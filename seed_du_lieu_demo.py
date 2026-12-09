"""Seed data for manually testing the main Trọ Xanh workflows.

Run with ``python seed_du_lieu_demo.py --apply`` after configuring the
intended test database in the environment.
"""

import argparse
import asyncio
from datetime import date, datetime, timedelta
from decimal import Decimal

from sqlalchemy import select, text

from ung_dung.co_so_du_lieu.ket_noi import PhienLamViec
from ung_dung.co_so_du_lieu.mo_hinh import (
    ChiPhi,
    DanhGia,
    DanhMuc,
    DatLich,
    HopDong,
    LoaiDanhMuc,
    NguoiDung,
    Phong,
    TrangThaiDanhGia,
    TrangThaiDatLich,
    TrangThaiHopDong,
    TrangThaiNguoiDung,
    TrangThaiPhong,
    TrangThaiTinDang,
    TienIchPhong,
    VaiTro,
    YeuThich,
)
from ung_dung.loi.bao_mat import bam_mat_khau


MAT_KHAU_DEMO = "Demo123!"
GHI_CHU_DEMO = "[SEED_DEMO]"


def thang_dich(thang_offset: int) -> date:
    ngay_hien_tai = date.today()
    chi_so_thang = ngay_hien_tai.year * 12 + ngay_hien_tai.month - 1 + thang_offset
    return date(chi_so_thang // 12, chi_so_thang % 12 + 1, 1)


async def lay_hoac_tao_danh_muc(
    phien, ten: str, loai: LoaiDanhMuc
) -> DanhMuc:
    ket_qua = await phien.execute(
        select(DanhMuc).where(DanhMuc.ten == ten, DanhMuc.loai == loai)
    )
    danh_muc = ket_qua.scalar_one_or_none()
    if danh_muc is None:
        danh_muc = DanhMuc(ten=ten, loai=loai, dang_su_dung=True)
        phien.add(danh_muc)
        await phien.flush()
    else:
        danh_muc.dang_su_dung = True
    return danh_muc


async def lay_hoac_tao_nguoi_dung(
    phien,
    *,
    ten_dang_nhap: str,
    ho_ten: str,
    email: str,
    so_dien_thoai: str,
    vai_tro: VaiTro,
    trang_thai: TrangThaiNguoiDung = TrangThaiNguoiDung.ACTIVE,
    dia_chi_nha_tro: str | None = None,
) -> NguoiDung:
    ket_qua = await phien.execute(
        select(NguoiDung).where(NguoiDung.ten_dang_nhap == ten_dang_nhap)
    )
    nguoi_dung = ket_qua.scalar_one_or_none()
    if nguoi_dung is None:
        nguoi_dung = NguoiDung(
            ten_dang_nhap=ten_dang_nhap,
            mat_khau_hash=bam_mat_khau(MAT_KHAU_DEMO),
            ho_ten=ho_ten,
            email=email,
            so_dien_thoai=so_dien_thoai,
            vai_tro=vai_tro,
            trang_thai=trang_thai,
            dia_chi_nha_tro=dia_chi_nha_tro,
        )
        phien.add(nguoi_dung)
    else:
        if nguoi_dung.vai_tro != vai_tro:
            raise ValueError(f"Tài khoản seed {ten_dang_nhap} đã có vai trò khác")
        nguoi_dung.mat_khau_hash = bam_mat_khau(MAT_KHAU_DEMO)
        nguoi_dung.ho_ten = ho_ten
        nguoi_dung.email = email
        nguoi_dung.so_dien_thoai = so_dien_thoai
        nguoi_dung.trang_thai = trang_thai
        nguoi_dung.dia_chi_nha_tro = dia_chi_nha_tro
    await phien.flush()
    return nguoi_dung


async def lay_hoac_tao_phong(
    phien,
    *,
    chu_tro: NguoiDung,
    loai_phong: DanhMuc,
    khu_vuc: DanhMuc,
    ten: str,
    trang_thai_tin: TrangThaiTinDang,
    trang_thai_phong: TrangThaiPhong = TrangThaiPhong.AVAILABLE,
    gia_thue: int = 3_000_000,
) -> Phong:
    ket_qua = await phien.execute(
        select(Phong).where(
            Phong.ma_chu_tro == chu_tro.ma_nguoi_dung,
            Phong.tieu_de == ten,
        )
    )
    phong = ket_qua.scalar_one_or_none()
    gia = Decimal(gia_thue)
    if phong is None:
        phong = Phong(
            ma_chu_tro=chu_tro.ma_nguoi_dung,
            ma_loai_phong=loai_phong.ma_danh_muc,
            ma_khu_vuc=khu_vuc.ma_danh_muc,
            ten_phong=ten,
            tieu_de=ten,
            mo_ta=f"{GHI_CHU_DEMO} Phòng mẫu để kiểm thử luồng.",
            dia_chi=f"12 Nguyễn Văn Linh, Hải Châu, Đà Nẵng",
            dien_tich_m2=Decimal("25.00"),
            gia_thue=gia,
            tien_coc=gia,
            don_gia_dien=Decimal("3500"),
            don_gia_nuoc=Decimal("15000"),
            so_nguoi_toi_da=2,
            trang_thai_tin_dang=trang_thai_tin,
            trang_thai_phong=trang_thai_phong,
        )
        phien.add(phong)
    else:
        phong.ma_loai_phong = loai_phong.ma_danh_muc
        phong.ma_khu_vuc = khu_vuc.ma_danh_muc
        phong.ten_phong = ten
        phong.mo_ta = f"{GHI_CHU_DEMO} Phòng mẫu để kiểm thử luồng."
        phong.dia_chi = "12 Nguyễn Văn Linh, Hải Châu, Đà Nẵng"
        phong.dien_tich_m2 = Decimal("25.00")
        phong.gia_thue = gia
        phong.tien_coc = gia
        phong.don_gia_dien = Decimal("3500")
        phong.don_gia_nuoc = Decimal("15000")
        phong.so_nguoi_toi_da = 2
        phong.trang_thai_tin_dang = trang_thai_tin
        phong.trang_thai_phong = trang_thai_phong
    await phien.flush()
    return phong


async def lay_hoac_tao_hop_dong(
    phien,
    *,
    phong: Phong,
    nguoi_thue: NguoiDung,
    ngay_bat_dau: date,
    ngay_ket_thuc: date,
    trang_thai: TrangThaiHopDong,
) -> HopDong:
    ket_qua = await phien.execute(
        select(HopDong).where(
            HopDong.ma_phong == phong.ma_phong,
            HopDong.ma_nguoi_thue == nguoi_thue.ma_nguoi_dung,
        )
    )
    hop_dong = ket_qua.scalar_one_or_none()
    if hop_dong is None:
        hop_dong = HopDong(
            ma_phong=phong.ma_phong,
            ma_nguoi_thue=nguoi_thue.ma_nguoi_dung,
            ngay_bat_dau=ngay_bat_dau,
            ngay_ket_thuc=ngay_ket_thuc,
            gia_thue_chot=phong.gia_thue,
            tien_coc_chot=phong.tien_coc,
            trang_thai=trang_thai,
        )
        phien.add(hop_dong)
    else:
        hop_dong.ngay_bat_dau = ngay_bat_dau
        hop_dong.ngay_ket_thuc = ngay_ket_thuc
        hop_dong.gia_thue_chot = phong.gia_thue
        hop_dong.tien_coc_chot = phong.tien_coc
        hop_dong.trang_thai = trang_thai
    await phien.flush()
    return hop_dong


async def lay_hoac_tao_hoa_don(
    phien,
    *,
    hop_dong: HopDong,
    thang: date,
    trang_thai: str,
) -> ChiPhi:
    ket_qua = await phien.execute(
        select(ChiPhi).where(
            ChiPhi.ma_hop_dong == hop_dong.ma_hop_dong,
            ChiPhi.thang_tinh_phi == thang,
        )
    )
    hoa_don = ket_qua.scalar_one_or_none()
    if hoa_don is None:
        hoa_don = ChiPhi(
            ma_hop_dong=hop_dong.ma_hop_dong,
            thang_tinh_phi=thang,
            tien_phong=hop_dong.gia_thue_chot,
            tien_dien=Decimal("150000"),
            tien_nuoc=Decimal("80000"),
            phi_khac=Decimal("50000"),
        )
        phien.add(hoa_don)
    hoa_don.tien_phong = hop_dong.gia_thue_chot
    hoa_don.tien_dien = Decimal("150000")
    hoa_don.tien_nuoc = Decimal("80000")
    hoa_don.phi_khac = Decimal("50000")
    hoa_don.trang_thai_thanh_toan = trang_thai
    hoa_don.ngay_thanh_toan = (
        datetime.now() - timedelta(days=2) if trang_thai == "PAID" else None
    )
    await phien.flush()
    return hoa_don


async def lay_hoac_tao_danh_gia(
    phien,
    *,
    hop_dong: HopDong,
    so_sao: int,
    trang_thai: TrangThaiDanhGia,
) -> DanhGia:
    ket_qua = await phien.execute(
        select(DanhGia).where(DanhGia.ma_hop_dong == hop_dong.ma_hop_dong)
    )
    danh_gia = ket_qua.scalar_one_or_none()
    if danh_gia is None:
        danh_gia = DanhGia(
            ma_hop_dong=hop_dong.ma_hop_dong,
            so_sao=so_sao,
            nhan_xet=f"{GHI_CHU_DEMO} Đánh giá mẫu.",
            trang_thai=trang_thai,
        )
        phien.add(danh_gia)
    else:
        danh_gia.so_sao = so_sao
        danh_gia.nhan_xet = f"{GHI_CHU_DEMO} Đánh giá mẫu."
        danh_gia.trang_thai = trang_thai
    return danh_gia


async def seed_du_lieu_demo() -> None:
    async with PhienLamViec() as phien:
        try:
            await phien.execute(
                text(
                    "ALTER TABLE chi_phi "
                    "ADD COLUMN IF NOT EXISTS trang_thai_thanh_toan "
                    "VARCHAR(24) NOT NULL DEFAULT 'UNPAID'"
                )
            )

            await lay_hoac_tao_nguoi_dung(
                phien,
                ten_dang_nhap="demo_admin",
                ho_ten="Demo Quản trị viên",
                email="demo.admin@troxanh.test",
                so_dien_thoai="0907000001",
                vai_tro=VaiTro.ADMIN,
            )
            landlord = await lay_hoac_tao_nguoi_dung(
                phien,
                ten_dang_nhap="demo_landlord",
                ho_ten="Demo Chủ trọ",
                email="demo.landlord@troxanh.test",
                so_dien_thoai="0907000002",
                vai_tro=VaiTro.LANDLORD,
                dia_chi_nha_tro="12 Nguyễn Văn Linh, Hải Châu, Đà Nẵng",
            )
            landlord_two = await lay_hoac_tao_nguoi_dung(
                phien,
                ten_dang_nhap="demo_landlord2",
                ho_ten="Demo Chủ trọ thứ hai",
                email="demo.landlord2@troxanh.test",
                so_dien_thoai="0907000003",
                vai_tro=VaiTro.LANDLORD,
                dia_chi_nha_tro="45 Lê Duẩn, Thanh Khê, Đà Nẵng",
            )

            tenants = []
            for index in range(1, 6):
                tenants.append(
                    await lay_hoac_tao_nguoi_dung(
                        phien,
                        ten_dang_nhap=f"demo_tenant{index}",
                        ho_ten=f"Demo Người thuê {index}",
                        email=f"demo.tenant{index}@troxanh.test",
                        so_dien_thoai=f"09070000{index + 10:02d}",
                        vai_tro=VaiTro.TENANT,
                        trang_thai=(
                            TrangThaiNguoiDung.BLOCKED
                            if index == 5
                            else TrangThaiNguoiDung.ACTIVE
                        ),
                    )
                )

            loai_phong = await lay_hoac_tao_danh_muc(
                phien, "Phòng trọ demo", LoaiDanhMuc.ROOM_TYPE
            )
            loai_can_ho = await lay_hoac_tao_danh_muc(
                phien, "Căn hộ mini demo", LoaiDanhMuc.ROOM_TYPE
            )
            hai_chau = await lay_hoac_tao_danh_muc(
                phien, "Quận Hải Châu", LoaiDanhMuc.AREA
            )
            thanh_khe = await lay_hoac_tao_danh_muc(
                phien, "Quận Thanh Khê", LoaiDanhMuc.AREA
            )
            wifi = await lay_hoac_tao_danh_muc(
                phien, "Wi-Fi demo", LoaiDanhMuc.AMENITY
            )
            dieu_hoa = await lay_hoac_tao_danh_muc(
                phien, "Điều hòa demo", LoaiDanhMuc.AMENITY
            )

            phong_101 = await lay_hoac_tao_phong(
                phien,
                chu_tro=landlord,
                loai_phong=loai_phong,
                khu_vuc=hai_chau,
                ten="DEMO - Phòng 101 (đang cho thuê)",
                trang_thai_tin=TrangThaiTinDang.APPROVED,
                trang_thai_phong=TrangThaiPhong.RENTED,
            )
            phong_102 = await lay_hoac_tao_phong(
                phien,
                chu_tro=landlord,
                loai_phong=loai_phong,
                khu_vuc=hai_chau,
                ten="DEMO - Phòng 102 (còn trống)",
                trang_thai_tin=TrangThaiTinDang.APPROVED,
            )
            await lay_hoac_tao_phong(
                phien,
                chu_tro=landlord,
                loai_phong=loai_can_ho,
                khu_vuc=thanh_khe,
                ten="DEMO - Phòng 103 (chờ duyệt)",
                trang_thai_tin=TrangThaiTinDang.PENDING,
            )
            await lay_hoac_tao_phong(
                phien,
                chu_tro=landlord,
                loai_phong=loai_phong,
                khu_vuc=hai_chau,
                ten="DEMO - Phòng 104 (bị từ chối)",
                trang_thai_tin=TrangThaiTinDang.REJECTED,
            )
            phong_105 = await lay_hoac_tao_phong(
                phien,
                chu_tro=landlord,
                loai_phong=loai_phong,
                khu_vuc=hai_chau,
                ten="DEMO - Phòng 105 (ẩn)",
                trang_thai_tin=TrangThaiTinDang.HIDDEN,
            )
            await lay_hoac_tao_phong(
                phien,
                chu_tro=landlord,
                loai_phong=loai_phong,
                khu_vuc=hai_chau,
                ten="DEMO - Phòng 106 (gỡ)",
                trang_thai_tin=TrangThaiTinDang.REMOVED,
            )
            await lay_hoac_tao_phong(
                phien,
                chu_tro=landlord,
                loai_phong=loai_phong,
                khu_vuc=hai_chau,
                ten="DEMO - Phòng 107 (bị từ chối)",
                trang_thai_tin=TrangThaiTinDang.REJECTED,
            )
            phong_khac_chu = await lay_hoac_tao_phong(
                phien,
                chu_tro=landlord_two,
                loai_phong=loai_can_ho,
                khu_vuc=thanh_khe,
                ten="DEMO - Căn hộ chủ trọ 2",
                trang_thai_tin=TrangThaiTinDang.APPROVED,
                gia_thue=4_200_000,
            )
            await phien.flush()

            for phong in (phong_101, phong_102):
                for tien_ich in (wifi, dieu_hoa):
                    quan_he = await phien.get(
                        TienIchPhong,
                        (phong.ma_phong, tien_ich.ma_danh_muc),
                    )
                    if quan_he is None:
                        phien.add(
                            TienIchPhong(
                                ma_phong=phong.ma_phong,
                                ma_tien_ich=tien_ich.ma_danh_muc,
                            )
                        )

            thang_hien_tai = thang_dich(0)
            hop_dong_active = await lay_hoac_tao_hop_dong(
                phien,
                phong=phong_101,
                nguoi_thue=tenants[0],
                ngay_bat_dau=thang_dich(-6),
                ngay_ket_thuc=thang_dich(12),
                trang_thai=TrangThaiHopDong.ACTIVE,
            )
            hop_dong_ended_visible = await lay_hoac_tao_hop_dong(
                phien,
                phong=phong_102,
                nguoi_thue=tenants[1],
                ngay_bat_dau=thang_dich(-14),
                ngay_ket_thuc=thang_dich(-8),
                trang_thai=TrangThaiHopDong.ENDED,
            )
            hop_dong_ended_hidden = await lay_hoac_tao_hop_dong(
                phien,
                phong=phong_khac_chu,
                nguoi_thue=tenants[2],
                ngay_bat_dau=thang_dich(-14),
                ngay_ket_thuc=thang_dich(-8),
                trang_thai=TrangThaiHopDong.ENDED,
            )
            phong_102.trang_thai_phong = TrangThaiPhong.AVAILABLE
            hop_dong_ended_deleted = await lay_hoac_tao_hop_dong(
                phien,
                phong=phong_102,
                nguoi_thue=tenants[3],
                ngay_bat_dau=thang_dich(-14),
                ngay_ket_thuc=thang_dich(-8),
                trang_thai=TrangThaiHopDong.ENDED,
            )
            await lay_hoac_tao_hop_dong(
                phien,
                phong=phong_105,
                nguoi_thue=tenants[4],
                ngay_bat_dau=thang_dich(-14),
                ngay_ket_thuc=thang_dich(-8),
                trang_thai=TrangThaiHopDong.CANCELLED,
            )

            await lay_hoac_tao_danh_gia(
                phien,
                hop_dong=hop_dong_ended_visible,
                so_sao=5,
                trang_thai=TrangThaiDanhGia.VISIBLE,
            )
            await lay_hoac_tao_danh_gia(
                phien,
                hop_dong=hop_dong_ended_hidden,
                so_sao=3,
                trang_thai=TrangThaiDanhGia.HIDDEN,
            )
            await lay_hoac_tao_danh_gia(
                phien,
                hop_dong=hop_dong_ended_deleted,
                so_sao=1,
                trang_thai=TrangThaiDanhGia.DELETED,
            )

            hoa_don_specs = (
                (hop_dong_active, thang_dich(-2), "UNPAID"),
                (hop_dong_active, thang_dich(-1), "PENDING_CONFIRMATION"),
                (hop_dong_active, thang_hien_tai, "PAID"),
                (hop_dong_ended_visible, thang_dich(-9), "PAID"),
            )
            for hop_dong, thang, trang_thai in hoa_don_specs:
                await lay_hoac_tao_hoa_don(
                    phien,
                    hop_dong=hop_dong,
                    thang=thang,
                    trang_thai=trang_thai,
                )

            lich_specs = (
                (phong_102, tenants[0], TrangThaiDatLich.PENDING, 2),
                (phong_102, tenants[1], TrangThaiDatLich.CONFIRMED, 3),
                (phong_102, tenants[2], TrangThaiDatLich.REJECTED, 4),
                (phong_102, tenants[3], TrangThaiDatLich.CANCELLED, 5),
            )
            for phong, nguoi_thue, trang_thai, ngay_cong in lich_specs:
                ket_qua = await phien.execute(
                    select(DatLich).where(
                        DatLich.ma_phong == phong.ma_phong,
                        DatLich.ma_nguoi_thue == nguoi_thue.ma_nguoi_dung,
                        DatLich.ghi_chu == f"{GHI_CHU_DEMO} {trang_thai.value}",
                    )
                )
                lich = ket_qua.scalar_one_or_none()
                if lich is None:
                    lich = DatLich(
                        ma_phong=phong.ma_phong,
                        ma_nguoi_thue=nguoi_thue.ma_nguoi_dung,
                        ten_lien_he=nguoi_thue.ho_ten,
                        sdt_lien_he=nguoi_thue.so_dien_thoai,
                        ngay_hen=datetime.now() + timedelta(days=ngay_cong),
                        ghi_chu=f"{GHI_CHU_DEMO} {trang_thai.value}",
                        trang_thai=trang_thai,
                    )
                    phien.add(lich)
                else:
                    lich.trang_thai = trang_thai
                    lich.ngay_hen = datetime.now() + timedelta(days=ngay_cong)

            for phong in (phong_102, phong_khac_chu):
                yeu_thich = await phien.get(
                    YeuThich,
                    (tenants[0].ma_nguoi_dung, phong.ma_phong),
                )
                if yeu_thich is None:
                    phien.add(
                        YeuThich(
                            ma_nguoi_thue=tenants[0].ma_nguoi_dung,
                            ma_phong=phong.ma_phong,
                        )
                    )

            await phien.commit()

            print("Đã seed dữ liệu demo (có thể chạy lại an toàn).")
            print("Tài khoản dùng chung mật khẩu:", MAT_KHAU_DEMO)
            print("  demo_admin       - ADMIN")
            print("  demo_landlord    - LANDLORD, có phòng và hóa đơn")
            print("  demo_landlord2   - LANDLORD, khu trọ thứ hai")
            print("  demo_tenant1-4   - TENANT, các trạng thái hợp đồng/lịch")
            print("  demo_tenant5     - TENANT, tài khoản BLOCKED")
            print("Trạng thái có sẵn: tin đăng, lịch hẹn, hợp đồng, hóa đơn, đánh giá.")
        except Exception:
            await phien.rollback()
            raise


def main() -> None:
    parser = argparse.ArgumentParser(description="Seed dữ liệu demo để kiểm thử.")
    parser.add_argument(
        "--apply",
        action="store_true",
        help="Ghi dữ liệu vào database đang cấu hình trong môi trường.",
    )
    args = parser.parse_args()
    if not args.apply:
        parser.error(
            "Chưa ghi dữ liệu. Kiểm tra database đích rồi chạy lại với --apply."
        )
    asyncio.run(seed_du_lieu_demo())


if __name__ == "__main__":
    main()
