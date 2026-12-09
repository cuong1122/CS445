from fastapi import APIRouter, Depends, File, HTTPException, UploadFile, status
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession
from ung_dung.api.phu_thuoc import lay_nguoi_dung_hien_tai
from ung_dung.co_so_du_lieu.ket_noi import lay_phien_csdl
from ung_dung.co_so_du_lieu.luoc_do import (
    CapNhatNguoiDungYeuCau,
    DangKyYeuCau,
    DoiMatKhauYeuCau,
    NguoiDungPhanHoi,
    TokenPhanHoi,
)
from ung_dung.co_so_du_lieu.mo_hinh import NguoiDung, TrangThaiNguoiDung, VaiTro
from ung_dung.loi.anh import nhan_dien_dinh_dang_anh
from ung_dung.loi.bao_mat import bam_mat_khau, kiem_tra_mat_khau, tao_token_truy_cap
from ung_dung.loi.cloudinary import tai_anh_len_cloudinary, xoa_anh_cloudinary
from ung_dung.thao_tac.nguoi_dung import (
    cap_nhat_thong_tin,
    kiem_tra_ton_tai,
    lay_nguoi_dung_theo_ten_dang_nhap,
    tao_nguoi_dung_moi,
)

router = APIRouter(prefix="/xac-thuc", tags=["Xác thực"])
KICH_THUOC_AVATAR_TOI_DA = 2 * 1024 * 1024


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
    try:
        return await cap_nhat_thong_tin(
            phien,
            nguoi_dung.ma_nguoi_dung,
            du_lieu.ho_ten,
            du_lieu.so_dien_thoai,
            du_lieu.email,
        )
    except ValueError as exc:
        await phien.rollback()
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    except IntegrityError as exc:
        await phien.rollback()
        raise HTTPException(
            status_code=409,
            detail="Email hoặc số điện thoại đã được tài khoản khác sử dụng.",
        ) from exc


@router.post("/upload-avatar", response_model=NguoiDungPhanHoi)
async def upload_avatar(
    file: UploadFile = File(...),
    phien: AsyncSession = Depends(lay_phien_csdl),
    nguoi_dung: NguoiDung = Depends(lay_nguoi_dung_hien_tai),
):
    noi_dung = await file.read(KICH_THUOC_AVATAR_TOI_DA + 1)
    if not noi_dung:
        raise HTTPException(status_code=422, detail="Vui lòng chọn ảnh đại diện.")
    if len(noi_dung) > KICH_THUOC_AVATAR_TOI_DA:
        raise HTTPException(
            status_code=413, detail="Ảnh đại diện không được vượt quá 2 MB."
        )
    if not nhan_dien_dinh_dang_anh(noi_dung, file.content_type):
        raise HTTPException(
            status_code=422, detail="Chỉ chấp nhận ảnh JPG, PNG hoặc WebP."
        )

    anh_cloudinary = await tai_anh_len_cloudinary(
        noi_dung, thu_muc=f"tro_xanh/avatar/{nguoi_dung.ma_nguoi_dung}"
    )
    nguoi_dung.duong_dan_anh_dai_dien = anh_cloudinary.url
    try:
        await phien.commit()
    except Exception:
        await phien.rollback()
        await xoa_anh_cloudinary([anh_cloudinary.public_id])
        raise
    await phien.refresh(nguoi_dung)
    return nguoi_dung
