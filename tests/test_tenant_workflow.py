"""Kiểm thử tự động schema & nghiệp vụ workflow người thuê (CS445)."""
import asyncio
from datetime import date, datetime, timedelta
from decimal import Decimal
from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import AsyncMock, patch

from pydantic import ValidationError
from starlette.datastructures import Headers, UploadFile
from ung_dung.api.tuyen.phong import (
    _anh_local_con_ton_tai,
    upload_anh_phong,
)
from ung_dung.api.tuyen.xac_thuc import upload_avatar
from ung_dung.co_so_du_lieu.ket_noi import _url_tuong_thich_asyncpg
from ung_dung.co_so_du_lieu.luoc_do import (
    TaoChiPhiYeuCau,
    TaoDatLichYeuCau,
    TaoHopDongYeuCau,
    TaoPhongYeuCau,
    TraCuuDatLichYeuCau,
    bay_gio_vn,
)
from ung_dung.co_so_du_lieu.mo_hinh import TrangThaiDatLich
from ung_dung.loi.anh import nhan_dien_dinh_dang_anh
from ung_dung.loi.cloudinary import AnhCloudinary, tai_anh_len_cloudinary
from ung_dung.main import ung_dung
from ung_dung.thao_tac.danh_muc import _chuan_hoa_ten_khu_vuc, la_khu_vuc_da_nang
from ung_dung.thao_tac.dat_lich import (
    _ten_khop,
    tra_cuu_lich_hen_theo_thong_tin,
)
from ung_dung.thao_tac.phong import lay_danh_sach_phong_cho_duyet


class TestDatabaseUrlCompatibility(unittest.TestCase):
    def test_asyncpg_url_drops_channel_binding_and_keeps_ssl(self):
        url = _url_tuong_thich_asyncpg(
            "postgresql+asyncpg://user:pass@localhost/db"
            "?ssl=require&channel_binding=require"
        )

        self.assertNotIn("channel_binding", url.query)
        self.assertEqual(url.query["ssl"], "require")


class TestCloudinaryAvatarUpload(unittest.TestCase):
    def test_avatar_luu_url_cloudinary_vao_nguoi_dung(self):
        class FakeSession:
            async def commit(self):
                pass

            async def refresh(self, entity):
                pass

        async def tai_avatar():
            user = SimpleNamespace(
                ma_nguoi_dung=7, duong_dan_anh_dai_dien="/avatar-cu.jpg"
            )
            file_anh = UploadFile(
                filename="avatar.jpg",
                file=BytesIO(b"\xff\xd8\xffimage"),
                headers=Headers({"content-type": "image/jpeg"}),
            )
            with patch(
                "ung_dung.api.tuyen.xac_thuc.tai_anh_len_cloudinary",
                new_callable=AsyncMock,
                return_value=AnhCloudinary(
                    url="https://res.cloudinary.com/demo/image/upload/avatar.jpg",
                    public_id="tro_xanh/avatar/7/avatar",
                ),
            ) as tai_len:
                await upload_avatar(file_anh, FakeSession(), user)
            tai_len.assert_awaited_once()
            return user.duong_dan_anh_dai_dien

        url = asyncio.run(tai_avatar())
        self.assertEqual(
            url, "https://res.cloudinary.com/demo/image/upload/avatar.jpg"
        )


class TestCloudinaryStorage(unittest.TestCase):
    def test_upload_uses_secure_url_and_cloudinary_url_configuration(self):
        async def tai_anh():
            with (
                patch(
                    "ung_dung.loi.cloudinary.cau_hinh",
                    SimpleNamespace(
                        cloudinary_url="cloudinary://test%2Bkey:test%40secret@demo"
                    ),
                ),
                patch("ung_dung.loi.cloudinary.cloudinary.config") as cau_hinh_cloud,
                patch(
                    "ung_dung.loi.cloudinary.run_in_threadpool",
                    new_callable=AsyncMock,
                    return_value={
                        "secure_url": "https://res.cloudinary.com/demo/image/upload/room.jpg",
                        "public_id": "tro_xanh/phong/12/room",
                    },
                ) as upload,
            ):
                ket_qua = await tai_anh_len_cloudinary(b"image-bytes", "tro_xanh/phong/12")

            cau_hinh_cloud.assert_called_once_with(
                cloud_name="demo",
                api_key="test+key",
                api_secret="test@secret",
                secure=True,
            )
            self.assertEqual(upload.await_args.kwargs["folder"], "tro_xanh/phong/12")
            return ket_qua

        ket_qua = asyncio.run(tai_anh())
        self.assertEqual(
            ket_qua.url, "https://res.cloudinary.com/demo/image/upload/room.jpg"
        )
        self.assertEqual(ket_qua.public_id, "tro_xanh/phong/12/room")


