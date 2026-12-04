from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession

from ung_dung.api.phu_thuoc import lay_nguoi_dung_hien_tai
from ung_dung.co_so_du_lieu.ket_noi import lay_phien_csdl
from ung_dung.co_so_du_lieu.mo_hinh import NguoiDung
from ung_dung.co_so_du_lieu.luoc_do import PhongPhanHoi
from ung_dung.thao_tac.yeu_thich import (
    thay_doi_yeu_thich,
    lay_danh_sach_phong_yeu_thich,
    lay_danh_sach_id_yeu_thich,
)

router = APIRouter(prefix="/yeu-thich", tags=["Yêu thích"])


@router.post("/{ma_phong}")
async def toggle_yeu_thich(
    ma_phong: int,
    phien: AsyncSession = Depends(lay_phien_csdl),
    nguoi_dung: NguoiDung = Depends(lay_nguoi_dung_hien_tai),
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
    nguoi_dung: NguoiDung = Depends(lay_nguoi_dung_hien_tai),
):
    return await lay_danh_sach_phong_yeu_thich(phien, nguoi_dung.ma_nguoi_dung)


@router.get("/ids")
async def danh_sach_id_yeu_thich(
    phien: AsyncSession = Depends(lay_phien_csdl),
    nguoi_dung: NguoiDung = Depends(lay_nguoi_dung_hien_tai),
):
    return await lay_danh_sach_id_yeu_thich(phien, nguoi_dung.ma_nguoi_dung)
