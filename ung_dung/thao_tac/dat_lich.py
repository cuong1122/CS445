from sqlalchemy import select, join
from sqlalchemy.ext.asyncio import AsyncSession
from ung_dung.co_so_du_lieu.mo_hinh import DatLich, Phong, TrangThaiDatLich
from ung_dung.co_so_du_lieu.luoc_do import TaoDatLichYeuCau


async def tao_dat_lich(
    phien: AsyncSession, du_lieu: TaoDatLichYeuCau, ma_phong: int, ma_nguoi_thue: int
) -> DatLich:
    # 1. Lấy dữ liệu từ Pydantic
    du_lieu_dict = du_lieu.model_dump()

    # 2. Xử lý triệt để lỗi timezone: Chuyển đổi datetime có múi giờ thành không có múi giờ
    if du_lieu_dict.get("ngay_hen") and du_lieu_dict["ngay_hen"].tzinfo is not None:
        du_lieu_dict["ngay_hen"] = du_lieu_dict["ngay_hen"].replace(tzinfo=None)

    # 3. Tạo bản ghi
    dat_lich_moi = DatLich(
        ma_phong=ma_phong, ma_nguoi_thue=ma_nguoi_thue, **du_lieu_dict
    )
    phien.add(dat_lich_moi)
    await phien.commit()
    await phien.refresh(dat_lich_moi)
    return dat_lich_moi


async def lay_lich_hen_cua_chu_tro(
    phien: AsyncSession, ma_chu_tro: int
) -> list[DatLich]:
    """Lấy danh sách lịch hẹn thuộc các phòng của chủ trọ này."""
    ket_qua = await phien.execute(
        select(DatLich)
        .join(Phong, DatLich.ma_phong == Phong.ma_phong)
        .where(Phong.ma_chu_tro == ma_chu_tro)
        .order_by(DatLich.ngay_tao.desc())
    )
    return list(ket_qua.scalars().all())


async def cap_nhat_trang_thai_dat_lich(
    phien: AsyncSession,
    ma_dat_lich: int,
    trang_thai: TrangThaiDatLich,
    phan_hoi: str | None = None,
) -> DatLich | None:
    ket_qua = await phien.execute(
        select(DatLich).where(DatLich.ma_dat_lich == ma_dat_lich)
    )
    dat_lich = ket_qua.scalar_one_or_none()
    if dat_lich:
        dat_lich.trang_thai = trang_thai
        if phan_hoi:
            dat_lich.phan_hoi_chu_tro = phan_hoi
        await phien.commit()
        await phien.refresh(dat_lich)
    return dat_lich


async def lay_lich_hen_cua_nguoi_thue(
    phien: AsyncSession, ma_nguoi_thue: int
) -> list[DatLich]:
    ket_qua = await phien.execute(
        select(DatLich)
        .where(DatLich.ma_nguoi_thue == ma_nguoi_thue)
        .order_by(DatLich.ngay_tao.desc())
    )
    return list(ket_qua.scalars().all())
