from contextlib import asynccontextmanager
import asyncio
from datetime import date
from pathlib import Path
from fastapi import FastAPI, Request
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from fastapi.responses import HTMLResponse
from sqlalchemy import select, text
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
from ung_dung.api.tuyen.phan_hoi import router as router_phan_hoi
from ung_dung.api.tuyen.cskh import router as router_cskh


async def het_han_hop_dong(phien) -> None:
    from ung_dung.co_so_du_lieu.mo_hinh import HopDong, TrangThaiHopDong
    from ung_dung.thao_tac.hop_dong import dong_bo_trang_thai_phong
    from ung_dung.co_so_du_lieu.mo_hinh import Phong

    ket_qua = await phien.execute(
        select(HopDong).where(
            HopDong.trang_thai == TrangThaiHopDong.ACTIVE,
            HopDong.ngay_ket_thuc.is_not(None),
            HopDong.ngay_ket_thuc < date.today(),
        )
    )
    hop_dong_het_han = list(ket_qua.scalars().all())
    phong_ids = {hop_dong.ma_phong for hop_dong in hop_dong_het_han}
    if not phong_ids:
        return
    for hop_dong in hop_dong_het_han:
        hop_dong.trang_thai = TrangThaiHopDong.ENDED
    await phien.flush()
    ket_qua_phong = await phien.execute(
        select(Phong).where(Phong.ma_phong.in_(phong_ids))
    )
    for phong in ket_qua_phong.scalars().all():
        await dong_bo_trang_thai_phong(phien, phong)
    await phien.commit()


async def vong_lap_het_han_hop_dong() -> None:
    while True:
        try:
            async with PhienLamViec() as phien:
                await het_han_hop_dong(phien)
        except asyncio.CancelledError:
            raise
        except Exception as exc:
            print(f"[contract-expiry] Không thể xử lý hợp đồng hết hạn: {exc}")
        await asyncio.sleep(3600)

