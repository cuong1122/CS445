# Tài liệu hệ thống Trọ Xanh

Tài liệu này mô tả kiến trúc, công nghệ, chức năng, cách xử lý dữ liệu và
workflow đang được triển khai trong mã nguồn hiện tại. Đây là tài liệu kỹ
thuật tham chiếu, không thay thế cho việc kiểm tra quyền và dữ liệu ở API.

## 1. Tổng quan

Trọ Xanh là ứng dụng web quản lý phòng trọ, có ba vai trò:

- **Khách:** tìm phòng, xem thông tin phòng, lưu danh sách yêu thích trên trình
  duyệt, đặt lịch xem phòng và tra cứu/hủy lịch bằng thông tin liên hệ.
- **Người thuê (`TENANT`):** ngoài chức năng công khai, có thể xem phòng đang
  thuê, hợp đồng, hóa đơn, lịch hẹn, gửi báo sự cố và đánh giá.
- **Chủ trọ (`LANDLORD`):** quản lý phòng, ảnh và tiện ích; xử lý lịch hẹn; tạo
  hợp đồng; lập hóa đơn; theo dõi và cập nhật trạng thái báo sự cố.
- **Quản trị viên (`ADMIN`):** duyệt/quản lý tin phòng, quản lý danh mục và tài
  khoản, kiểm duyệt đánh giá, xem số liệu tổng quan và biểu đồ theo khu vực.

Ứng dụng là một web server FastAPI phục vụ cả HTML và JSON API. Các trang dùng
Jinja2, HTML/CSS và JavaScript phía trình duyệt gọi API cùng origin bằng
`fetch`; không có frontend SPA riêng.

## 2. Công nghệ và thành phần

| Thành phần | Công nghệ/ thư viện | Vai trò |
|---|---|---|
| Backend | Python, FastAPI, Uvicorn | HTTP API, phục vụ trang và khởi chạy ứng dụng |
| Truy cập dữ liệu | SQLAlchemy async, `asyncpg` | ORM và kết nối bất đồng bộ tới PostgreSQL |
| CSDL | PostgreSQL | Lưu tài khoản, phòng, lịch, hợp đồng, hóa đơn, đánh giá và phản hồi |
| Kiểm tra dữ liệu | Pydantic v2, `pydantic-settings` | Schema request/response, kiểm tra dữ liệu và cấu hình môi trường |
| Xác thực | JWT (`python-jose`), bcrypt (`passlib`/`bcrypt`) | Token Bearer và băm mật khẩu |
| Template | Jinja2 | Render các trang HTML |
| Giao diện | Tailwind CSS, JavaScript thuần | Bố cục, biểu mẫu, gọi API, trạng thái và biểu đồ SVG |
| Thông báo/biểu tượng | SweetAlert2, Google Fonts/Material Symbols | Thông báo và biểu tượng giao diện |
| Lưu ảnh/tệp | Cloudinary, `python-multipart` | Nhận ảnh phòng/avatar/báo sự cố và tệp đính kèm chat |
| Nhập hóa đơn | pandas, openpyxl | Đọc bảng tính Excel để tạo nhiều hóa đơn |

JavaScript và CSS hiện nằm trong template/asset; `package.json` có script
`build:css` để biên dịch Tailwind. Một số thư viện giao diện được tải qua CDN.

## 3. Cấu trúc và luồng xử lý

```text
Trình duyệt
  ├─ GET trang HTML → ung_dung/main.py → Jinja2 template
  └─ fetch JSON/multipart → ung_dung/api/tuyen/*
                               ├─ ung_dung/api/phu_thuoc.py (xác thực/quyền)
                               ├─ ung_dung/co_so_du_lieu/luoc_do.py (Pydantic)
                               ├─ ung_dung/thao_tac/* (nghiệp vụ/truy vấn)
                               └─ ung_dung/co_so_du_lieu/* (SQLAlchemy/PostgreSQL)
```

- `ung_dung/main.py` tạo ứng dụng, mount `/tai-nguyen`, gắn router API và khai
  báo các route HTML.
- Mỗi API lấy `AsyncSession` qua dependency `lay_phien_csdl`; phiên được đóng
  sau request.
- Router xác thực request, kiểm tra vai trò và chuyển phần nghiệp vụ sang
  `ung_dung/thao_tac`.
- Pydantic kiểm tra request và định dạng response; SQLAlchemy thực thi truy vấn
  và ghi transaction.
- Các endpoint cần tài khoản nhận header `Authorization: Bearer <JWT>`.
- Trình duyệt giữ access token ở `localStorage` với key `access_token`. Hàm
  `goiApi` trong template cơ bản tự gắn token, xử lý lỗi và đưa người dùng về
  đăng nhập khi token hết hạn.
- Sidebar và các mục điều hướng thay đổi theo vai trò; thu gọn menu được lưu
  trong `localStorage`. API vẫn là lớp kiểm soát quyền thực tế.

### Các module chính

