from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from ung_dung.co_so_du_lieu.mo_hinh import (
    HopDong,
    NguoiDung,
    Phong,
    TrangThaiHopDong,
    TrangThaiNguoiDung,
    TrangThaiPhong,
    TrangThaiTinDang,
    VaiTro,
)
from ung_dung.co_so_du_lieu.luoc_do import TaoHopDongYeuCau


async def tao_hop_dong(
    phien: AsyncSession, du_lieu: TaoHopDongYeuCau, ma_chu_tro: int
) -> HopDong:
    # 1. Kiểm tra xem phòng có đúng của chủ trọ này không, đã duyệt và còn trống không
    ket_qua = await phien.execute(
        select(Phong).where(
            Phong.ma_phong == du_lieu.ma_phong, Phong.ma_chu_tro == ma_chu_tro
        )
    )
    phong = ket_qua.scalar_one_or_none()

    if not phong:
        raise ValueError("Phòng không tồn tại hoặc không thuộc quyền quản lý của bạn.")
    if phong.trang_thai_tin_dang != TrangThaiTinDang.APPROVED:
        raise ValueError("Phòng chưa được duyệt, không thể tạo hợp đồng.")
    if phong.trang_thai_phong == TrangThaiPhong.RENTED:
        raise ValueError("Phòng này đã được cho thuê.")

    # 2. Kiểm tra người thuê tồn tại, đúng vai trò TENANT và đang ACTIVE
    ket_qua_nt = await phien.execute(
        select(NguoiDung).where(NguoiDung.ma_nguoi_dung == du_lieu.ma_nguoi_thue)
    )
    nguoi_thue = ket_qua_nt.scalar_one_or_none()
    if (
        not nguoi_thue
        or nguoi_thue.vai_tro != VaiTro.TENANT
        or nguoi_thue.trang_thai != TrangThaiNguoiDung.ACTIVE
    ):
        raise ValueError("Người thuê không tồn tại hoặc tài khoản không hợp lệ.")

    # 3. Tạo hợp đồng
    hop_dong_moi = HopDong(**du_lieu.model_dump())
    phien.add(hop_dong_moi)

    # 4. Cập nhật trạng thái phòng thành RENTED (Đã cho thuê)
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

async def lay_hop_dong_cua_nguoi_thue(
    phien: AsyncSession, ma_nguoi_thue: int
) -> list[HopDong]:
    ket_qua = await phien.execute(
        select(HopDong)
        .where(HopDong.ma_nguoi_thue == ma_nguoi_thue)
        .order_by(HopDong.ngay_tao.desc())
    )
    return list(ket_qua.scalars().all())


async def cap_nhat_trang_thai_hop_dong(
    phien: AsyncSession,
    ma_hop_dong: int,
    ma_chu_tro: int,
    trang_thai_moi: TrangThaiHopDong,
) -> HopDong:
    """Kết thúc hoặc hủy hợp đồng (ACTIVE -> ENDED/CANCELLED) và trả phòng về AVAILABLE."""
    if trang_thai_moi not in [TrangThaiHopDong.ENDED, TrangThaiHopDong.CANCELLED]:
        raise ValueError("Chỉ được chuyển trạng thái sang ENDED hoặc CANCELLED.")

    ket_qua = await phien.execute(
        select(HopDong, Phong)
        .join(Phong, HopDong.ma_phong == Phong.ma_phong)
        .where(HopDong.ma_hop_dong == ma_hop_dong, Phong.ma_chu_tro == ma_chu_tro)
    )
    row = ket_qua.first()
    if not row:
        raise ValueError("Không tìm thấy hợp đồng hoặc bạn không có quyền cập nhật.")
    hop_dong, phong = row

    if hop_dong.trang_thai != TrangThaiHopDong.ACTIVE:
        raise ValueError("Chỉ có thể kết thúc hoặc hủy hợp đồng đang ở trạng thái ACTIVE.")

    hop_dong.trang_thai = trang_thai_moi

    # Kiểm tra còn hợp đồng ACTIVE nào khác cho phòng này không
    hd_khac = await phien.execute(
        select(HopDong).where(
            HopDong.ma_phong == phong.ma_phong,
            HopDong.ma_hop_dong != ma_hop_dong,
            HopDong.trang_thai == TrangThaiHopDong.ACTIVE,
        )
    )
    if not hd_khac.scalar_one_or_none():
        phong.trang_thai_phong = TrangThaiPhong.AVAILABLE

    await phien.commit()
    await phien.refresh(hop_dong)
    return hop_dong