from decimal import Decimal
from sqlalchemy import distinct, func, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from ung_dung.co_so_du_lieu.luoc_do import TaoPhongYeuCau
from ung_dung.co_so_du_lieu.mo_hinh import (
    AnhPhong,
    DanhMuc,
    DatLich,
    HopDong,
    LoaiDanhMuc,
    NguoiDung,
    Phong,
    TienIchPhong,
    TrangThaiHopDong,
    TrangThaiPhong,
    TrangThaiTinDang,
)


def chon_anh_chinh(phong: Phong) -> str | None:
    """Chọn ảnh đại diện nhất quán: ưu tiên la_anh_chinh rồi đến thu_tu."""
    if not phong.danh_sach_anh:
        return None
    anh_sap_xep = sorted(
        phong.danh_sach_anh,
        key=lambda a: (not a.la_anh_chinh, a.thu_tu, a.ma_anh),
    )
    return anh_sap_xep[0].duong_dan_anh


async def _kiem_tra_tien_ich(
    phien: AsyncSession, tien_ich_ids: list[int]
) -> list[int]:
    ids_duy_nhat = list(dict.fromkeys(tien_ich_ids))
    if not ids_duy_nhat:
        return []

    ket_qua = await phien.execute(
        select(DanhMuc.ma_danh_muc).where(
            DanhMuc.ma_danh_muc.in_(ids_duy_nhat),
            DanhMuc.loai == LoaiDanhMuc.AMENITY,
            DanhMuc.dang_su_dung.is_(True),
        )
    )
    ids_hop_le = set(ket_qua.scalars().all())
    if ids_hop_le != set(ids_duy_nhat):
        raise ValueError("Danh sách tiện ích không hợp lệ hoặc đã ngừng sử dụng.")
    return ids_duy_nhat


async def tao_phong_moi(
    phien: AsyncSession,
    du_lieu: TaoPhongYeuCau,
    ma_chu_tro: int,
    trang_thai_tin_dang: TrangThaiTinDang = TrangThaiTinDang.PENDING,
) -> Phong:
    """Tạo phòng mới và gán cho chủ trọ đang đăng nhập."""
    tien_ich_ids = await _kiem_tra_tien_ich(phien, du_lieu.tien_ich_ids)
    phong_moi = Phong(
        ma_chu_tro=ma_chu_tro,
        trang_thai_tin_dang=trang_thai_tin_dang,
        ten_phong=du_lieu.ten_phong or du_lieu.tieu_de,
        **du_lieu.model_dump(exclude={"ten_phong", "tien_ich_ids"}),
    )
    phien.add(phong_moi)
    if tien_ich_ids:
        await phien.flush()
        phien.add_all(
            [
                TienIchPhong(ma_phong=phong_moi.ma_phong, ma_tien_ich=ma_tien_ich)
                for ma_tien_ich in tien_ich_ids
            ]
        )
    await phien.commit()
    await phien.refresh(phong_moi)
    return phong_moi


from sqlalchemy.orm import selectinload


async def _lay_nguoi_thue_hien_tai_theo_phong(
    phien: AsyncSession, ds_ma_phong: list[int]
) -> dict[int, list[dict]]:
    if not ds_ma_phong:
        return {}

    ket_qua = await phien.execute(
        select(HopDong, NguoiDung)
        .join(NguoiDung, NguoiDung.ma_nguoi_dung == HopDong.ma_nguoi_thue)
        .where(
            HopDong.ma_phong.in_(ds_ma_phong),
            HopDong.trang_thai == TrangThaiHopDong.ACTIVE,
        )
        .order_by(HopDong.ngay_bat_dau, NguoiDung.ho_ten)
    )
    nguoi_thue_theo_phong: dict[int, list[dict]] = {}
    for hop_dong, nguoi_thue in ket_qua.all():
        nguoi_thue_theo_phong.setdefault(hop_dong.ma_phong, []).append(
            {
                "ma_nguoi_dung": nguoi_thue.ma_nguoi_dung,
                "ho_ten": nguoi_thue.ho_ten,
                "so_dien_thoai": nguoi_thue.so_dien_thoai,
                "ngay_bat_dau": hop_dong.ngay_bat_dau,
                "ngay_ket_thuc": hop_dong.ngay_ket_thuc,
            }
        )
    return nguoi_thue_theo_phong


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

    if danh_sach_phong:
        ds_ma_phong = [phong.ma_phong for phong in danh_sach_phong]
        ket_qua_tien_ich = await phien.execute(
            select(TienIchPhong.ma_phong, TienIchPhong.ma_tien_ich).where(
                TienIchPhong.ma_phong.in_(ds_ma_phong)
            )
        )
        tien_ich_theo_phong: dict[int, list[int]] = {}
        for ma_phong_item, ma_tien_ich in ket_qua_tien_ich.all():
            tien_ich_theo_phong.setdefault(ma_phong_item, []).append(ma_tien_ich)
        for phong in danh_sach_phong:
            phong.tien_ich_ids = tien_ich_theo_phong.get(phong.ma_phong, [])

        nguoi_thue_theo_phong = await _lay_nguoi_thue_hien_tai_theo_phong(
            phien, ds_ma_phong
        )
        for phong in danh_sach_phong:
            phong.nguoi_thue_hien_tai = nguoi_thue_theo_phong.get(
                phong.ma_phong, []
            )
            phong.so_nguoi_dang_thue = len(phong.nguoi_thue_hien_tai)

    for p in danh_sach_phong:
        p.anh_chinh = chon_anh_chinh(p)

    return danh_sach_phong


