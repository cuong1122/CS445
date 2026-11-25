from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from ung_dung.co_so_du_lieu.mo_hinh import HopDong, Phong, TrangThaiPhong
from ung_dung.co_so_du_lieu.luoc_do import TaoHopDongYeuCau


async def tao_hop_dong(
    phien: AsyncSession, du_lieu: TaoHopDongYeuCau, ma_chu_tro: int
) -> HopDong:
    # 1. Kiểm tra xem phòng có đúng của chủ trọ này không và còn trống không
    ket_qua = await phien.execute(
        select(Phong).where(
            Phong.ma_phong == du_lieu.ma_phong, Phong.ma_chu_tro == ma_chu_tro
        )
    )
    phong = ket_qua.scalar_one_or_none()

    if not phong:
        raise ValueError("Phòng không tồn tại hoặc không thuộc quyền quản lý của bạn.")
    if phong.trang_thai_phong == TrangThaiPhong.RENTED:
        raise ValueError("Phòng này đã được cho thuê.")

    # 2. Tạo hợp đồng
    hop_dong_moi = HopDong(**du_lieu.model_dump())
    phien.add(hop_dong_moi)

    # 3. Cập nhật trạng thái phòng thành RENTED (Đã cho thuê)
    phong.trang_thai_phong = TrangThaiPhong.RENTED

    await phien.commit()
    await phien.refresh(hop_dong_moi)
    return hop_dong_moi


async def lay_hop_dong_cua_chu_tro(
    phien: AsyncSession, ma_chu_tro: int
) -> list[HopDong]:
    ket_qua = await phien.execute(
        select(HopDong)
        .join(Phong)
        .where(Phong.ma_chu_tro == ma_chu_tro)
        .order_by(HopDong.ngay_tao.desc())
    )
    return list(ket_qua.scalars().all())
