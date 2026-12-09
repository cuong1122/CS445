from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from ung_dung.co_so_du_lieu.luoc_do import TaoCuocTroChuyenCSKH
from ung_dung.co_so_du_lieu.mo_hinh import (
    CuocTroChuyenCSKH,
    NguoiDung,
    TinNhanCSKH,
    VaiTro,
)


def _tao_phan_hoi_cuoc_tro_chuyen(hang) -> dict:
    cuoc_tro_chuyen, nguoi_dung, tin_nhan_cuoi = hang
    return {
        "ma_cuoc_tro_chuyen": cuoc_tro_chuyen.ma_cuoc_tro_chuyen,
        "ma_nguoi_dung": nguoi_dung.ma_nguoi_dung,
        "ten_nguoi_dung": nguoi_dung.ho_ten,
        "email_nguoi_dung": nguoi_dung.email,
        "vai_tro_nguoi_dung": nguoi_dung.vai_tro,
        "tieu_de": cuoc_tro_chuyen.tieu_de,
        "tin_nhan_cuoi": tin_nhan_cuoi,
        "ngay_tao": cuoc_tro_chuyen.ngay_tao,
        "ngay_cap_nhat": cuoc_tro_chuyen.ngay_cap_nhat,
    }


def _truy_van_cuoc_tro_chuyen():
    tin_nhan_cuoi = (
        select(
            func.coalesce(
                func.nullif(TinNhanCSKH.noi_dung, ""),
                "Tệp đính kèm",
            )
        )
        .where(
            TinNhanCSKH.ma_cuoc_tro_chuyen
            == CuocTroChuyenCSKH.ma_cuoc_tro_chuyen
        )
        .order_by(TinNhanCSKH.ma_tin_nhan.desc())
        .limit(1)
        .scalar_subquery()
    )
    return (
        select(CuocTroChuyenCSKH, NguoiDung, tin_nhan_cuoi)
        .join(
            NguoiDung,
            NguoiDung.ma_nguoi_dung == CuocTroChuyenCSKH.ma_nguoi_dung,
        )
    )


async def tao_cuoc_tro_chuyen(
    phien: AsyncSession,
    du_lieu: TaoCuocTroChuyenCSKH,
    nguoi_gui: NguoiDung,
    noi_dung: str,
    tep: dict | None = None,
) -> dict:
    noi_dung = noi_dung.strip()
    if not noi_dung and tep is None:
        raise ValueError("Hãy nhập nội dung hoặc đính kèm một tệp.")
    if len(noi_dung) > 4000:
        raise ValueError("Tin nhắn không được vượt quá 4000 ký tự.")

    cuoc_tro_chuyen = CuocTroChuyenCSKH(
        ma_nguoi_dung=nguoi_gui.ma_nguoi_dung,
        tieu_de=du_lieu.tieu_de,
    )
    phien.add(cuoc_tro_chuyen)
    await phien.flush()

    tin_nhan = TinNhanCSKH(
        ma_cuoc_tro_chuyen=cuoc_tro_chuyen.ma_cuoc_tro_chuyen,
        ma_nguoi_gui=nguoi_gui.ma_nguoi_dung,
        vai_tro_nguoi_gui=nguoi_gui.vai_tro,
        noi_dung=noi_dung,
        tep_url=tep["url"] if tep else None,
        ten_tep=tep["ten_tep"] if tep else None,
        loai_tep=tep["loai_tep"] if tep else None,
        kich_thuoc_tep=tep["kich_thuoc_tep"] if tep else None,
    )
    phien.add(tin_nhan)
    await phien.commit()
    await phien.refresh(cuoc_tro_chuyen)
    return {
        "ma_cuoc_tro_chuyen": cuoc_tro_chuyen.ma_cuoc_tro_chuyen,
        "ma_nguoi_dung": nguoi_gui.ma_nguoi_dung,
        "ten_nguoi_dung": nguoi_gui.ho_ten,
        "email_nguoi_dung": nguoi_gui.email,
        "vai_tro_nguoi_dung": nguoi_gui.vai_tro,
        "tieu_de": cuoc_tro_chuyen.tieu_de,
        "tin_nhan_cuoi": noi_dung,
        "ngay_tao": cuoc_tro_chuyen.ngay_tao,
        "ngay_cap_nhat": cuoc_tro_chuyen.ngay_cap_nhat,
    }


async def lay_cuoc_tro_chuyen_cua_nguoi_dung(
    phien: AsyncSession, ma_nguoi_dung: int
) -> list[dict]:
    ket_qua = await phien.execute(
        _truy_van_cuoc_tro_chuyen()
        .where(CuocTroChuyenCSKH.ma_nguoi_dung == ma_nguoi_dung)
        .order_by(CuocTroChuyenCSKH.ngay_cap_nhat.desc())
    )
    return [_tao_phan_hoi_cuoc_tro_chuyen(hang) for hang in ket_qua.all()]