| Đường dẫn | Trách nhiệm |
|---|---|
| `ung_dung/main.py` | Vòng đời ứng dụng, mount static, route HTML, đăng ký router |
| `ung_dung/api/tuyen/` | Các endpoint HTTP theo chức năng |
| `ung_dung/api/phu_thuoc.py` | Đọc JWT, tải người dùng hiện tại, kiểm tra vai trò |
| `ung_dung/thao_tac/` | Nghiệp vụ, truy vấn, cập nhật và commit dữ liệu |
| `ung_dung/api/tuyen/cskh.py` | API hội thoại CSKH, phân quyền và kiểm tra tệp đính kèm |
| `ung_dung/thao_tac/cskh.py` | Tạo hội thoại, giới hạn quyền đọc và ghi tin nhắn |
| `ung_dung/co_so_du_lieu/luoc_do.py` | Schema Pydantic và quy tắc kiểm tra dữ liệu |
| `ung_dung/co_so_du_lieu/mo_hinh.py` | Entity, enum, chỉ mục và quan hệ SQLAlchemy |
| `ung_dung/co_so_du_lieu/ket_noi.py` | Engine, session factory và dependency session |
| `ung_dung/loi/` | Cấu hình, bảo mật, nhận dạng ảnh, Cloudinary và lỗi |
| `giao_dien/` | Các template HTML/Jinja, CSS và JavaScript giao diện |
| `tai_nguyen/` | CSS và tài nguyên tĩnh |
| `tests/` | Kiểm thử workflow người thuê, tài khoản admin, báo sự cố và danh mục |

## 4. Cấu hình, khởi chạy và dữ liệu mẫu

### Cấu hình môi trường

Ứng dụng đọc `.env` ở thư mục gốc. Các biến chính:

| Biến | Bắt buộc | Ý nghĩa |
|---|---:|---|
| `duong_dan_csdl` | Có | URL PostgreSQL, thường dùng driver `postgresql+asyncpg` |
| `khoa_bi_mat` | Có | Khóa ký JWT; phải thay bằng giá trị riêng khi triển khai |
| `thuat_toan_jwt` | Không | Thuật toán JWT, mặc định `HS256` |
| `thoi_gian_het_han_token` | Không | Thời hạn token theo phút, mặc định 30 |
| `CLOUDINARY_URL` | Chỉ cần nếu dùng upload | URL thông tin kết nối Cloudinary |

Không đưa `.env`, mật khẩu hoặc khóa thật vào Git. Thiếu cấu hình CSDL/khóa JWT
thì settings không khởi tạo được; thiếu Cloudinary thì API upload trả lỗi cấu
hình thay vì báo upload thành công.

### Chạy ứng dụng

Từ thư mục gốc trên Windows:

```powershell
Copy-Item .env.example .env
python -m pip install -r requirements.txt
python run.py
```

`run.py` chạy Uvicorn tại `127.0.0.1:1836` với reload. FastAPI cung cấp trang
OpenAPI/Swagger tại `/docs` và `/redoc`.

### CSDL và đồng bộ lúc khởi động

Ứng dụng dùng PostgreSQL; dự án hiện không có cấu hình Alembic trong các file
được rà soát. `lifespan` trong `ung_dung/main.py` chạy một số câu SQL
`ALTER TABLE`/`CREATE TABLE IF NOT EXISTS` để bổ sung cột/trạng thái và tương
thích bảng phản hồi sự cố cũ; tạo bảng và chỉ mục hội thoại/tin nhắn CSKH; sau
đó đồng bộ các khu vực Đà Nẵng mặc định.
Các thao tác DDL này được viết trực tiếp trong mã nguồn. Nếu đồng bộ schema
thất bại, lỗi được in ra log khởi động nhưng ứng dụng vẫn tiếp tục chạy; cần
kiểm tra log và schema khi triển khai.

### Seed dữ liệu demo

`python seed_du_lieu_demo.py --apply` tạo/cập nhật dữ liệu demo cho cả ba vai
trò và các trạng thái phòng, lịch hẹn, hợp đồng, hóa đơn, đánh giá. Script chỉ
thao tác tài khoản/tin demo theo tiền tố đã quy định, có thể chạy lại và được
README định hướng cho database phát triển/kiểm thử; không chạy vào production.
Mật khẩu demo được mô tả trong README và script seed.

`tao_admin2.py` là tiện ích tạo tài khoản admin viết riêng, có mật khẩu đặt
trực tiếp trong mã. Không dùng tiện ích này ở môi trường production; quy trình
tạo admin cần được quản lý an toàn ngoài đăng ký công khai.

## 5. Tài khoản, đăng nhập và phân quyền

### Đăng ký

- Người dùng tự đăng ký vai trò `TENANT` hoặc `LANDLORD`; API chặn tự đăng ký
  `ADMIN`.
- Tên đăng nhập dài 3–50 ký tự; mật khẩu 6–128 ký tự; xác nhận mật khẩu phải
  khớp.
- Email được kiểm tra định dạng và giới hạn 100 ký tự. Tên đăng nhập, email và
  số điện thoại không được trùng.
- Số điện thoại Việt Nam phải gồm 10 chữ số, đầu số 03/05/07/08/09.
- Chủ trọ phải cung cấp số CCCD (ít nhất 9 ký tự) và địa chỉ nhà trọ thuộc
  Đà Nẵng.
- Mật khẩu được bcrypt trước khi lưu. Sau đăng ký, API trả JWT.

### Đăng nhập và kiểm tra quyền

1. Trình duyệt gửi username/password dạng OAuth2 form.
2. Backend tìm tài khoản, so bcrypt hash và chỉ chấp nhận tài khoản `ACTIVE`.
3. Backend cấp JWT chứa mã người dùng (`sub`) và thời điểm hết hạn.
4. Với request được bảo vệ, backend giải mã JWT, tải người dùng từ CSDL và kiểm
   tra role qua dependency.
