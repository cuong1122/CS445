import enum
from datetime import datetime
from sqlalchemy.orm import relationship
from sqlalchemy import (
    BigInteger,
    DateTime,
    Enum as SQLEnum,
    Identity,
    Index,
    String,
    func,
    UniqueConstraint,
)
from datetime import date, datetime  # Thêm 'date' vào đây
from sqlalchemy import Numeric, SmallInteger, Text, ForeignKey
from sqlalchemy.dialects.postgresql import TSVECTOR
from decimal import Decimal
from sqlalchemy import (
    BigInteger,
    DateTime,
    Date,
    Enum as SQLEnum,
    ForeignKey,
    Identity,
    Index,
    Numeric,
    SmallInteger,
    String,
    Text,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column

from ung_dung.co_so_du_lieu.ket_noi import CoSoMoHinh
from sqlalchemy import FetchedValue


class VaiTro(str, enum.Enum):
    ADMIN = "ADMIN"
    LANDLORD = "LANDLORD"
    TENANT = "TENANT"


class TrangThaiNguoiDung(str, enum.Enum):
    ACTIVE = "ACTIVE"
    BLOCKED = "BLOCKED"
    DELETED = "DELETED"


class NguoiDung(CoSoMoHinh):
    __tablename__ = "nguoi_dung"

    ma_nguoi_dung: Mapped[int] = mapped_column(
        BigInteger,
        Identity(always=True),
        primary_key=True,
    )
    ten_dang_nhap: Mapped[str] = mapped_column(String(50), nullable=False, unique=True)
    mat_khau_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    ho_ten: Mapped[str] = mapped_column(String(100), nullable=False)
    email: Mapped[str] = mapped_column(String(100), nullable=False, unique=True)
    so_dien_thoai: Mapped[str] = mapped_column(String(15), nullable=False, unique=True)
    duong_dan_anh_dai_dien: Mapped[str | None] = mapped_column(
        String(255), nullable=True
    )
    cccd_ma_hoa: Mapped[str | None] = mapped_column(String(255), nullable=True)
    dia_chi_nha_tro: Mapped[str | None] = mapped_column(String(255), nullable=True)
    vai_tro: Mapped[VaiTro] = mapped_column(
        SQLEnum(VaiTro, name="vai_tro_enum"), nullable=False
    )
    trang_thai: Mapped[TrangThaiNguoiDung] = mapped_column(
        SQLEnum(TrangThaiNguoiDung, name="trang_thai_nguoi_dung_enum"),
        nullable=False,
        default=TrangThaiNguoiDung.ACTIVE,
    )
    ngay_tao: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, server_default=func.now()
    )
    ngay_cap_nhat: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, server_default=func.now()
    )

    __table_args__ = (
        Index("idx_nguoi_dung_vai_tro_trang_thai", "vai_tro", "trang_thai"),
    )


class TrangThaiPhong(str, enum.Enum):
    AVAILABLE = "AVAILABLE"
    RENTED = "RENTED"


class TrangThaiTinDang(str, enum.Enum):
    PENDING = "PENDING"
    APPROVED = "APPROVED"
    REJECTED = "REJECTED"
    HIDDEN = "HIDDEN"
    REMOVED = "REMOVED"


class Phong(CoSoMoHinh):
    __tablename__ = "phong"

    ma_phong: Mapped[int] = mapped_column(
        BigInteger, Identity(always=True), primary_key=True
    )
    ma_chu_tro: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("nguoi_dung.ma_nguoi_dung"), nullable=False
    )
    ma_loai_phong: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("danh_muc.ma_danh_muc"), nullable=False
    )
    ma_khu_vuc: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("danh_muc.ma_danh_muc"), nullable=False
    )
    # Mối quan hệ 1-nhiều với bảng ảnh
    danh_sach_anh = relationship(
        "AnhPhong", backref="phong", cascade="all, delete-orphan"
    )
    ten_phong: Mapped[str] = mapped_column(String(200), nullable=False, default="")
    tieu_de: Mapped[str] = mapped_column(String(200), nullable=False)
    mo_ta: Mapped[str | None] = mapped_column(Text, nullable=True)
    dia_chi: Mapped[str] = mapped_column(String(255), nullable=False)
    dien_tich_m2: Mapped[Decimal] = mapped_column(Numeric(6, 2), nullable=False)
    gia_thue: Mapped[Decimal] = mapped_column(Numeric(12, 0), nullable=False)
    tien_coc: Mapped[Decimal] = mapped_column(Numeric(12, 0), nullable=False, default=0)
    don_gia_dien: Mapped[Decimal | None] = mapped_column(Numeric(10, 0), nullable=True)
    don_gia_nuoc: Mapped[Decimal | None] = mapped_column(Numeric(10, 0), nullable=True)
    so_nguoi_toi_da: Mapped[int | None] = mapped_column(SmallInteger, nullable=True)

    trang_thai_phong: Mapped[TrangThaiPhong] = mapped_column(
        SQLEnum(TrangThaiPhong, name="trang_thai_phong_enum"),
        nullable=False,
        default=TrangThaiPhong.AVAILABLE,
    )
    trang_thai_tin_dang: Mapped[TrangThaiTinDang] = mapped_column(
        SQLEnum(TrangThaiTinDang, name="trang_thai_tin_dang_enum"),
        nullable=False,
        default=TrangThaiTinDang.PENDING,
    )

    ngay_tao: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, server_default=func.now()
    )
    ngay_cap_nhat: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, server_default=func.now()
    )

    # Cột full-text search (đã có trong SQL của bạn)
    tieu_de_va_dia_chi_tsv: Mapped[str | None] = mapped_column(
        TSVECTOR, server_default=FetchedValue(), nullable=True
    )

    __table_args__ = (
        UniqueConstraint("ma_chu_tro", "ten_phong", name="uq_phong_chu_tro_ten"),
    )


