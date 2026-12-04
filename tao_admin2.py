import asyncio
from sqlalchemy import select
from ung_dung.co_so_du_lieu.ket_noi import PhienLamViec
from ung_dung.co_so_du_lieu.mo_hinh import NguoiDung, VaiTro
from ung_dung.loi.bao_mat import bam_mat_khau


async def tao_admin_moi():
    async with PhienLamViec() as phien:
        # Kiểm tra xem đã tồn tại chưa
        ket_qua = await phien.execute(
            select(NguoiDung).where(NguoiDung.ten_dang_nhap == "admin2")
        )
        if ket_qua.scalar_one_or_none():
            print("Tài khoản 'admin2' đã tồn tại trong Database!")
            return

        # Tạo mới
        admin_moi = NguoiDung(
            ten_dang_nhap="admin2",
            mat_khau_hash=bam_mat_khau("123456"),  # Băm mật khẩu tự động
            ho_ten="Quản Trị Viên Cấp 2",
            email="admin2@troxanh.com",
            so_dien_thoai="0900000004",
            vai_tro=VaiTro.ADMIN,
        )
        phien.add(admin_moi)
        await phien.commit()

        print("✅ Đã tạo thành công tài khoản admin2!")
        print("👉 Tên đăng nhập: admin2")
        print("👉 Mật khẩu: 123456")


if __name__ == "__main__":
    asyncio.run(tao_admin_moi())