@asynccontextmanager
async def lifespan(app: FastAPI):
    task_het_han = asyncio.create_task(vong_lap_het_han_hop_dong())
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
                    "ALTER TABLE phong "
                    "ADD COLUMN IF NOT EXISTS ten_phong VARCHAR(200) NOT NULL DEFAULT '';"
                )
            )
            await conn.execute(
                text("UPDATE phong SET ten_phong = tieu_de WHERE ten_phong = '';")
            )
            await conn.execute(
                text(
                    "ALTER TABLE anh_phong "
                    "ADD COLUMN IF NOT EXISTS public_id VARCHAR(255);"
                )
            )
            await conn.execute(
                text(
                    "ALTER TABLE dat_lich "
                    "ADD COLUMN IF NOT EXISTS ma_tra_cuu VARCHAR(32);"
                )
            )
            await conn.execute(
                text(
                    """
                    UPDATE dat_lich
                    SET ma_tra_cuu = substr(
                        md5(random()::text || ma_dat_lich::text),
                        1,
                        32
                    )
                    WHERE ma_tra_cuu IS NULL;
                    """
                )
            )
            await conn.execute(
                text(
                    """
                    WITH trung AS (
                        SELECT ma_dat_lich,
                               ROW_NUMBER() OVER (
                                   PARTITION BY ma_phong, ngay_hen, sdt_lien_he
                                   ORDER BY ngay_tao DESC, ma_dat_lich DESC
                               ) AS stt
                        FROM dat_lich
                        WHERE trang_thai IN ('PENDING', 'CONFIRMED')
                    )
                    UPDATE dat_lich
                    SET trang_thai = 'REJECTED'
                    FROM trung
                    WHERE dat_lich.ma_dat_lich = trung.ma_dat_lich
                      AND trung.stt > 1;
                    """
                )
            )
            await conn.execute(
                text(
                    """
                    CREATE UNIQUE INDEX IF NOT EXISTS uq_dat_lich_khong_trung
                    ON dat_lich (ma_phong, ngay_hen, sdt_lien_he)
                    WHERE trang_thai IN ('PENDING', 'CONFIRMED');
                    """
                )
            )
            await conn.execute(
                text(
                    """
                    WITH phuong_an AS (
                        SELECT ma_phong,
                               ROW_NUMBER() OVER (
                                   PARTITION BY ma_chu_tro, lower(btrim(ten_phong))
                                   ORDER BY ma_phong
                               ) AS stt
                        FROM phong
                    )
                    UPDATE phong
                    SET ten_phong = btrim(ten_phong) || ' #' || phong.ma_phong
                    FROM phuong_an
                    WHERE phong.ma_phong = phuong_an.ma_phong
                      AND phuong_an.stt > 1;
                    """
                )
            )
            await conn.execute(
                text(
                    "CREATE UNIQUE INDEX IF NOT EXISTS uq_phong_chu_tro_ten "
                    "ON phong (ma_chu_tro, lower(btrim(ten_phong)));"
                )
            )
            await conn.execute(
                text(
                    "ALTER TYPE trang_thai_dat_lich_enum "
                    "ADD VALUE IF NOT EXISTS 'CANCELLED';"
                )
            )
            await conn.execute(
                text(
                    "ALTER TABLE chi_phi "
                    "ADD COLUMN IF NOT EXISTS trang_thai_thanh_toan "
                    "VARCHAR(24) NOT NULL DEFAULT 'UNPAID';"
                )
            )
            await conn.execute(
                text(
                    """
                    DO $$
                    BEGIN
                        IF NOT EXISTS (
                            SELECT 1 FROM pg_type
                            WHERE typname = 'trang_thai_thanh_toan_enum'
                        ) THEN
                            CREATE TYPE trang_thai_thanh_toan_enum AS ENUM
                                ('UNPAID', 'PENDING_CONFIRMATION', 'PAID');
                        END IF;
                    END $$;
                    """
                )
            )
            await conn.execute(
                text(
                    """
                    DO $$
                    BEGIN
                        IF EXISTS (
                            SELECT 1
                            FROM information_schema.columns
                            WHERE table_schema = current_schema()
                              AND table_name = 'chi_phi'
                              AND column_name = 'trang_thai_thanh_toan'
                              AND data_type IN ('character varying', 'text')
                        ) THEN
                            ALTER TABLE chi_phi
                            ALTER COLUMN trang_thai_thanh_toan DROP DEFAULT,
                            ALTER COLUMN trang_thai_thanh_toan
                                TYPE trang_thai_thanh_toan_enum
                                USING upper(trim(trang_thai_thanh_toan))::trang_thai_thanh_toan_enum,
                            ALTER COLUMN trang_thai_thanh_toan
                                SET DEFAULT 'UNPAID';
                        END IF;
                    END $$;
                    """
                )
            )
            await conn.execute(
                text(
                    """
                    CREATE TABLE IF NOT EXISTS phan_hoi_phong (
                        ma_phan_hoi BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
                        ma_hop_dong BIGINT NOT NULL
                            REFERENCES hop_dong(ma_hop_dong),
                        noi_dung TEXT NOT NULL,
                        duong_dan_anh VARCHAR(512),
                        trang_thai VARCHAR(24) NOT NULL DEFAULT 'NEW',
                        ngay_tao TIMESTAMP NOT NULL DEFAULT now(),
                        ngay_cap_nhat TIMESTAMP NOT NULL DEFAULT now()
                    );
                    """
                )
            )
            await conn.execute(
                text(
                    "ALTER TABLE phan_hoi_phong "
                    "ADD COLUMN IF NOT EXISTS ma_hop_dong BIGINT "
                    "REFERENCES hop_dong(ma_hop_dong);"
                )
            )
            await conn.execute(
                text(
                    "ALTER TABLE phan_hoi_phong "
                    "ADD COLUMN IF NOT EXISTS noi_dung TEXT;"
                )
            )
            await conn.execute(
                text(
                    "ALTER TABLE phan_hoi_phong "
                    "ADD COLUMN IF NOT EXISTS duong_dan_anh VARCHAR(512);"
                )
            )
            await conn.execute(
                text(
                    "ALTER TABLE phan_hoi_phong "
                    "ADD COLUMN IF NOT EXISTS trang_thai "
                    "VARCHAR(24) NOT NULL DEFAULT 'NEW';"
                )
            )
            await conn.execute(
                text(
                    "ALTER TABLE phan_hoi_phong "
                    "ADD COLUMN IF NOT EXISTS ngay_tao "
                    "TIMESTAMP NOT NULL DEFAULT now();"
                )
            )
            await conn.execute(
                text(
                    "ALTER TABLE phan_hoi_phong "
                    "ADD COLUMN IF NOT EXISTS ngay_cap_nhat "
                    "TIMESTAMP NOT NULL DEFAULT now();"
                )
            )
            await conn.execute(
                text(
                    """
                    DO $$
                    BEGIN
                        IF EXISTS (
                            SELECT 1 FROM information_schema.columns
                            WHERE table_schema = current_schema()
                              AND table_name = 'phan_hoi_phong'
                              AND column_name = 'ma_phong'
                        ) THEN
                            ALTER TABLE phan_hoi_phong
                                ALTER COLUMN ma_phong DROP NOT NULL;
                        END IF;
                        IF EXISTS (
                            SELECT 1 FROM information_schema.columns
                            WHERE table_schema = current_schema()
                              AND table_name = 'phan_hoi_phong'
                              AND column_name = 'ma_nguoi_gui'
                        ) THEN
                            ALTER TABLE phan_hoi_phong
                                ALTER COLUMN ma_nguoi_gui DROP NOT NULL;
                        END IF;
                    END $$;
                    """
                )
            )
            await conn.execute(
                text(
                    "CREATE INDEX IF NOT EXISTS idx_phan_hoi_phong_hop_dong "
                    "ON phan_hoi_phong (ma_hop_dong);"
                )
            )
            await conn.execute(
                text(
                    "CREATE INDEX IF NOT EXISTS idx_phan_hoi_phong_trang_thai "
                    "ON phan_hoi_phong (trang_thai, ngay_tao);"
                )
            )
            await conn.execute(
                text(
                    """
                    CREATE TABLE IF NOT EXISTS cskh_cuoc_tro_chuyen (
                        ma_cuoc_tro_chuyen BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
                        ma_nguoi_dung BIGINT NOT NULL
                            REFERENCES nguoi_dung(ma_nguoi_dung),
                        tieu_de VARCHAR(120) NOT NULL,
                        ngay_tao TIMESTAMP NOT NULL DEFAULT now(),
                        ngay_cap_nhat TIMESTAMP NOT NULL DEFAULT now()
                    );
                    """
                )
            )
            await conn.execute(
                text(
                    """
                    CREATE TABLE IF NOT EXISTS cskh_tin_nhan (
                        ma_tin_nhan BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
                        ma_cuoc_tro_chuyen BIGINT NOT NULL
                            REFERENCES cskh_cuoc_tro_chuyen(ma_cuoc_tro_chuyen)
                            ON DELETE CASCADE,
                        ma_nguoi_gui BIGINT NOT NULL
                            REFERENCES nguoi_dung(ma_nguoi_dung),
                        vai_tro_nguoi_gui vai_tro_enum NOT NULL,
                        noi_dung TEXT NOT NULL DEFAULT '',
                        tep_url VARCHAR(1024),
                        ten_tep VARCHAR(255),
                        loai_tep VARCHAR(100),
                        kich_thuoc_tep INTEGER,
                        ngay_tao TIMESTAMP NOT NULL DEFAULT now()
                    );
                    """
                )
            )
            await conn.execute(
                text(
                    "CREATE INDEX IF NOT EXISTS idx_cskh_cuoc_tro_chuyen_nguoi_dung "
                    "ON cskh_cuoc_tro_chuyen (ma_nguoi_dung);"
                )
            )
            await conn.execute(
                text(
                    "CREATE INDEX IF NOT EXISTS idx_cskh_cuoc_tro_chuyen_cap_nhat "
                    "ON cskh_cuoc_tro_chuyen (ngay_cap_nhat);"
                )
            )
            await conn.execute(
                text(
                    "CREATE INDEX IF NOT EXISTS idx_cskh_tin_nhan_cuoc_tro_chuyen "
                    "ON cskh_tin_nhan (ma_cuoc_tro_chuyen, ma_tin_nhan);"
                )
            )
        async with PhienLamViec() as phien:
            await dong_bo_khu_vuc_da_nang(phien)
            try:
                from ung_dung.co_so_du_lieu.mo_hinh import NguoiDung
                from ung_dung.thao_tac.nguoi_dung import luu_tru_cccd_bao_mat

                ket_qua = await phien.execute(
                    select(NguoiDung).where(NguoiDung.cccd_ma_hoa.is_not(None))
                )
                for nguoi_dung in ket_qua.scalars().all():
                    gia_tri = nguoi_dung.cccd_ma_hoa or ""
                    if len(gia_tri) != 69 or gia_tri[64] != ":":
                        nguoi_dung.cccd_ma_hoa = luu_tru_cccd_bao_mat(gia_tri)
                await phien.commit()
            except Exception as exc:
                print(f"[startup] Không thể bảo mật dữ liệu CCCD cũ: {exc}")
    except Exception as exc:
        print(f"[startup] Không thể đồng bộ schema CSDL: {exc}")
    try:
        yield
    finally:
        task_het_han.cancel()
        try:
            await task_het_han
        except asyncio.CancelledError:
            pass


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
ung_dung.include_router(router_phan_hoi)
ung_dung.include_router(router_cskh)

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
async def trang_chu(request: Request):
    return giao_dien.TemplateResponse(
        request=request, name="tim_phong.html", context={}
    )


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


