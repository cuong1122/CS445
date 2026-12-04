import asyncio
from sqlalchemy import select
from ung_dung.co_so_du_lieu.ket_noi import PhienLamViec
from ung_dung.co_so_du_lieu.mo_hinh import NguoiDung, VaiTro
from ung_dung.loi.bao_mat import bam_mat_khau


async def tao_chu_tro_moi():
    async with PhienLamViec() as phien:
        # Kiểm tra xem đã tồn tại chưa
        ket_qua = await phien.execute(
            select(NguoiDung).where(NguoiDung.ten_dang_nhap == "chutro2")
        )
        if ket_qua.scalar_one_or_none():
            print("Tài khoản 'chutro2' đã tồn tại trong Database!")
            return

        # Tạo mới
        chu_tro_moi = NguoiDung(
            ten_dang_nhap="chutro2",
            mat_khau_hash=bam_mat_khau("123456"),
            ho_ten="Trần Văn Chủ Trọ 2",
            email="chutro2@troxanh.com",
            so_dien_thoai="0900000005",
            vai_tro=VaiTro.LANDLORD,
        )
        phien.add(chu_tro_moi)
        await phien.commit()

        print("✅ Đã tạo thành công tài khoản chutro2!")
        print("👉 Tên đăng nhập: chutro2")
        print("👉 Mật khẩu: 123456")
        print("👉 Vai trò: LANDLORD")


if __name__ == "__main__":
    asyncio.run(tao_chu_tro_moi())
