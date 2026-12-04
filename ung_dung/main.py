from contextlib import asynccontextmanager
from pathlib import Path
from fastapi import FastAPI, Request
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from fastapi.responses import HTMLResponse, RedirectResponse
from sqlalchemy import text
from ung_dung.co_so_du_lieu.ket_noi import PhienLamViec, engine
from ung_dung.thao_tac.danh_muc import dong_bo_khu_vuc_da_nang
from ung_dung.api.tuyen.phong import router as router_phong
from ung_dung.api.tuyen.danh_muc import router as router_danh_muc
from ung_dung.api.tuyen.xac_thuc import router as router_xac_thuc
from ung_dung.api.tuyen.dat_lich import router as router_dat_lich
from ung_dung.api.tuyen.hop_dong import router as router_hop_dong
from ung_dung.api.tuyen.chi_phi import router as router_chi_phi
from ung_dung.api.tuyen.quan_tri import router as router_quan_tri
from ung_dung.api.tuyen.yeu_thich import router as router_yeu_thich
from ung_dung.api.tuyen.danh_gia import router as router_danh_gia
from ung_dung.api.tuyen.thong_ke import router as router_thong_ke

@asynccontextmanager
async def lifespan(app: FastAPI):
    try:
        async with engine.begin() as conn:
            await conn.execute(
                text(
                    "ALTER TABLE nguoi_dung "
                    "ADD COLUMN IF NOT EXISTS dia_chi_nha_tro VARCHAR(255);"
                )
            )
            await conn.execute(
                text(
                    "ALTER TYPE trang_thai_dat_lich_enum "
                    "ADD VALUE IF NOT EXISTS 'CANCELLED';"
                )
            )
        async with PhienLamViec() as phien:
            await dong_bo_khu_vuc_da_nang(phien)
    except Exception as exc:
        print(f"[startup] Không thể đồng bộ schema CSDL: {exc}")
    yield


ung_dung = FastAPI(
    title="Hệ thống quản lý phòng trọ",
    version="1.0.0",
    lifespan=lifespan,
)

# Cấu hình thư mục tài nguyên tĩnh và giao diện
THU_MUC_TAI_NGUYEN = Path(__file__).resolve().parents[1] / "tai_nguyen"
ung_dung.mount(
    "/tai-nguyen", StaticFiles(directory=THU_MUC_TAI_NGUYEN), name="tai_nguyen"
)
giao_dien = Jinja2Templates(directory="giao_dien")

# Gắn các router API
ung_dung.include_router(router_yeu_thich)
ung_dung.include_router(router_quan_tri)
ung_dung.include_router(router_dat_lich)
ung_dung.include_router(router_chi_phi)
ung_dung.include_router(router_phong)
ung_dung.include_router(router_danh_muc)
ung_dung.include_router(router_xac_thuc)
ung_dung.include_router(router_hop_dong)
ung_dung.include_router(router_danh_gia)
ung_dung.include_router(router_thong_ke)

# --- CÁC ROUTE GIAO DIỆN ---


@ung_dung.get("/phong-yeu-thich", response_class=HTMLResponse)
async def view_phong_yeu_thich(request: Request):
    return giao_dien.TemplateResponse(
        request=request, name="phong_yeu_thich.html", context={}
    )


@ung_dung.get("/quan-ly-phong", response_class=HTMLResponse)
async def giao_dien_quan_ly_phong(request: Request):
    return giao_dien.TemplateResponse(
        request=request, name="quan_ly_phong.html", context={}
    )


@ung_dung.get("/", response_class=HTMLResponse)
async def trang_chu():
    # Chuyển hướng về trang Tìm phòng thay vì Đăng nhập
    return RedirectResponse(url="/tim-phong")


@ung_dung.get("/dang-nhap", response_class=HTMLResponse)
async def giao_dien_dang_nhap(request: Request):
    return giao_dien.TemplateResponse(
        request=request, name="dang_nhap.html", context={}
    )


