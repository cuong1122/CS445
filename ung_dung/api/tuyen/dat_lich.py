from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession

from ung_dung.api.phu_thuoc import lay_nguoi_dung_hien_tai, yeu_cau_vai_tro
from ung_dung.co_so_du_lieu.ket_noi import lay_phien_csdl
from ung_dung.co_so_du_lieu.luoc_do import (
    TaoDatLichYeuCau,
    DatLichPhanHoi,
    CapNhatDatLichYeuCau,
)
from ung_dung.co_so_du_lieu.mo_hinh import NguoiDung, VaiTro
from ung_dung.thao_tac.dat_lich import (
    tao_dat_lich,
    lay_lich_hen_cua_chu_tro,
    cap_nhat_trang_thai_dat_lich,
)
from ung_dung.thao_tac.dat_lich import lay_lich_hen_cua_nguoi_thue


router = APIRouter(prefix="/dat-lich", tags=["Đặt lịch"])


@router.get("/nguoi-thue", response_model=list[DatLichPhanHoi])
async def lay_lich_hen_cua_toi(
    phien: AsyncSession = Depends(lay_phien_csdl),
    nguoi_dung: NguoiDung = Depends(yeu_cau_vai_tro([VaiTro.TENANT])),  # Chỉ người thuê
):
    return await lay_lich_hen_cua_nguoi_thue(phien, nguoi_dung.ma_nguoi_dung)


@router.post("/{ma_phong}", response_model=DatLichPhanHoi)
async def dat_lich_xem_phong(
    ma_phong: int,
    du_lieu: TaoDatLichYeuCau,
    phien: AsyncSession = Depends(lay_phien_csdl),
    nguoi_dung: NguoiDung = Depends(lay_nguoi_dung_hien_tai),  # Bắt buộc đăng nhập
):
    return await tao_dat_lich(phien, du_lieu, ma_phong, nguoi_dung.ma_nguoi_dung)


@router.get("/chu-tro", response_model=list[DatLichPhanHoi])
async def lay_lich_hen(
    phien: AsyncSession = Depends(lay_phien_csdl),
    nguoi_dung: NguoiDung = Depends(yeu_cau_vai_tro([VaiTro.LANDLORD])),
):
    return await lay_lich_hen_cua_chu_tro(phien, nguoi_dung.ma_nguoi_dung)


@router.put("/{ma_dat_lich}/trang-thai", response_model=DatLichPhanHoi)
async def cap_nhat_trang_thai(
    ma_dat_lich: int,
    du_lieu: CapNhatDatLichYeuCau,
    phien: AsyncSession = Depends(lay_phien_csdl),
    nguoi_dung: NguoiDung = Depends(yeu_cau_vai_tro([VaiTro.LANDLORD])),
):
    dat_lich = await cap_nhat_trang_thai_dat_lich(
        phien, ma_dat_lich, du_lieu.trang_thai, du_lieu.phan_hoi_chu_tro
    )
    if not dat_lich:
        raise HTTPException(status_code=404, detail="Không tìm thấy lịch hẹn")
    return dat_lich