class LoaiDanhMuc(str, enum.Enum):
    ROOM_TYPE = "ROOM_TYPE"
    AREA = "AREA"
    AMENITY = "AMENITY"
    REPORT_REASON = "REPORT_REASON"


class DanhMuc(CoSoMoHinh):
    __tablename__ = "danh_muc"

    ma_danh_muc: Mapped[int] = mapped_column(
        BigInteger, Identity(always=True), primary_key=True
    )
    ten: Mapped[str] = mapped_column(String(100), nullable=False)
    loai: Mapped[LoaiDanhMuc] = mapped_column(
        SQLEnum(LoaiDanhMuc, name="loai_danh_muc_enum"), nullable=False
    )
    ma_danh_muc_cha: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    mo_ta: Mapped[str | None] = mapped_column(Text, nullable=True)
    dang_su_dung: Mapped[bool] = mapped_column(default=True)


class TrangThaiDatLich(str, enum.Enum):
    PENDING = "PENDING"
    CONFIRMED = "CONFIRMED"
    REJECTED = "REJECTED"
    CANCELLED = "CANCELLED"


class DatLich(CoSoMoHinh):
    __tablename__ = "dat_lich"

    ma_dat_lich: Mapped[int] = mapped_column(
        BigInteger, Identity(always=True), primary_key=True
    )
    ma_phong: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("phong.ma_phong"), nullable=False
    )
    ma_nguoi_thue: Mapped[int | None] = mapped_column(
        BigInteger, ForeignKey("nguoi_dung.ma_nguoi_dung"), nullable=True
    )

    ten_lien_he: Mapped[str] = mapped_column(String(100), nullable=False)
    sdt_lien_he: Mapped[str] = mapped_column(String(15), nullable=False)
    ngay_hen: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    ghi_chu: Mapped[str | None] = mapped_column(Text, nullable=True)
    ma_tra_cuu: Mapped[str | None] = mapped_column(String(32), nullable=True)

    trang_thai: Mapped[TrangThaiDatLich] = mapped_column(
        SQLEnum(TrangThaiDatLich, name="trang_thai_dat_lich_enum"),
        nullable=False,
        default=TrangThaiDatLich.PENDING,
    )
    phan_hoi_chu_tro: Mapped[str | None] = mapped_column(Text, nullable=True)
    ngay_tao: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, server_default=func.now()
    )

    __table_args__ = (
        Index("idx_dat_lich_nguoi_thue", "ma_nguoi_thue"),
        Index("idx_dat_lich_phong_ngay_hen", "ma_phong", "ngay_hen"),
        Index(
            "uq_dat_lich_khong_trung",
            "ma_phong",
            "ngay_hen",
            "sdt_lien_he",
            unique=True,
            postgresql_where=(
                trang_thai.in_([TrangThaiDatLich.PENDING, TrangThaiDatLich.CONFIRMED])
            ),
        ),
    )


class YeuThich(CoSoMoHinh):
    __tablename__ = "yeu_thich"

    ma_nguoi_thue: Mapped[int] = mapped_column(
        BigInteger,
        ForeignKey("nguoi_dung.ma_nguoi_dung", ondelete="CASCADE"),
        primary_key=True,
    )
    ma_phong: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("phong.ma_phong", ondelete="CASCADE"), primary_key=True
    )
    ngay_tao: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, server_default=func.now()
    )


