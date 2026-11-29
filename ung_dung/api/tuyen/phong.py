from fastapi import APIRouter, Depends, status
from sqlalchemy.ext.asyncio import AsyncSession
from ung_dung.co_so_du_lieu.luoc_do import CapNhatPhongYeuCau
from ung_dung.co_so_du_lieu.mo_hinh import TrangThaiTinDang
from ung_dung.thao_tac.phong import (
    lay_danh_sach_phong_cho_duyet,
    cap_nhat_trang_thai_phong,
)
from typing import Optional
import os
import shutil
import uuid
from fastapi import UploadFile, File
from fastapi import HTTPException
from ung_dung.api.phu_thuoc import lay_nguoi_dung_hien_tai, yeu_cau_vai_tro
from ung_dung.co_so_du_lieu.ket_noi import lay_phien_csdl
from ung_dung.co_so_du_lieu.luoc_do import TaoPhongYeuCau, PhongPhanHoi
from ung_dung.co_so_du_lieu.mo_hinh import NguoiDung, VaiTro
from ung_dung.thao_tac.phong import (
    tao_phong_moi,
    lay_danh_sach_phong_cua_toi,
    lay_danh_sach_phong_da_duyet,
)
from typing import Optional
from decimal import Decimal
from fastapi import Query

router = APIRouter(prefix="/phong", tags=["Quản lý Phòng"])


@router.post("/{ma_phong}/upload-anh")
async def upload_anh_phong(
    ma_phong: int,
    files: list[UploadFile] = File(...),
    phien: AsyncSession = Depends(lay_phien_csdl),
    nguoi_dung: NguoiDung = Depends(yeu_cau_vai_tro([VaiTro.LANDLORD])),
):
    """API cho phép chủ trọ upload nhiều ảnh cho 1 phòng."""
    from ung_dung.co_so_du_lieu.mo_hinh import AnhPhong, Phong
    from sqlalchemy import select

    # 1. Kiểm tra phòng có tồn tại và thuộc chủ trọ này không
    ket_qua = await phien.execute(
        select(Phong).where(
            Phong.ma_phong == ma_phong, Phong.ma_chu_tro == nguoi_dung.ma_nguoi_dung
        )
    )
    phong = ket_qua.scalar_one_or_none()
    if not phong:
        raise HTTPException(
            status_code=403, detail="Bạn không có quyền thêm ảnh cho phòng này."
        )

    # 2. Tạo thư mục nếu chưa có
    thu_muc_luu = "tai_nguyen/hinh_anh/phong"
    os.makedirs(thu_muc_luu, exist_ok=True)

    danh_sach_da_luu = []

    # 3. Duyệt từng file và lưu
    for file in files:
        # Tạo tên file ngẫu nhiên để không bị trùng (VD: 123e4567-e89b-12d3-a456-426614174000.jpg)
        ext = file.filename.split(".")[-1]
        ten_file_moi = f"{uuid.uuid4()}.{ext}"
        duong_dan_luu = os.path.join(thu_muc_luu, ten_file_moi)

        # Lưu file vật lý
        with open(duong_dan_luu, "wb") as buffer:
            shutil.copyfileobj(file.file, buffer)

        # Lưu đường dẫn vào Database
        anh_moi = AnhPhong(
            ma_phong=ma_phong,
            duong_dan_anh=f"/tai-nguyen/hinh_anh/phong/{ten_file_moi}",
            la_anh_chinh=(len(danh_sach_da_luu) == 0),  # Ảnh đầu tiên làm ảnh chính
        )
        phien.add(anh_moi)
        danh_sach_da_luu.append(anh_moi.duong_dan_anh)

    await phien.commit()
    return {
        "thong_bao": f"Đã upload thành công {len(danh_sach_da_luu)} ảnh",
        "danh_sach_anh": danh_sach_da_luu,
    }


@router.get("/cho-duyet", response_model=list[PhongPhanHoi])
async def danh_sach_phong_cho_duyet(
    phien: AsyncSession = Depends(lay_phien_csdl),
    nguoi_dung: NguoiDung = Depends(yeu_cau_vai_tro([VaiTro.ADMIN])),  # Chỉ Admin
):
    """API dành riêng cho Admin lấy danh sách chờ duyệt."""
    return await lay_danh_sach_phong_cho_duyet(phien)


@router.put("/{ma_phong}/duyet", response_model=PhongPhanHoi)
async def duyet_phong(
    ma_phong: int,
    trang_thai_moi: TrangThaiTinDang,  # Truyền vào APPROVED hoặc REJECTED
    phien: AsyncSession = Depends(lay_phien_csdl),
    nguoi_dung: NguoiDung = Depends(yeu_cau_vai_tro([VaiTro.ADMIN])),
):
    """API dành riêng cho Admin để duyệt hoặc từ chối tin."""
    if trang_thai_moi not in [TrangThaiTinDang.APPROVED, TrangThaiTinDang.REJECTED]:
        raise HTTPException(
            status_code=400, detail="Chỉ được duyệt APPROVED hoặc REJECTED"
        )

    phong = await cap_nhat_trang_thai_phong(phien, ma_phong, trang_thai_moi)
    if not phong:
        raise HTTPException(status_code=404, detail="Không tìm thấy phòng")
    return phong