class TestTenantWorkflowSchemas(unittest.TestCase):
    def test_dat_lich_hop_le(self):
        ngay_tuong_lai = bay_gio_vn() + timedelta(days=1)
        m = TaoDatLichYeuCau(
            ten_lien_he="Nguyen Van A",
            sdt_lien_he="0912345678",
            ngay_hen=ngay_tuong_lai,
        )
        self.assertEqual(m.sdt_lien_he, "0912345678")

    def test_dat_lich_qua_khu_bi_tu_choi(self):
        ngay_qua_khu = bay_gio_vn() - timedelta(hours=2)
        with self.assertRaises(ValidationError):
            TaoDatLichYeuCau(
                ten_lien_he="Nguyen Van A",
                sdt_lien_he="0912345678",
                ngay_hen=ngay_qua_khu,
            )

    def test_dat_lich_sdt_sai_dinh_dang(self):
        ngay_tuong_lai = bay_gio_vn() + timedelta(days=1)
        with self.assertRaises(ValidationError):
            TaoDatLichYeuCau(
                ten_lien_he="Nguyen Van A",
                sdt_lien_he="09123abcde",
                ngay_hen=ngay_tuong_lai,
            )

    def test_tao_phong_dia_chi_da_nang_va_tien_duong(self):
        p = TaoPhongYeuCau(
            ma_loai_phong=1,
            ma_khu_vuc=1,
            tieu_de="Phong tro moi sach se gan dai hoc",
            dia_chi="12 Nguyen Van Linh, Hai Chau, Da Nang",
            dien_tich_m2=Decimal("25"),
            gia_thue=Decimal("2500000"),
            tien_coc=Decimal("0"),
        )
        self.assertEqual(p.gia_thue, Decimal("2500000"))

        # Địa chỉ ngoài Đà Nẵng -> từ chối
        with self.assertRaises(ValidationError):
            TaoPhongYeuCau(
                ma_loai_phong=1,
                ma_khu_vuc=1,
                tieu_de="Phong tro moi sach se gan dai hoc",
                dia_chi="12 Le Loi, Quan 1, TP Ho Chi Minh",
                dien_tich_m2=Decimal("25"),
                gia_thue=Decimal("2500000"),
            )

        # Giá thuê <= 0 -> từ chối
        with self.assertRaises(ValidationError):
            TaoPhongYeuCau(
                ma_loai_phong=1,
                ma_khu_vuc=1,
                tieu_de="Phong tro moi sach se gan dai hoc",
                dia_chi="12 Nguyen Van Linh, Hai Chau, Da Nang",
                dien_tich_m2=Decimal("25"),
                gia_thue=Decimal("0"),
            )

    def test_tao_hop_dong_ngay_va_tien(self):
        hd = TaoHopDongYeuCau(
            ma_phong=1,
            ma_nguoi_thue=2,
            ngay_bat_dau=date(2026, 12, 1),
            ngay_ket_thuc=date(2027, 6, 1),
            gia_thue_chot=Decimal("3000000"),
            tien_coc_chot=Decimal("3000000"),
        )
        self.assertEqual(hd.gia_thue_chot, Decimal("3000000"))

        with self.assertRaises(ValidationError):
            TaoHopDongYeuCau(
                ma_phong=1,
                ma_nguoi_thue=2,
                ngay_bat_dau=date(2026, 12, 10),
                ngay_ket_thuc=date(2026, 12, 1),
                gia_thue_chot=Decimal("3000000"),
            )

    def test_tao_chi_phi_ngay_mung_1_va_tien(self):
        cp = TaoChiPhiYeuCau(
            ma_hop_dong=1,
            thang_tinh_phi=date(2026, 12, 1),
            tien_phong=Decimal("3000000"),
            tien_dien=Decimal("200000"),
        )
        self.assertEqual(cp.tien_phong, Decimal("3000000"))

        with self.assertRaises(ValidationError):
            TaoChiPhiYeuCau(
                ma_hop_dong=1,
                thang_tinh_phi=date(2026, 12, 5),
                tien_phong=Decimal("3000000"),
            )

        with self.assertRaises(ValidationError):
            TaoChiPhiYeuCau(
                ma_hop_dong=1,
                thang_tinh_phi=date(2026, 12, 1),
                tien_phong=Decimal("-1000"),
            )

    def test_routes_va_enum_da_dang_ky(self):
        paths = {r.path for r in ung_dung.routes if hasattr(r, "path")}
        self.assertIn("/hop-dong/nguoi-thue", paths)
        self.assertIn("/hop-dong/{ma_hop_dong}/trang-thai", paths)
        self.assertIn("/dat-lich/{ma_dat_lich}/huy", paths)
        self.assertIn("/hop-dong-cua-toi", paths)
        self.assertEqual(TrangThaiDatLich.CANCELLED.value, "CANCELLED")


