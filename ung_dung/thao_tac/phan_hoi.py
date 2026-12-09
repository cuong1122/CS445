from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from ung_dung.co_so_du_lieu.mo_hinh import (
    HopDong,
    NguoiDung,
    PhanHoiPhong,
    Phong,
    TrangThaiHopDong,
)


def _tao_phan_hoi_phan_hoi(hang) -> dict:
    phan_hoi, hop_dong, phong, nguoi_thue = hang
    return {
        "ma_phan_hoi": phan_hoi.ma_phan_hoi,
        "ma_hop_dong": hop_dong.ma_hop_dong,
        "ma_phong": phong.ma_phong,
        "ten_phong": phong.ten_phong,
        "tieu_de_phong": phong.tieu_de,
        "ten_nguoi_thue": nguoi_thue.ho_ten,
        "so_dien_thoai": nguoi_thue.so_dien_thoai,
        "noi_dung": phan_hoi.noi_dung,
        "duong_dan_anh": phan_hoi.duong_dan_anh,
        "trang_thai": phan_hoi.trang_thai,
        "ngay_tao": phan_hoi.ngay_tao,
        "ngay_cap_nhat": phan_hoi.ngay_cap_nhat,
    }


def _truy_van_phan_hoi():
    return (
        select(PhanHoiPhong, HopDong, Phong, NguoiDung)
        .join(HopDong, PhanHoiPhong.ma_hop_dong == HopDong.ma_hop_dong)
        .join(Phong, HopDong.ma_phong == Phong.ma_phong)
        .join(NguoiDung, HopDong.ma_nguoi_thue == NguoiDung.ma_nguoi_dung)
    )


async def kiem_tra_hop_dong_nguoi_thue(
    phien: AsyncSession, ma_hop_dong: int, ma_nguoi_thue: int
) -> bool:
    ket_qua = await phien.scalar(
        select(HopDong.ma_hop_dong).where(
            HopDong.ma_hop_dong == ma_hop_dong,
            HopDong.ma_nguoi_thue == ma_nguoi_thue,
            HopDong.trang_thai == TrangThaiHopDong.ACTIVE,
        )
    )
    return ket_qua is not None


async def tao_phan_hoi_phong(
    phien: AsyncSession,
    ma_hop_dong: int,
    ma_nguoi_thue: int,
    noi_dung: str,
    duong_dan_anh: str | None,
) -> dict:
    if not await kiem_tra_hop_dong_nguoi_thue(
        phien, ma_hop_dong, ma_nguoi_thue
    ):
        raise PermissionError("Bạn chỉ có thể báo sự cố cho phòng đang thuê.")

    phan_hoi = PhanHoiPhong(
        ma_hop_dong=ma_hop_dong,
        noi_dung=noi_dung,
        duong_dan_anh=duong_dan_anh,
    )
    phien.add(phan_hoi)
    await phien.commit()

    ket_qua = await phien.execute(
        _truy_van_phan_hoi().where(
            PhanHoiPhong.ma_phan_hoi == phan_hoi.ma_phan_hoi
        )
    )
    return _tao_phan_hoi_phan_hoi(ket_qua.one())


async def lay_phan_hoi_cua_nguoi_thue(
    phien: AsyncSession, ma_nguoi_thue: int
) -> list[dict]:
    ket_qua = await phien.execute(
        _truy_van_phan_hoi()
        .where(HopDong.ma_nguoi_thue == ma_nguoi_thue)
        .order_by(PhanHoiPhong.ngay_tao.desc(), PhanHoiPhong.ma_phan_hoi.desc())
    )
    return [_tao_phan_hoi_phan_hoi(hang) for hang in ket_qua.all()]


async def lay_phan_hoi_cua_chu_tro(
    phien: AsyncSession, ma_chu_tro: int
) -> list[dict]:
    ket_qua = await phien.execute(
        _truy_van_phan_hoi()
        .where(Phong.ma_chu_tro == ma_chu_tro)
        .order_by(PhanHoiPhong.ngay_tao.desc(), PhanHoiPhong.ma_phan_hoi.desc())
    )
    return [_tao_phan_hoi_phan_hoi(hang) for hang in ket_qua.all()]


async def cap_nhat_trang_thai_phan_hoi(
    phien: AsyncSession,
    ma_phan_hoi: int,
    ma_chu_tro: int,
    trang_thai: str,
) -> dict | None:
    ket_qua = await phien.execute(
        select(PhanHoiPhong)
        .join(HopDong, PhanHoiPhong.ma_hop_dong == HopDong.ma_hop_dong)
        .join(Phong, HopDong.ma_phong == Phong.ma_phong)
        .where(
            PhanHoiPhong.ma_phan_hoi == ma_phan_hoi,
            Phong.ma_chu_tro == ma_chu_tro,
        )
        .with_for_update(of=PhanHoiPhong)
    )
    phan_hoi = ket_qua.scalar_one_or_none()
    if phan_hoi is None:
        return None

    if trang_thai not in {"ACKNOWLEDGED", "RESOLVED"}:
        raise ValueError("Trạng thái cập nhật không hợp lệ.")
    if phan_hoi.trang_thai == "RESOLVED" and trang_thai != "RESOLVED":
        raise ValueError("Sự cố đã hoàn thành và không thể quay lại trạng thái trước.")

    phan_hoi.trang_thai = trang_thai
    await phien.commit()

    ket_qua = await phien.execute(
        _truy_van_phan_hoi().where(
            PhanHoiPhong.ma_phan_hoi == ma_phan_hoi
        )
    )
    return _tao_phan_hoi_phan_hoi(ket_qua.one())
