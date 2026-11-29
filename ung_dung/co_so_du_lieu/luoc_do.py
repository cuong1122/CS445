from pydantic import BaseModel, ConfigDict, EmailStr, Field
from ung_dung.co_so_du_lieu.mo_hinh import TrangThaiNguoiDung, VaiTro
from decimal import Decimal
from ung_dung.co_so_du_lieu.mo_hinh import Phong, TrangThaiPhong, TrangThaiTinDang
from datetime import datetime
from ung_dung.co_so_du_lieu.mo_hinh import TrangThaiDatLich
from ung_dung.co_so_du_lieu.mo_hinh import TrangThaiDanhGia
from ung_dung.co_so_du_lieu.mo_hinh import LoaiDanhMuc


# ---------- Đăng ký ----------
class DangKyYeuCau(BaseModel):
    ten_dang_nhap: str = Field(min_length=3, max_length=50)
    mat_khau: str = Field(min_length=6, max_length=128)
    ho_ten: str = Field(min_length=1, max_length=100)
    email: EmailStr
    so_dien_thoai: str = Field(min_length=10, max_length=15)
    vai_tro: VaiTro  # chỉ chấp nhận TENANT hoặc LANDLORD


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


class TaoPhongYeuCau(BaseModel):
    ma_loai_phong: int
    ma_khu_vuc: int
    tieu_de: str = Field(min_length=10, max_length=200)
    mo_ta: str | None = None
    dia_chi: str
    dien_tich_m2: Decimal
    gia_thue: Decimal
    tien_coc: Decimal = Decimal(0)
    don_gia_dien: Decimal | None = None
    don_gia_nuoc: Decimal | None = None
    so_nguoi_toi_da: int | None = None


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


class TaoDatLichYeuCau(BaseModel):
    ten_lien_he: str = Field(min_length=2, max_length=100)
    sdt_lien_he: str = Field(min_length=10, max_length=15)
    ngay_hen: datetime
    ghi_chu: str | None = None


class DatLichPhanHoi(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    ma_dat_lich: int
    ma_phong: int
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


from datetime import date
from ung_dung.co_so_du_lieu.mo_hinh import TrangThaiHopDong


class TaoHopDongYeuCau(BaseModel):
    ma_phong: int
    ma_nguoi_thue: int
    ngay_bat_dau: date
    ngay_ket_thuc: date | None = None
    gia_thue_chot: Decimal
    tien_coc_chot: Decimal = Decimal(0)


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
    tien_phong: Decimal
    tien_dien: Decimal = Decimal(0)
    tien_nuoc: Decimal = Decimal(0)
    phi_khac: Decimal = Decimal(0)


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

    # THÊM DÒNG NÀY ĐỂ CHỨA ẢNH:
    anh_chinh: str | None = None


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
    dia_chi: str
    dien_tich_m2: Decimal
    gia_thue: Decimal
    tien_coc: Decimal = Decimal(0)
    so_nguoi_toi_da: int | None = None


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
