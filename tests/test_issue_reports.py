import asyncio
from io import BytesIO
import unittest
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

from fastapi import HTTPException
from pydantic import ValidationError
from starlette.datastructures import Headers, UploadFile

from ung_dung.api.tuyen.phan_hoi import gui_phan_hoi_phong
from ung_dung.co_so_du_lieu.luoc_do import TaoPhanHoiPhongYeuCau
from ung_dung.main import ung_dung
from ung_dung.thao_tac.phan_hoi import cap_nhat_trang_thai_phan_hoi
from ung_dung.thao_tac.thong_ke import lay_thong_ke_khu_vuc


class TestIssueReportWorkflow(unittest.TestCase):
    def test_report_description_is_trimmed_and_cannot_be_blank(self):
        report = TaoPhanHoiPhongYeuCau(ma_hop_dong=4, noi_dung="  Vòi nước bị rò  ")
        self.assertEqual(report.noi_dung, "Vòi nước bị rò")

        with self.assertRaises(ValidationError):
            TaoPhanHoiPhongYeuCau(ma_hop_dong=4, noi_dung="   ")

    def test_landlord_cannot_update_another_landlords_report(self):
        class FakeResult:
            def scalar_one_or_none(self):
                return None

        class FakeSession:
            statement = None
            committed = False

            async def execute(self, statement):
                self.statement = statement
                return FakeResult()

            async def commit(self):
                self.committed = True

        async def update():
            session = FakeSession()
            result = await cap_nhat_trang_thai_phan_hoi(
                session, ma_phan_hoi=8, ma_chu_tro=3, trang_thai="ACKNOWLEDGED"
            )
            return result, session

        result, session = asyncio.run(update())
        self.assertIsNone(result)
        self.assertFalse(session.committed)
        self.assertIn("phong.ma_chu_tro", str(session.statement))
        self.assertTrue(session.statement._for_update_arg is not None)

    def test_resolved_report_cannot_be_reopened(self):
        report = SimpleNamespace(trang_thai="RESOLVED")

        class FakeResult:
            def scalar_one_or_none(self):
                return report

        class FakeSession:
            committed = False

            async def execute(self, statement):
                return FakeResult()

            async def commit(self):
                self.committed = True

        async def update():
            session = FakeSession()
            with self.assertRaisesRegex(ValueError, "không thể quay lại"):
                await cap_nhat_trang_thai_phan_hoi(
                    session, ma_phan_hoi=8, ma_chu_tro=3, trang_thai="ACKNOWLEDGED"
                )
            return session

        session = asyncio.run(update())
        self.assertFalse(session.committed)

    def test_invalid_upload_is_rejected_and_file_is_closed(self):
        file = UploadFile(
            filename="not-an-image.gif",
            file=BytesIO(b"GIF89a"),
            headers=Headers({"content-type": "image/gif"}),
        )

        class FakeSession:
            async def rollback(self):
                pass

        async def submit():
            with (
                patch(
                    "ung_dung.api.tuyen.phan_hoi.kiem_tra_hop_dong_nguoi_thue",
                    new_callable=AsyncMock,
                    return_value=True,
                ),
                patch(
                    "ung_dung.api.tuyen.phan_hoi.tai_anh_len_cloudinary",
                    new_callable=AsyncMock,
                ) as upload,
            ):
                with self.assertRaises(HTTPException) as error:
                    await gui_phan_hoi_phong(
                        ma_hop_dong=4,
                        noi_dung="Cửa bị hỏng",
                        file=file,
                        phien=FakeSession(),
                        nguoi_dung=SimpleNamespace(ma_nguoi_dung=5),
                    )
                upload.assert_not_awaited()
                return error.exception.status_code

        self.assertEqual(asyncio.run(submit()), 422)
        self.assertTrue(file.file.closed)

    def test_admin_regional_statistics_are_available_and_group_by_area(self):
        class FakeResult:
            def __iter__(self):
                return iter(
                    [
                        SimpleNamespace(
                            ma_khu_vuc=2,
                            ten_khu_vuc="Hải Châu",
                            tong_phong=10,
                            nguoi_thue_dang_o=7,
                            phong_con_trong=3,
                        )
                    ]
                )

        class FakeSession:
            statement = None

            async def execute(self, statement):
                self.statement = statement
                return FakeResult()

        async def query():
            session = FakeSession()
            result = await lay_thong_ke_khu_vuc(session)
            return result, session.statement

        result, statement = asyncio.run(query())
        self.assertEqual(
            result,
            [
                {
                    "ma_khu_vuc": 2,
                    "ten_khu_vuc": "Hải Châu",
                    "tong_phong": 10,
                    "nguoi_thue_dang_o": 7,
                    "phong_con_trong": 3,
                }
            ],
        )
        self.assertIn("danh_muc.loai", str(statement))
        self.assertIn("hop_dong.trang_thai", str(statement))

    def test_report_and_regional_statistics_routes_are_registered(self):
        paths = ung_dung.openapi()["paths"]
        self.assertIn("/phan-hoi/", paths)
        self.assertIn("/phan-hoi/nguoi-thue", paths)
        self.assertIn("/phan-hoi/chu-tro", paths)
        self.assertIn("/thong-ke/khu-vuc", paths)


if __name__ == "__main__":
    unittest.main()
