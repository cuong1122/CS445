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
from fastapi import HTTPException
from starlette.datastructures import Headers, UploadFile
from ung_dung.api.tuyen.phong import (
    _anh_local_con_ton_tai,
    lay_chi_tiet_phong,
    upload_anh_phong,
)
from ung_dung.api.tuyen.xac_thuc import upload_avatar
from ung_dung.api.tuyen.dat_lich import dat_lich_xem_phong
from ung_dung.co_so_du_lieu.ket_noi import _url_tuong_thich_asyncpg
from ung_dung.co_so_du_lieu.luoc_do import (
    DangKyYeuCau,
    CapNhatNguoiDungYeuCau,
    TaoChiPhiYeuCau,
    TaoDatLichYeuCau,
    TaoHopDongYeuCau,
    TaoPhongYeuCau,
    PhongPhanHoi,
    TraCuuDatLichYeuCau,
    bay_gio_vn,
)
from ung_dung.co_so_du_lieu.mo_hinh import (
    TrangThaiDatLich,
    TrangThaiHopDong,
    TrangThaiNguoiDung,
    TrangThaiPhong,
    TrangThaiTinDang,
    TienIchPhong,
    VaiTro,
)
from ung_dung.thao_tac.phong import (
    cap_nhat_trang_thai_tin_dang_quan_tri,
    lay_danh_sach_phong_cua_toi,
    tao_phong_moi,
    tim_kiem_phong,
)
from ung_dung.loi.anh import nhan_dien_dinh_dang_anh
from ung_dung.loi.cloudinary import AnhCloudinary, tai_anh_len_cloudinary
from ung_dung.main import ung_dung
from ung_dung.thao_tac.danh_muc import _chuan_hoa_ten_khu_vuc, la_khu_vuc_da_nang
from ung_dung.thao_tac.dat_lich import (
    _ten_khop,
    tra_cuu_lich_hen_theo_thong_tin,
)
from ung_dung.thao_tac.quan_tri import cap_nhat_trang_thai_nguoi_dung
from ung_dung.thao_tac.hop_dong import tao_hop_dong
from ung_dung.thao_tac.chi_phi import tao_chi_phi
from ung_dung.thao_tac.yeu_thich import lay_danh_sach_phong_yeu_thich_khach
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
    def test_tim_phong_chi_tra_ve_phong_con_trong(self):
        class FakeScalars:
            def all(self):
                return []

        class FakeResult:
            def scalars(self):
                return FakeScalars()

        class FakeSession:
            statement = None

            async def execute(self, statement):
                self.statement = statement
                return FakeResult()

        async def tim_kiem():
            session = FakeSession()
            await tim_kiem_phong(session)
            return session.statement

        statement = asyncio.run(tim_kiem())
        self.assertIn("phong.trang_thai_phong", str(statement))
        self.assertIn(TrangThaiPhong.AVAILABLE, statement.compile().params.values())

    def test_phong_yeu_thich_khach_chi_lay_tin_cong_khai(self):
        class FakeScalars:
            def all(self):
                return []

        class FakeResult:
            def scalars(self):
                return FakeScalars()

        class FakeSession:
            statement = None

            async def execute(self, statement):
                self.statement = statement
                return FakeResult()

        async def lay_danh_sach():
            session = FakeSession()
            await lay_danh_sach_phong_yeu_thich_khach(session, [3, 5])
            return session.statement

        statement = asyncio.run(lay_danh_sach())
        self.assertIn("phong.trang_thai_tin_dang", str(statement))
        self.assertIn([3, 5], statement.compile().params.values())

    def test_admin_chi_chuyen_trang_thai_tin_theo_quy_trinh(self):
        class FakeResult:
            def __init__(self, entity):
                self.entity = entity

            def scalar_one_or_none(self):
                return self.entity

        class FakeSession:
            def __init__(self, room):
                self.room = room
                self.committed = False

            async def execute(self, statement):
                return FakeResult(self.room)

            async def commit(self):
                self.committed = True

            async def refresh(self, entity):
                pass

        async def kiem_tra():
            phong = SimpleNamespace(trang_thai_tin_dang=TrangThaiTinDang.APPROVED)
            session = FakeSession(phong)
            await cap_nhat_trang_thai_tin_dang_quan_tri(
                session, 1, TrangThaiTinDang.HIDDEN
            )
            self.assertTrue(session.committed)
            self.assertEqual(phong.trang_thai_tin_dang, TrangThaiTinDang.HIDDEN)

            phong.trang_thai_tin_dang = TrangThaiTinDang.REMOVED
            session.committed = False
            with self.assertRaises(ValueError):
                await cap_nhat_trang_thai_tin_dang_quan_tri(
                    session, 1, TrangThaiTinDang.APPROVED
                )
            self.assertFalse(session.committed)

        asyncio.run(kiem_tra())

    def test_admin_khong_the_vo_hieu_hoa_quan_tri_vien_cuoi_cung(self):
        admin = SimpleNamespace(
            vai_tro=VaiTro.ADMIN,
            trang_thai=TrangThaiNguoiDung.ACTIVE,
        )

        class FakeResult:
            def scalar_one_or_none(self):
                return admin

        class FakeSession:
            committed = False

            async def execute(self, statement):
                return FakeResult()

            async def scalar(self, statement):
                return 1

            async def commit(self):
                self.committed = True

        async def kiem_tra():
            session = FakeSession()
            with self.assertRaisesRegex(ValueError, "quản trị viên cuối cùng"):
                await cap_nhat_trang_thai_nguoi_dung(
                    session, 1, TrangThaiNguoiDung.BLOCKED
                )
            self.assertFalse(session.committed)

        asyncio.run(kiem_tra())

    def test_chu_tro_bi_chan_dat_lich_cua_nguoi_thue(self):
        du_lieu = TaoDatLichYeuCau(
            ten_lien_he="Chu Tro",
            sdt_lien_he="0912345678",
            ngay_hen=bay_gio_vn() + timedelta(days=1),
        )
        chu_tro = SimpleNamespace(
            ma_nguoi_dung=7,
            vai_tro=VaiTro.LANDLORD,
        )

        async def kiem_tra():
            try:
                await dat_lich_xem_phong(
                    ma_phong=1,
                    du_lieu=du_lieu,
                    phien=SimpleNamespace(),
                    nguoi_dung=chu_tro,
                )
            except HTTPException as exc:
                return exc.status_code
            return None

        self.assertEqual(asyncio.run(kiem_tra()), 403)

    def test_them_phong_truc_tiep_duoc_duyet_ngay(self):
        class FakeSession:
            def add(self, entity):
                pass

            async def commit(self):
                pass

            async def refresh(self, entity):
                pass

        du_lieu = TaoPhongYeuCau(
            ma_loai_phong=1,
            ma_khu_vuc=1,
            ten_phong="P101",
            tieu_de="Phong tro moi sach se gan dai hoc",
            dia_chi="12 Nguyen Van Linh, Hai Chau, Da Nang",
            dien_tich_m2=Decimal("25"),
            gia_thue=Decimal("2500000"),
            tien_coc=Decimal("0"),
        )
        phong = asyncio.run(
            tao_phong_moi(
                FakeSession(),
                du_lieu,
                ma_chu_tro=7,
                trang_thai_tin_dang=TrangThaiTinDang.APPROVED,
            )
        )
        self.assertEqual(phong.trang_thai_tin_dang, TrangThaiTinDang.APPROVED)
        self.assertEqual(phong.ten_phong, "P101")

    def test_tao_phong_luu_tien_ich_da_chon(self):
        class FakeResult:
            def scalars(self):
                return self

            def all(self):
                return [2, 3]

        class FakeSession:
            def __init__(self):
                self.entities = []

            async def execute(self, statement):
                return FakeResult()

            def add(self, entity):
                self.entities.append(entity)

            async def flush(self):
                self.entities[0].ma_phong = 10

            def add_all(self, entities):
                self.entities.extend(entities)

            async def commit(self):
                pass

            async def refresh(self, entity):
                pass

        du_lieu = TaoPhongYeuCau(
            ma_loai_phong=1,
            ma_khu_vuc=1,
            ten_phong="P101",
            tieu_de="Phong tro moi sach se gan dai hoc",
            dia_chi="12 Nguyen Van Linh, Hai Chau, Da Nang",
            dien_tich_m2=Decimal("25"),
            gia_thue=Decimal("2500000"),
            tien_ich_ids=[2, 3, 2],
        )
        session = FakeSession()
        asyncio.run(tao_phong_moi(session, du_lieu, ma_chu_tro=7))

        tien_ichs = [item for item in session.entities if isinstance(item, TienIchPhong)]
        self.assertEqual([item.ma_tien_ich for item in tien_ichs], [2, 3])
        self.assertTrue(all(item.ma_phong == 10 for item in tien_ichs))

    def test_tao_phong_cu_tu_dong_dung_tieu_de_lam_ten_phong(self):
        class FakeSession:
            def add(self, entity):
                pass

            async def commit(self):
                pass

            async def refresh(self, entity):
                pass

        tieu_de = "Phong tro moi sach se gan dai hoc"
        du_lieu = TaoPhongYeuCau(
            ma_loai_phong=1,
            ma_khu_vuc=1,
            tieu_de=tieu_de,
            dia_chi="12 Nguyen Van Linh, Hai Chau, Da Nang",
            dien_tich_m2=Decimal("25"),
            gia_thue=Decimal("2500000"),
        )
        phong = asyncio.run(tao_phong_moi(FakeSession(), du_lieu, ma_chu_tro=7))

        self.assertEqual(phong.ten_phong, tieu_de)

    def test_dang_ky_so_dien_thoai_hop_le_va_sai_mau(self):
        du_lieu_hop_le = DangKyYeuCau(
            ten_dang_nhap="nguoi_ten",
            mat_khau="123456",
            xac_nhan_mat_khau="123456",
            ho_ten="Nguyen Van A",
            email="nguoi.ten@example.com",
            so_dien_thoai="0912345678",
            vai_tro=VaiTro.TENANT,
        )
        self.assertEqual(du_lieu_hop_le.so_dien_thoai, "0912345678")

        with self.assertRaises(ValidationError):
            DangKyYeuCau(
                ten_dang_nhap="nguoi_ten",
                mat_khau="123456",
                xac_nhan_mat_khau="123456",
                ho_ten="Nguyen Van A",
                email="nguoi.ten@example.com",
                so_dien_thoai="123456789",
                vai_tro=VaiTro.TENANT,
            )

    def test_cap_nhat_so_dien_thoai_sai_mau(self):
        with self.assertRaises(ValidationError):
            CapNhatNguoiDungYeuCau(
                ho_ten="Nguyen Van A",
                email="nguoi.ten@example.com",
                so_dien_thoai="+84912345678",
            )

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

    def test_tao_phong_tu_choi_gia_tri_am_va_ma_danh_muc_am(self):
        du_lieu_hop_le = {
            "ma_loai_phong": 1,
            "ma_khu_vuc": 1,
            "tieu_de": "Phong tro moi sach se gan dai hoc",
            "dia_chi": "12 Nguyen Van Linh, Hai Chau, Da Nang",
            "dien_tich_m2": Decimal("25"),
            "gia_thue": Decimal("2500000"),
        }
        for truong, gia_tri in (
            ("ma_loai_phong", -1),
            ("ma_khu_vuc", -1),
            ("dien_tich_m2", Decimal("-1")),
            ("gia_thue", Decimal("-1")),
            ("tien_coc", Decimal("-1")),
            ("so_nguoi_toi_da", -1),
        ):
            with self.subTest(truong=truong):
                with self.assertRaises(ValidationError):
                    TaoPhongYeuCau(**{**du_lieu_hop_le, truong: gia_tri})

    def test_tao_phong_kiem_tra_ma_tien_ich(self):
        du_lieu_hop_le = {
            "ma_loai_phong": 1,
            "ma_khu_vuc": 1,
            "tieu_de": "Phong tro moi sach se gan dai hoc",
            "dia_chi": "12 Nguyen Van Linh, Hai Chau, Da Nang",
            "dien_tich_m2": Decimal("25"),
            "gia_thue": Decimal("2500000"),
            "tien_ich_ids": [2, 3, 2],
        }
        phong = TaoPhongYeuCau(**du_lieu_hop_le)
        self.assertEqual(phong.tien_ich_ids, [2, 3, 2])

        with self.assertRaises(ValidationError):
            TaoPhongYeuCau(**{**du_lieu_hop_le, "tien_ich_ids": [0]})

    def test_nguoi_thue_active_khong_the_tao_hop_dong_khac(self):
        phong = SimpleNamespace(
            ma_phong=11,
            ma_chu_tro=7,
            trang_thai_tin_dang=TrangThaiTinDang.APPROVED,
            trang_thai_phong=TrangThaiPhong.AVAILABLE,
        )
        nguoi_thue = SimpleNamespace(
            ma_nguoi_dung=22,
            vai_tro=VaiTro.TENANT,
            trang_thai=TrangThaiNguoiDung.ACTIVE,
        )
        hop_dong_active = SimpleNamespace(
            ma_hop_dong=33,
            trang_thai=TrangThaiHopDong.ACTIVE,
        )

        class FakeResult:
            def __init__(self, entity):
                self.entity = entity

            def scalar_one_or_none(self):
                return self.entity

        class FakeSession:
            def __init__(self):
                self.results = [
                    FakeResult(phong),
                    FakeResult(nguoi_thue),
                    FakeResult(hop_dong_active),
                ]

            async def execute(self, statement):
                return self.results.pop(0)

        du_lieu = TaoHopDongYeuCau(
            ten_phong="Phòng 101",
            sdt_nguoi_thue="0912345678",
            ngay_bat_dau=date(2026, 12, 1),
            ngay_ket_thuc=date(2027, 2, 1),
            gia_thue_chot=Decimal("3000000"),
            tien_coc_chot=Decimal("3000000"),
        )

        async def kiem_tra():
            try:
                await tao_hop_dong(FakeSession(), du_lieu, ma_chu_tro=7)
            except ValueError as exc:
                return str(exc)
            return None

        loi = asyncio.run(kiem_tra())
        self.assertIn("đang có hợp đồng đang hiệu lực", loi)

    def test_tao_hop_dong_cho_them_nguoi_thue_den_suc_chua(self):
        phong = SimpleNamespace(
            ma_phong=11,
            ma_chu_tro=7,
            so_nguoi_toi_da=2,
            trang_thai_tin_dang=TrangThaiTinDang.APPROVED,
            trang_thai_phong=TrangThaiPhong.RENTED,
        )
        nguoi_thue = SimpleNamespace(
            ma_nguoi_dung=23,
            vai_tro=VaiTro.TENANT,
            trang_thai=TrangThaiNguoiDung.ACTIVE,
        )

        class FakeResult:
            def __init__(self, entity=None, count=None):
                self.entity = entity
                self.count = count

            def scalar_one_or_none(self):
                return self.entity

            def scalar_one(self):
                return self.count

        class FakeSession:
            def __init__(self):
                self.results = [
                    FakeResult(phong),
                    FakeResult(nguoi_thue),
                    FakeResult(),
                    FakeResult(count=1),
                ]
                self.added = None
                self.committed = False

            async def execute(self, statement):
                return self.results.pop(0)

            def add(self, entity):
                self.added = entity

            async def commit(self):
                self.committed = True

            async def refresh(self, entity):
                pass

        du_lieu = TaoHopDongYeuCau(
            ma_phong=11,
            sdt_nguoi_thue="0912345678",
            ngay_bat_dau=date(2026, 12, 1),
            ngay_ket_thuc=date(2027, 2, 1),
            gia_thue_chot=Decimal("3000000"),
            tien_coc_chot=Decimal("1000000"),
        )
        session = FakeSession()
        hop_dong = asyncio.run(tao_hop_dong(session, du_lieu, ma_chu_tro=7))

        self.assertEqual(hop_dong.ma_phong, 11)
        self.assertEqual(phong.trang_thai_phong, TrangThaiPhong.RENTED)
        self.assertTrue(session.committed)

    def test_tao_hop_dong_chan_vuot_suc_chua(self):
        phong = SimpleNamespace(
            ma_phong=11,
            ma_chu_tro=7,
            so_nguoi_toi_da=2,
            trang_thai_tin_dang=TrangThaiTinDang.APPROVED,
            trang_thai_phong=TrangThaiPhong.RENTED,
        )
        nguoi_thue = SimpleNamespace(
            ma_nguoi_dung=23,
            vai_tro=VaiTro.TENANT,
            trang_thai=TrangThaiNguoiDung.ACTIVE,
        )

        class FakeResult:
            def __init__(self, entity=None, count=None):
                self.entity = entity
                self.count = count

            def scalar_one_or_none(self):
                return self.entity

            def scalar_one(self):
                return self.count

        class FakeSession:
            def __init__(self):
                self.results = [
                    FakeResult(phong),
                    FakeResult(nguoi_thue),
                    FakeResult(),
                    FakeResult(count=2),
                ]
                self.committed = False

            async def execute(self, statement):
                return self.results.pop(0)

            async def commit(self):
                self.committed = True

        du_lieu = TaoHopDongYeuCau(
            ma_phong=11,
            sdt_nguoi_thue="0912345678",
            ngay_bat_dau=date(2026, 12, 1),
            ngay_ket_thuc=date(2027, 2, 1),
            gia_thue_chot=Decimal("3000000"),
            tien_coc_chot=Decimal("1000000"),
        )
        session = FakeSession()

        async def kiem_tra():
            with self.assertRaisesRegex(ValueError, "đã đủ sức chứa"):
                await tao_hop_dong(session, du_lieu, ma_chu_tro=7)

        asyncio.run(kiem_tra())
        self.assertFalse(session.committed)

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
                tien_coc_chot=Decimal("3000000"),
            )

        with self.assertRaises(ValidationError):
            TaoHopDongYeuCau(
                ma_phong=1,
                ma_nguoi_thue=2,
                ngay_bat_dau=date(2026, 12, 1),
                ngay_ket_thuc=date(2027, 1, 1),
                gia_thue_chot=Decimal("3000000"),
                tien_coc_chot=Decimal("3000000"),
            )

        with self.assertRaises(ValidationError):
            TaoHopDongYeuCau(
                ma_phong=1,
                ma_nguoi_thue=2,
                ngay_bat_dau=date(2026, 12, 1),
                ngay_ket_thuc=date(2027, 2, 1),
                gia_thue_chot=Decimal("-1"),
                tien_coc_chot=Decimal("3000000"),
            )

        with self.assertRaises(ValidationError):
            TaoHopDongYeuCau(
                ma_phong=1,
                ma_nguoi_thue=2,
                ngay_bat_dau=date(2026, 12, 1),
                ngay_ket_thuc=date(2027, 2, 1),
                gia_thue_chot=Decimal("3000000"),
                tien_coc_chot=Decimal("-1"),
            )

        hd_theo_thong_tin = TaoHopDongYeuCau(
            ten_phong="Phòng 101",
            sdt_nguoi_thue="0912345678",
            ngay_bat_dau=date(2026, 12, 1),
            ngay_ket_thuc=date(2027, 2, 1),
            gia_thue_chot=Decimal("3000000"),
            tien_coc_chot=Decimal("3000000"),
        )
        self.assertEqual(hd_theo_thong_tin.ten_phong, "Phòng 101")
        self.assertEqual(hd_theo_thong_tin.sdt_nguoi_thue, "0912345678")

    def test_tao_chi_phi_ngay_mung_1_va_tien(self):
        cp = TaoChiPhiYeuCau(
            ma_hop_dong=1,
            thang_tinh_phi=date(2026, 12, 1),
            tien_dien=Decimal("200000"),
        )
        self.assertEqual(cp.tien_dien, Decimal("200000"))

        with self.assertRaises(ValidationError):
            TaoChiPhiYeuCau(
                ma_hop_dong=1,
                thang_tinh_phi=date(2026, 12, 5),
            )

        with self.assertRaises(ValidationError):
            TaoChiPhiYeuCau(
                ma_hop_dong=1,
                thang_tinh_phi=date(2026, 12, 1),
                tien_dien=Decimal("-1000"),
            )

    def test_tao_hoa_don_tu_gia_thue_hop_dong_va_thang_hop_le(self):
        hop_dong = SimpleNamespace(
            ma_hop_dong=1,
            ngay_bat_dau=date(2026, 11, 1),
            ngay_ket_thuc=date(2027, 3, 1),
            gia_thue_chot=Decimal("2800000"),
        )

        class FakeResult:
            def __init__(self, entity):
                self.entity = entity

            def scalar_one_or_none(self):
                return self.entity

        class FakeSession:
            def __init__(self):
                self.results = [FakeResult(hop_dong), FakeResult(None)]

            async def execute(self, statement):
                return self.results.pop(0)

            def add(self, entity):
                self.entity = entity

            async def commit(self):
                pass

            async def refresh(self, entity):
                pass

        du_lieu = TaoChiPhiYeuCau(
            ma_hop_dong=1,
            thang_tinh_phi=date(2026, 12, 1),
            tien_dien=Decimal("200000"),
            tien_nuoc=Decimal("100000"),
        )

        async def tao():
            session = FakeSession()
            return await tao_chi_phi(session, du_lieu, ma_chu_tro=7), session

        chi_phi, session = asyncio.run(tao())
        self.assertEqual(chi_phi.tien_phong, Decimal("2800000"))
        self.assertEqual(chi_phi.trang_thai_thanh_toan, "UNPAID")

    def test_routes_va_enum_da_dang_ky(self):
        paths = set(ung_dung.openapi()["paths"])
        self.assertIn("/hop-dong/nguoi-thue", paths)
        self.assertIn("/danh-gia/hop-dong/{ma_hop_dong}", paths)
        self.assertIn("/phong/quan-tri", paths)
        self.assertIn("/yeu-thich/khach", paths)
        self.assertIn("/hop-dong/{ma_hop_dong}/trang-thai", paths)
        self.assertIn("/dat-lich/{ma_dat_lich}/huy", paths)
        self.assertIn("/hop-dong-cua-toi", paths)
        self.assertIn("/phong-cua-toi", paths)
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


