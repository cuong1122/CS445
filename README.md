# CS445

## Chạy ứng dụng trên Windows

1. Tạo file cấu hình từ mẫu trong thư mục gốc của dự án:

   ```powershell
   Copy-Item .env.example .env
   ```

2. Mở `.env` và cập nhật `duong_dan_csdl` theo thông tin PostgreSQL của bạn.
   Điền `CLOUDINARY_URL` bằng URL kết nối lấy từ Cloudinary để tải ảnh phòng và
   ảnh đại diện lên cloud. Thay `khoa_bi_mat` bằng một khóa bí mật riêng; không
   dùng khóa mẫu khi triển khai hoặc chia sẻ ứng dụng.

3. Cài đặt thư viện và khởi động ứng dụng:

   ```powershell
   python -m pip install -r requirements.txt
   python run.py
   ```

Chạy các lệnh từ thư mục gốc của dự án. Nếu thiếu `.env` hoặc hai giá trị
`duong_dan_csdl` và `khoa_bi_mat`, ứng dụng sẽ không khởi động. Nếu thiếu
`CLOUDINARY_URL`, các API tải ảnh sẽ trả về lỗi cấu hình rõ ràng.
