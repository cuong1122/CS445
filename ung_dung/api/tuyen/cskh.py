from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, UploadFile
from pydantic import ValidationError
from sqlalchemy.ext.asyncio import AsyncSession

from ung_dung.api.phu_thuoc import yeu_cau_vai_tro
from ung_dung.co_so_du_lieu.ket_noi import lay_phien_csdl
from ung_dung.co_so_du_lieu.luoc_do import (
    CuocTroChuyenCSKHPhanHoi,
    TaoCuocTroChuyenCSKH,
    TinNhanCSKHPhanHoi,
)
from ung_dung.co_so_du_lieu.mo_hinh import NguoiDung, VaiTro
from ung_dung.loi.cloudinary import (
    TepCloudinary,
    tai_tep_len_cloudinary,
    xoa_tep_cloudinary,
)
from ung_dung.loi.tep_dinh_kem import (
    KICH_THUOC_TEP_TOI_DA,
    kiem_tra_tep_dinh_kem,
)
from ung_dung.thao_tac.cskh import (
    gui_tin_nhan,
    lay_cuoc_tro_chuyen_cua_nguoi_dung,
    lay_tat_ca_cuoc_tro_chuyen,
    lay_tin_nhan,
    tao_cuoc_tro_chuyen,
)

router = APIRouter(prefix="/cskh", tags=["Chăm sóc khách hàng"])
VAI_TRO_NGUOI_DUNG_CSKH = [VaiTro.TENANT, VaiTro.LANDLORD]
VAI_TRO_NHAN_TIN_CSKH = [VaiTro.ADMIN, *VAI_TRO_NGUOI_DUNG_CSKH]


async def _tai_tep_tu_upload(
    file: UploadFile | None, ma_nguoi_dung: int
) -> tuple[dict | None, TepCloudinary | None]:
    if file is None:
        return None, None

    noi_dung_tep = await file.read(KICH_THUOC_TEP_TOI_DA + 1)
    if len(noi_dung_tep) > KICH_THUOC_TEP_TOI_DA:
        raise HTTPException(
            status_code=413, detail="Tệp đính kèm không được vượt quá 5 MB."
        )
    tep_hop_le = kiem_tra_tep_dinh_kem(
        noi_dung_tep, file.filename, file.content_type
    )
    if tep_hop_le is None:
        raise HTTPException(
            status_code=422,
            detail="Chỉ chấp nhận ảnh JPG, PNG, WebP hoặc tài liệu PDF hợp lệ.",
        )

    tep_cloudinary = await tai_tep_len_cloudinary(
        noi_dung_tep,
        thu_muc=f"tro_xanh/cskh/{ma_nguoi_dung}",
        ten_tep=tep_hop_le.ten_tep,
    )
    return (
        {
            "url": tep_cloudinary.url,
            "ten_tep": tep_hop_le.ten_tep,
            "loai_tep": tep_hop_le.loai_tep,
            "kich_thuoc_tep": len(noi_dung_tep),
        },
        tep_cloudinary,
    )


async def _dong_upload(file: UploadFile | None) -> None:
    if file is not None:
        await file.close()


@router.post(
    "/cuoc-tro-chuyen",
    response_model=CuocTroChuyenCSKHPhanHoi,
    status_code=201,
)
async def tao_hoi_thoai_cskh(
    tieu_de: str = Form(..., min_length=3, max_length=120),
    noi_dung: str = Form(default=""),
    file: UploadFile | None = File(default=None),
    phien: AsyncSession = Depends(lay_phien_csdl),
    nguoi_dung: NguoiDung = Depends(
        yeu_cau_vai_tro(VAI_TRO_NGUOI_DUNG_CSKH)
    ),
):
    tep_cloudinary = None
    try:
        try:
            du_lieu = TaoCuocTroChuyenCSKH(tieu_de=tieu_de)
        except ValidationError as exc:
            raise HTTPException(status_code=422, detail=exc.errors()) from exc

        tep, tep_cloudinary = await _tai_tep_tu_upload(
            file, nguoi_dung.ma_nguoi_dung
        )
        try:
            return await tao_cuoc_tro_chuyen(
                phien, du_lieu, nguoi_dung, noi_dung, tep
            )
        except ValueError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc
    except Exception:
        await phien.rollback()
        if tep_cloudinary:
            await xoa_tep_cloudinary(tep_cloudinary)
        raise
    finally:
        await _dong_upload(file)


@router.get(
    "/cuoc-tro-chuyen",
    response_model=list[CuocTroChuyenCSKHPhanHoi],
)
async def lay_hoi_thoai_cskh_cua_toi(
    phien: AsyncSession = Depends(lay_phien_csdl),
    nguoi_dung: NguoiDung = Depends(
        yeu_cau_vai_tro(VAI_TRO_NGUOI_DUNG_CSKH)
    ),
):
    return await lay_cuoc_tro_chuyen_cua_nguoi_dung(
        phien, nguoi_dung.ma_nguoi_dung
    )


@router.get(
    "/admin/cuoc-tro-chuyen",
    response_model=list[CuocTroChuyenCSKHPhanHoi],
)
async def lay_tat_ca_hoi_thoai_cskh(
    phien: AsyncSession = Depends(lay_phien_csdl),
    nguoi_dung: NguoiDung = Depends(yeu_cau_vai_tro([VaiTro.ADMIN])),
):
    return await lay_tat_ca_cuoc_tro_chuyen(phien)


@router.get(
    "/cuoc-tro-chuyen/{ma_cuoc_tro_chuyen}/tin-nhan",
    response_model=list[TinNhanCSKHPhanHoi],
)
async def lay_tin_nhan_cskh(
    ma_cuoc_tro_chuyen: int,
    after_id: int = Query(default=0, ge=0),
    phien: AsyncSession = Depends(lay_phien_csdl),
    nguoi_dung: NguoiDung = Depends(
        yeu_cau_vai_tro(VAI_TRO_NHAN_TIN_CSKH)
    ),
):
    tin_nhan = await lay_tin_nhan(
        phien, ma_cuoc_tro_chuyen, nguoi_dung, after_id
    )
    if tin_nhan is None:
        raise HTTPException(status_code=404, detail="Không tìm thấy hội thoại.")
    return tin_nhan


@router.post(
    "/cuoc-tro-chuyen/{ma_cuoc_tro_chuyen}/tin-nhan",
    response_model=TinNhanCSKHPhanHoi,
    status_code=201,
)
async def gui_tin_nhan_cskh(
    ma_cuoc_tro_chuyen: int,
    noi_dung: str = Form(default=""),
    file: UploadFile | None = File(default=None),
    phien: AsyncSession = Depends(lay_phien_csdl),
    nguoi_dung: NguoiDung = Depends(
        yeu_cau_vai_tro(VAI_TRO_NHAN_TIN_CSKH)
    ),
):
    tep_cloudinary = None
    try:
        tep, tep_cloudinary = await _tai_tep_tu_upload(
            file, nguoi_dung.ma_nguoi_dung
        )
        try:
            tin_nhan = await gui_tin_nhan(
                phien, ma_cuoc_tro_chuyen, nguoi_dung, noi_dung, tep
            )
        except ValueError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc
        if tin_nhan is None:
            raise HTTPException(status_code=404, detail="Không tìm thấy hội thoại.")
        return tin_nhan
    except Exception:
        await phien.rollback()
        if tep_cloudinary:
            await xoa_tep_cloudinary(tep_cloudinary)
        raise
    finally:
        await _dong_upload(file)