async def lay_danh_sach_phong_da_duyet(phien: AsyncSession) -> list[Phong]:
    ket_qua = await phien.execute(
        select(Phong)
        .options(selectinload(Phong.danh_sach_anh))
        .join(NguoiDung, NguoiDung.ma_nguoi_dung == Phong.ma_chu_tro)
        .where(
            Phong.trang_thai_tin_dang == TrangThaiTinDang.APPROVED,
            NguoiDung.trang_thai == "ACTIVE",
        )
    )
    danh_sach_phong = list(ket_qua.scalars().all())

    for p in danh_sach_phong:
        p.anh_chinh = chon_anh_chinh(p)

    return danh_sach_phong


async def lay_danh_sach_phong_cho_duyet(phien: AsyncSession) -> list[Phong]:
    """Lấy danh sách các phòng đang chờ duyệt (PENDING)."""
    ket_qua = await phien.execute(
        select(Phong)
        .options(selectinload(Phong.danh_sach_anh))
        .where(Phong.trang_thai_tin_dang == TrangThaiTinDang.PENDING)
    )
    danh_sach_phong = list(ket_qua.scalars().all())

    for phong in danh_sach_phong:
        phong.anh_chinh = chon_anh_chinh(phong)

    return danh_sach_phong


async def lay_danh_sach_phong_quan_tri(phien: AsyncSession) -> list[dict]:
    ket_qua = await phien.execute(
        select(Phong, NguoiDung)
        .join(NguoiDung, NguoiDung.ma_nguoi_dung == Phong.ma_chu_tro)
        .options(selectinload(Phong.danh_sach_anh))
        .order_by(Phong.ngay_tao.desc())
    )
    danh_sach = []
    for phong, chu_tro in ket_qua.all():
        danh_sach.append(
            {
                "ma_phong": phong.ma_phong,
                "ma_chu_tro": phong.ma_chu_tro,
                "ten_chu_tro": chu_tro.ho_ten,
                "email_chu_tro": chu_tro.email,
                "so_dien_thoai_chu_tro": chu_tro.so_dien_thoai,
                "tieu_de": phong.tieu_de,
                "dia_chi": phong.dia_chi,
                "mo_ta": phong.mo_ta,
                "dien_tich_m2": phong.dien_tich_m2,
                "gia_thue": phong.gia_thue,
                "trang_thai_phong": phong.trang_thai_phong,
                "trang_thai_tin_dang": phong.trang_thai_tin_dang,
                "ngay_tao": phong.ngay_tao,
                "anh_chinh": chon_anh_chinh(phong),
            }
        )
    nguoi_thue_theo_phong = await _lay_nguoi_thue_hien_tai_theo_phong(
        phien, [phong["ma_phong"] for phong in danh_sach]
    )
    for phong in danh_sach:
        phong["nguoi_thue_hien_tai"] = nguoi_thue_theo_phong.get(
            phong["ma_phong"], []
        )
        phong["so_nguoi_dang_thue"] = len(phong["nguoi_thue_hien_tai"])
    return danh_sach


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


