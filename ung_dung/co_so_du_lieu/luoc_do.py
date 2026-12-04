import re
import unicodedata
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
from typing import Annotated

from pydantic import (
    AfterValidator,
    BaseModel,
    ConfigDict,
    EmailStr,
    Field,
    field_validator,
    model_validator,
)
from ung_dung.co_so_du_lieu.mo_hinh import (
    LoaiDanhMuc,
    Phong,
    TrangThaiDanhGia,
    TrangThaiDatLich,
    TrangThaiHopDong,
    TrangThaiNguoiDung,
    TrangThaiPhong,
    TrangThaiTinDang,
    VaiTro,
)


# ---------- Giờ Việt Nam (UTC+7, ) ----------
MUI_GIO_VN = timezone(timedelta(hours=7))


def bay_gio_vn() -> datetime:
    return datetime.now(MUI_GIO_VN).replace(tzinfo=None)


# ---------- Kiểu số có ràng buộc ----------
def _tien(toi_thieu: int, toi_da: int):
    def kiem_tra(v: Decimal) -> Decimal:
        if not v.is_finite():
            raise ValueError("không hợp lệ")
        if v != v.to_integral_value():
            raise ValueError("phải là số nguyên (đơn vị: đồng)")
        if v < toi_thieu:
            raise ValueError("phải lớn hơn 0" if toi_thieu > 0 else "không được âm")
        if v > toi_da:
            raise ValueError(f"không được vượt quá {toi_da:,}")
        return v

    return AfterValidator(kiem_tra)


TienDuong = Annotated[Decimal, _tien(1, 999_999_999_999)]  # Numeric(12,0)
TienKhongAm = Annotated[Decimal, _tien(0, 999_999_999_999)]
DonGiaKhongAm = Annotated[Decimal, _tien(0, 9_999_999_999)]  # Numeric(10,0)


def _kiem_tra_dien_tich(v: Decimal) -> Decimal:
    if not v.is_finite() or v <= 0:
        raise ValueError("phải lớn hơn 0")
    if v > Decimal("9999.99"):  # Numeric(6,2)
        raise ValueError("không được vượt quá 9999.99 m²")
    return v


DienTich = Annotated[Decimal, AfterValidator(_kiem_tra_dien_tich)]


# ---------- Địa chỉ phải ở Đà Nẵng ----------
def _bo_dau(s: str) -> str:
    s = unicodedata.normalize("NFD", s.replace("đ", "d").replace("Đ", "D"))
    return "".join(c for c in s if unicodedata.category(c) != "Mn").lower()


_MAU_DA_NANG = re.compile(
    r"(^|[\s,])(tp\.?\s*|thanh\s*pho\s*)?da\s*nang(\s*,?\s*(viet\s*nam|vn))?$"
)


def kiem_tra_dia_chi_da_nang(v: str) -> str:
    v = " ".join(v.split())
    if len(v) < 10:
        raise ValueError("quá ngắn, hãy ghi rõ số nhà, đường, phường/quận")
    if not _MAU_DA_NANG.search(_bo_dau(v).strip(" ,.")):
        raise ValueError(
            "phải thuộc Thành phố Đà Nẵng và kết thúc bằng 'Đà Nẵng' "
            "(VD: 12 Nguyễn Văn Linh, Hải Châu, Đà Nẵng)"
        )
    return v


DiaChiDaNang = Annotated[str, AfterValidator(kiem_tra_dia_chi_da_nang)]
# ---------- Đăng ký ----------
class DangKyYeuCau(BaseModel):
    ten_dang_nhap: str = Field(min_length=3, max_length=50)
    mat_khau: str = Field(min_length=6, max_length=128)
    xac_nhan_mat_khau: str = Field(min_length=6, max_length=128)
    ho_ten: str = Field(min_length=1, max_length=100)
    email: EmailStr
    so_dien_thoai: str = Field(min_length=10, max_length=15)
    vai_tro: VaiTro  # chỉ chấp nhận TENANT hoặc LANDLORD
    so_cccd: str | None = Field(default=None, max_length=20)
    dia_chi_nha_tro: str | None = Field(default=None, max_length=255)

    @model_validator(mode="after")
    def kiem_tra_du_lieu_dang_ky(self):
        if self.mat_khau != self.xac_nhan_mat_khau:
            raise ValueError("Mật khẩu xác nhận không khớp")
        if self.vai_tro == VaiTro.LANDLORD:
            if not self.so_cccd or not self.so_cccd.strip():
                raise ValueError("Chủ trọ bắt buộc nhập số CCCD")
            if len(self.so_cccd.strip()) < 9:
                raise ValueError("Số CCCD phải có ít nhất 9 ký tự")
            if not self.dia_chi_nha_tro or not self.dia_chi_nha_tro.strip():
                raise ValueError("Chủ trọ bắt buộc nhập địa chỉ nhà trọ")
            self.dia_chi_nha_tro = kiem_tra_dia_chi_da_nang(self.dia_chi_nha_tro)
        return self


