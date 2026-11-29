from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import AsyncSession
from ung_dung.co_so_du_lieu.mo_hinh import (
    NguoiDung,
    Phong,
    ChiPhi,
    DatLich,
    TrangThaiNguoiDung,
    TrangThaiTinDang,
    TrangThaiDatLich,
)


async def lay_so_lieu_tong_quan(phien: AsyncSession) -> dict:
    # 1. Tổng số người dùng (trừ những người đã xóa)
    sl_nguoi_dung = await phien.scalar(
        select(func.count(NguoiDung.ma_nguoi_dung)).where(
            NguoiDung.trang_thai != TrangThaiNguoiDung.DELETED
        )
    )

    # 2. Tổng số phòng
    sl_phong = await phien.scalar(select(func.count(Phong.ma_phong)))

    # 3. Số tin đang chờ duyệt
    sl_cho_duyet = await phien.scalar(
        select(func.count(Phong.ma_phong)).where(
            Phong.trang_thai_tin_dang == TrangThaiTinDang.PENDING
        )
    )

    # 4. Số lịch hẹn đang chờ xử lý
    sl_lich_hen = await phien.scalar(
        select(func.count(DatLich.ma_dat_lich)).where(
            DatLich.trang_thai == TrangThaiDatLich.PENDING
        )
    )

    # 5. Tổng doanh thu (Tính tổng các hóa đơn ĐÃ THANH TOÁN)
    doanh_thu = await phien.scalar(
        select(
            func.sum(
                ChiPhi.tien_phong
                + ChiPhi.tien_dien
                + ChiPhi.tien_nuoc
                + ChiPhi.phi_khac
            )
        ).where(ChiPhi.ngay_thanh_toan.isnot(None))
    )

    return {
        "tong_nguoi_dung": sl_nguoi_dung or 0,
        "tong_phong": sl_phong or 0,
        "tin_cho_duyet": sl_cho_duyet or 0,
        "lich_hen_cho": sl_lich_hen or 0,
        "tong_doanh_thu": float(doanh_thu) if doanh_thu else 0.0,
    }
