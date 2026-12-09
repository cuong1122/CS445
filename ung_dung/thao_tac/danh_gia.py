from datetime import date
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload
from ung_dung.co_so_du_lieu.mo_hinh import (
    DanhGia,
    HopDong,
    NguoiDung,
    Phong,
    TrangThaiHopDong,
    TrangThaiDanhGia,
    TrangThaiTinDang,
)
from ung_dung.co_so_du_lieu.luoc_do import TaoDanhGiaYeuCau


async def tao_danh_gia(
    phien: AsyncSession, du_lieu: TaoDanhGiaYeuCau, ma_nguoi_dung: int
) -> DanhGia:
    # 1. Kiểm tra hợp đồng có tồn tại, thuộc về người dùng này và đã có hiệu lực/kết thúc không
    ket_qua = await phien.execute(
        select(HopDong).where(
            HopDong.ma_hop_dong == du_lieu.ma_hop_dong,
            HopDong.ma_nguoi_thue == ma_nguoi_dung,
            HopDong.trang_thai.in_([TrangThaiHopDong.ACTIVE, TrangThaiHopDong.ENDED]),
        )
    )
    hop_dong = ket_qua.scalar_one_or_none()
    if not hop_dong:
        raise ValueError("Bạn không có quyền đánh giá hoặc hợp đồng chưa có hiệu lực!")
    if hop_dong.ngay_bat_dau > date.today():
        raise ValueError("Hợp đồng chưa tới ngày bắt đầu, chưa thể gửi đánh giá!")
    da_ended = hop_dong.trang_thai == TrangThaiHopDong.ENDED
    da_du_30_ngay = (
        hop_dong.trang_thai == TrangThaiHopDong.ACTIVE
        and (date.today() - hop_dong.ngay_bat_dau).days >= 30
    )
    if not da_ended and not da_du_30_ngay:
        raise ValueError("Chỉ đánh giá sau hợp đồng kết thúc hoặc sau ít nhất 30 ngày")

    # 2. Kiểm tra xem hợp đồng này đã được đánh giá chưa (do cột unique=True)
    ket_qua_dg = await phien.execute(
        select(DanhGia).where(DanhGia.ma_hop_dong == du_lieu.ma_hop_dong)
    )
    if ket_qua_dg.scalar_one_or_none():
        raise ValueError("Bạn đã đánh giá phòng này rồi!")

    # 3. Tạo đánh giá mới
    danh_gia_moi = DanhGia(**du_lieu.model_dump())
    phien.add(danh_gia_moi)
    await phien.commit()
    await phien.refresh(danh_gia_moi)
    return danh_gia_moi


async def lay_danh_sach_danh_gia_cua_phong(
    phien: AsyncSession, ma_phong: int
) -> list[dict]:
    """Lấy các đánh giá VISIBLE của một phòng, kèm thông tin người đánh giá"""
    ket_qua = await phien.execute(
        select(DanhGia, NguoiDung)
        .join(HopDong, DanhGia.ma_hop_dong == HopDong.ma_hop_dong)
        .join(NguoiDung, HopDong.ma_nguoi_thue == NguoiDung.ma_nguoi_dung)
        .join(Phong, HopDong.ma_phong == Phong.ma_phong)
        .where(
            HopDong.ma_phong == ma_phong,
            DanhGia.trang_thai == TrangThaiDanhGia.VISIBLE,
            Phong.trang_thai_tin_dang == TrangThaiTinDang.APPROVED,
        )
        .order_by(DanhGia.ngay_tao.desc())
    )

    danh_sach = []
    for dg, nd in ket_qua.all():
        phan_ten = nd.ho_ten.strip().split()
        ten_rut_gon = (
            f"{phan_ten[0]} {' '.join([p[0] + '.' for p in phan_ten[1:]])}".strip()
            if phan_ten
            else "Người dùng"
        )
        danh_sach.append(
            {
                "ma_danh_gia": dg.ma_danh_gia,
                "ma_hop_dong": dg.ma_hop_dong,
                "so_sao": dg.so_sao,
                "nhan_xet": dg.nhan_xet,
                "trang_thai": dg.trang_thai,
                "ngay_tao": dg.ngay_tao,
                "ten_nguoi_danh_gia": ten_rut_gon,
                "avatar_nguoi_danh_gia": nd.duong_dan_anh_dai_dien,
            }
        )
    return danh_sach