@router.post(
    "/dang-tin", response_model=PhongPhanHoi, status_code=status.HTTP_201_CREATED
)
async def dang_tin_phong(
    du_lieu: TaoPhongYeuCau,
    phien: AsyncSession = Depends(lay_phien_csdl),
    # Chỉ LANDLORD mới được gọi API này
    nguoi_dung: NguoiDung = Depends(yeu_cau_vai_tro([VaiTro.LANDLORD])),
):
    """Dành cho Chủ trọ đăng tin phòng mới."""
    phong_moi = await tao_phong_moi(phien, du_lieu, nguoi_dung.ma_nguoi_dung)
    return phong_moi


@router.get("/cua-toi", response_model=list[PhongPhanHoi])
async def danh_sach_phong_cua_toi(
    phien: AsyncSession = Depends(lay_phien_csdl),
    nguoi_dung: NguoiDung = Depends(yeu_cau_vai_tro([VaiTro.LANDLORD])),
):
    """Lấy danh sách phòng do chính chủ trọ này đăng."""
    return await lay_danh_sach_phong_cua_toi(phien, nguoi_dung.ma_nguoi_dung)


@router.get("/", response_model=list[PhongPhanHoi])
async def danh_sach_phong_cong_khai(
    tu_khoa: Optional[str] = None,
    ma_khu_vuc: Optional[int] = None,
    gia_min: Optional[Decimal] = None,
    gia_max: Optional[Decimal] = None,
    dien_tich_min: Optional[float] = None,
    dien_tich_max: Optional[float] = None,
    tien_ich_ids: Optional[list[int]] = Query(None),  # Nhận mảng ID
    phien: AsyncSession = Depends(lay_phien_csdl),
):
    from ung_dung.thao_tac.phong import tim_kiem_phong

    return await tim_kiem_phong(
        phien,
        tu_khoa,
        ma_khu_vuc,
        gia_min,
        gia_max,
        dien_tich_min,
        dien_tich_max,
        tien_ich_ids,
    )


@router.get("/{ma_phong}/chi-tiet")
async def lay_chi_tiet_phong(
    ma_phong: int,
    phien: AsyncSession = Depends(lay_phien_csdl),
):
    from sqlalchemy import select
    from sqlalchemy.orm import selectinload
    from ung_dung.co_so_du_lieu.mo_hinh import (
        NguoiDung,
        Phong,
        TrangThaiTinDang,
    )

    ket_qua = await phien.execute(
        select(Phong)
        .options(selectinload(Phong.danh_sach_anh))
        .where(
            Phong.ma_phong == ma_phong,
            Phong.trang_thai_tin_dang == TrangThaiTinDang.APPROVED,
        )
    )
    phong = ket_qua.scalar_one_or_none()
    if not phong:
        raise HTTPException(status_code=404, detail="Không tìm thấy phòng")

    ket_qua_chu_tro = await phien.execute(
        select(NguoiDung).where(NguoiDung.ma_nguoi_dung == phong.ma_chu_tro)
    )
    chu_tro = ket_qua_chu_tro.scalar_one_or_none()
    if not chu_tro:
        raise HTTPException(status_code=404, detail="Không tìm thấy chủ trọ")

    danh_sach_anh = [
        anh.duong_dan_anh
        for anh in sorted(
            phong.danh_sach_anh,
            key=lambda item: (not item.la_anh_chinh, item.thu_tu),
        )
    ]

    return {
        "ma_phong": phong.ma_phong,
        "tieu_de": phong.tieu_de,
        "mo_ta": phong.mo_ta,
        "dia_chi": phong.dia_chi,
        "dien_tich_m2": phong.dien_tich_m2,
        "gia_thue": phong.gia_thue,
        "tien_coc": phong.tien_coc,
        "so_nguoi_toi_da": phong.so_nguoi_toi_da,
        "trang_thai_phong": phong.trang_thai_phong,
        "danh_sach_anh": danh_sach_anh,
        "chu_tro": {
            "ho_ten": chu_tro.ho_ten,
            "so_dien_thoai": chu_tro.so_dien_thoai,
            "avatar": chu_tro.duong_dan_anh_dai_dien,
        },
    }


@router.put("/{ma_phong}", response_model=PhongPhanHoi)
async def cap_nhat_thong_tin_phong(
    ma_phong: int,
    du_lieu: CapNhatPhongYeuCau,
    phien: AsyncSession = Depends(lay_phien_csdl),
    nguoi_dung: NguoiDung = Depends(yeu_cau_vai_tro([VaiTro.LANDLORD])),
):
    from ung_dung.thao_tac.phong import cap_nhat_phong

    phong = await cap_nhat_phong(
        phien, ma_phong, nguoi_dung.ma_nguoi_dung, du_lieu.model_dump()
    )
    if not phong:
        raise HTTPException(
            status_code=404, detail="Không tìm thấy phòng hoặc bạn không có quyền sửa!"
        )
    return phong


@router.delete("/{ma_phong}")
async def xoa_phong_cua_toi(
    ma_phong: int,
    phien: AsyncSession = Depends(lay_phien_csdl),
    nguoi_dung: NguoiDung = Depends(yeu_cau_vai_tro([VaiTro.LANDLORD])),
):
    from ung_dung.thao_tac.phong import xoa_phong

    try:
        thanh_cong = await xoa_phong(phien, ma_phong, nguoi_dung.ma_nguoi_dung)
        if not thanh_cong:
            raise HTTPException(
                status_code=404,
                detail="Không tìm thấy phòng hoặc bạn không có quyền xóa!",
            )
        return {"thong_bao": "Xóa phòng thành công!"}
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
