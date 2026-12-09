from sqlalchemy import func, select
from datetime import date
from sqlalchemy.ext.asyncio import AsyncSession
from ung_dung.co_so_du_lieu.mo_hinh import (
    HopDong,
    NguoiDung,
    Phong,
    TrangThaiHopDong,
    TrangThaiNguoiDung,
    TrangThaiPhong,
    TrangThaiTinDang,
    VaiTro,
)
from ung_dung.co_so_du_lieu.mo_hinh import DatLich, TrangThaiDatLich
from ung_dung.co_so_du_lieu.luoc_do import TaoHopDongYeuCau


async def dong_bo_trang_thai_phong(
    phien: AsyncSession, phong: Phong
) -> TrangThaiPhong:
    so_toi_da = phong.so_nguoi_toi_da if phong.so_nguoi_toi_da is not None else 1
    ket_qua = await phien.execute(
        select(func.count(HopDong.ma_hop_dong)).where(
            HopDong.ma_phong == phong.ma_phong,
            HopDong.trang_thai == TrangThaiHopDong.ACTIVE,
        )
    )
    so_con_lai = ket_qua.scalar_one() or 0
    phong.trang_thai_phong = (
        TrangThaiPhong.RENTED if so_con_lai >= so_toi_da else TrangThaiPhong.AVAILABLE
    )
    return phong.trang_thai_phong


async def tao_hop_dong(
    phien: AsyncSession, du_lieu: TaoHopDongYeuCau, ma_chu_tro: int
) -> HopDong:
    # 1. Tìm phòng theo tên/số phòng hoặc mã cũ, chỉ trong khu trọ của chủ trọ
    dieu_kien_phong = (Phong.ma_chu_tro == ma_chu_tro)
    if du_lieu.ma_phong:
        dieu_kien_phong = dieu_kien_phong & (Phong.ma_phong == du_lieu.ma_phong)
    elif du_lieu.ten_phong and du_lieu.ten_phong.strip():
        dieu_kien_phong = dieu_kien_phong & (
            func.lower(func.trim(Phong.ten_phong))
            == du_lieu.ten_phong.strip().lower()
        )

    ket_qua = await phien.execute(
        select(Phong).where(dieu_kien_phong).with_for_update()
    )
    if hasattr(ket_qua, "scalar_one_or_none"):
        phong = ket_qua.scalar_one_or_none()
    else:
        phong = None
    if not du_lieu.ma_phong and du_lieu.ten_phong and du_lieu.ten_phong.strip():
        if hasattr(ket_qua, "scalars"):
            phong_giong_ten = ket_qua.scalars().all()
            if len(phong_giong_ten) > 1:
                raise ValueError("Có nhiều phòng trùng tên; vui lòng chọn phòng bằng mã phòng")

    if not phong:
        raise ValueError(
            "Không tìm thấy phòng theo tên/số phòng trong khu trọ của bạn."
        )
    if phong.trang_thai_tin_dang != TrangThaiTinDang.APPROVED:
        raise ValueError("Phòng chưa được duyệt, không thể tạo hợp đồng.")
    # 2. Kiểm tra người thuê tồn tại, đúng vai trò TENANT và đang ACTIVE
    if du_lieu.sdt_nguoi_thue:
        ket_qua_nt = await phien.execute(
            select(NguoiDung).where(
                NguoiDung.so_dien_thoai == du_lieu.sdt_nguoi_thue
            )
        )
    else:
        ket_qua_nt = await phien.execute(
            select(NguoiDung).where(
                NguoiDung.ma_nguoi_dung == du_lieu.ma_nguoi_thue
            )
        )
    nguoi_thue = ket_qua_nt.scalar_one_or_none()
    if (
        not nguoi_thue
        or nguoi_thue.vai_tro != VaiTro.TENANT
        or nguoi_thue.trang_thai != TrangThaiNguoiDung.ACTIVE
    ):
        raise ValueError("Người thuê không tồn tại hoặc tài khoản không hợp lệ.")

    # 3. Một người thuê chỉ được nằm trong một hợp đồng ACTIVE tại một thời điểm.
    ket_qua_hop_dong = await phien.execute(
        select(HopDong).where(
            HopDong.ma_nguoi_thue == nguoi_thue.ma_nguoi_dung,
            HopDong.trang_thai == TrangThaiHopDong.ACTIVE,
        )
    )
    if ket_qua_hop_dong.scalar_one_or_none():
        raise ValueError(
            "Người thuê này đang có hợp đồng đang hiệu lực "
            "và không thể được thêm vào hợp đồng khác."
        )

    ket_qua_so_nguoi = await phien.execute(
        select(func.count(HopDong.ma_hop_dong)).where(
            HopDong.ma_phong == phong.ma_phong,
            HopDong.trang_thai == TrangThaiHopDong.ACTIVE,
        )
    )
    so_nguoi_hien_tai = ket_qua_so_nguoi.scalar_one()
    so_nguoi_toi_da = (
        phong.so_nguoi_toi_da if phong.so_nguoi_toi_da is not None else 1
    )
    if so_nguoi_hien_tai >= so_nguoi_toi_da:
        raise ValueError(
            f"Phòng đã đủ sức chứa ({so_nguoi_hien_tai}/{so_nguoi_toi_da} người)."
        )

    # 4. Tạo hợp đồng cho người thuê; mỗi hợp đồng chiếm một chỗ trong phòng.
    hop_dong_moi = HopDong(
        ma_phong=phong.ma_phong,
        ma_nguoi_thue=nguoi_thue.ma_nguoi_dung,
        ngay_bat_dau=du_lieu.ngay_bat_dau,
        ngay_ket_thuc=du_lieu.ngay_ket_thuc,
        gia_thue_chot=du_lieu.gia_thue_chot,
        tien_coc_chot=du_lieu.tien_coc_chot,
    )
    phien.add(hop_dong_moi)
    if hasattr(phien, "flush"):
        await phien.flush()
    phong.trang_thai_phong = (
        TrangThaiPhong.RENTED
        if so_nguoi_hien_tai + 1 >= so_nguoi_toi_da
        else TrangThaiPhong.AVAILABLE
    )
    try:
        lich_can_tu_choi = await phien.execute(
            select(DatLich).where(
                DatLich.ma_phong == phong.ma_phong,
                DatLich.trang_thai.in_(
                    [TrangThaiDatLich.PENDING, TrangThaiDatLich.CONFIRMED]
                ),
            )
        )
        if hasattr(lich_can_tu_choi, "scalars"):
            for lich in lich_can_tu_choi.scalars().all():
                lich.trang_thai = TrangThaiDatLich.REJECTED
                lich.phan_hoi_chu_tro = "Phòng đã được thuê"
    except IndexError:
        pass

    await phien.commit()
    await phien.refresh(hop_dong_moi)
    return hop_dong_moi


