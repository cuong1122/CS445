from typing import Optional
import hashlib
import hmac

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from ung_dung.co_so_du_lieu.mo_hinh import NguoiDung, VaiTro
from ung_dung.co_so_du_lieu.luoc_do import DangKyYeuCau
from ung_dung.loi.bao_mat import bam_mat_khau
from ung_dung.loi.cau_hinh import cau_hinh


def luu_tru_cccd_bao_mat(so_cccd: str) -> str:
    so_cccd = so_cccd.strip()
    ma_bam = hmac.new(
        cau_hinh.khoa_bi_mat.encode("utf-8"),
        so_cccd.encode("utf-8"),
        hashlib.sha256,
    ).hexdigest()
    return f"{ma_bam}:{so_cccd[-4:]}"


async def lay_nguoi_dung_theo_ten_dang_nhap(
    phien: AsyncSession, ten_dang_nhap: str
) -> Optional[NguoiDung]:
    ket_qua = await phien.execute(
        select(NguoiDung).where(NguoiDung.ten_dang_nhap == ten_dang_nhap)
    )
    return ket_qua.scalar_one_or_none()


async def lay_nguoi_dung_theo_ma(
    phien: AsyncSession, ma_nguoi_dung: int
) -> Optional[NguoiDung]:
    ket_qua = await phien.execute(
        select(NguoiDung).where(NguoiDung.ma_nguoi_dung == ma_nguoi_dung)
    )
    return ket_qua.scalar_one_or_none()


async def kiem_tra_ton_tai(
    phien: AsyncSession, ten_dang_nhap: str, email: str, so_dien_thoai: str
) -> bool:
    """Trả True nếu đã có user trùng ten_dang_nhap / email / sđt."""
    ket_qua = await phien.execute(
        select(NguoiDung).where(
            (NguoiDung.ten_dang_nhap == ten_dang_nhap)
            | (NguoiDung.email == email)
            | (NguoiDung.so_dien_thoai == so_dien_thoai)
        )
    )
    return ket_qua.first() is not None


async def tao_nguoi_dung_moi(phien: AsyncSession, du_lieu: DangKyYeuCau) -> NguoiDung:
    la_chu_tro = du_lieu.vai_tro == VaiTro.LANDLORD
    nguoi_dung_moi = NguoiDung(
        ten_dang_nhap=du_lieu.ten_dang_nhap,
        mat_khau_hash=bam_mat_khau(du_lieu.mat_khau),  # ⚠️ băm ngay tại đây
        ho_ten=du_lieu.ho_ten,
        email=du_lieu.email,
        so_dien_thoai=du_lieu.so_dien_thoai,
        vai_tro=du_lieu.vai_tro,
        cccd_ma_hoa=(
            luu_tru_cccd_bao_mat(du_lieu.so_cccd)
            if la_chu_tro and du_lieu.so_cccd
            else None
        ),
        dia_chi_nha_tro=(
            du_lieu.dia_chi_nha_tro.strip()
            if la_chu_tro and du_lieu.dia_chi_nha_tro
            else None
        ),
    )
    phien.add(nguoi_dung_moi)
    await phien.commit()
    await phien.refresh(nguoi_dung_moi)
    return nguoi_dung_moi


async def cap_nhat_thong_tin(
    phien: AsyncSession,
    ma_nguoi_dung: int,
    ho_ten: str,
    so_dien_thoai: str,
    email: str,
) -> NguoiDung | None:
    ket_qua = await phien.execute(
        select(NguoiDung).where(NguoiDung.ma_nguoi_dung == ma_nguoi_dung)
    )
    nguoi_dung = ket_qua.scalar_one_or_none()
    if nguoi_dung:
        if email != nguoi_dung.email:
            email_trung = await phien.execute(
                select(NguoiDung.ma_nguoi_dung).where(
                    NguoiDung.email == email,
                    NguoiDung.ma_nguoi_dung != ma_nguoi_dung,
                )
            )
            if email_trung.scalar_one_or_none() is not None:
                raise ValueError("Email này đã được tài khoản khác sử dụng.")

        nguoi_dung.ho_ten = ho_ten
        nguoi_dung.so_dien_thoai = so_dien_thoai
        nguoi_dung.email = email
        await phien.commit()
        await phien.refresh(nguoi_dung)
    return nguoi_dung
