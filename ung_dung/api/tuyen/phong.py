from decimal import Decimal
from pathlib import Path
from typing import Annotated, Optional
from urllib.parse import urlsplit

from fastapi import APIRouter, Depends, File, Header, HTTPException, Query, UploadFile, status
from pydantic import Field
from sqlalchemy import select
from sqlalchemy import func
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from ung_dung.api.phu_thuoc import lay_nguoi_dung_hien_tai, yeu_cau_vai_tro
from ung_dung.co_so_du_lieu.ket_noi import lay_phien_csdl
from ung_dung.co_so_du_lieu.luoc_do import (
    CapNhatPhongYeuCau,
    PhongPhanHoi,
    TaoPhongYeuCau,
)
from ung_dung.co_so_du_lieu.mo_hinh import (
    AnhPhong,
    DanhMuc,
    HopDong,
    LoaiDanhMuc,
    NguoiDung,
    Phong,
    TienIchPhong,
    TrangThaiHopDong,
    TrangThaiNguoiDung,
    TrangThaiTinDang,
    VaiTro,
)
from ung_dung.loi.anh import nhan_dien_dinh_dang_anh
from ung_dung.loi.bao_mat import giai_ma_token
from ung_dung.loi.cloudinary import tai_anh_len_cloudinary, xoa_anh_cloudinary
from ung_dung.thao_tac.nguoi_dung import lay_nguoi_dung_theo_ma
from ung_dung.thao_tac.phong import (
    cap_nhat_trang_thai_tin_dang_quan_tri,
    lay_danh_sach_phong_cho_duyet,
    lay_danh_sach_phong_cua_toi,
    lay_danh_sach_phong_quan_tri,
    tao_phong_moi,
    tim_kiem_phong,
)

router = APIRouter(prefix="/phong", tags=["Quản lý Phòng"])

THU_MUC_ANH = Path(__file__).resolve().parents[3] / "tai_nguyen" / "hinh_anh" / "phong"
URL_GOC_ANH = "/tai-nguyen/hinh_anh/phong"
KICH_THUOC_ANH_TOI_DA = 5 * 1024 * 1024  # 5 MB
SO_ANH_TOI_DA = 10


def _anh_local_con_ton_tai(duong_dan_anh: str) -> bool:
    duong_dan_url = urlsplit(duong_dan_anh).path
    tien_to_anh_local = f"{URL_GOC_ANH}/"
    if not duong_dan_url.startswith(tien_to_anh_local):
        return True
    return (THU_MUC_ANH / Path(duong_dan_url).name).is_file()