async def cap_nhat_trang_thai_tin_dang_quan_tri(
    phien: AsyncSession, ma_phong: int, trang_thai_moi: TrangThaiTinDang
) -> Phong | None:
    chuyen_trang_thai_duoc_phep = {
        TrangThaiTinDang.PENDING: {
            TrangThaiTinDang.APPROVED,
            TrangThaiTinDang.REJECTED,
            TrangThaiTinDang.REMOVED,
        },
        TrangThaiTinDang.APPROVED: {
            TrangThaiTinDang.HIDDEN,
            TrangThaiTinDang.REMOVED,
        },
        TrangThaiTinDang.REJECTED: {
            TrangThaiTinDang.PENDING,
            TrangThaiTinDang.REMOVED,
        },
        TrangThaiTinDang.HIDDEN: {
            TrangThaiTinDang.APPROVED,
            TrangThaiTinDang.REMOVED,
        },
        TrangThaiTinDang.REMOVED: {TrangThaiTinDang.HIDDEN},
    }

    ket_qua = await phien.execute(select(Phong).where(Phong.ma_phong == ma_phong))
    phong = ket_qua.scalar_one_or_none()
    if not phong:
        return None
    if trang_thai_moi not in chuyen_trang_thai_duoc_phep[phong.trang_thai_tin_dang]:
        raise ValueError(
            f"Không thể chuyển tin từ {phong.trang_thai_tin_dang.value} "
            f"sang {trang_thai_moi.value}"
        )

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
    if (gia_min is not None and gia_min < 0) or (gia_max is not None and gia_max < 0):
        raise ValueError("Giá lọc không được là số âm")
    if (
        (dien_tich_min is not None and dien_tich_min < 0)
        or (dien_tich_max is not None and dien_tich_max < 0)
    ):
        raise ValueError("Diện tích lọc không được là số âm")
    if gia_min is not None and gia_max is not None and gia_min > gia_max:
        raise ValueError("Giá tối thiểu không được lớn hơn giá tối đa")
    if dien_tich_min is not None and dien_tich_max is not None and dien_tich_min > dien_tich_max:
        raise ValueError("Diện tích tối thiểu không được lớn hơn diện tích tối đa")

    from ung_dung.co_so_du_lieu.mo_hinh import TienIchPhong

    lenh_truy_van = (
        select(Phong)
        .options(selectinload(Phong.danh_sach_anh))
        .join(NguoiDung, NguoiDung.ma_nguoi_dung == Phong.ma_chu_tro)
        .where(
            Phong.trang_thai_tin_dang == TrangThaiTinDang.APPROVED,
            Phong.trang_thai_phong == TrangThaiPhong.AVAILABLE,
            NguoiDung.trang_thai == "ACTIVE",
        )
    )

    if tu_khoa:
        tu_khoa_sach = (
            tu_khoa.strip()
            .replace("\\", "\\\\")
            .replace("%", "\\%")
            .replace("_", "\\_")
        )
        if tu_khoa_sach:
            lenh_truy_van = lenh_truy_van.where(
                or_(
                    Phong.tieu_de.ilike(f"%{tu_khoa_sach}%", escape="\\"),
                    Phong.dia_chi.ilike(f"%{tu_khoa_sach}%", escape="\\"),
                )
            )
    if ma_khu_vuc:
        lenh_truy_van = lenh_truy_van.where(Phong.ma_khu_vuc == ma_khu_vuc)
    if gia_min is not None:
        lenh_truy_van = lenh_truy_van.where(Phong.gia_thue >= gia_min)
    if gia_max is not None:
        lenh_truy_van = lenh_truy_van.where(Phong.gia_thue <= gia_max)

    if dien_tich_min is not None:
        lenh_truy_van = lenh_truy_van.where(Phong.dien_tich_m2 >= dien_tich_min)
    if dien_tich_max is not None:
        lenh_truy_van = lenh_truy_van.where(Phong.dien_tich_m2 <= dien_tich_max)

    if tien_ich_ids:
        ds_ids = list(dict.fromkeys(tien_ich_ids))
        lenh_truy_van = (
            lenh_truy_van.join(TienIchPhong, Phong.ma_phong == TienIchPhong.ma_phong)
            .where(TienIchPhong.ma_tien_ich.in_(ds_ids))
            .group_by(Phong.ma_phong)
            .having(func.count(distinct(TienIchPhong.ma_tien_ich)) == len(ds_ids))
        )

    ket_qua = await phien.execute(lenh_truy_van)
    danh_sach_phong = list(ket_qua.scalars().all())

    for p in danh_sach_phong:
        p.anh_chinh = chon_anh_chinh(p)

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
    tien_ich_ids = du_lieu.pop("tien_ich_ids", None)
    if tien_ich_ids is not None:
        tien_ich_ids = await _kiem_tra_tien_ich(phien, tien_ich_ids)

    ket_qua = await phien.execute(
        select(Phong)
        .where(Phong.ma_phong == ma_phong, Phong.ma_chu_tro == ma_chu_tro)
        .with_for_update()
    )
    phong = ket_qua.scalar_one_or_none()

    if phong:
        truong_nhay_cam = {"tieu_de", "mo_ta", "dia_chi", "ma_khu_vuc"}
        co_thay_doi_nhay_cam = any(
            key in du_lieu and getattr(phong, key) != du_lieu[key]
            for key in truong_nhay_cam
        )
        if "so_nguoi_toi_da" in du_lieu:
            ket_qua_so_nguoi = await phien.execute(
                select(func.count(HopDong.ma_hop_dong)).where(
                    HopDong.ma_phong == ma_phong,
                    HopDong.trang_thai == TrangThaiHopDong.ACTIVE,
                )
            )
            so_nguoi_dang_thue = ket_qua_so_nguoi.scalar_one()
            so_nguoi_toi_da = (
                du_lieu["so_nguoi_toi_da"]
                if du_lieu["so_nguoi_toi_da"] is not None
                else 1
            )
            if so_nguoi_toi_da < so_nguoi_dang_thue:
                raise ValueError(
                    "Số người tối đa không thể thấp hơn số người đang thuê "
                    f"({so_nguoi_dang_thue})."
                )

        for key, value in du_lieu.items():
            setattr(phong, key, value)
        if "so_nguoi_toi_da" in du_lieu:
            from ung_dung.thao_tac.hop_dong import dong_bo_trang_thai_phong
            await dong_bo_trang_thai_phong(phien, phong)
        if tien_ich_ids is not None:
            ket_qua_tien_ich = await phien.execute(
                select(TienIchPhong).where(TienIchPhong.ma_phong == ma_phong)
            )
            tien_ich_hien_tai = ket_qua_tien_ich.scalars().all()
            ids_hien_tai = {item.ma_tien_ich for item in tien_ich_hien_tai}
            ids_moi = set(tien_ich_ids)
            for tien_ich in tien_ich_hien_tai:
                if tien_ich.ma_tien_ich not in ids_moi:
                    await phien.delete(tien_ich)
            phien.add_all(
                [
                    TienIchPhong(ma_phong=ma_phong, ma_tien_ich=ma_tien_ich)
                    for ma_tien_ich in tien_ich_ids
                    if ma_tien_ich not in ids_hien_tai
                ]
            )
        if co_thay_doi_nhay_cam and phong.trang_thai_tin_dang in (
            TrangThaiTinDang.APPROVED,
            TrangThaiTinDang.HIDDEN,
        ):
            phong.trang_thai_tin_dang = TrangThaiTinDang.PENDING
        await phien.commit()
        await phien.refresh(phong)
    return phong