class TrangThaiHopDong(str, enum.Enum):
    ACTIVE = "ACTIVE"
    ENDED = "ENDED"
    CANCELLED = "CANCELLED"


class HopDong(CoSoMoHinh):
    __tablename__ = "hop_dong"

    ma_hop_dong: Mapped[int] = mapped_column(
        BigInteger, Identity(always=True), primary_key=True
    )
    ma_phong: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("phong.ma_phong"), nullable=False
    )
    ma_nguoi_thue: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("nguoi_dung.ma_nguoi_dung"), nullable=False
    )

    ngay_bat_dau: Mapped[date] = mapped_column(
        Date, nullable=False
    )  # Chú ý import Date từ sqlalchemy
    ngay_ket_thuc: Mapped[date | None] = mapped_column(Date, nullable=True)

    gia_thue_chot: Mapped[Decimal] = mapped_column(Numeric(12, 0), nullable=False)
    tien_coc_chot: Mapped[Decimal] = mapped_column(
        Numeric(12, 0), nullable=False, default=0
    )

    trang_thai: Mapped[TrangThaiHopDong] = mapped_column(
        SQLEnum(TrangThaiHopDong, name="trang_thai_hop_dong_enum"),
        nullable=False,
        default=TrangThaiHopDong.ACTIVE,
    )
    ngay_tao: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, server_default=func.now()
    )

    __table_args__ = (
        Index("idx_hop_dong_nguoi_thue", "ma_nguoi_thue"),
        Index("idx_hop_dong_phong_trang_thai", "ma_phong", "trang_thai"),
    )


class TrangThaiThanhToan(str, enum.Enum):
    UNPAID = "UNPAID"
    PENDING_CONFIRMATION = "PENDING_CONFIRMATION"
    PAID = "PAID"


class ChiPhi(CoSoMoHinh):
    __tablename__ = "chi_phi"

    ma_chi_phi: Mapped[int] = mapped_column(
        BigInteger, Identity(always=True), primary_key=True
    )
    ma_hop_dong: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("hop_dong.ma_hop_dong"), nullable=False
    )

    # Ngày 1 của tháng tính phí (VD: 2026-11-01)
    thang_tinh_phi: Mapped[date] = mapped_column(Date, nullable=False)

    tien_phong: Mapped[Decimal] = mapped_column(Numeric(12, 0), nullable=False)
    tien_dien: Mapped[Decimal] = mapped_column(
        Numeric(12, 0), nullable=False, default=0
    )
    tien_nuoc: Mapped[Decimal] = mapped_column(
        Numeric(12, 0), nullable=False, default=0
    )
    phi_khac: Mapped[Decimal] = mapped_column(Numeric(12, 0), nullable=False, default=0)

    ngay_thanh_toan: Mapped[datetime | None] = mapped_column(
        DateTime, nullable=True
    )  # Null = chưa thanh toán
    trang_thai_thanh_toan: Mapped[TrangThaiThanhToan] = mapped_column(
        SQLEnum(TrangThaiThanhToan, name="trang_thai_thanh_toan_enum"),
        nullable=False,
        default=TrangThaiThanhToan.UNPAID,
    )
    ngay_tao: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, server_default=func.now()
    )

    # Tự động tính tổng tiền khi lấy dữ liệu (tương tự View v_chi_phi trong SQL của bạn)
    @property
    def tong_tien(self) -> Decimal:
        return self.tien_phong + self.tien_dien + self.tien_nuoc + self.phi_khac


class AnhPhong(CoSoMoHinh):
    __tablename__ = "anh_phong"

    ma_anh: Mapped[int] = mapped_column(
        BigInteger, Identity(always=True), primary_key=True
    )
    ma_phong: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("phong.ma_phong", ondelete="CASCADE"), nullable=False
    )
    duong_dan_anh: Mapped[str] = mapped_column(String(255), nullable=False)
    public_id: Mapped[str | None] = mapped_column(String(255), nullable=True)
    la_anh_chinh: Mapped[bool] = mapped_column(default=False)
    thu_tu: Mapped[int] = mapped_column(default=0)


class TrangThaiDanhGia(str, enum.Enum):
    VISIBLE = "VISIBLE"
    HIDDEN = "HIDDEN"
    DELETED = "DELETED"


