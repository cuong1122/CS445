from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from ung_dung.co_so_du_lieu.mo_hinh import TrangThaiTinDang
from ung_dung.co_so_du_lieu.mo_hinh import Phong
from ung_dung.co_so_du_lieu.luoc_do import TaoPhongYeuCau
from sqlalchemy.orm import selectinload
from ung_dung.co_so_du_lieu.mo_hinh import AnhPhong
from sqlalchemy import select, or_
from sqlalchemy.orm import selectinload
from decimal import Decimal
from ung_dung.co_so_du_lieu.mo_hinh import Phong, TrangThaiTinDang
from sqlalchemy.exc import IntegrityError


async def tao_phong_moi(
    phien: AsyncSession, du_lieu: TaoPhongYeuCau, ma_chu_tro: int
) -> Phong:
    """Tạo phòng mới và gán cho chủ trọ đang đăng nhập."""
    phong_moi = Phong(
        ma_chu_tro=ma_chu_tro,
        **du_lieu.model_dump(),  # Tự động map các trường từ Pydantic sang Model
    )
    phien.add(phong_moi)
    await phien.commit()
    await phien.refresh(phong_moi)
    return phong_moi


from sqlalchemy.orm import selectinload


async def lay_danh_sach_phong_cua_toi(
    phien: AsyncSession, ma_chu_tro: int
) -> list[Phong]:
    """Lấy tất cả phòng do chủ trọ này đăng, kèm theo ảnh chính."""
    ket_qua = await phien.execute(
        select(Phong)
        .options(selectinload(Phong.danh_sach_anh))  # Tự động lấy kèm danh sách ảnh
        .where(Phong.ma_chu_tro == ma_chu_tro)
        .order_by(Phong.ngay_tao.desc())
    )
    danh_sach_phong = list(ket_qua.scalars().all())

    # Gán ảnh chính (ảnh đầu tiên) vào object để Pydantic trả về
    for p in danh_sach_phong:
        if p.danh_sach_anh:
            p.anh_chinh = p.danh_sach_anh[0].duong_dan_anh

    return danh_sach_phong


async def lay_danh_sach_phong_da_duyet(phien: AsyncSession) -> list[Phong]:
    from ung_dung.co_so_du_lieu.mo_hinh import TrangThaiTinDang

    ket_qua = await phien.execute(
        select(Phong)
        .options(selectinload(Phong.danh_sach_anh))  # Tự động lấy kèm ảnh
        .where(Phong.trang_thai_tin_dang == TrangThaiTinDang.APPROVED)
    )
    danh_sach_phong = list(ket_qua.scalars().all())

    # Gán ảnh chính vào object để Pydantic đọc được
    for p in danh_sach_phong:
        if p.danh_sach_anh:
            p.anh_chinh = p.danh_sach_anh[0].duong_dan_anh

    return danh_sach_phong


async def lay_danh_sach_phong_cho_duyet(phien: AsyncSession) -> list[Phong]:
    """Lấy danh sách các phòng đang chờ duyệt (PENDING)."""
    ket_qua = await phien.execute(
        select(Phong).where(Phong.trang_thai_tin_dang == TrangThaiTinDang.PENDING)
    )
    return list(ket_qua.scalars().all())


async def cap_nhat_trang_thai_phong(
    phien: AsyncSession, ma_phong: int, trang_thai_moi: TrangThaiTinDang
) -> Phong | None:
    """Cập nhật trạng thái duyệt của phòng."""
    ket_qua = await phien.execute(select(Phong).where(Phong.ma_phong == ma_phong))
    phong = ket_qua.scalar_one_or_none()
    if phong:
        phong.trang_thai_tin_dang = trang_thai_moi
        await phien.commit()
        await phien.refresh(phong)
    return phong


