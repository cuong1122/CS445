import unittest
from types import SimpleNamespace
from typing import cast

from pydantic import ValidationError
from sqlalchemy.ext.asyncio import AsyncSession

from ung_dung.co_so_du_lieu.luoc_do import (
    CapNhatNguoiDungYeuCau,
    DangKyYeuCau,
)
from ung_dung.co_so_du_lieu.mo_hinh import VaiTro
from ung_dung.thao_tac.nguoi_dung import cap_nhat_thong_tin


class KetQuaGia:
    def __init__(self, gia_tri):
        self.gia_tri = gia_tri

    def scalar_one_or_none(self):
        return self.gia_tri


class PhienGia:
    def __init__(self, ket_qua):
        self.ket_qua = iter(ket_qua)
        self.da_commit = False

    async def execute(self, _statement):
        return KetQuaGia(next(self.ket_qua))

    async def commit(self):
        self.da_commit = True

    async def refresh(self, _entity):
        pass


def du_lieu_dang_ky(email):
    return {
        "ten_dang_nhap": "nguoi_dung",
        "mat_khau": "123456",
        "xac_nhan_mat_khau": "123456",
        "ho_ten": "Nguyen Van A",
        "email": email,
        "so_dien_thoai": "0912345678",
        "vai_tro": VaiTro.TENANT,
    }


class EmailValidationTests(unittest.IsolatedAsyncioTestCase):
    def test_registration_rejects_malformed_email(self):
        with self.assertRaises(ValidationError):
            DangKyYeuCau(**du_lieu_dang_ky("khong-phai-email"))

    def test_registration_accepts_valid_email(self):
        registration = DangKyYeuCau(**du_lieu_dang_ky("user@example.com"))
        self.assertEqual(registration.email, "user@example.com")

    def test_profile_update_requires_valid_email(self):
        with self.assertRaises(ValidationError):
            CapNhatNguoiDungYeuCau(
                ho_ten="Nguyen Van A",
                email="khong-phai-email",
                so_dien_thoai="0912345678",
            )

    async def test_profile_update_saves_available_email(self):
        user = SimpleNamespace(ma_nguoi_dung=1, email="old@example.com")
        session = PhienGia([user, None])

        updated_user = await cap_nhat_thong_tin(
            cast(AsyncSession, session),
            ma_nguoi_dung=1,
            ho_ten="Nguyen Van A",
            so_dien_thoai="0912345678",
            email="new@example.com",
        )

        self.assertIs(updated_user, user)
        self.assertEqual(user.email, "new@example.com")
        self.assertTrue(session.da_commit)

    async def test_profile_update_rejects_email_used_by_another_user(self):
        user = SimpleNamespace(ma_nguoi_dung=1, email="old@example.com")
        session = PhienGia([user, 2])

        with self.assertRaisesRegex(ValueError, "đã được tài khoản khác sử dụng"):
            await cap_nhat_thong_tin(
                cast(AsyncSession, session),
                ma_nguoi_dung=1,
                ho_ten="Nguyen Van A",
                so_dien_thoai="0912345678",
                email="used@example.com",
            )
        self.assertFalse(session.da_commit)