async def lay_danh_gia_cua_nguoi_thue(
    phien: AsyncSession, ma_hop_dong: int, ma_nguoi_thue: int
) -> DanhGia | None:
    ket_qua = await phien.execute(
        select(DanhGia)
        .join(HopDong, DanhGia.ma_hop_dong == HopDong.ma_hop_dong)
        .where(
            HopDong.ma_hop_dong == ma_hop_dong,
            HopDong.ma_nguoi_thue == ma_nguoi_thue,
        )
    )
    return ket_qua.scalar_one_or_none()


async def sua_danh_gia_cua_toi(
    phien: AsyncSession, ma_danh_gia: int, ma_nguoi_thue: int, so_sao: int, nhan_xet: str | None
) -> DanhGia | None:
    ket_qua = await phien.execute(
        select(DanhGia)
        .join(HopDong, DanhGia.ma_hop_dong == HopDong.ma_hop_dong)
        .where(
            DanhGia.ma_danh_gia == ma_danh_gia,
            HopDong.ma_nguoi_thue == ma_nguoi_thue,
            DanhGia.trang_thai != TrangThaiDanhGia.DELETED,
        )
    )
    dg = ket_qua.scalar_one_or_none()
    if dg:
        dg.so_sao = so_sao
        dg.nhan_xet = nhan_xet
        await phien.commit()
        await phien.refresh(dg)
    return dg


async def xoa_danh_gia_cua_toi(
    phien: AsyncSession, ma_danh_gia: int, ma_nguoi_thue: int
) -> DanhGia | None:
    ket_qua = await phien.execute(
        select(DanhGia)
        .join(HopDong, DanhGia.ma_hop_dong == HopDong.ma_hop_dong)
        .where(
            DanhGia.ma_danh_gia == ma_danh_gia,
            HopDong.ma_nguoi_thue == ma_nguoi_thue,
        )
    )
    dg = ket_qua.scalar_one_or_none()
    if dg:
        dg.trang_thai = TrangThaiDanhGia.DELETED
        await phien.commit()
        await phien.refresh(dg)
    return dg


async def lay_tat_ca_danh_gia(phien: AsyncSession) -> list[dict]:
    """Dành cho Admin: lấy toàn bộ đánh giá (trừ những cái đã DELETED)"""
    ket_qua = await phien.execute(
        select(DanhGia, NguoiDung, Phong)
        .join(HopDong, DanhGia.ma_hop_dong == HopDong.ma_hop_dong)
        .join(NguoiDung, HopDong.ma_nguoi_thue == NguoiDung.ma_nguoi_dung)
        .join(Phong, HopDong.ma_phong == Phong.ma_phong)
        .where(DanhGia.trang_thai != TrangThaiDanhGia.DELETED)
        .order_by(DanhGia.ngay_tao.desc())
    )

    danh_sach = []
    for dg, nd, p in ket_qua.all():
        danh_sach.append(
            {
                "ma_danh_gia": dg.ma_danh_gia,
                "ma_hop_dong": dg.ma_hop_dong,
                "so_sao": dg.so_sao,
                "nhan_xet": dg.nhan_xet,
                "trang_thai": dg.trang_thai,
                "ngay_tao": dg.ngay_tao,
                "ten_nguoi_danh_gia": nd.ho_ten,
                "avatar_nguoi_danh_gia": nd.duong_dan_anh_dai_dien,
                "ten_phong": p.tieu_de,
                "ma_phong": p.ma_phong,
            }
        )
    return danh_sach


async def cap_nhat_trang_thai_danh_gia(
    phien: AsyncSession, ma_danh_gia: int, trang_thai: TrangThaiDanhGia
) -> DanhGia | None:
    ket_qua = await phien.execute(
        select(DanhGia).where(DanhGia.ma_danh_gia == ma_danh_gia)
    )
    dg = ket_qua.scalar_one_or_none()
    if dg:
        cho_phep = {
            TrangThaiDanhGia.VISIBLE: {TrangThaiDanhGia.VISIBLE, TrangThaiDanhGia.HIDDEN, TrangThaiDanhGia.DELETED},
            TrangThaiDanhGia.HIDDEN: {TrangThaiDanhGia.VISIBLE, TrangThaiDanhGia.HIDDEN, TrangThaiDanhGia.DELETED},
            TrangThaiDanhGia.DELETED: set(),
        }
        if trang_thai not in cho_phep[dg.trang_thai]:
            raise ValueError("Không thể chuyển trạng thái đánh giá đã xóa")
        dg.trang_thai = trang_thai
        await phien.commit()
        await phien.refresh(dg)
    return dg
