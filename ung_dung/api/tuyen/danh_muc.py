from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from ung_dung.co_so_du_lieu.ket_noi import lay_phien_csdl
from ung_dung.co_so_du_lieu.mo_hinh import DanhMuc, LoaiDanhMuc
from ung_dung.api.phu_thuoc import yeu_cau_vai_tro
from ung_dung.co_so_du_lieu.mo_hinh import NguoiDung, VaiTro
from ung_dung.co_so_du_lieu.luoc_do import (
    TaoDanhMucYeuCau,
    CapNhatDanhMucYeuCau,
    DanhMucPhanHoi,
)
from ung_dung.thao_tac.danh_muc import (
    lay_tat_ca_danh_muc_admin,
    tao_danh_muc,
    cap_nhat_danh_muc,
    doi_trang_thai_danh_muc,
    la_khu_vuc_da_nang,
)

router = APIRouter(prefix="/danh-muc", tags=["Danh mục"])


@router.get("/admin", response_model=list[DanhMucPhanHoi])
async def admin_lay_tat_ca_danh_muc(
    phien: AsyncSession = Depends(lay_phien_csdl),
    nguoi_dung: NguoiDung = Depends(yeu_cau_vai_tro([VaiTro.ADMIN])),
):
    return await lay_tat_ca_danh_muc_admin(phien)


@router.post("/", response_model=DanhMucPhanHoi)
async def admin_tao_danh_muc(
    du_lieu: TaoDanhMucYeuCau,
    phien: AsyncSession = Depends(lay_phien_csdl),
    nguoi_dung: NguoiDung = Depends(yeu_cau_vai_tro([VaiTro.ADMIN])),
):
    try:
        return await tao_danh_muc(phien, du_lieu)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.put("/{ma_danh_muc}", response_model=DanhMucPhanHoi)
async def admin_cap_nhat_danh_muc(
    ma_danh_muc: int,
    du_lieu: CapNhatDanhMucYeuCau,
    phien: AsyncSession = Depends(lay_phien_csdl),
    nguoi_dung: NguoiDung = Depends(yeu_cau_vai_tro([VaiTro.ADMIN])),
):
    try:
        dm = await cap_nhat_danh_muc(phien, ma_danh_muc, du_lieu)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    if not dm:
        raise HTTPException(status_code=404, detail="Không tìm thấy danh mục")
    return dm


@router.put("/{ma_danh_muc}/trang-thai", response_model=DanhMucPhanHoi)
async def admin_doi_trang_thai_danh_muc(
    ma_danh_muc: int,
    phien: AsyncSession = Depends(lay_phien_csdl),
    nguoi_dung: NguoiDung = Depends(yeu_cau_vai_tro([VaiTro.ADMIN])),
):
    dm = await doi_trang_thai_danh_muc(phien, ma_danh_muc)
    if not dm:
        raise HTTPException(status_code=404, detail="Không tìm thấy danh mục")
    return dm


@router.get("/loai-phong")
async def lay_danh_sach_loai_phong(phien: AsyncSession = Depends(lay_phien_csdl)):
    """Lấy danh sách loại phòng (ROOM_TYPE)"""
    ket_qua = await phien.execute(
        select(DanhMuc)
        .where(
            DanhMuc.loai == LoaiDanhMuc.ROOM_TYPE, DanhMuc.dang_su_dung == True
        )
        .order_by(DanhMuc.ma_danh_muc)
    )
    return ket_qua.scalars().all()


@router.get("/khu-vuc")
async def lay_danh_sach_khu_vuc(phien: AsyncSession = Depends(lay_phien_csdl)):
    """Lấy danh sách khu vực (AREA) tại Đà Nẵng"""
    ket_qua = await phien.execute(
        select(DanhMuc)
        .where(DanhMuc.loai == LoaiDanhMuc.AREA, DanhMuc.dang_su_dung == True)
        .order_by(DanhMuc.ma_danh_muc)
    )
    return [dm for dm in ket_qua.scalars().all() if la_khu_vuc_da_nang(dm.ten)]


@router.get("/tien-ich")
async def lay_danh_sach_tien_ich(phien: AsyncSession = Depends(lay_phien_csdl)):
    """Lấy danh sách tiện ích (AMENITY)"""
    ket_qua = await phien.execute(
        select(DanhMuc).where(
            DanhMuc.loai == LoaiDanhMuc.AMENITY, DanhMuc.dang_su_dung == True
        )
    )
    return ket_qua.scalars().all()