5. Token không hợp lệ/hết hạn trả 401; role không đủ trả 403.

Trạng thái tài khoản: `ACTIVE`, `BLOCKED`, `DELETED`. Admin có thể đổi trạng
thái; không được tự khóa/xóa chính mình và không thể vô hiệu hóa admin đang
hoạt động cuối cùng.

## 6. Chức năng và workflow

### 6.1 Tìm kiếm, xem phòng và quản lý tin

**Khách/người thuê**

- Tìm kiếm theo từ khóa tiêu đề/địa chỉ, khu vực, khoảng giá, diện tích và một
  hoặc nhiều tiện ích.
- Kết quả công khai chỉ gồm tin `APPROVED` và phòng `AVAILABLE`; phòng đang
  thuê không hiện trong tìm phòng.
- Chi tiết phòng công khai hiển thị giá, diện tích, địa chỉ, ảnh, tiện ích và
  thông tin liên hệ chủ trọ. Tin chưa duyệt không được tiết lộ như tin công
  khai; admin/chủ tin có thể xem trước, và người thuê có hợp đồng đang hiệu lực
  được phép xem phòng mình thuê.

**Chủ trọ**

1. Tạo tin: API tạo tin ở trạng thái `PENDING` để admin duyệt.
2. Thêm phòng trực tiếp: API `/phong/them-phong` tạo tin `APPROVED`.
3. Cập nhật thông tin hoặc tiện ích của phòng do mình sở hữu.
4. Tải ảnh lên sau khi tạo/cập nhật phòng; mỗi phòng tối đa 10 ảnh, mỗi ảnh
   không quá 5 MB.
5. Trang quản lý hiển thị trạng thái tin, ảnh đại diện, tiện ích, sức chứa và
   các người thuê gắn với hợp đồng `ACTIVE`.
6. Chỉ chủ sở hữu mới sửa, tải ảnh hoặc xóa phòng. Không xóa được phòng đã có
   dữ liệu hợp đồng/hóa đơn liên quan.

Giao diện không cho chọn loại phòng; hiện tự dùng loại phòng đang hoạt động
đầu tiên làm giá trị mặc định. API tạo/cập nhật vẫn nhận `ma_loai_phong`.

**Admin duyệt/quản lý tin**

- Danh sách chờ duyệt chỉ chứa `PENDING`; admin duyệt hoặc từ chối.
- Trạng thái tin gồm `PENDING`, `APPROVED`, `REJECTED`, `HIDDEN`, `REMOVED`.
- Luồng chuyển trạng thái được kiểm tra ở service:
  - `PENDING` → `APPROVED`, `REJECTED` hoặc `REMOVED`
  - `APPROVED` → `HIDDEN` hoặc `REMOVED`
  - `REJECTED` → `PENDING` hoặc `REMOVED`
  - `HIDDEN` → `APPROVED` hoặc `REMOVED`
  - `REMOVED` → `HIDDEN`
- `trang_thai_phong` tách biệt trạng thái tin: `AVAILABLE` hoặc `RENTED`.

### 6.2 Yêu thích

- Khách chưa đăng nhập lưu ID phòng trong `localStorage` của trình duyệt
  (`phong_yeu_thich_khach`); giới hạn 100 phòng. API công khai nhận danh sách
  ID và chỉ trả các tin `APPROVED`.
- Người thuê đã đăng nhập lưu yêu thích trong bảng `yeu_thich`; nhấn nút yêu
  thích sẽ bật/tắt bản ghi. Danh sách và ID yêu thích đọc từ API cần role
  `TENANT`.
- Dữ liệu yêu thích khách chưa được lưu server-side; xóa dữ liệu trình duyệt
  hoặc dùng thiết bị khác sẽ không giữ danh sách khách.

### 6.3 Lịch hẹn xem phòng

1. Khách hoặc người thuê chọn phòng còn trống, nhập tên, số điện thoại, giờ hẹn
   và ghi chú tùy chọn.
2. Backend yêu cầu phòng đã duyệt, đang `AVAILABLE`, và không phải phòng của
   chính chủ trọ đang đăng nhập.
3. Thời gian hẹn không được ở quá khứ; số điện thoại phải hợp lệ. Một người/số
   điện thoại không thể tạo lịch trùng cùng phòng và giờ khi lịch cũ còn
   `PENDING`/`CONFIRMED`.
4. Chủ trọ xem lịch thuộc các phòng mình và cập nhật trạng thái/phản hồi.
5. Người thuê có tài khoản xem lịch của mình. Khách tra cứu lịch bằng đúng họ
   tên (so sánh bỏ khác biệt hoa/thường/khoảng trắng) và số điện thoại.
6. Người thuê đăng nhập hủy lịch của mình; khách hủy bằng tên và số điện thoại.
   Chỉ lịch `PENDING`/`CONFIRMED` chưa đến giờ mới hủy được.

Trạng thái lịch: `PENDING`, `CONFIRMED`, `REJECTED`, `CANCELLED`.

### 6.4 Hợp đồng, thêm người thuê và phòng đang thuê

1. Chủ trọ chọn phòng của mình và người thuê bằng mã tài khoản hoặc số điện
   thoại.
