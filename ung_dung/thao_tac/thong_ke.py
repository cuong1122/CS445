from sqlalchemy import and_, case, distinct, func, select
from sqlalchemy.ext.asyncio import AsyncSession
from ung_dung.co_so_du_lieu.mo_hinh import (
    NguoiDung,
    Phong,
    ChiPhi,
    DatLich,
    DanhMuc,
    HopDong,
    LoaiDanhMuc,
    TrangThaiNguoiDung,
    TrangThaiHopDong,
    TrangThaiPhong,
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


async def lay_thong_ke_khu_vuc(phien: AsyncSession) -> list[dict]:
    ket_qua = await phien.execute(
        select(
            DanhMuc.ma_danh_muc.label("ma_khu_vuc"),
            DanhMuc.ten.label("ten_khu_vuc"),
            func.count(
                distinct(
                    case(
                        (
                            Phong.trang_thai_tin_dang != TrangThaiTinDang.REMOVED,
                            Phong.ma_phong,
                        ),
                        else_=None,
                    )
                )
            ).label("tong_phong"),
            func.count(
                distinct(
                    case(
                        (
                            and_(
                                Phong.trang_thai_tin_dang == TrangThaiTinDang.APPROVED,
                                Phong.trang_thai_phong == TrangThaiPhong.AVAILABLE,
                            ),
                            Phong.ma_phong,
                        ),
                        else_=None,
                    )
                )
            ).label("phong_con_trong"),
            func.count(distinct(HopDong.ma_nguoi_thue)).label(
                "nguoi_thue_dang_o"
            ),
        )
        .select_from(DanhMuc)
        .outerjoin(Phong, Phong.ma_khu_vuc == DanhMuc.ma_danh_muc)
        .outerjoin(
            HopDong,
            and_(
                HopDong.ma_phong == Phong.ma_phong,
                HopDong.trang_thai == TrangThaiHopDong.ACTIVE,
            ),
        )
        .where(
            DanhMuc.loai == LoaiDanhMuc.AREA,
            DanhMuc.dang_su_dung.is_(True),
        )
        .group_by(DanhMuc.ma_danh_muc, DanhMuc.ten)
        .order_by(DanhMuc.ten)
    )
    return [
        {
            "ma_khu_vuc": hang.ma_khu_vuc,
            "ten_khu_vuc": hang.ten_khu_vuc,
            "tong_phong": hang.tong_phong,
            "nguoi_thue_dang_o": hang.nguoi_thue_dang_o,
            "phong_con_trong": hang.phong_con_trong,
        }
        for hang in ket_qua
    ]
