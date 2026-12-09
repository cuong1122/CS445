CS445 van de nghiem trong
 · TXT
CS445 - HE THONG QUAN LY PHONG TRO
CAC VAN DE NGHIEM TRONG VA GIAI PHAP FIX
==========================================================================
Pham vi: doc code backend (ung_dung/api, ung_dung/thao_tac, mo_hinh, loi).
Chua doc ky frontend va test.
 
--------------------------------------------------------------------------
1. TAI KHOAN BI KHOA VAN DUNG DUOC TOKEN
--------------------------------------------------------------------------
Vi tri : ung_dung/api/phu_thuoc.py
         (lay_nguoi_dung_hien_tai, lay_nguoi_dung_tuy_chon)
Van de : Chi luc dang nhap moi chan trang_thai BLOCKED/DELETED. JWT da cap
         van hop le toi 30 phut (thoi_gian_het_han_token), trong thoi gian
         do tai khoan bi khoa van goi duoc moi API (dang tin, tao hop dong...).
Giai phap:
  # lay_nguoi_dung_hien_tai
  nguoi_dung = await lay_nguoi_dung_theo_ma(phien, int(du_lieu["sub"]))
  if nguoi_dung is None or nguoi_dung.trang_thai != TrangThaiNguoiDung.ACTIVE:
      raise loi_xac_thuc
 
  # lay_nguoi_dung_tuy_chon: tuong tu, tra None neu khong ACTIVE
  (import TrangThaiNguoiDung tu mo_hinh)
Nang cao (tuy chon): them cot token_version vao nguoi_dung, dua vao JWT;
  doi mat khau / khoa tai khoan thi tang token_version de huy token cu.
 
--------------------------------------------------------------------------
2. /phong/them-phong BO QUA BUOC ADMIN DUYET
--------------------------------------------------------------------------
Vi tri : ung_dung/api/tuyen/phong.py (them_phong)
         giao_dien/quan_ly_phong.html dong ~413 (loaiThaoTac == THEM_PHONG)
Van de : Endpoint tao phong voi trang_thai_tin_dang = APPROVED ngay. Frontend
         co dung (them phong vao khu tro), nen day la tinh nang chu dich, nhung
         bat ky chu tro moi nao cung tu goi duoc de dang tin khong qua kiem
         duyet. Luong duyet cua Admin tro thanh tuy chon.
Giai phap (giu duoc tinh nang, dong lo hong):
  Chi cho duyet thang khi chu tro da co it nhat 1 phong APPROVED:
  async def them_phong(...):
      da_co_tin_duyet = await phien.scalar(
          select(func.count(Phong.ma_phong)).where(
              Phong.ma_chu_tro == nguoi_dung.ma_nguoi_dung,
              Phong.trang_thai_tin_dang == TrangThaiTinDang.APPROVED))
      trang_thai = (TrangThaiTinDang.APPROVED if da_co_tin_duyet
                    else TrangThaiTinDang.PENDING)
      return await tao_phong_moi(phien, du_lieu, nguoi_dung.ma_nguoi_dung,
                                 trang_thai)
  Chat hon: yeu cau dia_chi trung voi mot phong da APPROVED cua chinh chu tro.
 
--------------------------------------------------------------------------
3. PHONG GHEP: RENTED NGAY TU NGUOI DAU TIEN
--------------------------------------------------------------------------
Vi tri : ung_dung/thao_tac/hop_dong.py (tao_hop_dong,
         cap_nhat_trang_thai_hop_dong), thao_tac/phong.py (tim_kiem_phong),
         thao_tac/dat_lich.py (tao_dat_lich)
Van de : tao_hop_dong luon dat phong RENTED. Phong so_nguoi_toi_da = 3 moi co
         1 nguoi da bien khoi tim kiem (loc AVAILABLE) va khong dat lich xem
         duoc ("Phong nay hien da duoc cho thue"), du code van cho them hop
         dong toi khi du 3 nguoi.
