const token = localStorage.getItem('access_token');
let maLoaiPhongMacDinh = '';
if (!token) window.location.href = '/dang-nhap';

document.addEventListener("DOMContentLoaded", async () => {
    await taiDanhMuc();
    await taiDanhSachPhong();
});

async function taiDanhMuc() {
    try {
        const resLoai = await fetch('/danh-muc/loai-phong');
        const loaiPhong = await resLoai.json();
        if (!resLoai.ok || loaiPhong.length === 0) {
            throw new Error('Hệ thống chưa có loại phòng để gán mặc định.');
        }
        maLoaiPhongMacDinh = String(loaiPhong[0].ma_danh_muc);
        document.getElementById('loai-phong').value = maLoaiPhongMacDinh;

        const resKhuVuc = await fetch('/danh-muc/khu-vuc');
        const khuVuc = await resKhuVuc.json();
        document.getElementById('khu-vuc').innerHTML = khuVuc.map(item => `<option value="${item.ma_danh_muc}">${item.ten}</option>`).join('');
    } catch (error) { console.error("Lỗi tải danh mục", error); }
}

async function taiDanhSachPhong() {
    try {
        const response = await fetch('/phong/cua-toi', { headers: { 'Authorization': 'Bearer ' + token }});
        const data = await response.json();
        const tbody = document.getElementById('danh-sach-phong');
        
        if (data.length === 0) {
            tbody.innerHTML = `
                <tr><td colspan="5" class="text-center py-16">
                    <span class="material-symbols-outlined text-5xl text-slate-300 mb-3">domain_disabled</span>
                    <p class="text-slate-500">Bạn chưa có phòng nào. Hãy đăng tin mới!</p>
                </td></tr>`;
            return;
        }

        tbody.innerHTML = '';
        data.forEach(phong => {
            const gia = new Intl.NumberFormat('vi-VN').format(phong.gia_thue);
            
            let badgeClass = "bg-amber-100 text-amber-700"; 
            let statusText = "Chờ duyệt";
            if (phong.trang_thai_tin_dang === 'APPROVED') {
                badgeClass = "bg-emerald-100 text-emerald-700"; statusText = "Đã duyệt";
            } else if (phong.trang_thai_tin_dang === 'REJECTED') {
                badgeClass = "bg-red-100 text-red-700"; statusText = "Bị từ chối";
            }

            const anh = phong.anh_chinh ? `<img src="${phong.anh_chinh}" class="w-12 h-12 rounded-lg object-cover">` : `<div class="w-12 h-12 rounded-lg bg-slate-100 flex items-center justify-center text-slate-400"><span class="material-symbols-outlined">image</span></div>`;

            // Lưu dữ liệu phòng vào một biến toàn cục để dùng khi bấm Sửa
            window['phong_' + phong.ma_phong] = phong;

            tbody.innerHTML += `
                <tr class="hover:bg-slate-50/50 transition">
                    <td class="py-4 px-6">
                        <div class="flex items-center gap-4">
                            ${anh}
                            <div>
                                <div class="font-bold text-slate-800 line-clamp-1 max-w-[250px]">${phong.tieu_de}</div>
                                <div class="text-xs text-slate-500 mt-1">Mã: #${phong.ma_phong}</div>
                            </div>
                        </div>
                    </td>
                    <td class="py-4 px-6 font-semibold text-brand">${gia} đ</td>
                    <td class="py-4 px-6 text-slate-600">${phong.dien_tich_m2} m²</td>
                    <td class="py-4 px-6">
                        <span class="px-2.5 py-1 rounded-full text-xs font-semibold ${badgeClass}">${statusText}</span>
                    </td>
                    <td class="py-4 px-6 text-right space-x-2">
                        <button onclick="moFormSua(${phong.ma_phong})" class="p-2 text-slate-400 hover:text-brand hover:bg-brand-light rounded-lg transition" title="Sửa"><span class="material-symbols-outlined text-[20px]">edit</span></button>
                        <button onclick="xoaPhong(${phong.ma_phong})" class="p-2 text-slate-400 hover:text-red-500 hover:bg-red-50 rounded-lg transition" title="Xóa"><span class="material-symbols-outlined text-[20px]">delete</span></button>
                    </td>
                </tr>
            `;
        });
    } catch (error) { console.error(error); }
}

// --- LOGIC ĐÓNG/MỞ FORM ---
function moFormDangTin() {
    document.getElementById('modal-tieu-de').innerText = "Đăng tin cho thuê phòng";
    document.getElementById('form-phong').reset();
    document.getElementById('phong-id-sua').value = ""; // Xóa ID cũ nếu có
    document.getElementById('loai-phong').value = maLoaiPhongMacDinh;
    document.getElementById('anh-phong').parentElement.style.display = 'block';
    document.getElementById('modal-dang-tin').classList.remove('hidden');
    document.getElementById('modal-dang-tin').classList.add('flex');
}

function dongFormDangTin() {
    document.getElementById('modal-dang-tin').classList.add('hidden');
    document.getElementById('modal-dang-tin').classList.remove('flex');
}