2. Tài khoản người thuê phải tồn tại, thuộc role `TENANT` và đang `ACTIVE`.
3. Phòng phải thuộc chủ trọ, tin phải `APPROVED`; người thuê không được có một
   hợp đồng `ACTIVE` khác tại cùng thời điểm.
4. Mỗi hợp đồng `ACTIVE` chiếm một chỗ. Số hợp đồng đang hiệu lực không được
   vượt `so_nguoi_toi_da` của phòng (mặc định 1 nếu không khai báo).
5. Hợp đồng lưu giá thuê/tiền cọc chốt, ngày bắt đầu/kết thúc; ngày kết thúc
   phải sau ngày bắt đầu và thời hạn phải dài hơn một tháng.
6. Tạo hợp đồng gắn người thuê trực tiếp với phòng đó; phòng chuyển sang
   `RENTED`. Trang quản lý phòng liệt kê người thuê/hợp đồng hiện hành.
7. Chủ trọ kết thúc hoặc hủy hợp đồng `ACTIVE`; phòng chỉ trở lại `AVAILABLE`
   khi không còn hợp đồng `ACTIVE` nào khác.
8. Người thuê đăng nhập sẽ xem phòng gắn với hợp đồng, thông tin phòng, hợp
   đồng, hóa đơn, đánh giá và phần báo sự cố ở các trang dành cho người thuê.

Mỗi người thuê chỉ có tối đa một hợp đồng `ACTIVE`; một phòng có thể có nhiều
hợp đồng/người thuê miễn không vượt sức chứa. Một hợp đồng tương ứng một người
thuê; thêm người khác là tạo hợp đồng khác cùng mã phòng.

### 6.5 Hóa đơn và thanh toán

- Chủ trọ tạo hóa đơn thủ công hoặc nhập Excel.
- Hóa đơn gắn một hợp đồng đang hiệu lực và thuộc phòng của chủ trọ hiện tại.
- Tháng tính phí phải là ngày mùng 1, nằm trong thời hạn hợp đồng, không ở
  tương lai và chưa có hóa đơn cho cùng hợp đồng/tháng.
- Tiền phòng lấy từ giá thuê chốt trong hợp đồng; tổng tiền bằng tiền phòng +
  tiền điện + tiền nước + phí khác.
- Giá trị tiền thuê phải dương; tiền cọc/điện/nước/phí khác không âm. Schema
  kiểm tra ở API; kiểu Numeric của ORM tự nó không thay thế ràng buộc CHECK ở
  CSDL.
- File Excel cần có các cột `ma_hop_dong`, `thang_tinh_phi`, `tien_dien`,
  `tien_nuoc`, `phi_khac`. Dòng sai tháng/hợp đồng/trùng kỳ/chi phí âm bị bỏ
  qua và trả về danh sách lỗi theo dòng.
- Trạng thái thanh toán:
  - `UNPAID`: chưa báo đã thanh toán.
  - `PENDING_CONFIRMATION`: người thuê báo đã thanh toán, chờ chủ trọ xác nhận.
  - `PAID`: chủ trọ xác nhận đã thu tiền.
- Chủ trọ có thể hoàn tác về `UNPAID` khi xác nhận nhầm/hủy giao dịch.
- Người thuê chỉ xem hóa đơn của hợp đồng mình; chủ trọ chỉ xem hóa đơn thuộc
  phòng mình.

### 6.6 Báo sự cố phòng và đánh giá

Hai luồng này khác nhau:

**Báo sự cố (`PhanHoiPhong`)**

1. Người thuê có hợp đồng `ACTIVE` gửi mô tả vấn đề; ảnh là tùy chọn.
2. Mô tả được trim và bắt buộc có nội dung. Ảnh JPG/PNG/WebP tối đa 5 MB.
3. Báo cáo gắn hợp đồng, từ đó xác định phòng, người thuê và chủ trọ.
4. Người thuê chỉ xem báo cáo của mình; chủ trọ chỉ xem báo cáo ở phòng mình.
5. Chủ trọ đổi trạng thái `NEW` → `ACKNOWLEDGED` (đã ghi nhận/đang xử lý) →
   `RESOLVED` (đã xử lý). Báo cáo `RESOLVED` không được quay lại trạng thái
   trước. Người thuê xem trạng thái mới trên trang của mình.

**Đánh giá (`DanhGia`)**

- Người thuê có hợp đồng `ACTIVE` hoặc `ENDED`, đã tới ngày bắt đầu, được đánh
  giá 1–5 sao và nhận xét tùy chọn.
- Mỗi hợp đồng chỉ có một đánh giá (unique theo mã hợp đồng).
- Chỉ đánh giá `VISIBLE` xuất hiện công khai trên trang phòng.
- Admin có thể chuyển trạng thái `VISIBLE`, `HIDDEN`, `DELETED`; màn admin lấy
  các đánh giá chưa `DELETED`.

### 6.7 Hồ sơ cá nhân và ảnh đại diện

- Người dùng đã đăng nhập xem hồ sơ, cập nhật họ tên, email và số điện thoại.
  Email mới phải đúng định dạng, không vượt quá 100 ký tự và chưa được tài
  khoản khác sử dụng; tên đăng nhập không được sửa.