class TestRoomModerationImages(unittest.TestCase):
    def test_danh_sach_cho_duyet_co_anh_chinh(self):
        anh = SimpleNamespace(
            la_anh_chinh=True,
            thu_tu=0,
            ma_anh=1,
            duong_dan_anh="/tai-nguyen/hinh_anh/phong/phong.jpg",
        )
        phong = SimpleNamespace(danh_sach_anh=[anh])

        class FakeResult:
            def scalars(self):
                return self

            def all(self):
                return [phong]

        class FakeSession:
            async def execute(self, query):
                return FakeResult()

        danh_sach = asyncio.run(lay_danh_sach_phong_cho_duyet(FakeSession()))

        self.assertEqual(danh_sach[0].anh_chinh, anh.duong_dan_anh)


class TestRoomImageUploadValidation(unittest.TestCase):
    def test_nhan_dien_dinh_dang_anh_hop_le(self):
        jpg_bytes = b"\xff\xd8\xff\xe0\x00\x10JFIF"
        png_bytes = b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR"
        webp_bytes = b"RIFF\x24\x00\x00\x00WEBPVP8 "

        self.assertEqual(nhan_dien_dinh_dang_anh(jpg_bytes, "image/jpeg"), "jpg")
        self.assertEqual(nhan_dien_dinh_dang_anh(jpg_bytes, "image/jpg"), "jpg")
        self.assertEqual(nhan_dien_dinh_dang_anh(jpg_bytes, "image/pjpeg"), "jpg")
        self.assertEqual(
            nhan_dien_dinh_dang_anh(jpg_bytes, "application/octet-stream"), "jpg"
        )
        self.assertEqual(nhan_dien_dinh_dang_anh(jpg_bytes, ""), "jpg")

        self.assertEqual(nhan_dien_dinh_dang_anh(png_bytes, "image/png"), "png")
        self.assertEqual(nhan_dien_dinh_dang_anh(png_bytes, "image/x-png"), "png")
        self.assertEqual(nhan_dien_dinh_dang_anh(png_bytes, None), "png")

        self.assertEqual(nhan_dien_dinh_dang_anh(webp_bytes, "image/webp"), "webp")
        self.assertEqual(nhan_dien_dinh_dang_anh(webp_bytes, ""), "webp")

    def test_nhan_dien_anh_cu_bi_thieu_tren_may_chu(self):
        with TemporaryDirectory() as thu_muc_tam:
            with patch("ung_dung.api.tuyen.phong.THU_MUC_ANH", Path(thu_muc_tam)):
                self.assertFalse(
                    _anh_local_con_ton_tai(
                        "/tai-nguyen/hinh_anh/phong/anh-khong-con.jpg"
                    )
                )
                anh_ton_tai = Path(thu_muc_tam) / "anh-moi.jpg"
                anh_ton_tai.write_bytes(b"image")
                self.assertTrue(
                    _anh_local_con_ton_tai(
                        "/tai-nguyen/hinh_anh/phong/anh-moi.jpg"
                    )
                )

    def test_tai_lai_anh_thay_the_anh_chinh_bi_thieu(self):
        class FakeResult:
            def __init__(self, value):
                self.value = value

            def scalar_one_or_none(self):
                return self.value

        class FakeSession:
            def __init__(self, room):
                self.room = room
                self.added = []

            async def execute(self, query):
                return FakeResult(self.room)

            def add(self, value):
                self.added.append(value)

            async def commit(self):
                pass

            async def rollback(self):
                pass

        async def tai_anh(thu_muc_tam):
            anh_cu = SimpleNamespace(
                la_anh_chinh=True,
                thu_tu=0,
                duong_dan_anh="/tai-nguyen/hinh_anh/phong/anh-cu.jpg",
            )
            phong = SimpleNamespace(ma_chu_tro=7, danh_sach_anh=[anh_cu])
            phien = FakeSession(phong)
            file_anh = UploadFile(
                filename="anh-moi.jpg",
                file=BytesIO(b"\xff\xd8\xffimage"),
                headers=Headers({"content-type": "image/jpeg"}),
            )
            with (
                patch("ung_dung.api.tuyen.phong.THU_MUC_ANH", Path(thu_muc_tam)),
                patch(
                    "ung_dung.api.tuyen.phong.tai_anh_len_cloudinary",
                    new_callable=AsyncMock,
                    return_value=AnhCloudinary(
                        url="https://res.cloudinary.com/demo/image/upload/room.jpg",
                        public_id="tro_xanh/phong/12/room",
                    ),
                ),
            ):
                await upload_anh_phong(
                    12, [file_anh], phien, SimpleNamespace(ma_nguoi_dung=7)
                )
            return anh_cu, phong, phien.added[0]

        with TemporaryDirectory() as thu_muc_tam:
            anh_cu, phong, anh_moi = asyncio.run(tai_anh(thu_muc_tam))
            self.assertNotIn(anh_cu, phong.danh_sach_anh)
            self.assertTrue(anh_moi.la_anh_chinh)
            self.assertEqual(
                anh_moi.duong_dan_anh,
                "https://res.cloudinary.com/demo/image/upload/room.jpg",
            )

    def test_tu_choi_file_khong_hop_le(self):
        self.assertIsNone(nhan_dien_dinh_dang_anh(b"GIF89a", "image/gif"))
        self.assertIsNone(nhan_dien_dinh_dang_anh(b"<svg></svg>", "image/svg+xml"))
        self.assertIsNone(
            nhan_dien_dinh_dang_anh(b"not an image", "image/jpeg")
        )