# ---------- Đăng nhập ----------
class DangNhapYeuCau(BaseModel):
    ten_dang_nhap: str
    mat_khau: str


# ---------- Token trả về ----------
class TokenPhanHoi(BaseModel):
    access_token: str
    token_type: str = "bearer"


# ---------- Thông tin người dùng trả về ----------
class NguoiDungPhanHoi(BaseModel):
    model_config = ConfigDict(from_attributes=True)  # cho phép đọc từ ORM

    ma_nguoi_dung: int
    ten_dang_nhap: str
    ho_ten: str
    email: EmailStr
    so_dien_thoai: str
    vai_tro: VaiTro
    trang_thai: TrangThaiNguoiDung
    dia_chi_nha_tro: str | None = None


class TaoPhongYeuCau(BaseModel):
    ma_loai_phong: int
    ma_khu_vuc: int
    tieu_de: str = Field(min_length=10, max_length=200)
    mo_ta: str | None = None
    dia_chi: DiaChiDaNang
    dien_tich_m2: DienTich
    gia_thue: TienDuong
    tien_coc: TienKhongAm = Decimal(0)
    don_gia_dien: DonGiaKhongAm | None = None
    don_gia_nuoc: DonGiaKhongAm | None = None
    so_nguoi_toi_da: int | None = Field(default=None, ge=1)