- Đổi mật khẩu yêu cầu mật khẩu cũ chính xác; mật khẩu mới tối thiểu 6 ký tự.
- Ảnh đại diện tối đa 2 MB, chỉ JPG/PNG/WebP; backend kiểm tra MIME và chữ ký
  byte ảnh rồi tải lên Cloudinary.
- Nếu ghi CSDL thất bại sau upload, backend cố gắng xóa ảnh vừa tải để tránh
  ảnh mồ côi.

### 6.8 Danh mục và khu vực

Admin quản lý các loại danh mục `ROOM_TYPE`, `AREA`, `AMENITY` và
`REPORT_REASON`; có thể tạo, đổi tên và bật/tắt sử dụng. Các danh mục đang
hoạt động được dùng trong bộ lọc/biểu mẫu.

- Khu vực được giới hạn trong Đà Nẵng; startup bổ sung bảy khu vực mặc định
  (sáu quận và huyện Hòa Vang), loại/ẩn khu vực ngoài phạm vi.
- Tên khu vực được chuẩn hóa bỏ dấu, dấu chấm, khoảng trắng và tiền tố hành
  chính như “Quận”, “Huyện”, “TP”. Tên trùng sau chuẩn hóa bị từ chối khi
  tạo/sửa.
- PostgreSQL advisory transaction lock tuần tự hóa thao tác kiểm tra/tạo khu
  vực cùng khóa chuẩn hóa để giảm nguy cơ ghi trùng đồng thời qua ứng dụng.
- Tiện ích của phòng được lưu trong bảng nối `tien_ich_phong`; chỉ tiện ích
  `AMENITY` đang hoạt động mới được gán.

### 6.9 Quản trị tài khoản

- Admin xem danh sách tất cả tài khoản, bao gồm cả tài khoản đã vô hiệu hóa.
- Có thể chuyển trạng thái tài khoản giữa `ACTIVE`, `BLOCKED`, `DELETED`.
- Không cho admin tự khóa/xóa mình; không cho vô hiệu hóa admin đang hoạt động
  cuối cùng.
- Đăng nhập từ chối tài khoản không ở `ACTIVE`.
- Trang quản lý tin/phòng cho phép lọc theo chủ trọ, xem tổng số phòng, số phòng
  có hợp đồng đang hoạt động và số người đang thuê; từng phòng hiển thị người
  thuê hiện tại cùng số điện thoại và ngày bắt đầu hợp đồng.

### 6.10 Thống kê admin

- `/thong-ke/tong-quan`: tổng tài khoản (không tính `DELETED`), tổng phòng,
  tin `PENDING`, lịch `PENDING` và tổng tiền hóa đơn đã có ngày thanh toán.
- `/thong-ke/khu-vuc`: gom theo danh mục khu vực đang hoạt động, cung cấp:
  - `tong_phong`: số phòng không ở trạng thái tin `REMOVED`.
  - `nguoi_thue_dang_o`: số người thuê khác nhau có hợp đồng `ACTIVE`.
  - `phong_con_trong`: phòng có tin `APPROVED` và trạng thái phòng `AVAILABLE`.
- Trang thống kê hiển thị ba biểu đồ thanh SVG: số phòng, người thuê đang ở và
  phòng còn trống theo khu vực. Đây là thống kê vị trí, không còn là dashboard
  tính tiền.

### 6.11 Điều hướng và giao diện

- Header/sidebar dùng chung; sidebar trái thay đổi menu theo vai trò và có thể
  thu gọn thành icon. Trạng thái thu gọn được lưu trong `localStorage`.
- Dashboard có sidebar riêng.
- Nút đăng xuất nhanh xóa `access_token` phía trình duyệt và chuyển tới
  `/dang-nhap`.
- Khách không được hiển thị mục hợp đồng/hóa đơn; ngoài kiểm soát giao diện,
  API hợp đồng/hóa đơn vẫn yêu cầu JWT đúng role.
- Các template trang được khai báo tại `ung_dung/main.py`; một số trang HTML
  được server trả về trước, rồi JavaScript kiểm tra đăng nhập/role khi tải dữ
  liệu. Không nên xem việc ẩn link hoặc chuyển hướng bằng JavaScript là biện
  pháp phân quyền thay cho API.

### 6.12 Chăm sóc khách hàng (CSKH)

1. Người dùng đã đăng nhập với role `TENANT` hoặc `LANDLORD` mở `/cskh` và tạo
   hội thoại với tiêu đề cùng tin nhắn đầu tiên.
2. Tin nhắn có thể chỉ là văn bản, chỉ có tệp hoặc kết hợp cả hai; nội dung
   tối đa 4.000 ký tự.
3. Mỗi hội thoại gắn với một tài khoản. Người dùng chỉ xem danh sách và tin
   nhắn của chính mình; API trả 404 khi truy cập hội thoại của tài khoản khác.
4. Admin mở `/admin-cskh`, xem hộp thư tổng hợp, chọn hội thoại và gửi phản
   hồi. Admin có thể xử lý mọi hội thoại.
5. Hai giao diện tải tin mới bằng polling API mỗi 5 giây khi tab đang hiển thị.
   Đây là cập nhật định kỳ, không phải WebSocket/push tức thời.
6. Một tin nhắn nhận tối đa một tệp, tối đa 5 MiB. Chấp nhận JPG/JPEG, PNG,
   WebP và PDF; server kiểm tra phần mở rộng, MIME nếu được cung cấp và chữ ký
   nội dung trước khi chuyển lên Cloudinary.