async def tim_kiem_phong(
    phien: AsyncSession,
    tu_khoa: str | None = None,
    ma_khu_vuc: int | None = None,
    gia_min: Decimal | None = None,
    gia_max: Decimal | None = None,
    dien_tich_min: float | None = None,
    dien_tich_max: float | None = None,
    tien_ich_ids: list[int] | None = None,
) -> list[Phong]:
    from ung_dung.co_so_du_lieu.mo_hinh import TienIchPhong

    lenh_truy_van = (
        select(Phong)
        .options(selectinload(Phong.danh_sach_anh))
        .where(Phong.trang_thai_tin_dang == TrangThaiTinDang.APPROVED)
    )

    if tu_khoa:
        lenh_truy_van = lenh_truy_van.where(
            or_(
                Phong.tieu_de.ilike(f"%{tu_khoa}%"), Phong.dia_chi.ilike(f"%{tu_khoa}%")
            )
        )
    if ma_khu_vuc:
        lenh_truy_van = lenh_truy_van.where(Phong.ma_khu_vuc == ma_khu_vuc)
    if gia_min is not None:
        lenh_truy_van = lenh_truy_van.where(Phong.gia_thue >= gia_min)
    if gia_max is not None:
        lenh_truy_van = lenh_truy_van.where(Phong.gia_thue <= gia_max)

    # Lọc theo diện tích
    if dien_tich_min is not None:
        lenh_truy_van = lenh_truy_van.where(Phong.dien_tich_m2 >= dien_tich_min)
    if dien_tich_max is not None:
        lenh_truy_van = lenh_truy_van.where(Phong.dien_tich_m2 <= dien_tich_max)

    # Lọc theo tiện ích (Phòng phải có chứa các tiện ích được chọn)
    if tien_ich_ids:
        lenh_truy_van = (
            lenh_truy_van.join(TienIchPhong, Phong.ma_phong == TienIchPhong.ma_phong)
            .where(TienIchPhong.ma_tien_ich.in_(tien_ich_ids))
            .distinct()
        )

    ket_qua = await phien.execute(lenh_truy_van)
    danh_sach_phong = list(ket_qua.scalars().all())

    for p in danh_sach_phong:
        if p.danh_sach_anh:
            p.anh_chinh = p.danh_sach_anh[0].duong_dan_anh

    return danh_sach_phong


async def lay_chi_tiet_phong(phien: AsyncSession, ma_phong: int):
    """Lấy thông tin phòng, kèm danh sách ảnh và thông tin chủ trọ."""
    from ung_dung.co_so_du_lieu.mo_hinh import NguoiDung

    ket_qua = await phien.execute(
        select(Phong, NguoiDung)
        .join(NguoiDung, Phong.ma_chu_tro == NguoiDung.ma_nguoi_dung)
        .options(selectinload(Phong.danh_sach_anh))
        .where(Phong.ma_phong == ma_phong)
    )
    return ket_qua.first()  # Trả về tuple (Phong, NguoiDung)


async def cap_nhat_phong(
    phien: AsyncSession, ma_phong: int, ma_chu_tro: int, du_lieu: dict
) -> Phong | None:
    ket_qua = await phien.execute(
        select(Phong).where(Phong.ma_phong == ma_phong, Phong.ma_chu_tro == ma_chu_tro)
    )
    phong = ket_qua.scalar_one_or_none()

    if phong:
        for key, value in du_lieu.items():
            setattr(phong, key, value)
        await phien.commit()
        await phien.refresh(phong)
    return phong


async def xoa_phong(phien: AsyncSession, ma_phong: int, ma_chu_tro: int) -> bool:
    ket_qua = await phien.execute(
        select(Phong).where(Phong.ma_phong == ma_phong, Phong.ma_chu_tro == ma_chu_tro)
    )
    phong = ket_qua.scalar_one_or_none()

    if not phong:
        return False

    try:
        await phien.delete(phong)
        await phien.commit()
        return True
    except IntegrityError:
        # Lỗi xảy ra khi phòng đã có hợp đồng hoặc hóa đơn liên kết (Khóa ngoại)
        await phien.rollback()
        raise ValueError(
            "Không thể xóa phòng này vì đã có dữ liệu Hợp đồng/Hóa đơn liên quan!"
        )
