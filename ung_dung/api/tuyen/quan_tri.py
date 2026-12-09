from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from ung_dung.api.phu_thuoc import yeu_cau_vai_tro
from ung_dung.co_so_du_lieu.ket_noi import lay_phien_csdl
from ung_dung.co_so_du_lieu.mo_hinh import NguoiDung, VaiTro, TrangThaiNguoiDung
from ung_dung.co_so_du_lieu.luoc_do import NguoiDungPhanHoi
from ung_dung.thao_tac.quan_tri import (
    lay_danh_sach_nguoi_dung,
    cap_nhat_trang_thai_nguoi_dung,
)

router = APIRouter(prefix="/quan-tri", tags=["Quản trị viên"])


@router.get("/nguoi-dung", response_model=list[NguoiDungPhanHoi])
async def get_danh_sach_nguoi_dung(
    phien: AsyncSession = Depends(lay_phien_csdl),
    nguoi_dung: NguoiDung = Depends(yeu_cau_vai_tro([VaiTro.ADMIN])),
):
    return await lay_danh_sach_nguoi_dung(phien)


@router.put("/nguoi-dung/{ma_nguoi_dung}/trang-thai", response_model=NguoiDungPhanHoi)
async def update_trang_thai(
    ma_nguoi_dung: int,
    trang_thai: TrangThaiNguoiDung,
    phien: AsyncSession = Depends(lay_phien_csdl),
    nguoi_dung: NguoiDung = Depends(yeu_cau_vai_tro([VaiTro.ADMIN])),
):
    if nguoi_dung.ma_nguoi_dung == ma_nguoi_dung:
        raise HTTPException(
            status_code=400, detail="Bạn không thể tự khóa/xóa chính mình!"
        )

    try:
        ket_qua = await cap_nhat_trang_thai_nguoi_dung(
            phien, ma_nguoi_dung, trang_thai
        )
    except ValueError as exc:
        raise HTTPException(status_code=409, detail=str(exc))
    if not ket_qua:
        raise HTTPException(status_code=404, detail="Không tìm thấy người dùng")
    return ket_qua