7. Tin nhắn, người gửi/vai trò, dấu thời gian và metadata URL/tên/MIME/kích
   thước tệp được lưu trong hai bảng `cskh_cuoc_tro_chuyen` và `cskh_tin_nhan`.

CSKH là kênh hỏi đáp với admin, độc lập với `phan_hoi_phong` (báo sự cố cho
chủ trọ). Tính năng hiện yêu cầu tài khoản; khách chưa đăng nhập không thể tạo
hội thoại.

## 7. Danh mục API

Các endpoint dưới đây là đường dẫn tương đối trên cùng host. `Công khai` nghĩa
là không cần token; `Đã đăng nhập` yêu cầu Bearer token; role trong cột quyền
là điều kiện ở backend.

### Xác thực và hồ sơ — `/xac-thuc`

| Method | Đường dẫn | Quyền | Chức năng |
|---|---|---|---|
| `POST` | `/dang-ky` | Công khai | Tạo tài khoản `TENANT`/`LANDLORD`, trả JWT |
| `POST` | `/dang-nhap` | Công khai | Đăng nhập bằng username/password |
| `GET` | `/toi` | Đã đăng nhập | Lấy tài khoản hiện tại |
| `PUT` | `/cap-nhat-thong-tin` | Đã đăng nhập | Cập nhật họ tên, email và số điện thoại |
| `PUT` | `/doi-mat-khau` | Đã đăng nhập | Kiểm tra mật khẩu cũ và đổi mật khẩu |
| `POST` | `/upload-avatar` | Đã đăng nhập | Upload ảnh đại diện |

### Phòng — `/phong`

| Method | Đường dẫn | Quyền | Chức năng |
|---|---|---|---|
| `GET` | `/` | Công khai | Tìm phòng, lọc theo từ khóa/khu vực/giá/diện tích/tiện ích |
| `GET` | `/{ma_phong}/chi-tiet` | Công khai, xem trước có điều kiện | Chi tiết phòng, chủ trọ, ảnh, tiện ích |
| `POST` | `/dang-tin` | `LANDLORD` | Tạo tin ở trạng thái chờ duyệt |
| `POST` | `/them-phong` | `LANDLORD` | Tạo phòng/tin được duyệt trực tiếp |
| `GET` | `/cua-toi` | `LANDLORD` | Danh sách phòng thuộc chủ trọ hiện tại |
| `PUT` | `/{ma_phong}` | Chủ phòng | Cập nhật thông tin/sức chứa/tiện ích |
| `DELETE` | `/{ma_phong}` | Chủ phòng | Xóa phòng nếu không vướng dữ liệu liên quan |
| `POST` | `/{ma_phong}/upload-anh` | Chủ phòng | Upload tối đa 10 ảnh cho phòng |
| `GET` | `/cho-duyet` | `ADMIN` | Danh sách tin `PENDING` |
| `GET` | `/quan-tri` | `ADMIN` | Danh sách phòng, chủ trọ và người thuê có hợp đồng `ACTIVE` |
| `PUT` | `/{ma_phong}/duyet` | `ADMIN` | Duyệt/từ chối tin |
| `PUT` | `/quan-tri/{ma_phong}/trang-thai` | `ADMIN` | Chuyển trạng thái tin theo luồng hợp lệ |

### Yêu thích — `/yeu-thich`

| Method | Đường dẫn | Quyền | Chức năng |
|---|---|---|---|
| `POST` | `/{ma_phong}` | `TENANT` | Bật/tắt yêu thích trong CSDL |
| `GET` | `/` | `TENANT` | Danh sách phòng yêu thích |
| `GET` | `/ids` | `TENANT` | ID yêu thích để tô trạng thái biểu tượng |
| `GET` | `/khach?ma_phong=...` | Công khai | Lấy chi tiết các ID yêu thích lưu trên trình duyệt |

### Lịch hẹn — `/dat-lich`

| Method | Đường dẫn | Quyền | Chức năng |
|---|---|---|---|
| `POST` | `/{ma_phong}` | Công khai; token tenant tùy chọn | Tạo lịch xem phòng |
| `POST` | `/tra-cuu` | Công khai | Tra cứu lịch khách bằng tên và số điện thoại |
| `GET` | `/nguoi-thue` | `TENANT` | Lịch của người thuê hiện tại |
| `GET` | `/chu-tro` | `LANDLORD` | Lịch thuộc các phòng chủ trọ quản lý |
| `PUT` | `/{ma_dat_lich}/trang-thai` | Chủ phòng | Cập nhật trạng thái/phản hồi lịch |
| `PUT` | `/{ma_dat_lich}/huy` | `TENANT` hoặc khách xác minh danh tính | Hủy lịch hợp lệ |

### Hợp đồng — `/hop-dong`

| Method | Đường dẫn | Quyền | Chức năng |
|---|---|---|---|
| `POST` | `/` | `LANDLORD` | Thêm người thuê vào phòng bằng cách tạo hợp đồng |
| `GET` | `/chu-tro` | `LANDLORD` | Danh sách hợp đồng thuộc phòng mình |
| `GET` | `/nguoi-thue` | `TENANT` | Danh sách hợp đồng của người thuê |
| `PUT` | `/{ma_hop_dong}/trang-thai` | Chủ phòng | Kết thúc/hủy hợp đồng `ACTIVE` |

