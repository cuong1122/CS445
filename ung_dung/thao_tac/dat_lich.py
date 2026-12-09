from sqlalchemy import or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.exc import IntegrityError
import secrets
from ung_dung.co_so_du_lieu.mo_hinh import (
    DatLich,
    Phong,
    TrangThaiDatLich,
    TrangThaiPhong,
    TrangThaiTinDang,
)
from ung_dung.co_so_du_lieu.luoc_do import TaoDatLichYeuCau, bay_gio_vn


def _ten_khop(ten_a: str, ten_b: str) -> bool:
    """So sánh họ tên đã chuẩn hóa khoảng trắng và không phân biệt hoa/thường."""
    return " ".join(ten_a.split()).casefold() == " ".join(ten_b.split()).casefold()


async def tao_dat_lich(
    phien: AsyncSession,
    du_lieu: TaoDatLichYeuCau,
    ma_phong: int,
    ma_nguoi_thue: int | None = None,
) -> DatLich:
    # 0. Kiểm tra phòng tồn tại, đã duyệt, còn trống và không phải của chính chủ trọ
    ket_qua_phong = await phien.execute(
        select(Phong).where(Phong.ma_phong == ma_phong)
    )
    phong = ket_qua_phong.scalar_one_or_none()
    if not phong or phong.trang_thai_tin_dang != TrangThaiTinDang.APPROVED:
        raise ValueError("Phòng không tồn tại hoặc chưa được duyệt")
    if phong.trang_thai_phong != TrangThaiPhong.AVAILABLE:
        raise ValueError("Phòng này hiện đã được cho thuê")
    if ma_nguoi_thue is not None and phong.ma_chu_tro == ma_nguoi_thue:
        raise ValueError("Bạn không thể tự đặt lịch xem phòng của chính mình")

    # 1. Lấy dữ liệu từ Pydantic
    du_lieu_dict = du_lieu.model_dump()
    if du_lieu_dict.get("ngay_hen") and du_lieu_dict["ngay_hen"].tzinfo is not None:
        du_lieu_dict["ngay_hen"] = du_lieu_dict["ngay_hen"].replace(tzinfo=None)

    # 2. Chặn đặt trùng cùng phòng, cùng người/SĐT, cùng giờ khi lịch còn PENDING/CONFIRMED
    dieu_kien_trung = [
        DatLich.ma_phong == ma_phong,
        DatLich.ngay_hen == du_lieu_dict["ngay_hen"],
        DatLich.trang_thai.in_(
            [TrangThaiDatLich.PENDING, TrangThaiDatLich.CONFIRMED]
        ),
    ]
    if ma_nguoi_thue is not None:
        dieu_kien_trung.append(
            or_(
                DatLich.ma_nguoi_thue == ma_nguoi_thue,
                DatLich.sdt_lien_he == du_lieu_dict["sdt_lien_he"],
            )
        )
    else:
        dieu_kien_trung.append(DatLich.sdt_lien_he == du_lieu_dict["sdt_lien_he"])

    trung_lich = await phien.execute(select(DatLich).where(*dieu_kien_trung).limit(1))
    if trung_lich.scalars().first():
        raise ValueError("Bạn đã đặt lịch xem phòng này vào khung giờ này rồi")

    # 3. Tạo bản ghi
    dat_lich_moi = DatLich(
        ma_phong=ma_phong,
        ma_nguoi_thue=ma_nguoi_thue,
        ma_tra_cuu=secrets.token_urlsafe(8),
        **du_lieu_dict,
    )
    phien.add(dat_lich_moi)
    try:
        await phien.commit()
    except IntegrityError:
        await phien.rollback()
        raise ValueError("Bạn đã đặt lịch xem phòng này vào khung giờ này rồi")
    await phien.refresh(dat_lich_moi)
    return dat_lich_moi


async def lay_lich_hen_cua_chu_tro(
    phien: AsyncSession, ma_chu_tro: int
) -> list[DatLich]:
    """Lấy danh sách lịch hẹn thuộc các phòng của chủ trọ này."""
    ket_qua = await phien.execute(
        select(DatLich)
        .join(Phong, DatLich.ma_phong == Phong.ma_phong)
        .where(Phong.ma_chu_tro == ma_chu_tro)
        .order_by(DatLich.ngay_tao.desc())
    )
    return list(ket_qua.scalars().all())


