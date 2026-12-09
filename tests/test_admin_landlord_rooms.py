import unittest
from datetime import date, datetime
from decimal import Decimal
from types import SimpleNamespace
from typing import cast

from sqlalchemy.ext.asyncio import AsyncSession

from ung_dung.thao_tac.phong import lay_danh_sach_phong_quan_tri


class KetQuaGia:
    def __init__(self, rows):
        self.rows = rows

    def all(self):
        return self.rows


class PhienGia:
    def __init__(self, rooms, active_tenants):
        self.results = iter([KetQuaGia(rooms), KetQuaGia(active_tenants)])

    async def execute(self, _statement):
        return next(self.results)


class AdminLandlordRoomTests(unittest.IsolatedAsyncioTestCase):
    async def test_admin_room_list_contains_active_tenants_per_room(self):
        landlord = SimpleNamespace(
            ho_ten="Chu Tro A",
            email="chu.tro@example.com",
            so_dien_thoai="0911111111",
        )
        occupied_room = SimpleNamespace(
            ma_phong=10,
            ma_chu_tro=1,
            tieu_de="Phong 10",
            dia_chi="12 Nguyen Van Linh",
            mo_ta="",
            dien_tich_m2=Decimal("25"),
            gia_thue=Decimal("2500000"),
            trang_thai_phong="RENTED",
            trang_thai_tin_dang="APPROVED",
            ngay_tao=datetime(2026, 1, 1),
            danh_sach_anh=[],
        )
        vacant_room = SimpleNamespace(
            ma_phong=11,
            ma_chu_tro=1,
            tieu_de="Phong 11",
            dia_chi="14 Nguyen Van Linh",
            mo_ta="",
            dien_tich_m2=Decimal("20"),
            gia_thue=Decimal("2000000"),
            trang_thai_phong="AVAILABLE",
            trang_thai_tin_dang="APPROVED",
            ngay_tao=datetime(2026, 1, 2),
            danh_sach_anh=[],
        )
        contract = SimpleNamespace(
            ma_phong=10,
            ngay_bat_dau=date(2026, 1, 3),
            ngay_ket_thuc=None,
        )
        tenant = SimpleNamespace(
            ma_nguoi_dung=2,
            ho_ten="Nguoi Thue B",
            so_dien_thoai="0922222222",
        )
        session = PhienGia(
            [(occupied_room, landlord), (vacant_room, landlord)],
            [(contract, tenant)],
        )

        rooms = await lay_danh_sach_phong_quan_tri(cast(AsyncSession, session))

        self.assertEqual(len(rooms), 2)
        self.assertEqual(rooms[0]["nguoi_thue_hien_tai"][0]["ho_ten"], "Nguoi Thue B")
        self.assertEqual(rooms[0]["so_nguoi_dang_thue"], 1)
        self.assertEqual(rooms[1]["nguoi_thue_hien_tai"], [])
        self.assertEqual(rooms[1]["so_nguoi_dang_thue"], 0)
