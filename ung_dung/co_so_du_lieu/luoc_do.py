import re
import unicodedata
from calendar import monthrange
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
    TrangThaiPhanHoiPhong,
    TrangThaiPhong,
    TrangThaiTinDang,
    VaiTro,
    TrangThaiThanhToan,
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
def _chuan_hoa_sdt_viet_nam(v: str) -> str:
    v = v.strip()
    if not re.fullmatch(r"0(?:3|5|7|8|9)\d{8}", v):
        raise ValueError(
            "Số điện thoại phải gồm 10 chữ số và bắt đầu bằng 0, "
            "ví dụ: 0912345678"
        )
    return v


class DangKyYeuCau(BaseModel):
    ten_dang_nhap: str = Field(min_length=3, max_length=50)
    mat_khau: str = Field(min_length=6, max_length=128)
    xac_nhan_mat_khau: str = Field(min_length=6, max_length=128)
    ho_ten: str = Field(min_length=1, max_length=100)
    email: EmailStr = Field(max_length=100)
    so_dien_thoai: str = Field(min_length=10, max_length=10)
    vai_tro: VaiTro  # chỉ chấp nhận TENANT hoặc LANDLORD
    so_cccd: str | None = Field(default=None, max_length=20)
    dia_chi_nha_tro: str | None = Field(default=None, max_length=255)

    @field_validator("so_dien_thoai")
    @classmethod
    def kiem_tra_so_dien_thoai(cls, v: str) -> str:
        return _chuan_hoa_sdt_viet_nam(v)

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
    email: str
    so_dien_thoai: str
    vai_tro: VaiTro
    trang_thai: TrangThaiNguoiDung
    dia_chi_nha_tro: str | None = None


class TaoPhongYeuCau(BaseModel):
    ma_loai_phong: int = Field(ge=1)
    ma_khu_vuc: int = Field(ge=1)
    tien_ich_ids: list[Annotated[int, Field(ge=1)]] = Field(default_factory=list)
    ten_phong: str | None = Field(default=None, min_length=1, max_length=200)
    tieu_de: str = Field(min_length=10, max_length=200)
    mo_ta: str | None = None
    dia_chi: DiaChiDaNang
    dien_tich_m2: DienTich
    gia_thue: TienDuong
    tien_coc: TienKhongAm = Decimal(0)
    don_gia_dien: DonGiaKhongAm | None = None
    don_gia_nuoc: DonGiaKhongAm | None = None
    so_nguoi_toi_da: int | None = Field(default=1, ge=1, le=32767)


class NguoiThuePhongPhanHoi(BaseModel):
    ma_nguoi_dung: int
    ho_ten: str
    so_dien_thoai: str
    ngay_bat_dau: date
    ngay_ket_thuc: date | None