### Hóa đơn — `/chi-phi`

| Method | Đường dẫn | Quyền | Chức năng |
|---|---|---|---|
| `POST` | `/` | `LANDLORD` | Tạo hóa đơn cho hợp đồng |
| `POST` | `/upload-excel` | `LANDLORD` | Tạo hàng loạt từ Excel |
| `GET` | `/chu-tro` | `LANDLORD` | Hóa đơn của các phòng chủ trọ |
| `GET` | `/nguoi-thue` | `TENANT` | Hóa đơn của người thuê |
| `PUT` | `/{ma_chi_phi}/thanh-toan` | Chủ phòng | Xác nhận đã thu tiền |
| `PUT` | `/{ma_chi_phi}/nguoi-thue-xac-nhan` | `TENANT` | Báo đã thanh toán, chờ chủ trọ xác nhận |
| `PUT` | `/{ma_chi_phi}/hoan-tac-thanh-toan` | Chủ phòng | Mở lại hóa đơn về chưa thanh toán |

### Đánh giá — `/danh-gia`

| Method | Đường dẫn | Quyền | Chức năng |
|---|---|---|---|
| `POST` | `/` | `TENANT` | Gửi đánh giá theo hợp đồng |
| `GET` | `/phong/{ma_phong}` | Công khai | Đánh giá đang hiển thị của phòng |
| `GET` | `/hop-dong/{ma_hop_dong}` | `TENANT` | Kiểm tra đánh giá của hợp đồng mình |
| `GET` | `/admin` | `ADMIN` | Danh sách đánh giá chưa xóa |
| `PUT` | `/{ma_danh_gia}/trang-thai` | `ADMIN` | Đổi trạng thái kiểm duyệt |

### Chăm sóc khách hàng — `/cskh`

| Method | Đường dẫn | Quyền | Chức năng |
|---|---|---|---|
| `POST` | `/cuoc-tro-chuyen` | `TENANT` hoặc `LANDLORD` | Tạo hội thoại và gửi tin đầu tiên; multipart |
| `GET` | `/cuoc-tro-chuyen` | `TENANT` hoặc `LANDLORD` | Danh sách hội thoại của tài khoản hiện tại |
| `GET` | `/admin/cuoc-tro-chuyen` | `ADMIN` | Hộp thư tất cả người dùng |
| `GET` | `/cuoc-tro-chuyen/{ma_cuoc_tro_chuyen}/tin-nhan?after_id=...` | Chủ hội thoại hoặc `ADMIN` | Tải lịch sử/những tin mới |
| `POST` | `/cuoc-tro-chuyen/{ma_cuoc_tro_chuyen}/tin-nhan` | Chủ hội thoại hoặc `ADMIN` | Gửi tin nhắn hoặc phản hồi, multipart |

`after_id` mặc định bằng 0 và trả tối đa 100 tin gần nhất; khi truyền ID, API
trả các tin có ID lớn hơn để giao diện polling bổ sung vào khung chat.

### Báo sự cố — `/phan-hoi`

| Method | Đường dẫn | Quyền | Chức năng |
|---|---|---|---|
| `POST` | `/` | `TENANT` | Gửi mô tả sự cố và ảnh tùy chọn (multipart) |
| `GET` | `/nguoi-thue` | `TENANT` | Báo cáo của người thuê hiện tại |
| `GET` | `/chu-tro` | `LANDLORD` | Báo cáo thuộc phòng chủ trọ |
| `PUT` | `/{ma_phan_hoi}/trang-thai?trang_thai=...` | Chủ phòng | Ghi nhận hoặc đánh dấu đã xử lý |

### Danh mục — `/danh-muc`

| Method | Đường dẫn | Quyền | Chức năng |
|---|---|---|---|
| `GET` | `/loai-phong` | Công khai | Loại phòng đang hoạt động |
| `GET` | `/khu-vuc` | Công khai | Khu vực Đà Nẵng đang hoạt động |
| `GET` | `/tien-ich` | Công khai | Tiện ích đang hoạt động |
| `GET` | `/admin` | `ADMIN` | Tất cả danh mục |
| `POST` | `/` | `ADMIN` | Tạo danh mục |
| `PUT` | `/{ma_danh_muc}` | `ADMIN` | Đổi tên danh mục |
| `PUT` | `/{ma_danh_muc}/trang-thai` | `ADMIN` | Bật/tắt sử dụng |

### Admin và thống kê

| Method | Đường dẫn | Quyền | Chức năng |
|---|---|---|---|
| `GET` | `/quan-tri/nguoi-dung` | `ADMIN` | Danh sách tài khoản |
| `PUT` | `/quan-tri/nguoi-dung/{ma_nguoi_dung}/trang-thai?trang_thai=...` | `ADMIN` | Khóa/mở/xóa tài khoản |
| `GET` | `/thong-ke/tong-quan` | `ADMIN` | Số liệu tổng quan |
| `GET` | `/thong-ke/khu-vuc` | `ADMIN` | Số phòng/người thuê/phòng trống theo khu vực |

## 8. Các trang giao diện

Các route dưới đây trả HTML/Jinja; quyền dữ liệu vẫn được kiểm tra tại API.

