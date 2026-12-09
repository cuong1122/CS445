from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload
from ung_dung.co_so_du_lieu.mo_hinh import (
    YeuThich,
    Phong,
    TrangThaiTinDang,
    NguoiDung,
)


async def thay_doi_yeu_thich(
    phien: AsyncSession, ma_nguoi_dung: int, ma_phong: int
) -> bool:
    """Trả về True nếu thêm vào yêu thích, False nếu xóa khỏi yêu thích"""
    phong_kq = await phien.execute(
        select(Phong).where(
            Phong.ma_phong == ma_phong,
            Phong.trang_thai_tin_dang == TrangThaiTinDang.APPROVED,
        )
    )
    if not phong_kq.scalar_one_or_none():
        raise ValueError("Phòng không tồn tại hoặc chưa được duyệt")

    ket_qua = await phien.execute(
        select(YeuThich).where(
            YeuThich.ma_nguoi_thue == ma_nguoi_dung, YeuThich.ma_phong == ma_phong
        )
    )
    da_ton_tai = ket_qua.scalar_one_or_none()

    if da_ton_tai:
        await phien.delete(da_ton_tai)
        await phien.commit()
        return False  # Đã xóa
    else:
        moi = YeuThich(ma_nguoi_thue=ma_nguoi_dung, ma_phong=ma_phong)
        phien.add(moi)
        await phien.commit()
        return True  # Đã thêm


async def lay_danh_sach_phong_yeu_thich(
    phien: AsyncSession, ma_nguoi_dung: int
) -> list[Phong]:
    ket_qua = await phien.execute(
        select(Phong)
        .join(YeuThich, YeuThich.ma_phong == Phong.ma_phong)
        .join(NguoiDung, NguoiDung.ma_nguoi_dung == Phong.ma_chu_tro)
        .options(selectinload(Phong.danh_sach_anh))
        .where(
            YeuThich.ma_nguoi_thue == ma_nguoi_dung,
            Phong.trang_thai_tin_dang == TrangThaiTinDang.APPROVED,
            NguoiDung.trang_thai == "ACTIVE",
        )
        .order_by(YeuThich.ngay_tao.desc())
    )
    danh_sach_phong = list(ket_qua.scalars().all())

    # Gán ảnh chính nhất quán
    from ung_dung.thao_tac.phong import chon_anh_chinh

    for p in danh_sach_phong:
        p.anh_chinh = chon_anh_chinh(p)

    return danh_sach_phong


async def lay_danh_sach_phong_yeu_thich_khach(
    phien: AsyncSession, danh_sach_ma_phong: list[int]
) -> list[Phong]:
    if not danh_sach_ma_phong:
        return []

    ket_qua = await phien.execute(
        select(Phong)
        .options(selectinload(Phong.danh_sach_anh))
        .join(NguoiDung, NguoiDung.ma_nguoi_dung == Phong.ma_chu_tro)
        .where(
            Phong.ma_phong.in_(set(danh_sach_ma_phong)),
            Phong.trang_thai_tin_dang == TrangThaiTinDang.APPROVED,
            NguoiDung.trang_thai == "ACTIVE",
        )
    )
    danh_sach_phong = list(ket_qua.scalars().all())

    from ung_dung.thao_tac.phong import chon_anh_chinh

    for phong in danh_sach_phong:
        phong.anh_chinh = chon_anh_chinh(phong)

    return danh_sach_phong


async def lay_danh_sach_id_yeu_thich(
    phien: AsyncSession, ma_nguoi_dung: int
) -> list[int]:
    """Lấy danh sách ID các phòng đã lưu (để hiển thị trạng thái trái tim)"""
    ket_qua = await phien.execute(
        select(YeuThich.ma_phong).where(YeuThich.ma_nguoi_thue == ma_nguoi_dung)
    )
    return list(ket_qua.scalars().all())