@router.post("/{ma_phong}/upload-anh")
async def upload_anh_phong(
    ma_phong: int,
    files: list[UploadFile] = File(...),
    phien: AsyncSession = Depends(lay_phien_csdl),
    nguoi_dung: NguoiDung = Depends(yeu_cau_vai_tro([VaiTro.LANDLORD])),
):
    """API cho phép chủ trọ upload nhiều ảnh cho 1 phòng."""
    ket_qua = await phien.execute(
        select(Phong)
        .options(selectinload(Phong.danh_sach_anh))
        .where(
            Phong.ma_phong == ma_phong, Phong.ma_chu_tro == nguoi_dung.ma_nguoi_dung
        )
    )
    phong = ket_qua.scalar_one_or_none()
    if not phong:
        raise HTTPException(
            status_code=403, detail="Bạn không có quyền thêm ảnh cho phòng này."
        )

    if not files:
        raise HTTPException(
            status_code=422, detail="Vui lòng chọn ít nhất 1 ảnh để tải lên."
        )

    anh_cu_bi_thieu = [
        anh
        for anh in phong.danh_sach_anh
        if not _anh_local_con_ton_tai(anh.duong_dan_anh)
    ]
    anh_hien_co = len(phong.danh_sach_anh) - len(anh_cu_bi_thieu)
    if anh_hien_co + len(files) > SO_ANH_TOI_DA:
        raise HTTPException(
            status_code=422,
            detail=f"Mỗi phòng chỉ được tối đa {SO_ANH_TOI_DA} ảnh (hiện đã có {anh_hien_co} ảnh).",
        )

    # Validate toàn bộ file trước khi tải lên Cloudinary.
    du_lieu_files = []
    for file in files:
        noi_dung = await file.read()
        if len(noi_dung) == 0 or len(noi_dung) > KICH_THUOC_ANH_TOI_DA:
            raise HTTPException(
                status_code=413,
                detail="Dung lượng mỗi ảnh phải lớn hơn 0 và không vượt quá 5 MB.",
            )
        if not nhan_dien_dinh_dang_anh(noi_dung, file.content_type):
            raise HTTPException(
                status_code=422,
                detail="Chỉ chấp nhận ảnh định dạng JPG, PNG hoặc WebP.",
            )
        du_lieu_files.append(noi_dung)

    da_co_anh_chinh = any(
        anh.la_anh_chinh and _anh_local_con_ton_tai(anh.duong_dan_anh)
        for anh in phong.danh_sach_anh
    )

    danh_sach_da_luu = []
    anh_da_tai_len = []

    try:
        for noi_dung in du_lieu_files:
            anh_da_tai_len.append(
                await tai_anh_len_cloudinary(
                    noi_dung, thu_muc=f"tro_xanh/phong/{ma_phong}"
                )
            )

        for anh in anh_cu_bi_thieu:
            phong.danh_sach_anh.remove(anh)
        if not da_co_anh_chinh:
            for anh in phong.danh_sach_anh:
                anh.la_anh_chinh = False

        thu_tu_bat_dau = max((a.thu_tu for a in phong.danh_sach_anh), default=-1) + 1
        for idx, anh_cloudinary in enumerate(anh_da_tai_len):
            la_chinh = (not da_co_anh_chinh) and (idx == 0)
            anh_moi = AnhPhong(
                ma_phong=ma_phong,
                duong_dan_anh=anh_cloudinary.url,
                public_id=anh_cloudinary.public_id,
                la_anh_chinh=la_chinh,
                thu_tu=thu_tu_bat_dau + idx,
            )
            phien.add(anh_moi)
            danh_sach_da_luu.append(anh_moi.duong_dan_anh)

        await phien.commit()
    except Exception:
        await phien.rollback()
        if anh_da_tai_len:
            await xoa_anh_cloudinary([anh.public_id for anh in anh_da_tai_len])
        raise

    return {
        "thong_bao": f"Đã upload thành công {len(danh_sach_da_luu)} ảnh",
        "danh_sach_anh": danh_sach_da_luu,
    }


@router.get("/cho-duyet", response_model=list[PhongPhanHoi])
async def danh_sach_phong_cho_duyet(
    phien: AsyncSession = Depends(lay_phien_csdl),
    nguoi_dung: NguoiDung = Depends(yeu_cau_vai_tro([VaiTro.ADMIN])),  # Chỉ Admin
):
    """API dành riêng cho Admin lấy danh sách chờ duyệt."""
    return await lay_danh_sach_phong_cho_duyet(phien)


@router.get("/quan-tri")
async def danh_sach_phong_quan_tri_api(
    phien: AsyncSession = Depends(lay_phien_csdl),
    nguoi_dung: NguoiDung = Depends(yeu_cau_vai_tro([VaiTro.ADMIN])),
):
    return await lay_danh_sach_phong_quan_tri(phien)


@router.put("/quan-tri/{ma_phong}/trang-thai", response_model=PhongPhanHoi)
async def cap_nhat_trang_thai_tin_dang_admin(
    ma_phong: int,
    trang_thai_moi: TrangThaiTinDang,
    phien: AsyncSession = Depends(lay_phien_csdl),
    nguoi_dung: NguoiDung = Depends(yeu_cau_vai_tro([VaiTro.ADMIN])),
):
    try:
        phong = await cap_nhat_trang_thai_tin_dang_quan_tri(
            phien, ma_phong, trang_thai_moi
        )
    except ValueError as exc:
        raise HTTPException(status_code=409, detail=str(exc))
    if not phong:
        raise HTTPException(status_code=404, detail="Không tìm thấy phòng")
    return phong


