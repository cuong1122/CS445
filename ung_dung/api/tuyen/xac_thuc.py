from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy.ext.asyncio import AsyncSession
from ung_dung.co_so_du_lieu.luoc_do import DoiMatKhauYeuCau
from ung_dung.loi.bao_mat import bam_mat_khau, kiem_tra_mat_khau
from ung_dung.api.phu_thuoc import lay_nguoi_dung_hien_tai
from ung_dung.co_so_du_lieu.ket_noi import lay_phien_csdl
from ung_dung.co_so_du_lieu.luoc_do import (
    DangKyYeuCau,
    NguoiDungPhanHoi,
    TokenPhanHoi,
)
from ung_dung.co_so_du_lieu.mo_hinh import TrangThaiNguoiDung
from ung_dung.co_so_du_lieu.mo_hinh import NguoiDung, VaiTro
from ung_dung.loi.bao_mat import kiem_tra_mat_khau, tao_token_truy_cap
from ung_dung.thao_tac.nguoi_dung import (
    kiem_tra_ton_tai,
    lay_nguoi_dung_theo_ten_dang_nhap,
    tao_nguoi_dung_moi,
)
import os
import shutil
import uuid
from fastapi import UploadFile, File
from ung_dung.co_so_du_lieu.luoc_do import CapNhatNguoiDungYeuCau, NguoiDungPhanHoi
from ung_dung.thao_tac.nguoi_dung import cap_nhat_thong_tin
from ung_dung.api.phu_thuoc import lay_nguoi_dung_hien_tai

router = APIRouter(prefix="/xac-thuc", tags=["Xác thực"])


@router.put("/doi-mat-khau")
async def doi_mat_khau(
    du_lieu: DoiMatKhauYeuCau,
    phien: AsyncSession = Depends(lay_phien_csdl),
    nguoi_dung: NguoiDung = Depends(lay_nguoi_dung_hien_tai),
):
    # 1. Kiểm tra mật khẩu cũ có đúng không
    if not kiem_tra_mat_khau(du_lieu.mat_khau_cu, nguoi_dung.mat_khau_hash):
        raise HTTPException(
            status_code=400, detail="Mật khẩu hiện tại không chính xác!"
        )

    # 2. Băm mật khẩu mới và cập nhật
    nguoi_dung.mat_khau_hash = bam_mat_khau(du_lieu.mat_khau_moi)
    await phien.commit()

    return {"thong_bao": "Đổi mật khẩu thành công!"}


@router.post("/dang-ky", response_model=TokenPhanHoi, status_code=201)
async def dang_ky(
    du_lieu: DangKyYeuCau,
    phien: AsyncSession = Depends(lay_phien_csdl),
):
    # Không cho phép tự đăng ký ADMIN
    if du_lieu.vai_tro == VaiTro.ADMIN:
        raise HTTPException(
            status_code=403, detail="Không thể tự đăng ký vai trò ADMIN"
        )

    if await kiem_tra_ton_tai(
        phien, du_lieu.ten_dang_nhap, du_lieu.email, du_lieu.so_dien_thoai
    ):
        raise HTTPException(
            status_code=400,
            detail="Tên đăng nhập, email hoặc số điện thoại đã tồn tại",
        )

    nguoi_dung = await tao_nguoi_dung_moi(phien, du_lieu)
    token = tao_token_truy_cap(nguoi_dung.ma_nguoi_dung)
    return TokenPhanHoi(access_token=token)


@router.post("/dang-nhap", response_model=TokenPhanHoi)
async def dang_nhap(
    hinh_thuc: OAuth2PasswordRequestForm = Depends(),
    phien: AsyncSession = Depends(lay_phien_csdl),
):
    nguoi_dung = await lay_nguoi_dung_theo_ten_dang_nhap(phien, hinh_thuc.username)
    if not nguoi_dung or not kiem_tra_mat_khau(
        hinh_thuc.password, nguoi_dung.mat_khau_hash
    ):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Tên đăng nhập hoặc mật khẩu không chính xác",
            headers={"WWW-Authenticate": "Bearer"},
        )
    if nguoi_dung.trang_thai != TrangThaiNguoiDung.ACTIVE:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Tài khoản của bạn đã bị khóa hoặc xóa bởi Quản trị viên!",
        )

    token = tao_token_truy_cap(nguoi_dung.ma_nguoi_dung)
    return TokenPhanHoi(access_token=token)


@router.get("/toi", response_model=NguoiDungPhanHoi)
async def thong_tin_ca_nhan(
    nguoi_dung: NguoiDung = Depends(lay_nguoi_dung_hien_tai),
):
    """Trả về thông tin người dùng đang đăng nhập."""
    return nguoi_dung


@router.put("/cap-nhat-thong-tin", response_model=NguoiDungPhanHoi)
async def cap_nhat_ho_so(
    du_lieu: CapNhatNguoiDungYeuCau,
    phien: AsyncSession = Depends(lay_phien_csdl),
    nguoi_dung: NguoiDung = Depends(lay_nguoi_dung_hien_tai),
):
    return await cap_nhat_thong_tin(
        phien, nguoi_dung.ma_nguoi_dung, du_lieu.ho_ten, du_lieu.so_dien_thoai
    )


@router.post("/upload-avatar", response_model=NguoiDungPhanHoi)
async def upload_avatar(
    file: UploadFile = File(...),
    phien: AsyncSession = Depends(lay_phien_csdl),
    nguoi_dung: NguoiDung = Depends(lay_nguoi_dung_hien_tai),
):
    # Lưu ảnh vào thư mục tai_nguyen/hinh_anh/avatar
    thu_muc_luu = "tai_nguyen/hinh_anh/avatar"
    os.makedirs(thu_muc_luu, exist_ok=True)

    ext = file.filename.split(".")[-1]
    ten_file_moi = f"{uuid.uuid4()}.{ext}"
    duong_dan_luu = os.path.join(thu_muc_luu, ten_file_moi)

    with open(duong_dan_luu, "wb") as buffer:
        shutil.copyfileobj(file.file, buffer)

    # Cập nhật đường dẫn vào DB
    nguoi_dung.duong_dan_anh_dai_dien = f"/tai-nguyen/hinh_anh/avatar/{ten_file_moi}"
    await phien.commit()
    await phien.refresh(nguoi_dung)
    return nguoi_dung