class TestLandlordRoomOccupants(unittest.TestCase):
    def test_danh_sach_phong_kem_nguoi_thue_hien_tai(self):
        phong = SimpleNamespace(
            ma_phong=11,
            ma_chu_tro=7,
            ma_loai_phong=1,
            ten_phong="P101",
            tieu_de="Phong tro dang cho thue",
            dia_chi="12 Nguyen Van Linh, Hai Chau, Da Nang",
            gia_thue=Decimal("2500000"),
            dien_tich_m2=Decimal("25"),
            so_nguoi_toi_da=2,
            trang_thai_phong=TrangThaiPhong.RENTED,
            trang_thai_tin_dang=TrangThaiTinDang.APPROVED,
            ngay_tao=datetime(2026, 12, 1),
            danh_sach_anh=[],
        )
        hop_dong = SimpleNamespace(
            ma_phong=11,
            ngay_bat_dau=date(2026, 12, 1),
            ngay_ket_thuc=date(2027, 2, 1),
        )
        nguoi_thue = SimpleNamespace(
            ma_nguoi_dung=23,
            ho_ten="Nguyen Van A",
            so_dien_thoai="0912345678",
        )

        class FakeResult:
            def __init__(self, scalars=None, rows=None):
                self.scalar_values = scalars or []
                self.rows = rows or []

            def scalars(self):
                return self

            def all(self):
                return self.rows if self.rows else self.scalar_values

        class FakeSession:
            def __init__(self):
                self.results = [
                    FakeResult(scalars=[phong]),
                    FakeResult(rows=[]),
                    FakeResult(rows=[(hop_dong, nguoi_thue)]),
                ]

            async def execute(self, statement):
                return self.results.pop(0)

        rooms = asyncio.run(lay_danh_sach_phong_cua_toi(FakeSession(), 7))
        response = PhongPhanHoi.model_validate(rooms[0])

        self.assertEqual(response.so_nguoi_dang_thue, 1)
        self.assertEqual(response.nguoi_thue_hien_tai[0].ho_ten, "Nguyen Van A")