@router.put("/{ma_phong}/duyet", response_model=PhongPhanHoi)
async def duyet_phong(
    ma_phong: int,
    trang_thai_moi: TrangThaiTinDang,  # Truyền vào APPROVED hoặc REJECTED
    phien: AsyncSession = Depends(lay_phien_csdl),
    nguoi_dung: NguoiDung = Depends(yeu_cau_vai_tro([VaiTro.ADMIN])),
):
    """API dành riêng cho Admin để duyệt hoặc từ chối tin."""
    if trang_thai_moi not in [TrangThaiTinDang.APPROVED, TrangThaiTinDang.REJECTED]:
        raise HTTPException(
            status_code=400, detail="Chỉ được duyệt APPROVED hoặc REJECTED"
        )

    try:
        phong = await cap_nhat_trang_thai_tin_dang_quan_tri(
            phien, ma_phong, trang_thai_moi
        )
    except ValueError as exc:
        raise HTTPException(status_code=409, detail=str(exc))
    if not phong:
        raise HTTPException(status_code=404, detail="Không tìm thấy phòng")
    return phong


@router.post(
    "/dang-tin", response_model=PhongPhanHoi, status_code=status.HTTP_201_CREATED
)
async def dang_tin_phong(
    du_lieu: TaoPhongYeuCau,
    phien: AsyncSession = Depends(lay_phien_csdl),
    # Chỉ LANDLORD mới được gọi API này
    nguoi_dung: NguoiDung = Depends(yeu_cau_vai_tro([VaiTro.LANDLORD])),
):
    """Dành cho Chủ trọ đăng tin phòng mới."""
    try:
        phong_moi = await tao_phong_moi(phien, du_lieu, nguoi_dung.ma_nguoi_dung)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc))
    return phong_moi


@router.post(
    "/them-phong", response_model=PhongPhanHoi, status_code=status.HTTP_201_CREATED
)
async def them_phong(
    du_lieu: TaoPhongYeuCau,
    phien: AsyncSession = Depends(lay_phien_csdl),
    nguoi_dung: NguoiDung = Depends(yeu_cau_vai_tro([VaiTro.LANDLORD])),
):
    """Tin mới cần duyệt trừ chủ trọ đã có ít nhất một tin APPROVED."""
    try:
        da_co_tin_duyet = await phien.scalar(
            select(func.count(Phong.ma_phong)).where(
                Phong.ma_chu_tro == nguoi_dung.ma_nguoi_dung,
                Phong.trang_thai_tin_dang == TrangThaiTinDang.APPROVED,
            )
        )
        trang_thai = (
            TrangThaiTinDang.APPROVED
            if (da_co_tin_duyet or 0) > 0
            else TrangThaiTinDang.PENDING
        )
        return await tao_phong_moi(
            phien,
            du_lieu,
            nguoi_dung.ma_nguoi_dung,
            trang_thai,
        )
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc))


@router.get("/cua-toi", response_model=list[PhongPhanHoi])
async def danh_sach_phong_cua_toi(
    phien: AsyncSession = Depends(lay_phien_csdl),
    nguoi_dung: NguoiDung = Depends(yeu_cau_vai_tro([VaiTro.LANDLORD])),
):
    """Lấy danh sách phòng do chính chủ trọ này đăng."""
    return await lay_danh_sach_phong_cua_toi(phien, nguoi_dung.ma_nguoi_dung)


