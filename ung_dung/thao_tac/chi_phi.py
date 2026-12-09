from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from ung_dung.co_so_du_lieu.mo_hinh import (
    ChiPhi,
    HopDong,
    Phong,
    TrangThaiHopDong,
)
from ung_dung.co_so_du_lieu.luoc_do import TaoChiPhiYeuCau
from datetime import datetime


async def tao_chi_phi(
    phien: AsyncSession, du_lieu: TaoChiPhiYeuCau, ma_chu_tro: int
) -> ChiPhi:
    # 0. Chỉ lập hóa đơn cho hợp đồng đang hiệu lực và thuộc khu trọ của chủ trọ
    ket_qua_hd = await phien.execute(
        select(HopDong)
        .join(Phong, HopDong.ma_phong == Phong.ma_phong)
        .where(
            HopDong.ma_hop_dong == du_lieu.ma_hop_dong,
            Phong.ma_chu_tro == ma_chu_tro,
            HopDong.trang_thai == TrangThaiHopDong.ACTIVE,
        )
    )
    hop_dong = ket_qua_hd.scalar_one_or_none()
    if not hop_dong:
        raise ValueError(
            "Hợp đồng không tồn tại, không thuộc khu trọ của bạn "
            "hoặc không đang hiệu lực!"
        )

    thang_moi = du_lieu.thang_tinh_phi
    thang_bat_dau = hop_dong.ngay_bat_dau.replace(day=1)
    thang_ket_thuc = (
        hop_dong.ngay_ket_thuc.replace(day=1)
        if hop_dong.ngay_ket_thuc
        else datetime.now().date().replace(day=1)
    )
    if thang_moi < thang_bat_dau or thang_moi > thang_ket_thuc:
        raise ValueError("Tháng tính phí phải nằm trong thời hạn hợp đồng!")

    thang_hien_tai = datetime.now().date().replace(day=1)
    if thang_moi > thang_hien_tai:
        raise ValueError("Không thể tạo hóa đơn cho tháng chưa đến!")

    # 1. Kiểm tra xem tháng này đã tạo hóa đơn chưa (tránh trùng lặp)
    ket_qua_cp = await phien.execute(
        select(ChiPhi).where(
            ChiPhi.ma_hop_dong == du_lieu.ma_hop_dong,
            ChiPhi.thang_tinh_phi == du_lieu.thang_tinh_phi,
        )
    )
    if ket_qua_cp.scalar_one_or_none():
        raise ValueError("Hóa đơn cho tháng này đã tồn tại!")

    # 2. Tạo hóa đơn mới
    chi_phi_moi = ChiPhi(
        ma_hop_dong=du_lieu.ma_hop_dong,
        thang_tinh_phi=du_lieu.thang_tinh_phi,
        tien_phong=hop_dong.gia_thue_chot,
        tien_dien=du_lieu.tien_dien,
        tien_nuoc=du_lieu.tien_nuoc,
        phi_khac=du_lieu.phi_khac,
        trang_thai_thanh_toan="UNPAID",
    )
    phien.add(chi_phi_moi)
    await phien.commit()
    await phien.refresh(chi_phi_moi)
    return chi_phi_moi


async def lay_chi_phi_theo_hop_dong(
    phien: AsyncSession, ma_hop_dong: int
) -> list[ChiPhi]:
    ket_qua = await phien.execute(
        select(ChiPhi)
        .where(ChiPhi.ma_hop_dong == ma_hop_dong)
        .order_by(ChiPhi.thang_tinh_phi.desc())
    )
    return list(ket_qua.scalars().all())


async def lay_tat_ca_chi_phi_cua_chu_tro(
    phien: AsyncSession, ma_chu_tro: int
) -> list[ChiPhi]:
    # Lấy tất cả hóa đơn của tất cả các phòng thuộc chủ trọ này
    ket_qua = await phien.execute(
        select(ChiPhi)
        .join(HopDong, ChiPhi.ma_hop_dong == HopDong.ma_hop_dong)
        .join(Phong, HopDong.ma_phong == Phong.ma_phong)
        .where(Phong.ma_chu_tro == ma_chu_tro)
        .order_by(ChiPhi.ngay_tao.desc())
    )
    return list(ket_qua.scalars().all())


async def lay_chi_phi_cua_nguoi_thue(
    phien: AsyncSession, ma_nguoi_thue: int
) -> list[ChiPhi]:
    """Lấy tất cả hóa đơn thuộc các hợp đồng của người thuê này."""
    ket_qua = await phien.execute(
        select(ChiPhi)
        .join(HopDong, ChiPhi.ma_hop_dong == HopDong.ma_hop_dong)
        .where(HopDong.ma_nguoi_thue == ma_nguoi_thue)
        .order_by(ChiPhi.thang_tinh_phi.desc())
    )
    return list(ket_qua.scalars().all())


async def danh_dau_thanh_toan(
    phien: AsyncSession, ma_chi_phi: int, ma_chu_tro: int
) -> ChiPhi | None:
    """Chủ trọ xác nhận đã thu đủ tiền hóa đơn."""
    ket_qua = await phien.execute(
        select(ChiPhi)
        .join(HopDong, ChiPhi.ma_hop_dong == HopDong.ma_hop_dong)
        .join(Phong, HopDong.ma_phong == Phong.ma_phong)
        .where(ChiPhi.ma_chi_phi == ma_chi_phi, Phong.ma_chu_tro == ma_chu_tro)
    )
    chi_phi = ket_qua.scalar_one_or_none()
    if chi_phi:
        chi_phi.ngay_thanh_toan = datetime.now()
        chi_phi.trang_thai_thanh_toan = "PAID"
        await phien.commit()
        await phien.refresh(chi_phi)
    return chi_phi


async def nguoi_thue_xac_nhan_da_thanh_toan(
    phien: AsyncSession, ma_chi_phi: int, ma_nguoi_thue: int
) -> ChiPhi | None:
    """Người thuê báo đã thanh toán; Chủ trọ vẫn phải xác nhận cuối cùng."""
    ket_qua = await phien.execute(
        select(ChiPhi)
        .join(HopDong, ChiPhi.ma_hop_dong == HopDong.ma_hop_dong)
        .where(
            ChiPhi.ma_chi_phi == ma_chi_phi,
            HopDong.ma_nguoi_thue == ma_nguoi_thue,
        )
    )
    chi_phi = ket_qua.scalar_one_or_none()
    if chi_phi and chi_phi.trang_thai_thanh_toan == "UNPAID":
        chi_phi.trang_thai_thanh_toan = "PENDING_CONFIRMATION"
        await phien.commit()
        await phien.refresh(chi_phi)
    return chi_phi


async def hoan_tac_thanh_toan(
    phien: AsyncSession, ma_chi_phi: int, ma_chu_tro: int
) -> ChiPhi | None:
    """Chủ trọ mở lại hóa đơn khi xác nhận sai hoặc thanh toán bị hủy."""
    ket_qua = await phien.execute(
        select(ChiPhi)
        .join(HopDong, ChiPhi.ma_hop_dong == HopDong.ma_hop_dong)
        .join(Phong, HopDong.ma_phong == Phong.ma_phong)
        .where(ChiPhi.ma_chi_phi == ma_chi_phi, Phong.ma_chu_tro == ma_chu_tro)
    )
    chi_phi = ket_qua.scalar_one_or_none()
    if chi_phi:
        chi_phi.ngay_thanh_toan = None
        chi_phi.trang_thai_thanh_toan = "UNPAID"
        await phien.commit()
        await phien.refresh(chi_phi)
    return chi_phi