@ung_dung.get("/dang-ky", response_class=HTMLResponse)
async def giao_dien_dang_ky(request: Request):
    return giao_dien.TemplateResponse(request=request, name="dang_ky.html", context={})


# THÊM ROUTE NÀY:
@ung_dung.get("/dashboard", response_class=HTMLResponse)
async def giao_dien_dashboard(request: Request):
    return giao_dien.TemplateResponse(
        request=request, name="dashboard.html", context={}
    )


@ung_dung.get("/admin-duyet-tin", response_class=HTMLResponse)
async def giao_dien_admin_duyet_tin(request: Request):
    return giao_dien.TemplateResponse(
        request=request, name="admin_duyet_tin.html", context={}
    )


@ung_dung.get("/tim-phong", response_class=HTMLResponse)
async def giao_dien_tim_phong(request: Request):
    return giao_dien.TemplateResponse(
        request=request, name="tim_phong.html", context={}
    )


@ung_dung.get("/quan-ly-lich-hen", response_class=HTMLResponse)
async def giao_dien_quan_ly_lich_hen(request: Request):
    return giao_dien.TemplateResponse(
        request=request, name="quan_ly_lich_hen.html", context={}
    )


@ung_dung.get("/lich-hen-cua-toi", response_class=HTMLResponse)
async def giao_dien_lich_hen(request: Request):
    return giao_dien.TemplateResponse(
        request=request, name="lich_hen_cua_toi.html", context={}
    )


@ung_dung.get("/quan-ly-hop-dong", response_class=HTMLResponse)
async def giao_dien_hop_dong(request: Request):
    return giao_dien.TemplateResponse(
        request=request, name="quan_ly_hop_dong.html", context={}
    )


@ung_dung.get("/hop-dong-cua-toi", response_class=HTMLResponse)
async def giao_dien_hop_dong_cua_toi(request: Request):
    return giao_dien.TemplateResponse(
        request=request, name="hop_dong_cua_toi.html", context={}
    )


@ung_dung.get("/quan-ly-chi-phi", response_class=HTMLResponse)
async def giao_dien_chi_phi(request: Request):
    return giao_dien.TemplateResponse(
        request=request, name="quan_ly_chi_phi.html", context={}
    )


@ung_dung.get("/hoa-don-cua-toi", response_class=HTMLResponse)
async def giao_dien_hoa_don(request: Request):
    return giao_dien.TemplateResponse(
        request=request, name="hoa_don_cua_toi.html", context={}
    )


@ung_dung.get("/ho-so-ca-nhan", response_class=HTMLResponse)
async def giao_dien_ho_so(request: Request):
    return giao_dien.TemplateResponse(
        request=request, name="ho_so_ca_nhan.html", context={}
    )


@ung_dung.get("/phong-chi-tiet/{ma_phong}", response_class=HTMLResponse)
async def view_chi_tiet_phong(request: Request, ma_phong: int):
    return giao_dien.TemplateResponse(
        request=request, name="chi_tiet_phong.html", context={"ma_phong": ma_phong}
    )


@ung_dung.get("/doi-mat-khau", response_class=HTMLResponse)
async def view_doi_mat_khau(request: Request):
    return giao_dien.TemplateResponse(
        request=request, name="doi_mat_khau.html", context={}
    )


@ung_dung.get("/admin-quan-ly-danh-gia", response_class=HTMLResponse)
async def view_admin_danh_gia(request: Request):
    return giao_dien.TemplateResponse(
        request=request, name="admin_quan_ly_danh_gia.html", context={}
    )


@ung_dung.get("/admin-thong-ke", response_class=HTMLResponse)
async def view_admin_thong_ke(request: Request):
    return giao_dien.TemplateResponse(
        request=request, name="admin_thong_ke.html", context={}
    )


@ung_dung.get("/admin-quan-ly-danh-muc", response_class=HTMLResponse)
async def view_admin_danh_muc(request: Request):
    return giao_dien.TemplateResponse(
        request=request, name="admin_quan_ly_danh_muc.html", context={}
    )