@router.get("/", response_model=list[PhongPhanHoi])
async def danh_sach_phong_cong_khai(
    tu_khoa: Optional[str] = None,
    ma_khu_vuc: Optional[int] = Query(None, ge=1),
    gia_min: Optional[Decimal] = Query(None, ge=0, le=999_999_999_999),
    gia_max: Optional[Decimal] = Query(None, ge=0, le=999_999_999_999),
    dien_tich_min: Optional[float] = Query(
        None, ge=0, le=9999.99, allow_inf_nan=False
    ),
    dien_tich_max: Optional[float] = Query(
        None, ge=0, le=9999.99, allow_inf_nan=False
    ),
    tien_ich_ids: Optional[list[Annotated[int, Field(ge=1)]]] = Query(None),
    phien: AsyncSession = Depends(lay_phien_csdl),
):
    if gia_min is not None and gia_max is not None and gia_min > gia_max:
        raise HTTPException(
            status_code=422, detail="Giá tối thiểu không được lớn hơn giá tối đa"
        )
    if (
        dien_tich_min is not None
        and dien_tich_max is not None
        and dien_tich_min > dien_tich_max
    ):
        raise HTTPException(
            status_code=422,
            detail="Diện tích tối thiểu không được lớn hơn diện tích tối đa",
        )

    return await tim_kiem_phong(
        phien,
        tu_khoa,
        ma_khu_vuc,
        gia_min,
        gia_max,
        dien_tich_min,
        dien_tich_max,
        tien_ich_ids,
    )


@router.get("/{ma_phong}/chi-tiet")
async def lay_chi_tiet_phong(
    ma_phong: int,
    phien: AsyncSession = Depends(lay_phien_csdl),
    authorization: Optional[str] = Header(default=None),
):
    ket_qua = await phien.execute(
        select(Phong)
        .options(selectinload(Phong.danh_sach_anh))
        .where(Phong.ma_phong == ma_phong)
    )
    phong = ket_qua.scalar_one_or_none()
    if not phong:
        raise HTTPException(status_code=404, detail="Không tìm thấy phòng")

    if phong.trang_thai_tin_dang != TrangThaiTinDang.APPROVED:
        duoc_xem_truoc = False
        if authorization and authorization.startswith("Bearer "):
            payload = giai_ma_token(authorization.removeprefix("Bearer ").strip())
            if payload and payload.get("sub"):
                nd = await lay_nguoi_dung_theo_ma(phien, int(payload["sub"]))
                if nd and (
                    nd.vai_tro == VaiTro.ADMIN or phong.ma_chu_tro == nd.ma_nguoi_dung
                ):
                    duoc_xem_truoc = True
                elif (
                    nd
                    and nd.vai_tro == VaiTro.TENANT
                    and nd.trang_thai == TrangThaiNguoiDung.ACTIVE
                ):
                    hop_dong = await phien.execute(
                        select(HopDong.ma_hop_dong).where(
                            HopDong.ma_phong == ma_phong,
                            HopDong.ma_nguoi_thue == nd.ma_nguoi_dung,
                            HopDong.trang_thai == TrangThaiHopDong.ACTIVE,
                        )
                    )
                    duoc_xem_truoc = hop_dong.scalar_one_or_none() is not None
        if not duoc_xem_truoc:
            raise HTTPException(status_code=404, detail="Không tìm thấy phòng")

    ket_qua_chu_tro = await phien.execute(
        select(NguoiDung).where(NguoiDung.ma_nguoi_dung == phong.ma_chu_tro)
    )
    chu_tro = ket_qua_chu_tro.scalar_one_or_none()
    if not chu_tro or (
        hasattr(chu_tro, "trang_thai")
        and chu_tro.trang_thai != TrangThaiNguoiDung.ACTIVE
    ):
        raise HTTPException(status_code=404, detail="Không tìm thấy chủ trọ")

    danh_sach_anh = [
        anh.duong_dan_anh
        for anh in sorted(
            phong.danh_sach_anh,
            key=lambda item: (not item.la_anh_chinh, item.thu_tu, item.ma_anh),
        )
    ]
    ket_qua_tien_ich = await phien.execute(
        select(DanhMuc.ma_danh_muc, DanhMuc.ten)
        .join(TienIchPhong, TienIchPhong.ma_tien_ich == DanhMuc.ma_danh_muc)
        .where(
            TienIchPhong.ma_phong == ma_phong,
            DanhMuc.loai == LoaiDanhMuc.AMENITY,
            DanhMuc.dang_su_dung.is_(True),
        )
        .order_by(DanhMuc.ten)
    )
    danh_sach_tien_ich = [
        {"ma_tien_ich": ma_tien_ich, "ten": ten}
        for ma_tien_ich, ten in ket_qua_tien_ich.all()
    ]

    return {
        "ma_phong": phong.ma_phong,
        "ten_phong": phong.ten_phong,
        "tieu_de": phong.tieu_de,
        "mo_ta": phong.mo_ta,
        "dia_chi": phong.dia_chi,
        "dien_tich_m2": phong.dien_tich_m2,
        "gia_thue": phong.gia_thue,
        "tien_coc": phong.tien_coc,
        "so_nguoi_toi_da": phong.so_nguoi_toi_da,
        "trang_thai_phong": phong.trang_thai_phong,
        "trang_thai_tin_dang": phong.trang_thai_tin_dang,
        "danh_sach_anh": danh_sach_anh,
        "tien_ich_ids": [item["ma_tien_ich"] for item in danh_sach_tien_ich],
        "tien_ichs": danh_sach_tien_ich,
        "chu_tro": {
            "ho_ten": chu_tro.ho_ten,
            "so_dien_thoai": chu_tro.so_dien_thoai,
            "avatar": chu_tro.duong_dan_anh_dai_dien,
        },
    }