class TestTenantAssignedRoomAccess(unittest.TestCase):
    def test_nguoi_thue_co_hop_dong_hien_luc_xem_duoc_phong_da_an(self):
        phong = SimpleNamespace(
            ma_phong=10,
            ma_chu_tro=7,
            ten_phong="P101",
            tieu_de="Phong tro dang thue",
            mo_ta="",
            dia_chi="12 Nguyen Van Linh, Hai Chau, Da Nang",
            dien_tich_m2=Decimal("25"),
            gia_thue=Decimal("2500000"),
            tien_coc=Decimal("1000000"),
            so_nguoi_toi_da=2,
            trang_thai_phong=TrangThaiPhong.RENTED,
            trang_thai_tin_dang=TrangThaiTinDang.HIDDEN,
            danh_sach_anh=[],
        )
        nguoi_thue = SimpleNamespace(
            ma_nguoi_dung=5,
            vai_tro=VaiTro.TENANT,
            trang_thai=TrangThaiNguoiDung.ACTIVE,
        )
        chu_tro = SimpleNamespace(
            ho_ten="Chu Tro",
            so_dien_thoai="0912345678",
            duong_dan_anh_dai_dien=None,
        )

        class FakeResult:
            def __init__(self, entity=None, rows=None):
                self.entity = entity
                self.rows = rows or []

            def scalar_one_or_none(self):
                return self.entity

            def all(self):
                return self.rows

        class FakeSession:
            def __init__(self):
                self.results = [
                    FakeResult(phong),
                    FakeResult(1),
                    FakeResult(chu_tro),
                    FakeResult(rows=[]),
                ]

            async def execute(self, statement):
                return self.results.pop(0)

        async def tai_phong():
            with (
                patch(
                    "ung_dung.api.tuyen.phong.giai_ma_token",
                    return_value={"sub": "5"},
                ),
                patch(
                    "ung_dung.api.tuyen.phong.lay_nguoi_dung_theo_ma",
                    new_callable=AsyncMock,
                    return_value=nguoi_thue,
                ),
            ):
                return await lay_chi_tiet_phong(
                    10, FakeSession(), authorization="Bearer token"
                )

        chi_tiet = asyncio.run(tai_phong())
        self.assertEqual(chi_tiet["ma_phong"], 10)
        self.assertEqual(chi_tiet["ten_phong"], "P101")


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
