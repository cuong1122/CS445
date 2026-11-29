from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from ung_dung.co_so_du_lieu.mo_hinh import NguoiDung, TrangThaiNguoiDung


async def lay_danh_sach_nguoi_dung(phien: AsyncSession) -> list[NguoiDung]:
    """Lấy tất cả người dùng, trừ những người đã bị xóa (DELETED)"""
    ket_qua = await phien.execute(
        select(NguoiDung)
        .where(NguoiDung.trang_thai != TrangThaiNguoiDung.DELETED)
        .order_by(NguoiDung.ma_nguoi_dung.desc())
    )
    return list(ket_qua.scalars().all())


async def cap_nhat_trang_thai_nguoi_dung(
    phien: AsyncSession, ma_nguoi_dung: int, trang_thai_moi: TrangThaiNguoiDung
) -> NguoiDung | None:
    ket_qua = await phien.execute(
        select(NguoiDung).where(NguoiDung.ma_nguoi_dung == ma_nguoi_dung)
    )
    nguoi_dung = ket_qua.scalar_one_or_none()

    if nguoi_dung:
        nguoi_dung.trang_thai = trang_thai_moi
        await phien.commit()
        await phien.refresh(nguoi_dung)
    return nguoi_dung