@router.put("/{ma_phong}", response_model=PhongPhanHoi)
async def cap_nhat_thong_tin_phong(
    ma_phong: int,
    du_lieu: CapNhatPhongYeuCau,
    phien: AsyncSession = Depends(lay_phien_csdl),
    nguoi_dung: NguoiDung = Depends(yeu_cau_vai_tro([VaiTro.LANDLORD])),
):
    from ung_dung.thao_tac.phong import cap_nhat_phong

    du_lieu_cap_nhat = du_lieu.model_dump()
    du_lieu_cap_nhat["ten_phong"] = du_lieu.ten_phong or du_lieu.tieu_de
    try:
        phong = await cap_nhat_phong(
            phien, ma_phong, nguoi_dung.ma_nguoi_dung, du_lieu_cap_nhat
        )
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc))
    if not phong:
        raise HTTPException(
            status_code=404, detail="Không tìm thấy phòng hoặc bạn không có quyền sửa!"
        )
    return phong


@router.put("/{ma_phong}/an-hien")
async def an_hien_tin_phong(
    ma_phong: int,
    trang_thai: TrangThaiTinDang,
    phien: AsyncSession = Depends(lay_phien_csdl),
    nguoi_dung: NguoiDung = Depends(yeu_cau_vai_tro([VaiTro.LANDLORD])),
):
    from ung_dung.thao_tac.phong import an_hien_phong
    try:
        return await an_hien_phong(
            phien, ma_phong, nguoi_dung.ma_nguoi_dung, trang_thai
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@router.delete("/{ma_phong}")
async def xoa_phong_cua_toi(
    ma_phong: int,
    phien: AsyncSession = Depends(lay_phien_csdl),
    nguoi_dung: NguoiDung = Depends(yeu_cau_vai_tro([VaiTro.LANDLORD])),
):
    from ung_dung.thao_tac.phong import xoa_phong

    try:
        thanh_cong = await xoa_phong(phien, ma_phong, nguoi_dung.ma_nguoi_dung)
        if not thanh_cong:
            raise HTTPException(
                status_code=404,
                detail="Không tìm thấy phòng hoặc bạn không có quyền xóa!",
            )
        return {"thong_bao": "Xóa phòng thành công!"}
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
