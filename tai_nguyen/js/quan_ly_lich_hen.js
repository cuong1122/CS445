const token = localStorage.getItem('access_token');
if (!token) window.location.href = '/dang-nhap';

document.addEventListener("DOMContentLoaded", taiDanhSachLichHen);

async function taiDanhSachLichHen() {
    try {
        // Gọi API lấy lịch hẹn của chủ trọ
        const response = await fetch('/dat-lich/chu-tro', {
            headers: { 'Authorization': 'Bearer ' + token }
        });
        
        if (!response.ok) {
            alert("Bạn không có quyền truy cập!");
            window.location.href = '/dashboard';
            return;
        }

        const data = await response.json();
        const tbody = document.getElementById('bang-lich-hen');
        
        if (data.length === 0) {
            tbody.innerHTML = '<tr><td colspan="5" style="text-align:center;">Chưa có ai đặt lịch xem phòng.</td></tr>';
            return;
        }

        tbody.innerHTML = '';
        data.forEach(item => {
            // Format ngày giờ
            const ngayHen = new Date(item.ngay_hen).toLocaleString('vi-VN');
            
            // Xử lý trạng thái và nút bấm
            let hanhDong = '';
            let classTrangThai = '';
            if (item.trang_thai === 'PENDING') {
                classTrangThai = 'status-pending';
                hanhDong = `
                    <button class="btn btn-approve" onclick="capNhatLich(${item.ma_dat_lich}, 'CONFIRMED')">Đồng ý</button>
                    <button class="btn btn-reject" onclick="capNhatLich(${item.ma_dat_lich}, 'REJECTED')">Từ chối</button>
                `;
            } else if (item.trang_thai === 'CONFIRMED') {
                classTrangThai = 'status-confirmed';
            } else {
                classTrangThai = 'status-rejected';
            }

            tbody.innerHTML += `
                <tr id="row-${item.ma_dat_lich}">
                    <td><b>#${item.ma_phong}</b></td>
                    <td>
                        ${item.ten_lien_he}<br>
                        <a href="tel:${item.sdt_lien_he}">${item.sdt_lien_he}</a>
                    </td>
                    <td>${ngayHen}</td>
                    <td>${item.ghi_chu || '<i>Không có</i>'}</td>
                    <td>
                        <span class="${classTrangThai}">${item.trang_thai}</span><br><br>
                        ${hanhDong}
                    </td>
                </tr>
            `;
        });
    } catch (error) {
        console.error("Lỗi:", error);
    }
}

async function capNhatLich(maDatLich, trangThaiMoi) {
    let phanHoi = "";
    if (trangThaiMoi === 'CONFIRMED') {
        phanHoi = prompt("Nhập lời nhắn cho khách (VD: Ok em, 3h chiều ghé nhé):", "Đã xác nhận lịch hẹn.");
    } else {
        phanHoi = prompt("Lý do từ chối (VD: Phòng đã có người thuê):", "Rất tiếc, phòng đã có người thuê.");
    }
    
    if (phanHoi === null) return; // Người dùng bấm Cancel

    try {
        const response = await fetch(`/dat-lich/${maDatLich}/trang-thai`, {
            method: 'PUT',
            headers: { 
                'Content-Type': 'application/json',
                'Authorization': 'Bearer ' + token
            },
            body: JSON.stringify({
                trang_thai: trangThaiMoi,
                phan_hoi_chu_tro: phanHoi
            })
        });

        if (response.ok) {
            taiDanhSachLichHen(); // Tải lại bảng
        } else {
            alert("Lỗi khi cập nhật!");
        }
    } catch (error) {
        alert("Lỗi kết nối server!");
    }
}