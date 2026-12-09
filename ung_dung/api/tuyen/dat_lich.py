from fastapi import APIRouter, Body, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession

from ung_dung.api.phu_thuoc import (
    lay_nguoi_dung_tuy_chon,
    yeu_cau_vai_tro,
)
from ung_dung.co_so_du_lieu.ket_noi import lay_phien_csdl
from ung_dung.co_so_du_lieu.luoc_do import (
    CapNhatDatLichYeuCau,
    DatLichPhanHoi,
    TaoDatLichYeuCau,
    TraCuuDatLichYeuCau,
)
from ung_dung.co_so_du_lieu.mo_hinh import NguoiDung, VaiTro
from ung_dung.thao_tac.dat_lich import (
    cap_nhat_trang_thai_dat_lich,
    huy_lich_hen_nguoi_thue,
    huy_lich_hen_theo_thong_tin,
    lay_lich_hen_cua_chu_tro,
    lay_lich_hen_cua_nguoi_thue,
    tao_dat_lich,
    tra_cuu_lich_hen_theo_thong_tin,
)


router = APIRouter(prefix="/dat-lich", tags=["Đặt lịch"])


@router.get("/nguoi-thue", response_model=list[DatLichPhanHoi])
async def lay_lich_hen_cua_toi(
    phien: AsyncSession = Depends(lay_phien_csdl),
    nguoi_dung: NguoiDung = Depends(yeu_cau_vai_tro([VaiTro.TENANT])),  # Chỉ người thuê
):
    return await lay_lich_hen_cua_nguoi_thue(phien, nguoi_dung.ma_nguoi_dung)


@router.post("/tra-cuu", response_model=list[DatLichPhanHoi])
async def tra_cuu_lich_hen(
    du_lieu: TraCuuDatLichYeuCau,
    phien: AsyncSession = Depends(lay_phien_csdl),
):
    """Tra cứu lịch hẹn khi chưa đăng nhập bằng họ tên và số điện thoại."""
    return await tra_cuu_lich_hen_theo_thong_tin(
        phien, du_lieu.ten_lien_he, du_lieu.sdt_lien_he
    )


@router.post("/{ma_phong}", response_model=DatLichPhanHoi)
async def dat_lich_xem_phong(
    ma_phong: int,
    du_lieu: TaoDatLichYeuCau,
    phien: AsyncSession = Depends(lay_phien_csdl),
    nguoi_dung: NguoiDung | None = Depends(lay_nguoi_dung_tuy_chon),
):
    try:
        if nguoi_dung is not None and nguoi_dung.vai_tro != VaiTro.TENANT:
            raise HTTPException(
                status_code=403,
                detail="Chủ trọ không thể đặt lịch hoặc sử dụng chức năng của người thuê",
            )
        ma_nguoi_thue = nguoi_dung.ma_nguoi_dung if nguoi_dung else None
        return await tao_dat_lich(phien, du_lieu, ma_phong, ma_nguoi_thue)
    except ValueError as e:
        msg = str(e)
        code = 404 if "không tồn tại" in msg.lower() else 400
        raise HTTPException(status_code=code, detail=msg)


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
        phien,
        ma_dat_lich,
        nguoi_dung.ma_nguoi_dung,
        du_lieu.trang_thai,
        du_lieu.phan_hoi_chu_tro,
    )
    if not dat_lich:
        raise HTTPException(
            status_code=404,
            detail="Không tìm thấy lịch hẹn hoặc bạn không có quyền cập nhật",
        )
    return dat_lich


@router.put("/{ma_dat_lich}/huy", response_model=DatLichPhanHoi)
async def huy_lich_hen(
    ma_dat_lich: int,
    du_lieu: TraCuuDatLichYeuCau | None = Body(default=None),
    phien: AsyncSession = Depends(lay_phien_csdl),
    nguoi_dung: NguoiDung | None = Depends(lay_nguoi_dung_tuy_chon),
):
    try:
        if nguoi_dung is not None:
            if nguoi_dung.vai_tro != VaiTro.TENANT:
                raise HTTPException(
                    status_code=403,
                    detail="Bạn không có quyền thực hiện hành động này",
                )
            return await huy_lich_hen_nguoi_thue(
                phien, ma_dat_lich, nguoi_dung.ma_nguoi_dung
            )
        if du_lieu is not None:
            return await huy_lich_hen_theo_thong_tin(
                phien, ma_dat_lich, du_lieu.ten_lien_he, du_lieu.sdt_lien_he
            )
        if nguoi_dung is None:
            raise HTTPException(
                status_code=401,
                detail="Vui lòng đăng nhập hoặc nhập đúng họ tên và số điện thoại",
            )
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
