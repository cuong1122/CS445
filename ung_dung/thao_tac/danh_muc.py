import re
import unicodedata

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from ung_dung.co_so_du_lieu.mo_hinh import DanhMuc, LoaiDanhMuc, Phong
from ung_dung.co_so_du_lieu.luoc_do import TaoDanhMucYeuCau, CapNhatDanhMucYeuCau

KHU_VUC_DA_NANG_MAC_DINH = (
    "Quận Hải Châu",
    "Quận Thanh Khê",
    "Quận Sơn Trà",
    "Quận Ngũ Hành Sơn",
    "Quận Liên Chiểu",
    "Quận Cẩm Lệ",
    "Huyện Hòa Vang",
)

_TU_KHOA_HCM = (
    "ho chi minh",
    "tp hcm",
    "tphcm",
    "hcm",
    "sai gon",
    "binh thanh",
    "thu duc",
    "go vap",
    "phu nhuan",
    "tan binh",
    "tan phu",
    "binh tan",
    "binh chanh",
    "hoc mon",
    "cu chi",
    "nha be",
    "can gio",
)
_MAU_QUAN_SO_HCM = re.compile(r"\bquan\s*([1-9]|1[0-2])\b")

_TU_KHOA_DA_NANG = (
    "hai chau",
    "thanh khe",
    "son tra",
    "ngu hanh son",
    "lien chieu",
    "cam le",
    "hoa vang",
    "hoang sa",
    "da nang",
    "hoa khanh",
    "my an",
    "my khe",
    "an hai",
    "nai hien dong",
    "tho quang",
    "phuoc my",
    "khue my",
    "hoa hai",
    "hoa quy",
    "hoa xuan",
    "khue trung",
    "hoa an",
    "hoa phat",
    "hoa minh",
    "hoa hiep",
    "thuan phuoc",
    "thach thang",
    "phuoc ninh",
    "binh hien",
    "nam duong",
    "binh thuan",
    "hoa thuan",
    "hoa cuong",
    "thanh binh",
    "tam thuan",
    "xuan ha",
    "tan chinh",
    "chinh gian",
    "thac gian",
    "vinh trung",
    "an khe",
    "hoa khe",
    "lang dai hoc",
    "fpt",
    "cau rong",
    "song han",
)


def _bo_dau(s: str) -> str:
    s = unicodedata.normalize("NFD", s.replace("đ", "d").replace("Đ", "D"))
    return "".join(c for c in s if unicodedata.category(c) != "Mn").lower()


def _chuan_hoa_ten_khu_vuc(ten: str) -> str:
    s = " ".join(_bo_dau(ten).replace(".", " ").split())
    for tien_to in ("quan ", "huyen ", "thi xa ", "tp ", "thanh pho "):
        if s.startswith(tien_to):
            s = s[len(tien_to) :].strip()
    return s


def la_khu_vuc_da_nang(ten: str) -> bool:
    """Kiểm tra tên khu vực thuộc Đà Nẵng và không phải khu vực TP.HCM."""
    sach = " ".join(_bo_dau(ten).replace(".", " ").split())
    if not sach:
        return False
    if _MAU_QUAN_SO_HCM.search(sach):
        return False
    if any(re.search(rf"\b{re.escape(tu)}\b", sach) for tu in _TU_KHOA_HCM):
        return False
    return any(re.search(rf"\b{re.escape(tu)}\b", sach) for tu in _TU_KHOA_DA_NANG)


async def dong_bo_khu_vuc_da_nang(phien: AsyncSession) -> None:
    """Xóa/ẩn các khu vực ngoài Đà Nẵng (như TP.HCM) và bổ sung các quận/huyện Đà Nẵng."""
    ket_qua = await phien.execute(
        select(DanhMuc).where(DanhMuc.loai == LoaiDanhMuc.AREA)
    )
    ds_khu_vuc = list(ket_qua.scalars().all())

    ket_qua_dang_dung = await phien.execute(select(Phong.ma_khu_vuc).distinct())
    ma_dang_dung = set(ket_qua_dang_dung.scalars().all())

    da_co: set[str] = set()
    for dm in ds_khu_vuc:
        if la_khu_vuc_da_nang(dm.ten):
            da_co.add(_chuan_hoa_ten_khu_vuc(dm.ten))
        elif dm.ma_danh_muc in ma_dang_dung:
            dm.dang_su_dung = False
        else:
            await phien.delete(dm)

    for ten_mac_dinh in KHU_VUC_DA_NANG_MAC_DINH:
        if _chuan_hoa_ten_khu_vuc(ten_mac_dinh) not in da_co:
            phien.add(
                DanhMuc(ten=ten_mac_dinh, loai=LoaiDanhMuc.AREA, dang_su_dung=True)
            )

    await phien.commit()