class PhongPhanHoi(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    ma_phong: int
    ma_chu_tro: int
    ma_loai_phong: int
    ten_phong: str
    tieu_de: str
    dia_chi: str
    gia_thue: Decimal
    dien_tich_m2: Decimal
    so_nguoi_toi_da: int | None = None
    so_nguoi_dang_thue: int = 0
    nguoi_thue_hien_tai: list[NguoiThuePhongPhanHoi] = Field(default_factory=list)
    trang_thai_phong: TrangThaiPhong
    trang_thai_tin_dang: TrangThaiTinDang
    ngay_tao: datetime
    anh_chinh: str | None = None
    tien_ich_ids: list[int] = Field(default_factory=list)


def _chuan_hoa_ten_lien_he(v: str) -> str:
    v = " ".join(v.split())
    if len(v) < 2:
        raise ValueError("Tên liên hệ phải có ít nhất 2 ký tự")
    return v


def _chuan_hoa_sdt_lien_he(v: str) -> str:
    return _chuan_hoa_sdt_viet_nam(v)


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
    ma_phong: int | None = Field(default=None, ge=1)
    ma_nguoi_thue: int | None = Field(default=None, ge=1)
    ten_phong: str | None = Field(default=None, max_length=200)
    sdt_nguoi_thue: str | None = Field(default=None, max_length=10)
    ngay_bat_dau: date
    ngay_ket_thuc: date
    gia_thue_chot: TienDuong
    tien_coc_chot: TienKhongAm = Decimal(0)

    @field_validator("sdt_nguoi_thue")
    @classmethod
    def kiem_tra_sdt_nguoi_thue(cls, v: str | None) -> str | None:
        if v is None:
            return v
        return _chuan_hoa_sdt_viet_nam(v)

    @model_validator(mode="after")
    def kiem_tra_ngay_hop_dong(self):
        co_thong_tin_phong = bool(
            (self.ten_phong and self.ten_phong.strip()) or self.ma_phong
        )
        co_thong_tin_nguoi_thue = bool(
            (self.sdt_nguoi_thue and self.sdt_nguoi_thue.strip())
            or self.ma_nguoi_thue
        )
        if not co_thong_tin_phong:
            raise ValueError("Vui lòng nhập tên hoặc số phòng")
        if not co_thong_tin_nguoi_thue:
            raise ValueError("Vui lòng nhập số điện thoại người thuê")

        if self.ngay_ket_thuc <= self.ngay_bat_dau:
            raise ValueError("Ngày kết thúc phải sau ngày bắt đầu")
        if self.ngay_bat_dau > date.today() + timedelta(days=30):
            raise ValueError("Ngày bắt đầu hợp đồng không được quá 30 ngày tới")

        thang = self.ngay_bat_dau.month
        nam = self.ngay_bat_dau.year
        thang += 1
        if thang > 12:
            thang = 1
            nam += 1
        ngay_het_han_mot_thang = date(
            nam,
            thang,
            min(self.ngay_bat_dau.day, monthrange(nam, thang)[1]),
        )
        if self.ngay_ket_thuc <= ngay_het_han_mot_thang:
            raise ValueError("Hợp đồng phải kéo dài trên 1 tháng")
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
    ma_hop_dong: int = Field(ge=1)
    thang_tinh_phi: date  # Phải là ngày 1 của tháng (VD: 2026-11-01)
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
    trang_thai_thanh_toan: TrangThaiThanhToan = TrangThaiThanhToan.UNPAID
    ngay_tao: datetime


class CapNhatNguoiDungYeuCau(BaseModel):
    ho_ten: str = Field(min_length=1, max_length=100)
    email: EmailStr = Field(max_length=100)
    so_dien_thoai: str = Field(min_length=10, max_length=10)

    @field_validator("so_dien_thoai")
    @classmethod
    def kiem_tra_so_dien_thoai(cls, v: str) -> str:
        return _chuan_hoa_sdt_viet_nam(v)


class DoiMatKhauYeuCau(BaseModel):
    mat_khau_cu: str
    mat_khau_moi: str = Field(min_length=6, max_length=128)


class CapNhatPhongYeuCau(BaseModel):
    ma_loai_phong: int = Field(ge=1)
    ma_khu_vuc: int = Field(ge=1)
    tien_ich_ids: list[Annotated[int, Field(ge=1)]] | None = None
    ten_phong: str | None = Field(default=None, min_length=1, max_length=200)
    tieu_de: str = Field(min_length=10, max_length=200)
    mo_ta: str | None = None
    dia_chi: DiaChiDaNang
    dien_tich_m2: DienTich
    gia_thue: TienDuong
    tien_coc: TienKhongAm = Decimal(0)
    so_nguoi_toi_da: int | None = Field(default=None, ge=1, le=32767)


class TaoDanhGiaYeuCau(BaseModel):
    ma_hop_dong: int = Field(ge=1)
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


class TaoPhanHoiPhongYeuCau(BaseModel):
    ma_hop_dong: int = Field(ge=1)
    noi_dung: str = Field(min_length=1, max_length=4000)

    @field_validator("noi_dung")
    @classmethod
    def kiem_tra_noi_dung(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("Vui lòng mô tả vấn đề của phòng.")
        return value


class PhanHoiPhongPhanHoi(BaseModel):
    ma_phan_hoi: int
    ma_hop_dong: int
    ma_phong: int
    ten_phong: str
    tieu_de_phong: str
    ten_nguoi_thue: str
    so_dien_thoai: str
    noi_dung: str
    duong_dan_anh: str | None
    trang_thai: TrangThaiPhanHoiPhong
    ngay_tao: datetime
    ngay_cap_nhat: datetime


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


class TaoCuocTroChuyenCSKH(BaseModel):
    tieu_de: str = Field(min_length=3, max_length=120)

    @field_validator("tieu_de")
    @classmethod
    def kiem_tra_tieu_de_cskh(cls, value: str) -> str:
        value = " ".join(value.split())
        if len(value) < 3:
            raise ValueError("Tiêu đề cần có ít nhất 3 ký tự.")
        return value


class CuocTroChuyenCSKHPhanHoi(BaseModel):
    ma_cuoc_tro_chuyen: int
    ma_nguoi_dung: int
    ten_nguoi_dung: str | None = None
    email_nguoi_dung: str | None = None
    vai_tro_nguoi_dung: VaiTro | None = None
    tieu_de: str
    tin_nhan_cuoi: str | None = None
    ngay_tao: datetime
    ngay_cap_nhat: datetime


class TinNhanCSKHPhanHoi(BaseModel):
    ma_tin_nhan: int
    ma_cuoc_tro_chuyen: int
    ma_nguoi_gui: int
    ten_nguoi_gui: str
    vai_tro_nguoi_gui: VaiTro
    noi_dung: str
    tep_url: str | None = None
    ten_tep: str | None = None
    loai_tep: str | None = None
    kich_thuoc_tep: int | None = None
    ngay_tao: datetime
