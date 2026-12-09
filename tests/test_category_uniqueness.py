import asyncio
import unittest
from types import SimpleNamespace

from ung_dung.co_so_du_lieu.luoc_do import (
    CapNhatDanhMucYeuCau,
    TaoDanhMucYeuCau,
)
from ung_dung.co_so_du_lieu.mo_hinh import LoaiDanhMuc
from ung_dung.thao_tac.danh_muc import cap_nhat_danh_muc, tao_danh_muc


class FakeResult:
    def __init__(self, names=None, entity=None):
        self.names = names or []
        self.entity = entity

    def scalars(self):
        return self

    def all(self):
        return self.names

    def scalar_one_or_none(self):
        return self.entity


class FakeSession:
    def __init__(self, results):
        self.results = list(results)
        self.statements = []
        self.added = []
        self.committed = False

    async def execute(self, statement):
        self.statements.append(statement)
        return self.results.pop(0)

    def add(self, entity):
        self.added.append(entity)

    async def commit(self):
        self.committed = True

    async def refresh(self, entity):
        pass


class TestUniqueAreas(unittest.TestCase):
    def test_create_rejects_duplicate_with_accent_or_prefix_difference(self):
        session = FakeSession(
            [
                FakeResult(),
                FakeResult(names=["Quận Hải Châu"]),
            ]
        )
        data = TaoDanhMucYeuCau(ten="Hai Chau", loai=LoaiDanhMuc.AREA)

        async def create():
            with self.assertRaisesRegex(ValueError, "đã tồn tại"):
                await tao_danh_muc(session, data)

        asyncio.run(create())
        self.assertFalse(session.added)
        self.assertFalse(session.committed)
        self.assertIn("pg_advisory_xact_lock", str(session.statements[0]))

    def test_update_rejects_another_existing_area(self):
        current = SimpleNamespace(
            ma_danh_muc=9,
            ten="Quận Hải Châu",
            loai=LoaiDanhMuc.AREA,
        )
        session = FakeSession(
            [
                FakeResult(entity=current),
                FakeResult(),
                FakeResult(names=["Quận Sơn Trà"]),
            ]
        )
        data = CapNhatDanhMucYeuCau(ten="Son Tra")

        async def update():
            with self.assertRaisesRegex(ValueError, "đã tồn tại"):
                await cap_nhat_danh_muc(session, 9, data)

        asyncio.run(update())
        self.assertFalse(session.committed)

    def test_update_keeps_current_area_name_without_self_duplicate(self):
        current = SimpleNamespace(
            ma_danh_muc=9,
            ten="Quận Hải Châu",
            loai=LoaiDanhMuc.AREA,
        )
        session = FakeSession(
            [
                FakeResult(entity=current),
                FakeResult(),
                FakeResult(names=[]),
            ]
        )
        data = CapNhatDanhMucYeuCau(ten="Hai Chau")

        updated = asyncio.run(cap_nhat_danh_muc(session, 9, data))

        self.assertIs(updated, current)
        self.assertEqual(current.ten, "Hai Chau")
        self.assertTrue(session.committed)


if __name__ == "__main__":
    unittest.main()