class DanhGia(CoSoMoHinh):
    __tablename__ = "danh_gia"

    ma_danh_gia: Mapped[int] = mapped_column(
        BigInteger, Identity(always=True), primary_key=True
    )
    ma_hop_dong: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("hop_dong.ma_hop_dong"), unique=True, nullable=False
    )
    so_sao: Mapped[int] = mapped_column(SmallInteger, nullable=False)
    nhan_xet: Mapped[str | None] = mapped_column(Text, nullable=True)
    trang_thai: Mapped[TrangThaiDanhGia] = mapped_column(
        SQLEnum(TrangThaiDanhGia, name="trang_thai_danh_gia_enum"),
        nullable=False,
        default=TrangThaiDanhGia.VISIBLE,
    )
    ngay_tao: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, server_default=func.now()
    )


class TrangThaiPhanHoiPhong(str, enum.Enum):
    NEW = "NEW"
    ACKNOWLEDGED = "ACKNOWLEDGED"
    RESOLVED = "RESOLVED"
    REOPENED = "REOPENED"


class PhanHoiPhong(CoSoMoHinh):
    __tablename__ = "phan_hoi_phong"

    ma_phan_hoi: Mapped[int] = mapped_column(
        BigInteger, Identity(always=True), primary_key=True
    )
    ma_hop_dong: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("hop_dong.ma_hop_dong"), nullable=False
    )
    noi_dung: Mapped[str] = mapped_column(Text, nullable=False)
    duong_dan_anh: Mapped[str | None] = mapped_column(String(512), nullable=True)
    trang_thai: Mapped[str] = mapped_column(
        String(24), nullable=False, default="NEW", server_default="NEW"
    )
    ngay_tao: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, server_default=func.now()
    )
    ngay_cap_nhat: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, server_default=func.now(), onupdate=func.now()
    )

    __table_args__ = (
        Index("idx_phan_hoi_phong_hop_dong", "ma_hop_dong"),
        Index("idx_phan_hoi_phong_trang_thai", "trang_thai", "ngay_tao"),
    )


class TienIchPhong(CoSoMoHinh):
    __tablename__ = "tien_ich_phong"
    ma_phong: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("phong.ma_phong", ondelete="CASCADE"), primary_key=True
    )
    ma_tien_ich: Mapped[int] = mapped_column(
        BigInteger,
        ForeignKey("danh_muc.ma_danh_muc", ondelete="CASCADE"),
        primary_key=True,
    )


class CuocTroChuyenCSKH(CoSoMoHinh):
    __tablename__ = "cskh_cuoc_tro_chuyen"

    ma_cuoc_tro_chuyen: Mapped[int] = mapped_column(
        BigInteger, Identity(always=True), primary_key=True
    )
    ma_nguoi_dung: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("nguoi_dung.ma_nguoi_dung"), nullable=False
    )
    tieu_de: Mapped[str] = mapped_column(String(120), nullable=False)
    ngay_tao: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, server_default=func.now()
    )
    ngay_cap_nhat: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, server_default=func.now(), onupdate=func.now()
    )

    __table_args__ = (
        Index("idx_cskh_cuoc_tro_chuyen_nguoi_dung", "ma_nguoi_dung"),
        Index("idx_cskh_cuoc_tro_chuyen_cap_nhat", "ngay_cap_nhat"),
    )


class TinNhanCSKH(CoSoMoHinh):
    __tablename__ = "cskh_tin_nhan"

    ma_tin_nhan: Mapped[int] = mapped_column(
        BigInteger, Identity(always=True), primary_key=True
    )
    ma_cuoc_tro_chuyen: Mapped[int] = mapped_column(
        BigInteger,
        ForeignKey("cskh_cuoc_tro_chuyen.ma_cuoc_tro_chuyen", ondelete="CASCADE"),
        nullable=False,
    )
    ma_nguoi_gui: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("nguoi_dung.ma_nguoi_dung"), nullable=False
    )
    vai_tro_nguoi_gui: Mapped[VaiTro] = mapped_column(
        SQLEnum(VaiTro, name="vai_tro_enum"), nullable=False
    )
    noi_dung: Mapped[str] = mapped_column(Text, nullable=False, default="")
    tep_url: Mapped[str | None] = mapped_column(String(1024), nullable=True)
    ten_tep: Mapped[str | None] = mapped_column(String(255), nullable=True)
    loai_tep: Mapped[str | None] = mapped_column(String(100), nullable=True)
    kich_thuoc_tep: Mapped[int | None] = mapped_column(nullable=True)
    ngay_tao: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, server_default=func.now()
    )

    __table_args__ = (
        Index("idx_cskh_tin_nhan_cuoc_tro_chuyen", "ma_cuoc_tro_chuyen", "ma_tin_nhan"),
    )