class PhongPhanHoi(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    ma_phong: int
    ma_chu_tro: int
    tieu_de: str
    dia_chi: str
    gia_thue: Decimal
    dien_tich_m2: Decimal
    trang_thai_phong: TrangThaiPhong
    trang_thai_tin_dang: TrangThaiTinDang
    ngay_tao: datetime
    anh_chinh: str | None = None


def _chuan_hoa_ten_lien_he(v: str) -> str:
    v = " ".join(v.split())
    if len(v) < 2:
        raise ValueError("Tên liên hệ phải có ít nhất 2 ký tự")
    return v


def _chuan_hoa_sdt_lien_he(v: str) -> str:
    v = v.strip()
    if not re.fullmatch(r"\d{10,11}", v):
        raise ValueError("Số điện thoại phải gồm 10-11 chữ số")
    return v


class TaoDatLichYeuCau(BaseModel):
    ten_lien_he: str = Field(min_length=2, max_length=100)
    sdt_lien_he: str = Field(min_length=10, max_length=15)
    ngay_hen: datetime
    ghi_chu: str | None = None

    @field_validator("ten_lien_he")
    @classmethod
    def kiem_tra_ten(cls, v: str) -> str:
        return _chuan_hoa_ten_lien_he(v)

    @field_validator("sdt_lien_he")
    @classmethod
    def kiem_tra_sdt(cls, v: str) -> str:
        return _chuan_hoa_sdt_lien_he(v)

    @field_validator("ngay_hen")
    @classmethod
    def kiem_tra_ngay_hen(cls, v: datetime) -> datetime:
        if v.tzinfo is not None:
            v = v.astimezone(MUI_GIO_VN).replace(tzinfo=None)
        if v < bay_gio_vn():
            raise ValueError("Ngày hẹn không được ở trong quá khứ")
        return v


class TraCuuDatLichYeuCau(BaseModel):
    ten_lien_he: str = Field(min_length=2, max_length=100)
    sdt_lien_he: str = Field(min_length=10, max_length=15)

    @field_validator("ten_lien_he")
    @classmethod
    def kiem_tra_ten(cls, v: str) -> str:
        return _chuan_hoa_ten_lien_he(v)

    @field_validator("sdt_lien_he")
    @classmethod
    def kiem_tra_sdt(cls, v: str) -> str:
        return _chuan_hoa_sdt_lien_he(v)


class DatLichPhanHoi(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    ma_dat_lich: int
    ma_phong: int
    ma_nguoi_thue: int | None = None
    ten_lien_he: str
    sdt_lien_he: str
    ngay_hen: datetime
    ghi_chu: str | None
    trang_thai: TrangThaiDatLich
    phan_hoi_chu_tro: str | None
    ngay_tao: datetime


class CapNhatDatLichYeuCau(BaseModel):
    trang_thai: TrangThaiDatLich  # CONFIRMED hoặc REJECTED
    phan_hoi_chu_tro: str | None = None


class TaoHopDongYeuCau(BaseModel):
    ma_phong: int
    ma_nguoi_thue: int
    ngay_bat_dau: date
    ngay_ket_thuc: date | None = None
    gia_thue_chot: TienDuong
    tien_coc_chot: TienKhongAm = Decimal(0)

    @model_validator(mode="after")
    def kiem_tra_ngay_hop_dong(self):
        if self.ngay_ket_thuc is not None and self.ngay_ket_thuc < self.ngay_bat_dau:
            raise ValueError("Ngày kết thúc phải lớn hơn hoặc bằng ngày bắt đầu")
        return self


class HopDongPhanHoi(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    ma_hop_dong: int
    ma_phong: int
    ma_nguoi_thue: int
    ngay_bat_dau: date
    ngay_ket_thuc: date | None
    gia_thue_chot: Decimal
    tien_coc_chot: Decimal
    trang_thai: TrangThaiHopDong
    ngay_tao: datetime


# --- Schema cho Chi phí ---
class TaoChiPhiYeuCau(BaseModel):
    ma_hop_dong: int
    thang_tinh_phi: date  # Phải là ngày 1 của tháng (VD: 2026-11-01)
    tien_phong: TienDuong
    tien_dien: TienKhongAm = Decimal(0)
    tien_nuoc: TienKhongAm = Decimal(0)
    phi_khac: TienKhongAm = Decimal(0)

    @field_validator("thang_tinh_phi")
    @classmethod
    def kiem_tra_ngay_mung_1(cls, v: date) -> date:
        if v.day != 1:
            raise ValueError("Ngày tính phí phải là ngày mùng 1 của tháng")
        return v


class ChiPhiPhanHoi(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    ma_chi_phi: int
    ma_hop_dong: int
    thang_tinh_phi: date
    tien_phong: Decimal
    tien_dien: Decimal
    tien_nuoc: Decimal
    phi_khac: Decimal
    tong_tien: Decimal  # Thuộc tính @property bên model
    ngay_thanh_toan: datetime | None
    ngay_tao: datetime


class CapNhatNguoiDungYeuCau(BaseModel):
    ho_ten: str = Field(min_length=1, max_length=100)
    so_dien_thoai: str = Field(min_length=10, max_length=15)
    # Email và tên đăng nhập thường không cho đổi để tránh rắc rối, chỉ cho đổi tên và SĐT


class DoiMatKhauYeuCau(BaseModel):
    mat_khau_cu: str
    mat_khau_moi: str = Field(min_length=6, max_length=128)


class CapNhatPhongYeuCau(BaseModel):
    ma_loai_phong: int
    ma_khu_vuc: int
    tieu_de: str = Field(min_length=10, max_length=200)
    mo_ta: str | None = None
    dia_chi: DiaChiDaNang
    dien_tich_m2: DienTich
    gia_thue: TienDuong
    tien_coc: TienKhongAm = Decimal(0)
    so_nguoi_toi_da: int | None = Field(default=None, ge=1)


class TaoDanhGiaYeuCau(BaseModel):
    ma_hop_dong: int
    so_sao: int = Field(ge=1, le=5)
    nhan_xet: str | None = None


class DanhGiaPhanHoi(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    ma_danh_gia: int
    ma_hop_dong: int
    so_sao: int
    nhan_xet: str | None
    trang_thai: TrangThaiDanhGia
    ngay_tao: datetime

    # Thêm thông tin người đánh giá (sẽ gán động từ API)
    ten_nguoi_danh_gia: str | None = None
    avatar_nguoi_danh_gia: str | None = None


class TaoDanhMucYeuCau(BaseModel):
    ten: str = Field(min_length=2, max_length=100)
    loai: LoaiDanhMuc


class CapNhatDanhMucYeuCau(BaseModel):
    ten: str = Field(min_length=2, max_length=100)


class DanhMucPhanHoi(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    ma_danh_muc: int
    ten: str
    loai: LoaiDanhMuc
    dang_su_dung: bool