| Nhóm | Trang |
|---|---|
| Công khai | `/`, `/tim-phong`, `/phong-chi-tiet/{ma_phong}`, `/phong-yeu-thich`, `/dang-nhap`, `/dang-ky` |
| Chung sau đăng nhập | `/dashboard`, `/ho-so-ca-nhan`, `/doi-mat-khau` |
| Người thuê | `/phong-cua-toi`, `/lich-hen-cua-toi`, `/hop-dong-cua-toi`, `/hoa-don-cua-toi`, `/phan-hoi-cua-toi`, `/cskh` |
| Chủ trọ | `/quan-ly-phong`, `/quan-ly-lich-hen`, `/quan-ly-hop-dong`, `/quan-ly-chi-phi`, `/quan-ly-phan-hoi`, `/cskh` |
| Admin | `/admin-duyet-tin`, `/admin-quan-ly-phong`, `/admin-quan-ly-danh-muc`, `/admin-quan-ly-danh-gia`, `/admin-thong-ke`, `/quan-ly-tai-khoan`, `/admin-cskh` |

## 9. Mô hình dữ liệu chính

| Entity/bảng | Ý nghĩa |
|---|---|
| `nguoi_dung` | Tài khoản, vai trò, trạng thái, hồ sơ và avatar |
| `danh_muc` | Khu vực, loại phòng, tiện ích và nhóm danh mục |
| `phong` | Phòng, chủ sở hữu, địa chỉ, giá, sức chứa và trạng thái |
| `anh_phong` | URL ảnh, ảnh chính và thứ tự hiển thị |
| `tien_ich_phong` | Bảng nối phòng với tiện ích |
| `yeu_thich` | Quan hệ người thuê–phòng yêu thích |
| `dat_lich` | Lịch xem phòng và thông tin liên hệ |
| `hop_dong` | Quan hệ người thuê–phòng, kỳ hạn, giá chốt và trạng thái |
| `chi_phi` | Hóa đơn theo hợp đồng/tháng và trạng thái thanh toán |
| `danh_gia` | Đánh giá theo hợp đồng, sao, nội dung, trạng thái kiểm duyệt |
| `phan_hoi_phong` | Báo sự cố theo hợp đồng, mô tả, ảnh và tiến độ xử lý |
| `cskh_cuoc_tro_chuyen` | Hội thoại CSKH gắn với tài khoản người dùng |
| `cskh_tin_nhan` | Nội dung, người gửi/vai trò và tệp đính kèm của từng tin |

Các enum nghiệp vụ đáng chú ý: vai trò `ADMIN/LANDLORD/TENANT`; phòng
`AVAILABLE/RENTED`; tin `PENDING/APPROVED/REJECTED/HIDDEN/REMOVED`; hợp đồng
`ACTIVE/ENDED/CANCELLED`; lịch hẹn `PENDING/CONFIRMED/REJECTED/CANCELLED`; đánh
giá `VISIBLE/HIDDEN/DELETED`; báo sự cố `NEW/ACKNOWLEDGED/RESOLVED`.

## 10. Kiểm tra dữ liệu và lưu ý vận hành

- Pydantic kiểm tra các request ở tầng API: giá thuê, đặt cọc, điện/nước/phí,
  diện tích, sức chứa, số điện thoại, ngày tháng, nội dung báo sự cố và sao
  đánh giá.
- Các ràng buộc được nêu trong tài liệu là ràng buộc của API/nghiệp vụ đang
  triển khai; không phải mọi cột số đều có CHECK constraint ở PostgreSQL.
  Ghi trực tiếp vào CSDL có thể bỏ qua một số quy tắc ứng dụng.
- Token được giữ trong `localStorage`; cần cân nhắc rủi ro XSS và chiến lược
  cookie an toàn nếu triển khai hệ thống thật.
- Trường CSDL `cccd_ma_hoa` có tên gợi ý mã hóa, nhưng luồng đăng ký hiện gán
  CCCD đã trim trực tiếp vào trường này; không có bước mã hóa được gọi trong
  luồng đó. Không được coi CCCD là dữ liệu đã mã hóa nếu chưa thay đổi và kiểm
  thử cách lưu trữ.
- Ảnh do Cloudinary quản lý; URL ảnh được lưu vào CSDL. Cần cấu hình tài khoản,
  hạn mức và chính sách xóa ảnh ở môi trường thật.
- Thống kê hiện giới hạn dữ liệu khu vực Đà Nẵng.
- `REPORT_REASON` là một loại danh mục có trong enum, nhưng luồng báo sự cố
  hiện nhận mô tả tự do, chưa buộc chọn danh mục lý do.
- Dùng dữ liệu demo và tài khoản seed chỉ trong database phát triển/kiểm thử.

## 11. Kiểm thử hiện có

Các test hiện có trong `tests/`:

- `test_tenant_workflow.py`: các quy tắc liên quan workflow/phòng thuê.
- `test_issue_reports.py`: quyền gửi, phạm vi xem và cập nhật trạng thái báo sự
  cố.
- `test_admin_users.py`: luồng/quy tắc quản trị tài khoản.
- `test_category_uniqueness.py`: tạo/sửa khu vực, chuẩn hóa và chống trùng.
- `test_customer_support.py`: tiêu đề hội thoại, định dạng tệp, giới hạn theo chủ
  hội thoại và đăng ký endpoint CSKH.

Chạy toàn bộ unittest:

```powershell
python -m unittest discover -s tests
```
