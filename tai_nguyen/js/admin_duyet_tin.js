const token = localStorage.getItem('access_token');
if (!token) window.location.href = '/dang-nhap';

document.addEventListener("DOMContentLoaded", taiDanhSachChoDuyet);

async function taiDanhSachChoDuyet() {
    try {
        const response = await fetch('/phong/cho-duyet', {
            headers: { 'Authorization': 'Bearer ' + token }
        });
        
        if (!response.ok) {
            alert("Bạn không có quyền truy cập trang này!");
            window.location.href = '/dashboard';
            return;
        }

        const data = await response.json();
        const tbody = document.getElementById('bang-cho-duyet');
        
        if (data.length === 0) {
            tbody.innerHTML = '<tr><td colspan="5" class="empty-msg">Tuyệt vời! Không có tin nào đang chờ duyệt.</td></tr>';
            return;
        }

        tbody.innerHTML = '';
        data.forEach(phong => {
            const gia = new Intl.NumberFormat('vi-VN').format(phong.gia_thue);
            tbody.innerHTML += `
                <tr id="row-${phong.ma_phong}">
                    <td>#${phong.ma_phong}</td>
                    <td><b>${phong.tieu_de}</b><br><small>${phong.dia_chi}</small></td>
                    <td>${gia} đ<br>${phong.dien_tich_m2} m2</td>
                    <td>${phong.mo_ta || '<i>Không có</i>'}</td>
                    <td>
                        <button class="btn btn-approve" onclick="xuLyDuyet(${phong.ma_phong}, 'APPROVED')">Duyệt</button>
                        <button class="btn btn-reject" onclick="xuLyDuyet(${phong.ma_phong}, 'REJECTED')">Từ chối</button>
                    </td>
                </tr>
            `;
        });
    } catch (error) {
        console.error("Lỗi:", error);
    }
}

async function xuLyDuyet(maPhong, trangThai) {
    if (!confirm(`Bạn có chắc muốn chuyển trạng thái thành ${trangThai}?`)) return;

    try {
        const response = await fetch(`/phong/${maPhong}/duyet?trang_thai_moi=${trangThai}`, {
            method: 'PUT',
            headers: { 'Authorization': 'Bearer ' + token }
        });

        if (response.ok) {
            // Xóa dòng vừa duyệt khỏi bảng
            document.getElementById(`row-${maPhong}`).remove();
        } else {
            const err = await response.json();
            alert("Lỗi: " + (err.detail || "Không thể cập nhật"));
        }
    } catch (error) {
        alert("Lỗi kết nối server!");
    }
}