// --- LOGIC SỬA PHÒNG ---
function moFormSua(maPhong) {
    const phong = window['phong_' + maPhong];
    if (!phong) return;

    document.getElementById('modal-tieu-de').innerText = "Chỉnh sửa thông tin phòng";
    document.getElementById('phong-id-sua').value = phong.ma_phong; // Gắn ID vào form ẩn
    document.getElementById('loai-phong').value = phong.ma_loai_phong;
    
    // Điền dữ liệu cũ vào form
    document.getElementById('tieu-de').value = phong.tieu_de;
    document.getElementById('dia-chi').value = phong.dia_chi;
    document.getElementById('gia-thue').value = phong.gia_thue;
    document.getElementById('tien-coc').value = phong.tien_coc;
    document.getElementById('dien-tich').value = phong.dien_tich_m2;
    document.getElementById('so-nguoi').value = phong.so_nguoi_toi_da;
    document.getElementById('mo-ta').value = phong.mo_ta;
    
    // Bỏ qua chọn ảnh khi sửa (vì cần code API riêng cho phần xóa/thêm ảnh)
    document.getElementById('anh-phong').parentElement.style.display = 'none';

    document.getElementById('modal-dang-tin').classList.remove('hidden');
    document.getElementById('modal-dang-tin').classList.add('flex');
}

// --- LOGIC SUBMIT FORM (Dùng chung cho cả Thêm và Sửa) ---
async function xuLyDangTin(event) {
    event.preventDefault();
    const btnSubmit = event.target.querySelector('button[type="submit"]');
    const originalText = btnSubmit.innerHTML;
    const maPhongSua = document.getElementById('phong-id-sua').value;
    const isEdit = maPhongSua !== "";
    if (!document.getElementById('loai-phong').value) {
        thongBao('error', 'Không có loại phòng mặc định. Vui lòng liên hệ quản trị viên.');
        return;
    }
    btnSubmit.innerHTML = `<span class="material-symbols-outlined animate-spin text-[18px]">sync</span> Đang xử lý...`;
    btnSubmit.disabled = true;

    const duLieu = {
        ma_loai_phong: parseInt(document.getElementById('loai-phong').value),
        ma_khu_vuc: parseInt(document.getElementById('khu-vuc').value),
        tieu_de: document.getElementById('tieu-de').value,
        dia_chi: document.getElementById('dia-chi').value,
        gia_thue: parseFloat(document.getElementById('gia-thue').value),
        tien_coc: parseFloat(document.getElementById('tien-coc').value || 0),
        dien_tich_m2: parseFloat(document.getElementById('dien-tich').value),
        so_nguoi_toi_da: document.getElementById('so-nguoi').value ? parseInt(document.getElementById('so-nguoi').value) : null,
        mo_ta: document.getElementById('mo-ta').value
    };

    try {
        let url = '/phong/dang-tin';
        let method = 'POST';

        if (isEdit) {
            url = `/phong/${maPhongSua}`;
            method = 'PUT';
        }

        const response = await fetch(url, {
            method: method,
            headers: { 'Content-Type': 'application/json', 'Authorization': 'Bearer ' + token },
            body: JSON.stringify(duLieu)
        });

        if (!response.ok) {
            const err = await response.json();
            thongBao('error', err.detail || "Có lỗi xảy ra");
            return;
        }

        // Nếu là THÊM MỚI thì mới upload ảnh
        if (!isEdit) {
            const phongMoi = await response.json();
            const fileInput = document.getElementById('anh-phong');
            if (fileInput && fileInput.files.length > 0) {
                const formData = new FormData();
                for (let i = 0; i < fileInput.files.length; i++) {
                    formData.append("files", fileInput.files[i]);
                }
                await fetch(`/phong/${phongMoi.ma_phong}/upload-anh`, {
                    method: 'POST',
                    headers: { 'Authorization': 'Bearer ' + token },
                    body: formData
                });
            }
            thongBao('success', "Đăng tin thành công! Vui lòng chờ duyệt.");
        } else {
            thongBao('success', "Cập nhật thông tin thành công!");
        }

        dongFormDangTin();
        taiDanhSachPhong();
    } catch (error) { 
        thongBao('error', "Lỗi kết nối server!"); 
    } finally {
        btnSubmit.innerHTML = originalText;
        btnSubmit.disabled = false;
    }
}

// --- LOGIC XÓA PHÒNG ---
async function xoaPhong(maPhong) {
    const dongY = await xacNhanHanhDong(
        'Xóa phòng trọ?', 
        'Bạn có chắc chắn muốn xóa phòng này không? Hành động này không thể hoàn tác.',
        'Đúng, Xóa phòng',
        true // isDanger
    );

    if (!dongY) return;

    try {
        const res = await fetch(`/phong/${maPhong}`, {
            method: 'DELETE',
            headers: { 'Authorization': 'Bearer ' + token }
        });

        if (res.ok) {
            thongBao('success', 'Đã xóa phòng thành công!');
            taiDanhSachPhong();
        } else {
            const err = await res.json();
            thongBao('error', err.detail || 'Không thể xóa phòng này!');
        }
    } catch (error) {
        thongBao('error', 'Lỗi kết nối server!');
    }
}