@ung_dung.get("/admin-quan-ly-phong", response_class=HTMLResponse)
async def giao_dien_admin_quan_ly_phong(request: Request):
    return giao_dien.TemplateResponse(
        request=request, name="admin_quan_ly_phong.html", context={}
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


@ung_dung.get("/phong-cua-toi", response_class=HTMLResponse)
async def giao_dien_phong_cua_toi(request: Request):
    return giao_dien.TemplateResponse(
        request=request, name="phong_cua_toi.html", context={}
    )


@ung_dung.get("/phan-hoi-cua-toi", response_class=HTMLResponse)
async def giao_dien_phan_hoi_cua_toi(request: Request):
    return giao_dien.TemplateResponse(
        request=request, name="phan_hoi_cua_toi.html", context={}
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


@ung_dung.get("/quan-ly-tai-khoan", response_class=HTMLResponse)
async def view_quan_ly_tai_khoan(request: Request):
    return giao_dien.TemplateResponse(
        request=request, name="quan_ly_tai_khoan.html", context={}
    )


@ung_dung.get("/quan-ly-phan-hoi", response_class=HTMLResponse)
async def view_quan_ly_phan_hoi(request: Request):
    return giao_dien.TemplateResponse(
        request=request, name="quan_ly_phan_hoi.html", context={}
    )


@ung_dung.get("/cskh", response_class=HTMLResponse)
async def view_cskh(request: Request):
    return giao_dien.TemplateResponse(request=request, name="cskh.html", context={})


@ung_dung.get("/admin-cskh", response_class=HTMLResponse)
async def view_admin_cskh(request: Request):
    return giao_dien.TemplateResponse(
        request=request, name="admin_cskh.html", context={}
    )