async def lay_tat_ca_cuoc_tro_chuyen(phien: AsyncSession) -> list[dict]:
    ket_qua = await phien.execute(
        _truy_van_cuoc_tro_chuyen().order_by(
            CuocTroChuyenCSKH.ngay_cap_nhat.desc()
        )
    )
    return [_tao_phan_hoi_cuoc_tro_chuyen(hang) for hang in ket_qua.all()]


def _tao_phan_hoi_tin_nhan(hang) -> dict:
    tin_nhan, nguoi_gui = hang
    return {
        "ma_tin_nhan": tin_nhan.ma_tin_nhan,
        "ma_cuoc_tro_chuyen": tin_nhan.ma_cuoc_tro_chuyen,
        "ma_nguoi_gui": nguoi_gui.ma_nguoi_dung,
        "ten_nguoi_gui": nguoi_gui.ho_ten,
        "vai_tro_nguoi_gui": tin_nhan.vai_tro_nguoi_gui,
        "noi_dung": tin_nhan.noi_dung,
        "tep_url": tin_nhan.tep_url,
        "ten_tep": tin_nhan.ten_tep,
        "loai_tep": tin_nhan.loai_tep,
        "kich_thuoc_tep": tin_nhan.kich_thuoc_tep,
        "ngay_tao": tin_nhan.ngay_tao,
    }


async def lay_tin_nhan(
    phien: AsyncSession,
    ma_cuoc_tro_chuyen: int,
    nguoi_dung: NguoiDung,
    after_id: int = 0,
) -> list[dict] | None:
    truy_van_cuoc = select(CuocTroChuyenCSKH).where(
        CuocTroChuyenCSKH.ma_cuoc_tro_chuyen == ma_cuoc_tro_chuyen
    )
    if nguoi_dung.vai_tro != VaiTro.ADMIN:
        truy_van_cuoc = truy_van_cuoc.where(
            CuocTroChuyenCSKH.ma_nguoi_dung == nguoi_dung.ma_nguoi_dung
        )
    if (await phien.execute(truy_van_cuoc)).scalar_one_or_none() is None:
        return None

    truy_van_tin_nhan = (
        select(TinNhanCSKH, NguoiDung)
        .join(NguoiDung, NguoiDung.ma_nguoi_dung == TinNhanCSKH.ma_nguoi_gui)
        .where(TinNhanCSKH.ma_cuoc_tro_chuyen == ma_cuoc_tro_chuyen)
    )
    if after_id:
        truy_van_tin_nhan = truy_van_tin_nhan.where(
            TinNhanCSKH.ma_tin_nhan > after_id
        )
        truy_van_tin_nhan = truy_van_tin_nhan.order_by(
            TinNhanCSKH.ma_tin_nhan.asc()
        )
    else:
        truy_van_tin_nhan = truy_van_tin_nhan.order_by(
            TinNhanCSKH.ma_tin_nhan.desc()
        )
    truy_van_tin_nhan = truy_van_tin_nhan.limit(100)
    ket_qua = await phien.execute(truy_van_tin_nhan)
    hang = list(ket_qua.all())
    hang.reverse()
    return [_tao_phan_hoi_tin_nhan(item) for item in hang]


async def gui_tin_nhan(
    phien: AsyncSession,
    ma_cuoc_tro_chuyen: int,
    nguoi_gui: NguoiDung,
    noi_dung: str,
    tep: dict | None = None,
) -> dict | None:
    noi_dung = noi_dung.strip()
    if not noi_dung and tep is None:
        raise ValueError("Hãy nhập nội dung hoặc đính kèm một tệp.")
    if len(noi_dung) > 4000:
        raise ValueError("Tin nhắn không được vượt quá 4000 ký tự.")

    truy_van = select(CuocTroChuyenCSKH).where(
        CuocTroChuyenCSKH.ma_cuoc_tro_chuyen == ma_cuoc_tro_chuyen
    )
    if nguoi_gui.vai_tro != VaiTro.ADMIN:
        truy_van = truy_van.where(
            CuocTroChuyenCSKH.ma_nguoi_dung == nguoi_gui.ma_nguoi_dung
        )
    ket_qua = await phien.execute(truy_van.with_for_update())
    cuoc_tro_chuyen = ket_qua.scalar_one_or_none()
    if cuoc_tro_chuyen is None:
        return None

    tin_nhan = TinNhanCSKH(
        ma_cuoc_tro_chuyen=ma_cuoc_tro_chuyen,
        ma_nguoi_gui=nguoi_gui.ma_nguoi_dung,
        vai_tro_nguoi_gui=nguoi_gui.vai_tro,
        noi_dung=noi_dung,
        tep_url=tep["url"] if tep else None,
        ten_tep=tep["ten_tep"] if tep else None,
        loai_tep=tep["loai_tep"] if tep else None,
        kich_thuoc_tep=tep["kich_thuoc_tep"] if tep else None,
    )
    phien.add(tin_nhan)
    cuoc_tro_chuyen.ngay_cap_nhat = func.now()
    await phien.flush()
    await phien.commit()
    await phien.refresh(cuoc_tro_chuyen)
    await phien.refresh(tin_nhan)
    return _tao_phan_hoi_tin_nhan((tin_nhan, nguoi_gui))
