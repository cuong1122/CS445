from decimal import Decimal
from pathlib import Path
from typing import Annotated, Optional
import uuid

from fastapi import APIRouter, Depends, File, Header, HTTPException, Query, UploadFile, status
from pydantic import Field
from sqlalchemy import select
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
    NguoiDung,
    Phong,
    TrangThaiTinDang,
    VaiTro,
)
from ung_dung.loi.bao_mat import giai_ma_token
from ung_dung.thao_tac.nguoi_dung import lay_nguoi_dung_theo_ma
from ung_dung.thao_tac.phong import (
    cap_nhat_trang_thai_phong,
    lay_danh_sach_phong_cho_duyet,
    lay_danh_sach_phong_cua_toi,
    tao_phong_moi,
    tim_kiem_phong,
)

router = APIRouter(prefix="/phong", tags=["Quản lý Phòng"])

THU_MUC_ANH = Path(__file__).resolve().parents[3] / "tai_nguyen" / "hinh_anh" / "phong"
URL_GOC_ANH = "/tai-nguyen/hinh_anh/phong"
DINH_DANG_ANH_CHO_PHEP = {
    "image/jpeg": "jpg",
    "image/jpg": "jpg",
    "image/pjpeg": "jpg",
    "image/png": "png",
    "image/x-png": "png",
    "image/webp": "webp",
}
KICH_THUOC_ANH_TOI_DA = 5 * 1024 * 1024  # 5 MB
SO_ANH_TOI_DA = 10


def _nhan_dien_dinh_dang_anh(noi_dung: bytes, content_type: str | None) -> str | None:
    """Xác định định dạng JPG/PNG/WebP dựa trên magic bytes và MIME type."""
    mime = (content_type or "").split(";")[0].strip().lower()
    if mime and mime != "application/octet-stream" and mime not in DINH_DANG_ANH_CHO_PHEP:
        return None

    if noi_dung.startswith(b"\xff\xd8\xff"):
        return "jpg"
    if noi_dung.startswith(b"\x89PNG\r\n\x1a\n"):
        return "png"
    if len(noi_dung) >= 12 and noi_dung[:4] == b"RIFF" and noi_dung[8:12] == b"WEBP":
        return "webp"
    return None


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

    anh_hien_co = len(phong.danh_sach_anh)
    if anh_hien_co + len(files) > SO_ANH_TOI_DA:
        raise HTTPException(
            status_code=422,
            detail=f"Mỗi phòng chỉ được tối đa {SO_ANH_TOI_DA} ảnh (hiện đã có {anh_hien_co} ảnh).",
        )

    # Validate toàn bộ file trước khi ghi đĩa
    du_lieu_files = []
    for file in files:
        noi_dung = await file.read()
        if len(noi_dung) == 0 or len(noi_dung) > KICH_THUOC_ANH_TOI_DA:
            raise HTTPException(
                status_code=413,
                detail="Dung lượng mỗi ảnh phải lớn hơn 0 và không vượt quá 5 MB.",
            )
        ext = _nhan_dien_dinh_dang_anh(noi_dung, file.content_type)
        if not ext:
            raise HTTPException(
                status_code=422,
                detail="Chỉ chấp nhận ảnh định dạng JPG, PNG hoặc WebP.",
            )
        du_lieu_files.append((ext, noi_dung))

    try:
        THU_MUC_ANH.mkdir(parents=True, exist_ok=True)
    except OSError as exc:
        raise HTTPException(
            status_code=500, detail=f"Không thể tạo thư mục lưu ảnh: {exc}"
        )

    da_co_anh_chinh = any(a.la_anh_chinh for a in phong.danh_sach_anh)
    thu_tu_bat_dau = max((a.thu_tu for a in phong.danh_sach_anh), default=-1) + 1
    danh_sach_da_luu = []
    files_da_ghi: list[Path] = []

    try:
        for idx, (ext, noi_dung) in enumerate(du_lieu_files):
            ten_file_moi = f"{uuid.uuid4()}.{ext}"
            duong_dan_luu = THU_MUC_ANH / ten_file_moi
            duong_dan_luu.write_bytes(noi_dung)
            files_da_ghi.append(duong_dan_luu)

            la_chinh = (not da_co_anh_chinh) and (idx == 0)
            anh_moi = AnhPhong(
                ma_phong=ma_phong,
                duong_dan_anh=f"{URL_GOC_ANH}/{ten_file_moi}",
                la_anh_chinh=la_chinh,
                thu_tu=thu_tu_bat_dau + idx,
            )
            phien.add(anh_moi)
            danh_sach_da_luu.append(anh_moi.duong_dan_anh)

        await phien.commit()
    except Exception:
        await phien.rollback()
        for duong_dan_luu in files_da_ghi:
            duong_dan_luu.unlink(missing_ok=True)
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

    phong = await cap_nhat_trang_thai_phong(phien, ma_phong, trang_thai_moi)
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
    phong_moi = await tao_phong_moi(phien, du_lieu, nguoi_dung.ma_nguoi_dung)
    return phong_moi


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
    gia_min: Optional[Decimal] = Query(None, le=999_999_999_999),
    gia_max: Optional[Decimal] = Query(None, le=999_999_999_999),
    dien_tich_min: Optional[float] = Query(None, le=9999.99, allow_inf_nan=False),
    dien_tich_max: Optional[float] = Query(None, le=9999.99, allow_inf_nan=False),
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
        if not duoc_xem_truoc:
            raise HTTPException(status_code=404, detail="Không tìm thấy phòng")

    ket_qua_chu_tro = await phien.execute(
        select(NguoiDung).where(NguoiDung.ma_nguoi_dung == phong.ma_chu_tro)
    )
    chu_tro = ket_qua_chu_tro.scalar_one_or_none()
    if not chu_tro:
        raise HTTPException(status_code=404, detail="Không tìm thấy chủ trọ")

    danh_sach_anh = [
        anh.duong_dan_anh
        for anh in sorted(
            phong.danh_sach_anh,
            key=lambda item: (not item.la_anh_chinh, item.thu_tu, item.ma_anh),
        )
    ]

    return {
        "ma_phong": phong.ma_phong,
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

    phong = await cap_nhat_phong(
        phien, ma_phong, nguoi_dung.ma_nguoi_dung, du_lieu.model_dump()
    )
    if not phong:
        raise HTTPException(
            status_code=404, detail="Không tìm thấy phòng hoặc bạn không có quyền sửa!"
        )
    return phong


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
