from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, UploadFile
from pydantic import ValidationError
from sqlalchemy.ext.asyncio import AsyncSession

from ung_dung.api.phu_thuoc import yeu_cau_vai_tro
from ung_dung.co_so_du_lieu.ket_noi import lay_phien_csdl
from ung_dung.co_so_du_lieu.luoc_do import (
    PhanHoiPhongPhanHoi,
    TaoPhanHoiPhongYeuCau,
)
from ung_dung.co_so_du_lieu.mo_hinh import (
    NguoiDung,
    TrangThaiPhanHoiPhong,
    VaiTro,
)
from ung_dung.loi.anh import nhan_dien_dinh_dang_anh
from ung_dung.loi.cloudinary import tai_anh_len_cloudinary, xoa_anh_cloudinary
from ung_dung.thao_tac.phan_hoi import (
    cap_nhat_trang_thai_phan_hoi,
    kiem_tra_hop_dong_nguoi_thue,
    lay_phan_hoi_cua_chu_tro,
    lay_phan_hoi_cua_nguoi_thue,
    tao_phan_hoi_phong,
)

router = APIRouter(prefix="/phan-hoi", tags=["Phản hồi sự cố phòng"])
KICH_THUOC_ANH_TOI_DA = 5 * 1024 * 1024


@router.post("/", response_model=PhanHoiPhongPhanHoi, status_code=201)
async def gui_phan_hoi_phong(
    ma_hop_dong: int = Form(..., gt=0),
    noi_dung: str = Form(...),
    file: UploadFile | None = File(default=None),
    phien: AsyncSession = Depends(lay_phien_csdl),
    nguoi_dung: NguoiDung = Depends(yeu_cau_vai_tro([VaiTro.TENANT])),
):
    anh_cloudinary = None
    try:
        try:
            du_lieu = TaoPhanHoiPhongYeuCau(
                ma_hop_dong=ma_hop_dong,
                noi_dung=noi_dung,
            )
        except ValidationError as exc:
            raise HTTPException(status_code=422, detail=exc.errors()) from exc

        if not await kiem_tra_hop_dong_nguoi_thue(
            phien, du_lieu.ma_hop_dong, nguoi_dung.ma_nguoi_dung
        ):
            raise HTTPException(
                status_code=403,
                detail="Bạn chỉ có thể báo sự cố cho phòng đang thuê.",
            )

        if file is not None:
            noi_dung_anh = await file.read(KICH_THUOC_ANH_TOI_DA + 1)
            if not noi_dung_anh or len(noi_dung_anh) > KICH_THUOC_ANH_TOI_DA:
                raise HTTPException(
                    status_code=413,
                    detail="Dung lượng ảnh phải lớn hơn 0 và không vượt quá 5 MB.",
                )
            if not nhan_dien_dinh_dang_anh(noi_dung_anh, file.content_type):
                raise HTTPException(
                    status_code=422,
                    detail="Chỉ chấp nhận ảnh định dạng JPG, PNG hoặc WebP.",
                )
            anh_cloudinary = await tai_anh_len_cloudinary(
                noi_dung_anh,
                thu_muc=f"tro_xanh/bao_cao_su_co/{nguoi_dung.ma_nguoi_dung}",
            )

        return await tao_phan_hoi_phong(
            phien,
            du_lieu.ma_hop_dong,
            nguoi_dung.ma_nguoi_dung,
            du_lieu.noi_dung,
            anh_cloudinary.url if anh_cloudinary else None,
        )
    except PermissionError as exc:
        await phien.rollback()
        if anh_cloudinary:
            await xoa_anh_cloudinary([anh_cloudinary.public_id])
        raise HTTPException(status_code=403, detail=str(exc)) from exc
    except Exception:
        await phien.rollback()
        if anh_cloudinary:
            await xoa_anh_cloudinary([anh_cloudinary.public_id])
        raise
    finally:
        if file is not None:
            await file.close()


@router.get("/nguoi-thue", response_model=list[PhanHoiPhongPhanHoi])
async def danh_sach_phan_hoi_nguoi_thue(
    phien: AsyncSession = Depends(lay_phien_csdl),
    nguoi_dung: NguoiDung = Depends(yeu_cau_vai_tro([VaiTro.TENANT])),
):
    return await lay_phan_hoi_cua_nguoi_thue(phien, nguoi_dung.ma_nguoi_dung)


@router.get("/chu-tro", response_model=list[PhanHoiPhongPhanHoi])
async def danh_sach_phan_hoi_chu_tro(
    phien: AsyncSession = Depends(lay_phien_csdl),
    nguoi_dung: NguoiDung = Depends(yeu_cau_vai_tro([VaiTro.LANDLORD])),
):
    return await lay_phan_hoi_cua_chu_tro(phien, nguoi_dung.ma_nguoi_dung)


@router.put(
    "/{ma_phan_hoi}/trang-thai", response_model=PhanHoiPhongPhanHoi
)
async def cap_nhat_phan_hoi_phong(
    ma_phan_hoi: int,
    trang_thai: TrangThaiPhanHoiPhong = Query(...),
    phien: AsyncSession = Depends(lay_phien_csdl),
    nguoi_dung: NguoiDung = Depends(yeu_cau_vai_tro([VaiTro.LANDLORD])),
):
    try:
        phan_hoi = await cap_nhat_trang_thai_phan_hoi(
            phien,
            ma_phan_hoi,
            nguoi_dung.ma_nguoi_dung,
            trang_thai.value,
        )
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    if phan_hoi is None:
        raise HTTPException(status_code=404, detail="Không tìm thấy phản hồi.")
    return phan_hoi