class TestGuestAppointmentLookup(unittest.TestCase):
    def test_tra_cuu_schema_chuan_hoa_ten_va_sdt(self):
        tc = TraCuuDatLichYeuCau(
            ten_lien_he="  Nguyễn   Văn A  ",
            sdt_lien_he=" 0912345678 ",
        )
        self.assertEqual(tc.ten_lien_he, "Nguyễn Văn A")
        self.assertEqual(tc.sdt_lien_he, "0912345678")

        with self.assertRaises(ValidationError):
            TraCuuDatLichYeuCau(ten_lien_he="A", sdt_lien_he="0912345678")

        with self.assertRaises(ValidationError):
            TraCuuDatLichYeuCau(ten_lien_he="Nguyen Van A", sdt_lien_he="09123abcde")

    def test_ten_khop_khong_phan_biet_hoa_thuong_va_khoang_trang(self):
        self.assertTrue(_ten_khop("Nguyễn Văn A", "  nguyễn   văn a "))
        self.assertFalse(_ten_khop("Nguyễn Văn A", "Nguyễn Văn B"))

    def test_tra_cuu_chi_tra_ve_lich_cua_khach_vang_lai(self):
        lich_khach = SimpleNamespace(
            ten_lien_he="Nguyễn Văn A", ma_nguoi_thue=None
        )
        lich_tai_khoan = SimpleNamespace(
            ten_lien_he="Nguyễn Văn A", ma_nguoi_thue=12
        )

        class FakeResult:
            def scalars(self):
                return self

            def all(self):
                return [lich_khach, lich_tai_khoan]

        class FakeSession:
            async def execute(self, query):
                return FakeResult()

        ket_qua = asyncio.run(
            tra_cuu_lich_hen_theo_thong_tin(
                FakeSession(), "Nguyễn Văn A", "0912345678"
            )
        )

        self.assertEqual(ket_qua, [lich_khach])

    def test_route_tra_cuu_da_dang_ky(self):
        paths = ung_dung.openapi()["paths"]
        self.assertIn("/dat-lich/tra-cuu", paths)
        self.assertIn("/dat-lich/{ma_phong}", paths)
        self.assertIn("/dat-lich/{ma_dat_lich}/huy", paths)


class TestDaNangAreasOnly(unittest.TestCase):
    def test_chap_nhan_khu_vuc_da_nang(self):
        for ten in (
            "Quận Hải Châu",
            "Quận Thanh Khê",
            "Quận Sơn Trà",
            "Quận Ngũ Hành Sơn",
            "Quận Liên Chiểu",
            "Quận Cẩm Lệ",
            "Huyện Hòa Vang",
            "Hòa Khánh, Liên Chiểu",
        ):
            self.assertTrue(la_khu_vuc_da_nang(ten), ten)

        self.assertEqual(_chuan_hoa_ten_khu_vuc("Quận Hải Châu"), "hai chau")
        self.assertEqual(_chuan_hoa_ten_khu_vuc("Huyện Hòa Vang"), "hoa vang")

    def test_loai_bo_khu_vuc_tphcm(self):
        for ten in (
            "Quận 1",
            "Quận 3",
            "Quận 7",
            "Quận 10",
            "Quận Bình Thạnh",
            "TP. Thủ Đức",
            "Gò Vấp",
            "Tân Bình",
            "Huyện Bình Chánh",
            "TP. Hồ Chí Minh",
        ):
            self.assertFalse(la_khu_vuc_da_nang(ten), ten)


if __name__ == "__main__":
    unittest.main()