async def an_hien_phong(
    phien: AsyncSession, ma_phong: int, ma_chu_tro: int, trang_thai_moi: TrangThaiTinDang
) -> Phong:
    ket_qua = await phien.execute(
        select(Phong).where(Phong.ma_phong == ma_phong, Phong.ma_chu_tro == ma_chu_tro)
    )
    phong = ket_qua.scalar_one_or_none()
    if not phong:
        raise ValueError("Không tìm thấy phòng hoặc bạn không có quyền cập nhật.")
    if trang_thai_moi not in (TrangThaiTinDang.APPROVED, TrangThaiTinDang.HIDDEN):
        raise ValueError("Chỉ được chuyển tin giữa APPROVED và HIDDEN.")
    if phong.trang_thai_tin_dang not in (
        TrangThaiTinDang.APPROVED,
        TrangThaiTinDang.HIDDEN,
    ):
        raise ValueError("Chỉ ẩn hoặc hiện lại tin đã được duyệt.")
    phong.trang_thai_tin_dang = trang_thai_moi
    await phien.commit()
    await phien.refresh(phong)
    return phong


async def xoa_phong(phien: AsyncSession, ma_phong: int, ma_chu_tro: int) -> bool:
    ket_qua = await phien.execute(
        select(Phong)
        .options(selectinload(Phong.danh_sach_anh))
        .where(Phong.ma_phong == ma_phong, Phong.ma_chu_tro == ma_chu_tro)
    )
    phong = ket_qua.scalar_one_or_none()

    if not phong:
        return False

    lich_hen = await phien.execute(
        select(DatLich.ma_dat_lich).where(DatLich.ma_phong == ma_phong).limit(1)
    )
    if lich_hen.scalar_one_or_none():
        raise ValueError(
            "Không thể xóa phòng vì đang có lịch hẹn liên quan. "
            "Vui lòng ẩn tin thay cho xóa."
        )
    hop_dong = await phien.execute(
        select(HopDong.ma_hop_dong).where(HopDong.ma_phong == ma_phong).limit(1)
    )
    if hop_dong.scalar_one_or_none():
        raise ValueError(
            "Không thể xóa phòng vì đang có hợp đồng liên quan. "
            "Vui lòng ẩn tin thay cho xóa."
        )


    try:
        public_ids = [
            anh.public_id
            for anh in getattr(phong, "danh_sach_anh", [])
            if getattr(anh, "public_id", None)
        ]
        await phien.delete(phong)
        await phien.commit()
        if public_ids:
            from ung_dung.loi.cloudinary import xoa_anh_cloudinary
            await xoa_anh_cloudinary(public_ids)
        return True
    except IntegrityError:
        # Lỗi xảy ra khi phòng đã có hợp đồng hoặc hóa đơn liên kết (Khóa ngoại)
        await phien.rollback()
        raise ValueError(
            "Không thể xóa phòng này vì đã có dữ liệu Hợp đồng/Hóa đơn liên quan!"
        )
