import io
import pandas as pd
from fastapi import APIRouter, Depends, HTTPException, UploadFile, File
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from decimal import Decimal
from ung_dung.thao_tac.chi_phi import lay_chi_phi_cua_nguoi_thue, danh_dau_thanh_toan
from ung_dung.api.phu_thuoc import yeu_cau_vai_tro
from ung_dung.co_so_du_lieu.ket_noi import lay_phien_csdl
from ung_dung.co_so_du_lieu.luoc_do import TaoChiPhiYeuCau, ChiPhiPhanHoi
from ung_dung.co_so_du_lieu.mo_hinh import NguoiDung, VaiTro, ChiPhi, HopDong, Phong
from ung_dung.thao_tac.chi_phi import tao_chi_phi, lay_tat_ca_chi_phi_cua_chu_tro

router = APIRouter(prefix="/chi-phi", tags=["Chi phí"])


# API 1: Tạo hóa đơn bằng nhập tay
@router.post("/", response_model=ChiPhiPhanHoi)
async def tao_hoa_don(
    du_lieu: TaoChiPhiYeuCau,
    phien: AsyncSession = Depends(lay_phien_csdl),
    nguoi_dung: NguoiDung = Depends(yeu_cau_vai_tro([VaiTro.LANDLORD])),
):
    try:
        if du_lieu.thang_tinh_phi.day != 1:
            raise HTTPException(
                status_code=400, detail="Ngày tính phí phải là ngày mùng 1 của tháng!"
            )
        return await tao_chi_phi(phien, du_lieu, nguoi_dung.ma_nguoi_dung)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


# API 2: Tạo hóa đơn hàng loạt bằng file Excel
@router.post("/upload-excel")
async def upload_hoa_don_excel(
    file: UploadFile = File(...),
    phien: AsyncSession = Depends(lay_phien_csdl),
    nguoi_dung: NguoiDung = Depends(yeu_cau_vai_tro([VaiTro.LANDLORD])),
):
    if not file.filename.endswith((".xlsx", ".xls")):
        raise HTTPException(
            status_code=400, detail="Vui lòng upload file Excel (.xlsx)"
        )

    try:
        contents = await file.read()
        df = pd.read_excel(io.BytesIO(contents))

        required_cols = [
            "ma_hop_dong",
            "thang_tinh_phi",
            "tien_phong",
            "tien_dien",
            "tien_nuoc",
            "phi_khac",
        ]
        for col in required_cols:
            if col not in df.columns:
                raise HTTPException(
                    status_code=400, detail=f"Thiếu cột '{col}' trong file Excel"
                )

        thanh_cong = 0
        loi = []

        for index, row in df.iterrows():
            ma_hop_dong = int(row["ma_hop_dong"])
            thang_tinh_phi = pd.to_datetime(row["thang_tinh_phi"]).date()

            if thang_tinh_phi.day != 1:
                loi.append(f"Dòng {index + 2}: Ngày phải là mùng 1 (bỏ qua)")
                continue

            check_hd = await phien.execute(
                select(HopDong)
                .join(Phong, HopDong.ma_phong == Phong.ma_phong)
                .where(
                    HopDong.ma_hop_dong == ma_hop_dong,
                    Phong.ma_chu_tro == nguoi_dung.ma_nguoi_dung,
                )
            )
            if not check_hd.scalar_one_or_none():
                loi.append(
                    f"Dòng {index + 2}: HĐ #{ma_hop_dong} không tồn tại hoặc không thuộc quyền quản lý của bạn (bỏ qua)"
                )
                continue

            check_trung = await phien.execute(
                select(ChiPhi).where(
                    ChiPhi.ma_hop_dong == ma_hop_dong,
                    ChiPhi.thang_tinh_phi == thang_tinh_phi,
                )
            )
            if check_trung.scalar_one_or_none():
                loi.append(
                    f"Dòng {index + 2}: HĐ #{ma_hop_dong} đã có hóa đơn tháng này (bỏ qua)"
                )
                continue

            # Xử lý giá trị NaN của Pandas (nếu ô Excel bị trống)
            def get_val(col_name):
                val = row[col_name]
                return Decimal(0) if pd.isna(val) else Decimal(str(val))

            tien_phong = get_val("tien_phong")
            tien_dien = get_val("tien_dien")
            tien_nuoc = get_val("tien_nuoc")
            phi_khac = get_val("phi_khac")

            if tien_phong <= 0 or tien_dien < 0 or tien_nuoc < 0 or phi_khac < 0:
                loi.append(
                    f"Dòng {index + 2}: Tiền phòng phải > 0 và các khoản phí khác >= 0 (bỏ qua)"
                )
                continue

            chi_phi_moi = ChiPhi(
                ma_hop_dong=ma_hop_dong,
                thang_tinh_phi=thang_tinh_phi,
                tien_phong=tien_phong,
                tien_dien=tien_dien,
                tien_nuoc=tien_nuoc,
                phi_khac=phi_khac,
            )
            phien.add(chi_phi_moi)
            thanh_cong += 1

        await phien.commit()
        return {
            "thong_bao": f"Xử lý thành công {thanh_cong} hóa đơn.",
            "cac_dong_bi_loi": loi,
        }

    except Exception as e:
        await phien.rollback()
        raise HTTPException(status_code=500, detail=f"Lỗi xử lý file: {str(e)}")


# API 3: Lấy danh sách hóa đơn
@router.get("/chu-tro", response_model=list[ChiPhiPhanHoi])
async def lay_hoa_don_cua_toi(
    phien: AsyncSession = Depends(lay_phien_csdl),
    nguoi_dung: NguoiDung = Depends(yeu_cau_vai_tro([VaiTro.LANDLORD])),
):
    return await lay_tat_ca_chi_phi_cua_chu_tro(phien, nguoi_dung.ma_nguoi_dung)


@router.get("/nguoi-thue", response_model=list[ChiPhiPhanHoi])
async def lay_hoa_don_cua_nguoi_thue(
    phien: AsyncSession = Depends(lay_phien_csdl),
    nguoi_dung: NguoiDung = Depends(yeu_cau_vai_tro([VaiTro.TENANT])),
):
    return await lay_chi_phi_cua_nguoi_thue(phien, nguoi_dung.ma_nguoi_dung)


@router.put("/{ma_chi_phi}/thanh-toan", response_model=ChiPhiPhanHoi)
async def thanh_toan_hoa_don(
    ma_chi_phi: int,
    phien: AsyncSession = Depends(lay_phien_csdl),
    nguoi_dung: NguoiDung = Depends(yeu_cau_vai_tro([VaiTro.LANDLORD])),
):
    chi_phi = await danh_dau_thanh_toan(phien, ma_chi_phi, nguoi_dung.ma_nguoi_dung)
    if not chi_phi:
        raise HTTPException(status_code=404, detail="Không tìm thấy hóa đơn")
    return chi_phi
