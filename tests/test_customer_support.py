import asyncio
from io import BytesIO
import unittest
from datetime import datetime
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

from fastapi import HTTPException
from pydantic import ValidationError
from starlette.datastructures import Headers, UploadFile

from ung_dung.api.tuyen.cskh import _tai_tep_tu_upload
from ung_dung.co_so_du_lieu.luoc_do import TaoCuocTroChuyenCSKH
from ung_dung.co_so_du_lieu.mo_hinh import VaiTro
from ung_dung.loi.tep_dinh_kem import (
    KICH_THUOC_TEP_TOI_DA,
    kiem_tra_tep_dinh_kem,
)
from ung_dung.main import ung_dung
from ung_dung.thao_tac.cskh import gui_tin_nhan, lay_tin_nhan


class TestCustomerSupport(unittest.TestCase):
    def test_conversation_title_is_trimmed_and_cannot_be_blank(self):
        conversation = TaoCuocTroChuyenCSKH(tieu_de="  Cần hỗ trợ tài khoản  ")
        self.assertEqual(conversation.tieu_de, "Cần hỗ trợ tài khoản")

        with self.assertRaises(ValidationError):
            TaoCuocTroChuyenCSKH(tieu_de="    ")

    def test_attachment_requires_allowed_extension_and_matching_signature(self):
        valid_pdf = kiem_tra_tep_dinh_kem(
            b"%PDF-1.7\n", r"C:\fakepath\invoice.pdf", "application/pdf"
        )
        self.assertEqual(valid_pdf.ten_tep, "invoice.pdf")
        self.assertEqual(valid_pdf.loai_tep, "application/pdf")

        self.assertIsNone(
            kiem_tra_tep_dinh_kem(b"%PDF-1.7\n", "invoice.exe", "application/pdf")
        )
        self.assertIsNone(
            kiem_tra_tep_dinh_kem(b"%PDF-1.7\n", "invoice.pdf", "image/png")
        )

    def test_attachment_over_limit_is_rejected_before_cloud_upload(self):
        file = UploadFile(
            filename="large.pdf",
            file=BytesIO(b"%PDF-" + b"x" * KICH_THUOC_TEP_TOI_DA),
            headers=Headers({"content-type": "application/pdf"}),
        )

        async def run():
            try:
                with patch(
                    "ung_dung.api.tuyen.cskh.tai_tep_len_cloudinary",
                    new_callable=AsyncMock,
                ) as upload:
                    with self.assertRaises(HTTPException) as error:
                        await _tai_tep_tu_upload(file, ma_nguoi_dung=2)
                    upload.assert_not_awaited()
                    return error.exception.status_code
            finally:
                await file.close()

        self.assertEqual(asyncio.run(run()), 413)

    def test_user_message_query_is_scoped_to_its_conversation_owner(self):
        class FakeResult:
            def scalar_one_or_none(self):
                return object()

            def all(self):
                return []

        class FakeSession:
            statements = []

            async def execute(self, statement):
                self.statements.append(str(statement))
                return FakeResult()

        async def run():
            session = FakeSession()
            user = SimpleNamespace(ma_nguoi_dung=17, vai_tro=VaiTro.TENANT)
            messages = await lay_tin_nhan(session, 9, user)
            return messages, session.statements

        messages, statements = asyncio.run(run())
        self.assertEqual(messages, [])
        self.assertIn("cskh_cuoc_tro_chuyen.ma_nguoi_dung", statements[0])

    def test_user_cannot_send_to_another_users_conversation(self):
        class FakeResult:
            def scalar_one_or_none(self):
                return None

        class FakeSession:
            statement = None
            committed = False

            async def execute(self, statement):
                self.statement = str(statement)
                return FakeResult()

            async def commit(self):
                self.committed = True

        async def run():
            session = FakeSession()
            user = SimpleNamespace(ma_nguoi_dung=17, vai_tro=VaiTro.TENANT)
            result = await gui_tin_nhan(session, 9, user, "Xin chào")
            return result, session

        result, session = asyncio.run(run())
        self.assertIsNone(result)
        self.assertFalse(session.committed)
        self.assertIn("cskh_cuoc_tro_chuyen.ma_nguoi_dung", session.statement)

    def test_admin_reply_is_stored_with_admin_role(self):
        conversation = SimpleNamespace(
            ma_cuoc_tro_chuyen=9,
            ma_nguoi_dung=17,
            tieu_de="Hỗ trợ",
            ngay_tao=datetime.now(),
        )

        class FakeResult:
            def scalar_one_or_none(self):
                return conversation

        class FakeSession:
            added = []
            committed = False

            async def execute(self, statement):
                return FakeResult()

            def add(self, item):
                self.added.append(item)

            async def flush(self):
                for item in self.added:
                    item.ma_tin_nhan = 41
                    item.ngay_tao = datetime.now()

            async def commit(self):
                self.committed = True

            async def refresh(self, item):
                pass

        async def run():
            session = FakeSession()
            admin = SimpleNamespace(
                ma_nguoi_dung=2,
                ho_ten="Admin",
                vai_tro=VaiTro.ADMIN,
            )
            result = await gui_tin_nhan(session, 9, admin, "Đã nhận yêu cầu")
            return result, session

        result, session = asyncio.run(run())
        self.assertTrue(session.committed)
        self.assertEqual(result["vai_tro_nguoi_gui"], VaiTro.ADMIN)
        self.assertEqual(result["noi_dung"], "Đã nhận yêu cầu")

    def test_support_routes_are_registered(self):
        paths = ung_dung.openapi()["paths"]
        self.assertIn("/cskh/cuoc-tro-chuyen", paths)
        self.assertIn("/cskh/admin/cuoc-tro-chuyen", paths)
        self.assertIn("/cskh/cuoc-tro-chuyen/{ma_cuoc_tro_chuyen}/tin-nhan", paths)


if __name__ == "__main__":
    unittest.main()
