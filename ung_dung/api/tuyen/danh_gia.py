from typing import Optional

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from ung_dung.api.phu_thuoc import lay_nguoi_dung_hien_tai, yeu_cau_vai_tro
from ung_dung.co_so_du_lieu.ket_noi import lay_phien_csdl
from ung_dung.co_so_du_lieu.luoc_do import TaoDanhGiaYeuCau, DanhGiaPhanHoi
from ung_dung.co_so_du_lieu.mo_hinh import NguoiDung, VaiTro, TrangThaiDanhGia
from ung_dung.thao_tac.danh_gia import (
    tao_danh_gia,
    lay_danh_sach_danh_gia_cua_phong,
    lay_danh_gia_cua_nguoi_thue,
    lay_tat_ca_danh_gia,
    cap_nhat_trang_thai_danh_gia,
    sua_danh_gia_cua_toi,
    xoa_danh_gia_cua_toi,
)

router = APIRouter(prefix="/danh-gia", tags=["Đánh giá"])


@router.post("/", response_model=DanhGiaPhanHoi)
async def gui_danh_gia(
    du_lieu: TaoDanhGiaYeuCau,
    phien: AsyncSession = Depends(lay_phien_csdl),
    nguoi_dung: NguoiDung = Depends(yeu_cau_vai_tro([VaiTro.TENANT])),
):
    try:
        return await tao_danh_gia(phien, du_lieu, nguoi_dung.ma_nguoi_dung)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.get("/phong/{ma_phong}")
async def get_danh_gia_cua_phong(
    ma_phong: int, phien: AsyncSession = Depends(lay_phien_csdl)
):
    return await lay_danh_sach_danh_gia_cua_phong(phien, ma_phong)


@router.get(
    "/hop-dong/{ma_hop_dong}", response_model=Optional[DanhGiaPhanHoi]
)
async def get_danh_gia_cua_hop_dong(
    ma_hop_dong: int,
    phien: AsyncSession = Depends(lay_phien_csdl),
    nguoi_dung: NguoiDung = Depends(yeu_cau_vai_tro([VaiTro.TENANT])),
):
    return await lay_danh_gia_cua_nguoi_thue(
        phien, ma_hop_dong, nguoi_dung.ma_nguoi_dung
    )


@router.put("/{ma_danh_gia}", response_model=DanhGiaPhanHoi)
async def sua_danh_gia(
    ma_danh_gia: int,
    so_sao: int,
    nhan_xet: str | None = None,
    phien: AsyncSession = Depends(lay_phien_csdl),
    nguoi_dung: NguoiDung = Depends(yeu_cau_vai_tro([VaiTro.TENANT])),
):
    dg = await sua_danh_gia_cua_toi(
        phien, ma_danh_gia, nguoi_dung.ma_nguoi_dung, so_sao, nhan_xet
    )
    if not dg:
        raise HTTPException(status_code=404, detail="Không tìm thấy đánh giá của bạn")
    return dg


@router.delete("/{ma_danh_gia}", response_model=DanhGiaPhanHoi)
async def xoa_danh_gia(
    ma_danh_gia: int,
    phien: AsyncSession = Depends(lay_phien_csdl),
    nguoi_dung: NguoiDung = Depends(yeu_cau_vai_tro([VaiTro.TENANT])),
):
    dg = await xoa_danh_gia_cua_toi(
        phien, ma_danh_gia, nguoi_dung.ma_nguoi_dung
    )
    if not dg:
        raise HTTPException(status_code=404, detail="Không tìm thấy đánh giá của bạn")
    return dg


@router.get("/admin", response_model=list[dict])
async def get_tat_ca_danh_gia(
    phien: AsyncSession = Depends(lay_phien_csdl),
    nguoi_dung: NguoiDung = Depends(yeu_cau_vai_tro([VaiTro.ADMIN])),
):
    return await lay_tat_ca_danh_gia(phien)


@router.put("/{ma_danh_gia}/trang-thai", response_model=DanhGiaPhanHoi)
async def update_trang_thai_danh_gia(
    ma_danh_gia: int,
    trang_thai: TrangThaiDanhGia,
    phien: AsyncSession = Depends(lay_phien_csdl),
    nguoi_dung: NguoiDung = Depends(yeu_cau_vai_tro([VaiTro.ADMIN])),
):
    dg = await cap_nhat_trang_thai_danh_gia(phien, ma_danh_gia, trang_thai)
    if not dg:
        raise HTTPException(status_code=404, detail="Không tìm thấy đánh giá")
    return dg