async def lay_tat_ca_danh_muc_admin(phien: AsyncSession) -> list[DanhMuc]:
    ket_qua = await phien.execute(
        select(DanhMuc).order_by(DanhMuc.loai, DanhMuc.ma_danh_muc)
    )
    return [
        dm
        for dm in ket_qua.scalars().all()
        if dm.loai != LoaiDanhMuc.AREA or la_khu_vuc_da_nang(dm.ten)
    ]


async def _kiem_tra_khu_vuc_trung(
    phien: AsyncSession, ten: str, ma_danh_muc_ngoai_tru: int | None = None
) -> None:
    ten_chuan_hoa = _chuan_hoa_ten_khu_vuc(ten)
    await phien.execute(
        select(func.pg_advisory_xact_lock(0, func.hashtext(f"area:{ten_chuan_hoa}")))
    )

    truy_van = select(DanhMuc.ten).where(DanhMuc.loai == LoaiDanhMuc.AREA)
    if ma_danh_muc_ngoai_tru is not None:
        truy_van = truy_van.where(
            DanhMuc.ma_danh_muc != ma_danh_muc_ngoai_tru
        )
    ket_qua = await phien.execute(truy_van)
    if any(
        _chuan_hoa_ten_khu_vuc(ten_hien_co) == ten_chuan_hoa
        for ten_hien_co in ket_qua.scalars().all()
    ):
        raise ValueError("Khu vực này đã tồn tại.")


async def tao_danh_muc(phien: AsyncSession, du_lieu: TaoDanhMucYeuCau) -> DanhMuc:
    if du_lieu.loai == LoaiDanhMuc.AREA and not la_khu_vuc_da_nang(du_lieu.ten):
        raise ValueError("Chỉ hỗ trợ các khu vực thuộc Thành phố Đà Nẵng")
    if du_lieu.loai == LoaiDanhMuc.AREA:
        await _kiem_tra_khu_vuc_trung(phien, du_lieu.ten)
    moi = DanhMuc(**du_lieu.model_dump())
    phien.add(moi)
    await phien.commit()
    await phien.refresh(moi)
    return moi


async def cap_nhat_danh_muc(
    phien: AsyncSession, ma_danh_muc: int, du_lieu: CapNhatDanhMucYeuCau
) -> DanhMuc | None:
    ket_qua = await phien.execute(
        select(DanhMuc).where(DanhMuc.ma_danh_muc == ma_danh_muc)
    )
    dm = ket_qua.scalar_one_or_none()
    if dm:
        if dm.loai == LoaiDanhMuc.AREA and not la_khu_vuc_da_nang(du_lieu.ten):
            raise ValueError("Chỉ hỗ trợ các khu vực thuộc Thành phố Đà Nẵng")
        if dm.loai == LoaiDanhMuc.AREA:
            await _kiem_tra_khu_vuc_trung(
                phien, du_lieu.ten, ma_danh_muc_ngoai_tru=ma_danh_muc
            )
        dm.ten = du_lieu.ten
        await phien.commit()
        await phien.refresh(dm)
    return dm


async def doi_trang_thai_danh_muc(
    phien: AsyncSession, ma_danh_muc: int
) -> DanhMuc | None:
    ket_qua = await phien.execute(
        select(DanhMuc).where(DanhMuc.ma_danh_muc == ma_danh_muc)
    )
    dm = ket_qua.scalar_one_or_none()
    if dm:
        dm.dang_su_dung = not dm.dang_su_dung
        await phien.commit()
        await phien.refresh(dm)
    return dm
