from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from ung_dung.co_so_du_lieu.mo_hinh import DanhMuc, LoaiDanhMuc, Phong
from ung_dung.co_so_du_lieu.luoc_do import TaoDanhMucYeuCau, CapNhatDanhMucYeuCau


async def lay_tat_ca_danh_muc_admin(phien: AsyncSession) -> list[DanhMuc]:
    ket_qua = await phien.execute(
        select(DanhMuc).order_by(DanhMuc.loai, DanhMuc.ma_danh_muc)
    )
    return list(ket_qua.scalars().all())


async def tao_danh_muc(phien: AsyncSession, du_lieu: TaoDanhMucYeuCau) -> DanhMuc:
    moi = DanhMuc(**du_lieu.model_dump())
    phien.add(moi)
    await phien.commit()
    await phien.refresh(moi)
    return moi


async def cap_nhat_danh_muc(
    phien: AsyncSession, ma_danh_muc: int, du_lieu: CapNhatDanhMucYeuCau
) -> DanhMuc | None:
    ket_qua = await phien.execute(
        select(DanhMuc).where(DanhMuc.ma_danh_muc == ma_danh_muc)
    )
    dm = ket_qua.scalar_one_or_none()
    if dm:
        dm.ten = du_lieu.ten
        await phien.commit()
        await phien.refresh(dm)
    return dm


async def doi_trang_thai_danh_muc(
    phien: AsyncSession, ma_danh_muc: int
) -> DanhMuc | None:
    ket_qua = await phien.execute(
        select(DanhMuc).where(DanhMuc.ma_danh_muc == ma_danh_muc)
    )
    dm = ket_qua.scalar_one_or_none()
    if dm:
        dm.dang_su_dung = not dm.dang_su_dung
        await phien.commit()
        await phien.refresh(dm)
    return dm
