from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from ung_dung.co_so_du_lieu.mo_hinh import (
    NguoiDung,
    TrangThaiNguoiDung,
    VaiTro,
)


async def lay_danh_sach_nguoi_dung(phien: AsyncSession) -> list[NguoiDung]:
    """Lấy toàn bộ tài khoản để admin có thể kiểm tra cả hồ sơ đã vô hiệu hóa."""
    ket_qua = await phien.execute(
        select(NguoiDung)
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
        if (
            nguoi_dung.vai_tro == VaiTro.ADMIN
            and nguoi_dung.trang_thai == TrangThaiNguoiDung.ACTIVE
            and trang_thai_moi != TrangThaiNguoiDung.ACTIVE
        ):
            so_admin_dang_hoat_dong = await phien.scalar(
                select(func.count(NguoiDung.ma_nguoi_dung)).where(
                    NguoiDung.vai_tro == VaiTro.ADMIN,
                    NguoiDung.trang_thai == TrangThaiNguoiDung.ACTIVE,
                )
            )
            if (so_admin_dang_hoat_dong or 0) <= 1:
                raise ValueError("Không thể vô hiệu hóa quản trị viên cuối cùng.")

        nguoi_dung.trang_thai = trang_thai_moi
        await phien.commit()
        await phien.refresh(nguoi_dung)
    return nguoi_dung