async def lay_hop_dong_cua_chu_tro(
    phien: AsyncSession, ma_chu_tro: int
) -> list[HopDong]:
    ket_qua = await phien.execute(
        select(HopDong)
        .join(Phong)
        .where(Phong.ma_chu_tro == ma_chu_tro)
        .order_by(HopDong.ngay_tao.desc())
    )
    return list(ket_qua.scalars().all())

async def lay_hop_dong_cua_nguoi_thue(
    phien: AsyncSession, ma_nguoi_thue: int
) -> list[HopDong]:
    ket_qua = await phien.execute(
        select(HopDong)
        .where(HopDong.ma_nguoi_thue == ma_nguoi_thue)
        .order_by(HopDong.ngay_tao.desc())
    )
    return list(ket_qua.scalars().all())


async def cap_nhat_trang_thai_hop_dong(
    phien: AsyncSession,
    ma_hop_dong: int,
    ma_chu_tro: int,
    trang_thai_moi: TrangThaiHopDong,
) -> HopDong:
    """Kết thúc hoặc hủy hợp đồng (ACTIVE -> ENDED/CANCELLED) và trả phòng về AVAILABLE."""
    if trang_thai_moi not in [TrangThaiHopDong.ENDED, TrangThaiHopDong.CANCELLED]:
        raise ValueError("Chỉ được chuyển trạng thái sang ENDED hoặc CANCELLED.")

    ket_qua = await phien.execute(
        select(HopDong, Phong)
        .join(Phong, HopDong.ma_phong == Phong.ma_phong)
        .where(HopDong.ma_hop_dong == ma_hop_dong, Phong.ma_chu_tro == ma_chu_tro)
    )
    row = ket_qua.first()
    if not row:
        raise ValueError("Không tìm thấy hợp đồng hoặc bạn không có quyền cập nhật.")
    hop_dong, phong = row

    if hop_dong.trang_thai != TrangThaiHopDong.ACTIVE:
        raise ValueError("Chỉ có thể kết thúc hoặc hủy hợp đồng đang ở trạng thái ACTIVE.")

    hop_dong.trang_thai = trang_thai_moi
    if trang_thai_moi == TrangThaiHopDong.ENDED:
        if hop_dong.ngay_ket_thuc is None or hop_dong.ngay_ket_thuc > date.today():
            hop_dong.ngay_ket_thuc = date.today()

    await dong_bo_trang_thai_phong(phien, phong)

    await phien.commit()
    await phien.refresh(hop_dong)
    return hop_dong