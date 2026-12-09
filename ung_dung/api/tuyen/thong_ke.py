from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession
from ung_dung.api.phu_thuoc import yeu_cau_vai_tro
from ung_dung.co_so_du_lieu.ket_noi import lay_phien_csdl
from ung_dung.co_so_du_lieu.mo_hinh import NguoiDung, VaiTro
from ung_dung.thao_tac.thong_ke import (
    lay_so_lieu_tong_quan,
    lay_thong_ke_khu_vuc,
)

router = APIRouter(prefix="/thong-ke", tags=["Thống kê"])


@router.get("/tong-quan")
async def get_thong_ke_tong_quan(
    phien: AsyncSession = Depends(lay_phien_csdl),
    nguoi_dung: NguoiDung = Depends(yeu_cau_vai_tro([VaiTro.ADMIN])),
):
    return await lay_so_lieu_tong_quan(phien)


@router.get("/khu-vuc")
async def get_thong_ke_khu_vuc(
    phien: AsyncSession = Depends(lay_phien_csdl),
    nguoi_dung: NguoiDung = Depends(yeu_cau_vai_tro([VaiTro.ADMIN])),
):
    return await lay_thong_ke_khu_vuc(phien)
