import unittest
from types import SimpleNamespace

from pydantic import ValidationError

from ung_dung.co_so_du_lieu.luoc_do import DangKyYeuCau, NguoiDungPhanHoi
from ung_dung.co_so_du_lieu.mo_hinh import TrangThaiNguoiDung, VaiTro


class TestAdminUserSerialization(unittest.TestCase):
    def test_user_response_can_display_existing_test_domain_email(self):
        user = SimpleNamespace(
            ma_nguoi_dung=1,
            ten_dang_nhap="demo_admin",
            ho_ten="Demo Admin",
            email="demo.admin@troxanh.test",
            so_dien_thoai="0900000001",
            vai_tro=VaiTro.ADMIN,
            trang_thai=TrangThaiNguoiDung.ACTIVE,
        )

        response = NguoiDungPhanHoi.model_validate(user)

        self.assertEqual(response.email, "demo.admin@troxanh.test")

    def test_registration_still_rejects_reserved_test_domain(self):
        with self.assertRaises(ValidationError):
            DangKyYeuCau(
                ten_dang_nhap="demo_user",
                mat_khau="Demo123!",
                xac_nhan_mat_khau="Demo123!",
                ho_ten="Demo User",
                email="demo.user@troxanh.test",
                so_dien_thoai="0912345678",
                vai_tro=VaiTro.TENANT,
            )


if __name__ == "__main__":
    unittest.main()