Giai phap:
  # tao_hop_dong
  phien.add(hop_dong_moi)
  await phien.flush()
  if so_nguoi_hien_tai + 1 >= so_nguoi_toi_da:
      phong.trang_thai_phong = TrangThaiPhong.RENTED
  # chua du nguoi -> giu AVAILABLE
 
  # cap_nhat_trang_thai_hop_dong (sau khi doi trang thai hop dong)
  con_lai = (SELECT count HD ACTIVE cua phong, tru hop dong vua doi)
  so_toi_da = phong.so_nguoi_toi_da or 1
  phong.trang_thai_phong = (RENTED if con_lai >= so_toi_da else AVAILABLE)
 
  # cap_nhat_phong: khi sua so_nguoi_toi_da, tinh lai trang thai tuong tu.
  Nen gom thanh 1 ham dung chung: dong_bo_trang_thai_phong(phien, phong).
 
--------------------------------------------------------------------------
4. HOP DONG QUA HAN KHONG TU KET THUC
--------------------------------------------------------------------------
Vi tri : toan bo luong hop dong (khong co job nen)
Van de : Khong thay co che chuyen ACTIVE -> ENDED khi qua ngay_ket_thuc. Hop
         dong het han van giu phong RENTED, chiem cho, va chan nguoi thue ky
         hop dong moi ("dang co hop dong hieu luc").
Giai phap: tac vu nen chay dinh ky trong lifespan (main.py):
  async def het_han_hop_dong(phien):
      hom_nay = date.today()
      ds = (await phien.execute(select(HopDong).where(
              HopDong.trang_thai == TrangThaiHopDong.ACTIVE,
              HopDong.ngay_ket_thuc < hom_nay))).scalars().all()
      for hd in ds:
          hd.trang_thai = TrangThaiHopDong.ENDED
      await phien.flush()
      # voi moi phong bi anh huong: dong_bo_trang_thai_phong (muc 3)
      await phien.commit()
 
  async def vong_lap_het_han():
      while True:
          async with PhienLamViec() as phien:
              await het_han_hop_dong(phien)
          await asyncio.sleep(3600)
 
  # trong lifespan: asyncio.create_task(vong_lap_het_han())
  Luu y: lam cung muc 1 cua file logic nghiep vu (lap hoa don cho HD ENDED)
  de khong mat hoa don thang cuoi.
 
--------------------------------------------------------------------------
5. CCCD LUU PLAINTEXT DU CO TEN "cccd_ma_hoa"
--------------------------------------------------------------------------
Vi tri : ung_dung/thao_tac/nguoi_dung.py (tao_nguoi_dung_moi)
Van de : cccd_ma_hoa = du_lieu.so_cccd.strip() -> luu so CCCD thang vao DB.
         Ten cot gay hieu nham la da ma hoa. Day la du lieu ca nhan nhay cam.
Giai phap:
  - Neu can doc lai: ma hoa doi xung bang cryptography.Fernet, khoa luu trong
    .env (khoa_ma_hoa), them vao CauHinh:
      from cryptography.fernet import Fernet
      f = Fernet(cau_hinh.khoa_ma_hoa)
      cccd_ma_hoa = f.encrypt(so_cccd.strip().encode()).decode()
  - Neu chi can doi chieu/chong trung: luu hash (HMAC-SHA256 voi khoa rieng)
    va 4 so cuoi de hien thi, khong luu so goc.
  - Neu khong dung vao dau: bo thu thap.
  - Migrate du lieu cu: doc cac dong dang plaintext, ma hoa lai mot lan.
  - Them `cryptography` vao requirements.txt (python-jose[cryptography] da
    keo san, nhung nen khai bao ro).
 
--------------------------------------------------------------------------

==========================================================================
THU TU UU TIEN FIX DE XUAT: 1 -> 2 -> 3 -> 4 -> 5
