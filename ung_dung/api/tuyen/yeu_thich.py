from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.ext.asyncio import AsyncSession

from ung_dung.api.phu_thuoc import yeu_cau_vai_tro
from ung_dung.co_so_du_lieu.ket_noi import lay_phien_csdl
from ung_dung.co_so_du_lieu.mo_hinh import NguoiDung, VaiTro
from ung_dung.co_so_du_lieu.luoc_do import PhongPhanHoi
from ung_dung.thao_tac.yeu_thich import (
    thay_doi_yeu_thich,
    lay_danh_sach_phong_yeu_thich,
    lay_danh_sach_phong_yeu_thich_khach,
    lay_danh_sach_id_yeu_thich,
)

router = APIRouter(prefix="/yeu-thich", tags=["Yêu thích"])


@router.post("/{ma_phong}")
async def toggle_yeu_thich(
    ma_phong: int,
    phien: AsyncSession = Depends(lay_phien_csdl),
    nguoi_dung: NguoiDung = Depends(yeu_cau_vai_tro([VaiTro.TENANT]))
):
    """Thêm hoặc xóa phòng khỏi danh sách yêu thích"""
    try:
        trang_thai = await thay_doi_yeu_thich(phien, nguoi_dung.ma_nguoi_dung, ma_phong)
        return {"da_yeu_thich": trang_thai}
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))


@router.get("/", response_model=list[PhongPhanHoi])
async def danh_sach_phong_yeu_thich(
    phien: AsyncSession = Depends(lay_phien_csdl),
    nguoi_dung: NguoiDung = Depends(yeu_cau_vai_tro([VaiTro.TENANT]))
):
    return await lay_danh_sach_phong_yeu_thich(phien, nguoi_dung.ma_nguoi_dung)


@router.get("/ids")
async def danh_sach_id_yeu_thich(
    phien: AsyncSession = Depends(lay_phien_csdl),
    nguoi_dung: NguoiDung = Depends(yeu_cau_vai_tro([VaiTro.TENANT]))
):
    return await lay_danh_sach_id_yeu_thich(phien, nguoi_dung.ma_nguoi_dung)


@router.get("/khach", response_model=list[PhongPhanHoi])
async def danh_sach_phong_yeu_thich_khach(
    ma_phong: list[int] | None = Query(default=None),
    phien: AsyncSession = Depends(lay_phien_csdl),
):
    """Lấy các phòng công khai đã lưu trên trình duyệt của khách."""
    danh_sach_ma_phong = ma_phong or []
    if len(danh_sach_ma_phong) > 100:
        raise HTTPException(
            status_code=422, detail="Danh sách yêu thích tối đa 100 phòng"
        )
    return await lay_danh_sach_phong_yeu_thich_khach(phien, danh_sach_ma_phong)
