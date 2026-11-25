from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession

from ung_dung.api.phu_thuoc import yeu_cau_vai_tro
from ung_dung.co_so_du_lieu.ket_noi import lay_phien_csdl
from ung_dung.co_so_du_lieu.luoc_do import TaoHopDongYeuCau, HopDongPhanHoi
from ung_dung.co_so_du_lieu.mo_hinh import NguoiDung, VaiTro
from ung_dung.thao_tac.hop_dong import tao_hop_dong, lay_hop_dong_cua_chu_tro

router = APIRouter(prefix="/hop-dong", tags=["Hợp đồng"])


@router.post("/", response_model=HopDongPhanHoi)
async def tao_hop_dong_moi(
    du_lieu: TaoHopDongYeuCau,
    phien: AsyncSession = Depends(lay_phien_csdl),
    nguoi_dung: NguoiDung = Depends(yeu_cau_vai_tro([VaiTro.LANDLORD])),
):
    try:
        return await tao_hop_dong(phien, du_lieu, nguoi_dung.ma_nguoi_dung)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.get("/chu-tro", response_model=list[HopDongPhanHoi])
async def lay_hop_dong_cua_toi(
    phien: AsyncSession = Depends(lay_phien_csdl),
    nguoi_dung: NguoiDung = Depends(yeu_cau_vai_tro([VaiTro.LANDLORD])),
):
    return await lay_hop_dong_cua_chu_tro(phien, nguoi_dung.ma_nguoi_dung)
