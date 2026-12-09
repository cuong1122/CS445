# CS445

## Chạy ứng dụng trên Windows

1. Tạo file cấu hình từ mẫu trong thư mục gốc của dự án:

   ```powershell
   Copy-Item .env.example .env
   ```

2. Mở `.env` và cập nhật `duong_dan_csdl` theo thông tin PostgreSQL của bạn.
   Điền `CLOUDINARY_URL` bằng URL kết nối lấy từ Cloudinary để tải ảnh phòng,
   ảnh đại diện và ảnh báo sự cố lên cloud. Thay `khoa_bi_mat` bằng một khóa bí mật riêng; không
   dùng khóa mẫu khi triển khai hoặc chia sẻ ứng dụng.

3. Cài đặt thư viện và khởi động ứng dụng:

   ```powershell
   python -m pip install -r requirements.txt
   python run.py
   ```

Chạy các lệnh từ thư mục gốc của dự án. Nếu thiếu `.env` hoặc hai giá trị
`duong_dan_csdl` và `khoa_bi_mat`, ứng dụng sẽ không khởi động. Nếu thiếu
`CLOUDINARY_URL`, các API tải ảnh sẽ trả về lỗi cấu hình rõ ràng.

## Seed dữ liệu demo để kiểm thử

Trỏ `.env` vào database phát triển/test, sau đó chạy từ thư mục gốc:

```powershell
python seed_du_lieu_demo.py --apply
```

Script chỉ thêm/cập nhật dữ liệu có tiền tố `demo_`/`DEMO -`, không xóa dữ liệu
khác và có thể chạy lại. Không chạy trên database production. Mật khẩu chung
của các tài khoản demo là `Demo123!`.

Dữ liệu bao gồm vai trò Admin/Chủ trọ/Người thuê, tài khoản bị khóa, tin đăng
đang chờ duyệt/đã duyệt/bị từ chối/ẩn/gỡ, phòng trống/đang thuê, lịch hẹn ở
các trạng thái, hợp đồng đang hiệu lực/đã kết thúc/đã hủy, hóa đơn chưa trả/đang
chờ xác nhận/đã thanh toán, đánh giá hiển thị/ẩn/xóa, cùng danh sách yêu thích
và tiện ích phòng.

Người thuê có hợp đồng đang hoạt động có thể gửi báo cáo sự cố kèm ảnh và theo
dõi trạng thái sửa chữa; chủ trọ chỉ xem và cập nhật phản hồi thuộc các phòng
của mình. Dashboard Admin thống kê số phòng, người đang thuê và phòng còn trống
theo khu vực.