async def cap_nhat_trang_thai_dat_lich(
    phien: AsyncSession,
    ma_dat_lich: int,
    ma_chu_tro: int,
    trang_thai: TrangThaiDatLich,
    phan_hoi: str | None = None,
) -> DatLich | None:
    """Cập nhật trạng thái lịch hẹn nếu lịch hẹn thuộc phòng của chủ trọ."""
    ket_qua = await phien.execute(
        select(DatLich)
        .join(Phong, DatLich.ma_phong == Phong.ma_phong)
        .where(
            DatLich.ma_dat_lich == ma_dat_lich,
            Phong.ma_chu_tro == ma_chu_tro,
        )
    )
    dat_lich = ket_qua.scalar_one_or_none()
    if dat_lich:
        cho_phep = {
            TrangThaiDatLich.PENDING: {
                TrangThaiDatLich.CONFIRMED,
                TrangThaiDatLich.REJECTED,
            },
            TrangThaiDatLich.CONFIRMED: {TrangThaiDatLich.REJECTED},
            TrangThaiDatLich.REJECTED: set(),
            TrangThaiDatLich.CANCELLED: set(),
        }
        if trang_thai not in cho_phep[dat_lich.trang_thai]:
            raise ValueError(
                f"Không thể chuyển lịch hẹn từ {dat_lich.trang_thai.value} "
                f"sang {trang_thai.value}"
            )
        if trang_thai == TrangThaiDatLich.CONFIRMED:
            if dat_lich.ngay_hen <= bay_gio_vn():
                raise ValueError("Không thể xác nhận lịch hẹn đã qua giờ")
            if dat_lich.ma_phong:
                ket_qua_phong = await phien.execute(
                    select(Phong).where(Phong.ma_phong == dat_lich.ma_phong)
                )
                phong = ket_qua_phong.scalar_one_or_none()
                if not phong or phong.trang_thai_phong != TrangThaiPhong.AVAILABLE:
                    raise ValueError("Phòng hiện không còn trống để xác nhận lịch hẹn")
        dat_lich.trang_thai = trang_thai
        if phan_hoi:
            dat_lich.phan_hoi_chu_tro = phan_hoi
        await phien.commit()
        await phien.refresh(dat_lich)
    return dat_lich


async def lay_lich_hen_cua_nguoi_thue(
    phien: AsyncSession, ma_nguoi_thue: int
) -> list[DatLich]:
    ket_qua = await phien.execute(
        select(DatLich)
        .where(DatLich.ma_nguoi_thue == ma_nguoi_thue)
        .order_by(DatLich.ngay_tao.desc())
    )
    return list(ket_qua.scalars().all())


async def tra_cuu_lich_hen_theo_thong_tin(
    phien: AsyncSession, ten_lien_he: str, sdt_lien_he: str
) -> list[DatLich]:
    """Tra cứu lịch hẹn khớp đúng cả họ tên và số điện thoại."""
    sdt_sach = sdt_lien_he.strip()
    ket_qua = await phien.execute(
        select(DatLich)
        .where(
            DatLich.sdt_lien_he == sdt_sach,
            DatLich.ma_nguoi_thue.is_(None),
        )
        .order_by(DatLich.ngay_tao.desc())
    )
    return [
        dl
        for dl in ket_qua.scalars().all()
        if dl.ma_nguoi_thue is None and _ten_khop(dl.ten_lien_he, ten_lien_he)
    ]


async def _huy_dat_lich_neu_hop_le(
    phien: AsyncSession, dat_lich: DatLich | None
) -> DatLich:
    if not dat_lich:
        raise ValueError("Không tìm thấy lịch hẹn của bạn")
    if dat_lich.trang_thai not in [TrangThaiDatLich.PENDING, TrangThaiDatLich.CONFIRMED]:
        raise ValueError("Chỉ có thể hủy lịch hẹn đang chờ hoặc đã xác nhận")
    if dat_lich.ngay_hen <= bay_gio_vn():
        raise ValueError("Không thể hủy lịch hẹn đã qua thời gian hẹn")

    dat_lich.trang_thai = TrangThaiDatLich.CANCELLED
    await phien.commit()
    await phien.refresh(dat_lich)
    return dat_lich


async def huy_lich_hen_nguoi_thue(
    phien: AsyncSession, ma_dat_lich: int, ma_nguoi_thue: int
) -> DatLich:
    """Người thuê hủy lịch hẹn của chính mình khi lịch còn PENDING/CONFIRMED và chưa quá giờ."""
    ket_qua = await phien.execute(
        select(DatLich).where(
            DatLich.ma_dat_lich == ma_dat_lich,
            DatLich.ma_nguoi_thue == ma_nguoi_thue,
        )
    )
    return await _huy_dat_lich_neu_hop_le(phien, ket_qua.scalar_one_or_none())


async def huy_lich_hen_theo_thong_tin(
    phien: AsyncSession, ma_dat_lich: int, ten_lien_he: str, sdt_lien_he: str
) -> DatLich:
    """Khách chưa đăng nhập hủy lịch hẹn khi khớp đúng họ tên và số điện thoại."""
    ket_qua = await phien.execute(
        select(DatLich).where(
            DatLich.ma_dat_lich == ma_dat_lich,
            DatLich.sdt_lien_he == sdt_lien_he.strip(),
            DatLich.ma_nguoi_thue.is_(None),
        )
    )
    dat_lich = ket_qua.scalar_one_or_none()
    if dat_lich and not _ten_khop(dat_lich.ten_lien_he, ten_lien_he):
        dat_lich = None
    return await _huy_dat_lich_neu_hop_le(phien, dat_lich)
