# HƯỚNG DẪN CÀI ĐẶT, VẬN HÀNH VÀ KIỂM THỬ HỆ THỐNG
## H2T Healthcare - Hệ Thống Quản Lý Bệnh Viện & Phòng Khám Đa Khoa
Nền tảng: **Python 3.10+ (Flask Framework)** & **Microsoft SQL Server (100% T-SQL)**

Tài liệu này cung cấp hướng dẫn chi tiết từ A đến Z dành cho giảng viên, hội đồng phản biện, kỹ sư triển khai và người dùng thử nghiệm: từ thiết lập môi trường, nạp cơ sở dữ liệu, khởi chạy ứng dụng đến kịch bản kiểm thử quy trình y tế khép kín cho cả 6 vai trò.

---

## I. YÊU CẦU MÔI TRƯỜNG & HỆ THỐNG

### 1. Phần Cứng Khuyến Nghị
- **CPU**: Intel Core i3 / AMD Ryzen 3 trở lên (khuyến nghị 4 nhân).
- **RAM**: Tối thiểu 4 GB (khuyến nghị 8 GB trở lên khi chạy song song SQL Server và trình duyệt).
- **Ổ cứng**: Còn trống tối thiểu 5 GB.
- **Hệ điều hành**: Windows 10 / 11 64-bit hoặc Windows Server 2016/2019/2022.

### 2. Phần Mềm Bắt Buộc
- **Python**: Phiên bản 3.9, 3.10, 3.11 hoặc 3.12 (khuyến nghị **Python 3.10** hoặc **3.11** 64-bit). Đảm bảo tích chọn *"Add Python to PATH"* khi cài đặt.
- **Hệ quản trị CSDL**: **Microsoft SQL Server** (bản 2017, 2019, 2022 hoặc **SQL Server Express** miễn phí).
- **Driver kết nối**: **Microsoft ODBC Driver 18 for SQL Server** (hệ thống mặc định ưu tiên Driver 18 và tự động fallback sang **ODBC Driver 17 for SQL Server**).
- **Công cụ quản trị CSDL (tùy chọn)**: SQL Server Management Studio (SSMS) hoặc Azure Data Studio.

---

## II. CÁC BƯỚC CÀI ĐẶT & THIẾT LẬP DỰ ÁN

### Bước 1: Mở Thư Mục Dự Án & Tạo Môi Trường Ảo (Khuyến Nghị)
Mở cửa sổ dòng lệnh (PowerShell hoặc CMD) tại thư mục gốc dự án:
```powershell
cd "d:\baitap\Khoa Luan\KLCN_QuanLyPhongKhamDaKhoa"
```

Tạo và kích hoạt môi trường ảo Python:
```powershell
# Tạo môi trường ảo
python -m venv venv

# Kích hoạt trên Windows PowerShell:
.\venv\Scripts\Activate.ps1

# (Hoặc kích hoạt trên Command Prompt thông thường: .\venv\Scripts\activate.bat)
```

### Bước 2: Cài Đặt Các Gói Thư Viện Phụ Thuộc
Chạy lệnh cài đặt từ file `requirements.txt`:
```powershell
pip install -r requirements.txt
```

Danh mục các thư viện cốt lõi:
- `flask>=3.0.0`: Micro-framework phát triển Web MVC và RESTful API.
- `pyodbc>=5.3.0`: Driver kết nối và thực thi lệnh T-SQL với Microsoft SQL Server.
- `pillow>=10.0.0`: Xử lý hình ảnh y tế, nén tối ưu WebP và thumbnail kết quả cận lâm sàng.
- `reportlab>=4.0.0`: Xuất đơn thuốc và phiếu chỉ định cận lâm sàng ra PDF.
- `qrcode>=7.4.0`: Sinh mã QR VietQR dự phòng ngoại tuyến.

### Bước 3: Thiết Lập và Đồng Bộ Cơ Sở Dữ Liệu Microsoft SQL Server
Hệ thống sử dụng cơ sở dữ liệu có tên mặc định là: `quan_ly_phong_kham`.

> **Lưu ý quan trọng về việc bảo toàn dữ liệu khi làm việc nhóm (Git Pull)**:
> * Khi kéo mã nguồn mới về máy, nếu bạn đã từng tạo các bản ghi mới (bệnh nhân, lịch hẹn, đơn thuốc, tài khoản test) trên máy của mình, **tuyệt đối không chạy thẳng tệp `cosodulieu.sql` trên SSMS** vì tệp này chứa lệnh `DROP TABLE` sẽ xóa sạch dữ liệu bạn đã tạo.
> * Hãy sử dụng công cụ `sync_db.py` với các chế độ phù hợp dưới đây.

#### Lựa chọn A: Đồng bộ An toàn (Khuyến nghị cao nhất khi Git Pull - Giữ 100% dữ liệu đã tạo)
Chạy lệnh đồng bộ tự động không kèm tham số:
```powershell
python sync_db.py
```
* **Cơ chế hoạt động**:
  * Tự động dò tìm SQL Server instance (`localhost` hoặc `.\SQLEXPRESS`) và driver ODBC 17 hoặc 18.
  * Tự động tạo CSDL `quan_ly_phong_kham` nếu máy chưa có.
  * Kích hoạt chế độ **Safe Migration**: Chỉ tạo mới bảng còn thiếu (như `cai_dat_he_thong`) và bổ sung cột mới còn thiếu, **tuyệt đối không xóa bảng (`DROP TABLE`), bảo toàn 100% toàn bộ dữ liệu bạn đã tự tạo trước đó**.
  * Tự động cập nhật `config.py` nếu phát hiện cấu hình máy khác biệt.

#### Lựa chọn B: Sao chép nguyên xi dữ liệu mới nhất giữa 2 máy tính (Bằng tệp .bak)
Nếu bạn muốn máy của bạn mình có đầy đủ dữ liệu mới nhất giống hệt máy của bạn:
1. **Tại máy nguồn (máy có dữ liệu mới)**: Đăng nhập tài khoản Quản trị viên, vào mục **Sao lưu và Bảo trì** (`/admin/backups`) bấm **"Sao lưu CSDL ngay"**. Hệ thống tạo ra tệp `.bak` trong thư mục `backups/`.
2. **Gửi tệp**: Gửi tệp `.bak` đó cho bạn của bạn (qua Google Drive, Zalo hoặc mạng nội bộ).
3. **Tại máy đích (máy nhận dữ liệu)**: Đặt tệp `.bak` vào thư mục `backups/` và chạy lệnh:
   ```powershell
   python sync_db.py --restore
   ```
   *(Hoặc vào trang `/admin/backups` bấm "Phục hồi CSDL")*. CSDL trên máy đích sẽ lập tức chuyển thành bản sao hoàn chỉnh 100% của máy nguồn.

#### Lựa chọn C: Làm mới toàn bộ từ đầu theo dữ liệu mẫu gốc (Fresh Reset)
Chỉ sử dụng khi bạn muốn xóa sạch mọi dữ liệu thử nghiệm để quay về trạng thái xuất xưởng ban đầu:
```powershell
python sync_db.py --fresh
```
*(Hệ thống sẽ tự động tạo một bản sao lưu an toàn `.bak` trước khi làm sạch để có thể hoàn tác nếu cần).*

#### Lựa chọn D: Sử dụng công cụ SQL Server Management Studio (SSMS)
> **Cảnh báo**: Thao tác này sẽ xóa sạch toàn bộ các bảng hiện có và nạp lại dữ liệu mẫu gốc ban đầu:
1. Mở SSMS, kết nối tới SQL Server instance của bạn (`localhost` hoặc `.\SQLEXPRESS`).
2. Mở file script SQL có sẵn tại đường dẫn: `database/cosodulieu.sql`.
3. Bấm nút **Execute** (hoặc phím **F5**). Script sẽ tự động xóa bảng cũ, tạo mới toàn bộ 28 bảng và nạp dữ liệu mẫu ban đầu.

### Bước 4: Kiểm Tra Cấu Hình Kết Nối Trong `config.py`
Mở file `config.py` tại thư mục gốc và kiểm tra cấu hình `SQLSERVER_CONFIG`:
```python
SQLSERVER_CONFIG = {
    'driver': os.environ.get('SQL_ODBC_DRIVER', '{ODBC Driver 18 for SQL Server}'),
    'server': os.environ.get('SQL_SERVER_NAME', 'localhost'),
    'database': 'quan_ly_phong_kham',
    'trusted_connection': 'yes',
    'TrustServerCertificate': 'yes',
    'uid': 'sa',
    'pwd': 'your_password'
}
```

> **Lưu ý Driver ODBC**: Hệ thống mặc định dùng `ODBC Driver 18 for SQL Server` (đã bật `TrustServerCertificate=yes`) và tự động fallback sang `ODBC Driver 17 for SQL Server` nếu máy chưa cài Driver 18; có thể chỉ định tường minh qua biến môi trường `SQL_ODBC_DRIVER`.

---

## III. KHỞI CHẠY HỆ THỐNG

### 1. Khởi Chạy Ứng Dụng Web
Tại thư mục gốc dự án (đã kích hoạt môi trường ảo), thực thi:
```powershell
python app.py
```

Khi màn hình xuất hiện thông báo:
```text
 * Running on http://127.0.0.1:5000 (Press CTRL+C to quit)
 * Restarting with stat
 * Debugger is active!
```
Ứng dụng đã sẵn sàng! Mở trình duyệt web bất kỳ (Chrome, Edge, Firefox, Brave) và truy cập:
👉 **`http://localhost:5000`** hoặc **`http://127.0.0.1:5000`**

### 2. Chế Độ Chạy Mobile Test Server (Tùy Chọn)
Để kiểm thử riêng cổng Mobile API trên port độc lập (port 5001):
```powershell
$env:MOBILE_TOKEN_SECRET="super_secret_mobile_token_key_32bytes_long"
python run_mobile_auth_test_server.py
```

---

## IV. BẢNG TÀI KHOẢN MẪU VÀ MẬT KHẨU MẶC ĐỊNH (80 TÀI KHOẢN)

Hệ thống cho phép đăng nhập linh hoạt bằng:
- **Tên đăng nhập (Username)**
- **Số điện thoại (SĐT)**
- **Mã Bệnh nhân (`BN...`) / Mã Nhân viên (`NV...`)**

### 1. Quản Trị Viên (`ADMIN`) - Mật khẩu: `123456` hoặc `admin123`
| STT | Username / Mã | Số điện thoại | Họ và tên | Chức danh |
| :---: | :--- | :--- | :--- | :--- |
| 1 | `admin` | `0999999999` | Quản Trị Viên Hệ Thống | Giám đốc Điều hành và Quản trị Hệ thống |

### 2. Nhân Viên Lễ Tân và Thu Ngân (`LETAN`) - Mật khẩu: `123`
| STT | Username / Mã | Số điện thoại | Họ và tên | Vị trí công tác |
| :---: | :--- | :--- | :--- | :--- |
| 1 | `letan_1` | `0908111221` | Nguyễn Thị Lan | Lễ tân trưởng - Quầy tiếp đón Tầng 1 |
| 2 | `letan_2` | `0908111222` | Trần Thu Huyền | Tiếp đón và Điều phối lịch hẹn - Quầy A |
| 3 | `letan_3` | `0908111223` | Lê Phương Thảo | Thu ngân viện phí và Tiếp nhận BHYT - Quầy B |
| 4 | `letan_4` | `0908111224` | Phạm Ngọc Bích | Chăm sóc khách hàng và Hướng dẫn khám |
| 5 | `letan_5` | `0908111225` | Đỗ Thu Hà | Lễ tân ca trực và Điều phối bệnh nhân cấp cứu |

### 3. Bác Sĩ Chuyên Khoa (`BACSI`) - Mật khẩu: `123`
Hệ thống gồm 35 bác sĩ phân bổ đều cho 7 chuyên khoa lâm sàng (mỗi khoa 5 bác sĩ):

#### Khoa Nội Tổng Quát
| STT | Username | Số điện thoại | Họ và tên bác sĩ | Phòng khám |
| :---: | :--- | :--- | :--- | :--- |
| 1 | `bs_noi_1` | `0912111001` | BS. Trần Minh Quân | P.101 Nội Tổng Quát |
| 2 | `bs_noi_2` | `0912111002` | BS. Phạm Anh Tuấn | P.102 Nội Tim Mạch |
| 3 | `bs_noi_3` | `0912111003` | BS. Nguyễn Thu Trang | P.103 Nội Tiêu Hóa |
| 4 | `bs_noi_4` | `0912111004` | BS. Vũ Quốc Hưng | P.104 Nội Hô Hấp |
| 5 | `bs_noi_5` | `0912111005` | BS. Lê Hoài An | P.105 Nội Tiết |

#### Khoa Ngoại Tổng Quát
| STT | Username | Số điện thoại | Họ và tên bác sĩ | Phòng khám |
| :---: | :--- | :--- | :--- | :--- |
| 6 | `bs_ngoai_1` | `0912222001` | BS. Nguyễn Hoàng Nam | P.201 Ngoại Tổng Quát |
| 7 | `bs_ngoai_2` | `0912222002` | BS. Phan Thanh Phong | P.202 Ngoại Xương Khớp |
| 8 | `bs_ngoai_3` | `0912222003` | BS. Đinh Văn Hùng | P.203 Ngoại Tiết Niệu |
| 9 | `bs_ngoai_4` | `0912222004` | BS. Hoàng Đức Lâm | P.204 Ngoại Tiêu Hóa |
| 10 | `bs_ngoai_5` | `0912222005` | BS. Trịnh Văn Long | P.205 Tiểu Phẫu và Vết Thương |

#### Khoa Nhi
| STT | Username | Số điện thoại | Họ và tên bác sĩ | Phòng khám |
| :---: | :--- | :--- | :--- | :--- |
| 11 | `bs_nhi_1` | `0912333001` | BS. Lê Thị Mai | P.301 Khám Nhi Chung |
| 12 | `bs_nhi_2` | `0912333002` | BS. Dương Diệu Linh | P.302 Nhi Hô Hấp |
| 13 | `bs_nhi_3` | `0912333003` | BS. Ngô Đình Quân | P.303 Nhi Dinh Dưỡng |
| 14 | `bs_nhi_4` | `0912333004` | BS. Phạm Thúy Hằng | P.304 Tiêm Chủng Trẻ Em |
| 15 | `bs_nhi_5` | `0912333005` | BS. Đỗ Tuấn Nghĩa | P.305 Nhi Sơ Sinh |

#### Khoa Răng Hàm Mặt
| STT | Username | Số điện thoại | Họ và tên bác sĩ | Phòng khám |
| :---: | :--- | :--- | :--- | :--- |
| 16 | `bs_rhm_1` | `0912444001` | BS. Hoàng Đức Duy | P.401 Nha Khoa Tổng Quát |
| 17 | `bs_rhm_2` | `0912444002` | BS. Đoàn Minh Khang | P.402 Phục Hình Răng Sứ |
| 18 | `bs_rhm_3` | `0912444003` | BS. Vũ Hồng Loan | P.403 Chỉnh Nha và Niềng Răng |
| 19 | `bs_rhm_4` | `0912444004` | BS. Mai Văn Trọng | P.404 Tiểu Phẫu Răng Khôn |
| 20 | `bs_rhm_5` | `0912444005` | BS. Nguyễn Bích Thủy | P.405 Cấy Ghép Implant |

#### Khoa Sản - Phụ Khoa
| STT | Username | Số điện thoại | Họ và tên bác sĩ | Phòng khám |
| :---: | :--- | :--- | :--- | :--- |
| 21 | `bs_san_1` | `0912555001` | BS. Đặng Thu Hương | P.501 Quản Lý Thai Kỳ |
| 22 | `bs_san_2` | `0912555002` | BS. Trần Kiều Nga | P.502 Khám Phụ Khoa Định Kỳ |
| 23 | `bs_san_3` | `0912555003` | BS. Nguyễn Thanh Huyền | P.503 Tầm Soát Ung Thư Phụ Khoa |
| 24 | `bs_san_4` | `0912555004` | BS. Bùi Thị Minh Tâm | P.504 Tư Vấn Tiền Sản |
| 25 | `bs_san_5` | `0912555005` | BS. Lê Tuyết Lan | P.505 Kế Hoạch Hóa Gia Đình |

#### Khoa Tai Mũi Họng
| STT | Username | Số điện thoại | Họ và tên bác sĩ | Phòng khám |
| :---: | :--- | :--- | :--- | :--- |
| 26 | `bs_tmh_1` | `0912666001` | BS. Võ Thanh Bình | P.601 Nội Soi Tai Mũi Họng |
| 27 | `bs_tmh_2` | `0912666002` | BS. Hoàng Quốc Tuấn | P.602 Bệnh Lý Mũi Xoang |
| 28 | `bs_tmh_3` | `0912666003` | BS. Nguyễn Thị Thục Anh | P.603 Bệnh Lý Họng và Thanh Quản |
| 29 | `bs_tmh_4` | `0912666004` | BS. Trương Hoài Nam | P.604 Thính Lực và Tiền Đình |
| 30 | `bs_tmh_5` | `0912666005` | BS. Chu Đức Cảnh | P.605 Khám Tai Mũi Họng Nhi |

#### Khoa Mắt
| STT | Username | Số điện thoại | Họ và tên bác sĩ | Phòng khám |
| :---: | :--- | :--- | :--- | :--- |
| 31 | `bs_mat_1` | `0912777001` | BS. Đỗ Viết Thắng | P.701 Đo Khúc Xạ và Đáy Mắt |
| 32 | `bs_mat_2` | `0912777002` | BS. Lê Khánh Linh | P.702 Khám Mắt Tổng Quát |
| 33 | `bs_mat_3` | `0912777003` | BS. Nguyễn Hữu Đạt | P.703 Bệnh Lý Giác Mạc và Thể Thủy Tinh |
| 34 | `bs_mat_4` | `0912777004` | BS. Phạm Hồng Nhung | P.704 Nhược Thị và Tật Khúc Xạ Học Đường |
| 35 | `bs_mat_5` | `0912777005` | BS. Vũ Văn Hải | P.705 Glaucoma và Bệnh Nhãn Áp |

### 4. Dược Sĩ và Quản Lý Kho Dược (`DUOCSI`) - Mật khẩu: `123`
| STT | Username / Mã | Số điện thoại | Họ và tên | Chức năng phụ trách |
| :---: | :--- | :--- | :--- | :--- |
| 1 | `duocsi_1` | `0908222331` | Dược sĩ Phạm Hoàng Minh | Quầy phát thuốc BHYT |
| 2 | `duocsi_2` | `0908222332` | Dược sĩ Nguyễn Thị Kim Oanh | Quầy phát thuốc theo yêu cầu |
| 3 | `duocsi_3` | `0908222333` | Dược sĩ Vũ Đình Trọng | Quản lý kho chẵn |
| 4 | `duocsi_4` | `0908222334` | Dược sĩ Hoàng Thanh Trúc | Kiểm định hạn dùng |
| 5 | `duocsi_5` | `0908222335` | Dược sĩ Trần Văn Phúc | Theo dõi xuất nhập tồn |

### 5. Kỹ Thuật Viên Cận Lâm Sàng (`KTV`) - 14 Tài khoản (Mật khẩu: `123`)
| STT | Username / Mã | Số điện thoại | Họ và tên | Bộ phận chuyên môn phụ trách |
| :---: | :--- | :--- | :--- | :--- |
| 1 | `ktv_1` | `0908333441` | KTV. Võ Anh Đức | KTV Trưởng Xét nghiệm Huyết học - Hóa sinh |
| 2 | `ktv_2` | `0908333442` | KTV. Hoàng Văn Cường | KTV Chẩn đoán hình ảnh - Chụp X-Quang kỹ thuật số |
| 3 | `ktv_3` | `0908333443` | KTV. Đặng Mỹ Linh | KTV Siêu âm tổng quát và Doppler mạch máu |
| 4 | `ktv_4` | `0908333444` | KTV. Bùi Quốc Tuấn | KTV Thăm dò chức năng và Điện tâm đồ ECG |
| 5 | `ktv_5` | `0908333445` | KTV. Lê Thùy Trang | KTV Xét nghiệm Vi sinh - Nước tiểu |
| 6 | `ktv_6` | `0908333446` | KTV. Nguyễn Minh Khôi | KTV Thủ thuật Ngoại khoa, Bó bột và Chăm sóc vết mổ |
| 7 | `ktv_7` | `0908333447` | KTV. Phan Thanh Trúc | KTV Siêu âm Cơ xương khớp và Mô mềm Ngoại khoa |
| 8 | `ktv_8` | `0908333448` | KTV. Trần Bảo Vy | KTV Xét nghiệm Vi mẫu và Phun khí dung Nhi khoa |
| 9 | `ktv_9` | `0908333449` | KTV. Trương Gia Huy | KTV Thăm dò chức năng và Test dị ứng Nhi khoa |
| 10 | `ktv_10` | `0908333450` | KTV. Vũ Ngọc Diệp | KTV Chụp X-Quang Răng Panorama toàn cảnh và Cận chóp |
| 11 | `ktv_11` | `0908333451` | KTV. Lý Hữu Nghĩa | KTV Cạo vôi siêu âm, Lấy dấu chỉnh nha và Scan hàm 3D |
| 12 | `ktv_12` | `0908333452` | KTV. Huỳnh Mai Phương | KTV Monitoring Sản khoa và Lấy mẫu Pap Smear |
| 13 | `ktv_13` | `0908333453` | KTV. Đỗ Quang Khải | KTV Đo Thính lực đơn âm và Nội soi Tai Mũi Họng |
| 14 | `ktv_14` | `0908333454` | KTV. Mai Xuân Nhi | KTV Đo Khúc xạ tự động, Bản đồ Giác mạc và Nhãn áp |

### 6. Khách Hàng / Bệnh Nhân (`BENHNHAN`) - 20 Tài khoản mẫu (Mật khẩu: `123` hoặc `123456`)
| STT | Username / Mã BN | Số điện thoại | Họ và tên | Tình trạng thẻ BHYT |
| :---: | :--- | :--- | :--- | :--- |
| 1 | `hoangbaonam` | `0901234561` | Hoàng Bảo Nam | **Đã có thẻ BHYT** (`DN4790123456789`) |
| 2 | `0926677889` | `0926677889` | Hoàng Mỹ Duyên | **Đã có thẻ BHYT** (`4790445566`) |
| 3 | `0989900112` | `0989900112` | Mai Văn Khiêm | **Chưa có thẻ BHYT** (Khám viện phí 100%) |
| 4 | `0901234562` | `0901234562` | Trần Thị Thu Hà | Đã có thẻ BHYT |
| 5 | `0901234563` | `0901234563` | Nguyễn Văn Hùng | Đã có thẻ BHYT |
| 6 | `0901234564` | `0901234564` | Lê Minh Anh | Đã có thẻ BHYT |
| 7 | `0901234565` | `0901234565` | Phạm Đức Trọng | Đã có thẻ BHYT |
| 8 | `0901234566` | `0901234566` | Đỗ Thị Bích Ngân | Đã có thẻ BHYT |
| 9 | `0901234567` | `0901234567` | Vũ Đình Khang | Đã có thẻ BHYT |
| 10 | `0901234568` | `0901234568` | Bùi Tuyết Mai | Đã có thẻ BHYT |
| 11 | `0901234569` | `0901234569` | Đặng Quốc Bảo | Đã có thẻ BHYT |
| 12 | `0901234570` | `0901234570` | Phan Mỹ Duyên | Đã có thẻ BHYT |
| 13 | `0981122334` | `0981122334` | Lê Hoàng Long | Đã có thẻ BHYT |
| 14 | `0972233445` | `0972233445` | Vũ Thị Bích Ngọc | Đã có thẻ BHYT |
| 15 | `0963344556` | `0963344556` | Đặng Quốc Bảo | Đã có thẻ BHYT |
| 16 | `0944455667` | `0944455667` | Phạm Thanh Thảo | Đã có thẻ BHYT |
| 17 | `0935566778` | `0935566778` | Trịnh Đình Trọng | Đã có thẻ BHYT |
| 18 | `0917788990` | `0917788990` | Bùi Hải Đăng | Đã có thẻ BHYT |
| 19 | `0908899001` | `0908899001` | Nguyễn Khánh Vy | Đã có thẻ BHYT |
| 20 | `0970011223` | `0970011223` | Đỗ Thị Kim Chi | Đã có thẻ BHYT |

---

## V. KỊCH BẢN KIỂM THỬ QUY TRÌNH Y TẾ KHÉP KÍN (END-TO-END DEMO)

Để đánh giá toàn diện hoạt động của hệ thống, người kiểm thử có thể thực hiện tuần tự theo luồng nghiệp vụ 7 bước sau:

### Kịch Bản: Bệnh nhân Hoàng Bảo Nam đặt khám Chuyên sâu Tim mạch -> Khám EMR -> Chỉ định CLS -> Thu ngân BHYT -> Cấp phát thuốc

```mermaid
sequenceDiagram
    autonumber
    actor BN as Bệnh nhân (hoangbaonam)
    actor LT as Lễ tân (letan_1)
    actor BS as Bác sĩ (bs_noi_2)
    actor KTV as Kỹ thuật viên (ktv_1)
    actor TN as Thu ngân (letan_3)
    actor DS as Dược sĩ (duocsi_1)

    BN->>BN: 1. Vào /pricing -> Bấm Đặt khám 'Khám chuyên sâu Tim mạch'
    BN->>BN: 2. Tự động chọn Khoa Nội, Dịch vụ & Bác sĩ -> Gửi phiếu hẹn
    LT->>LT: 3. Vào /admin/reception -> Tiếp nhận, đo huyết áp, cấp STT
    BS->>BS: 4. Mở /admin/emr -> Khám bệnh, nhập ICD-10, chỉ định CLS Điện tim
    KTV->>KTV: 5. Vào /admin/lab -> Nhập kết quả điện tim & đính kèm ảnh
    BS->>BS: 6. Xem kết quả CLS -> Kê đơn thuốc -> Lưu & Hoàn thành khám
    TN->>TN: 7. Vào /admin/billing -> Xem hóa đơn tự động trừ BHYT -> Thu tiền
    DS->>DS: 8. Vào /admin/pharmacy -> Kiểm tra đơn đã đóng tiền -> Phát thuốc
```

#### Bước 1: Bệnh nhân đặt khám từ bảng giá
1. Truy cập `http://localhost:5000/pricing`.
2. Tìm dịch vụ *"Khám chuyên sâu Tim mạch và Tăng huyết áp"* (giá gốc 200.000 đ, BHYT trả 80%).
3. Bấm nút **Đặt khám**.
4. Hệ thống chuyển sang trang đặt lịch `http://localhost:5000/patient/booking`:
   - Chuyên khoa *Khoa Nội Tổng Quát* đã được chọn tự động.
   - Hình thức khám *Khám chuyên sâu Tim mạch* được chọn sẵn kèm giá niêm yết 200.000 đ.
   - Tóm tắt phiếu hẹn hiển thị chính xác.
5. Chọn giờ khám phù hợp và bấm **Xác nhận Đặt Lịch**.

#### Bước 2: Lễ tân tiếp đón bệnh nhân tại quầy
1. Đăng xuất và đăng nhập tài khoản Lễ tân: `letan_1` / `123`.
2. Truy cập phân hệ **Tiếp đón** (`/admin/reception`).
3. Tìm bệnh nhân *Hoàng Bảo Nam* trong danh sách chờ tiếp nhận.
4. Nhập chỉ số sinh hiệu (Huyết áp: `120/80`, Mạch: `75`, Nhiệt độ: `36.8`, SpO2: `98%`).
5. Bấm **Tiếp nhận & Cấp số khám**. Bệnh nhân được chuyển thẳng vào buồng khám của bác sĩ.

#### Bước 3: Bác sĩ thực hiện Bệnh án điện tử EMR 4 bước
1. Đăng nhập tài khoản Bác sĩ Nội: `bs_noi_2` / `123`.
2. Truy cập phân hệ **Khám bệnh EMR** (`/admin/emr`).
3. Chọn hồ sơ của bệnh nhân *Hoàng Bảo Nam*:
   - **Bước 1 - Khám lâm sàng**: Nhập triệu chứng, tiền sử, chọn mã bệnh ICD-10: `I10 - Tăng huyết áp vô căn`.
   - **Bước 2 - Chỉ định Cận lâm sàng**: Chọn dịch vụ *"Đo điện tim (ECG)"*. Giao diện hiển thị giá gốc và ghi chú BHYT. Bấm gửi chỉ định.
   - **Bước 3 - Kê đơn thuốc**: Thêm thuốc hạ áp (VD: Amlodipine 5mg, ngày 1 viên buổi sáng x 30 ngày).
   - **Bước 4 - Kết luận & Dặn dò**: Nhập lời dặn, hẹn tái khám sau 30 ngày.
   - Bấm **Hoàn tất khám & Xuất phiếu**. Hệ thống tự động sinh hóa đơn viện phí và đẩy đơn thuốc sang Nhà thuốc.

#### Bước 4: Kỹ thuật viên trả kết quả xét nghiệm
1. Đăng nhập tài khoản KTV: `ktv_1` / `123`.
2. Truy cập phân hệ **Cận lâm sàng** (`/admin/lab`).
3. Tìm chỉ định của bệnh nhân, nhập kết luận: *"Nhịp xoang đều, tần số 75ck/phút, không có rối loạn tái cực"*.
4. Bấm **Trả kết quả xét nghiệm**.

#### Bước 5: Quyết toán viện phí có trừ BHYT
1. Đăng nhập tài khoản Thu ngân: `letan_3` / `123`.
2. Truy cập phân hệ **Viện phí** (`/admin/billing`).
3. Mở hóa đơn vừa sinh của bệnh nhân *Hoàng Bảo Nam*:
   - Tổng chi phí (giá gốc): Gồm tiền khám + tiền điện tim + tiền thuốc.
   - Dòng **Quỹ BHYT chi trả / hoàn trả**: Hiển thị rõ ràng số tiền BHYT đã hỗ trợ khấu trừ.
   - Số tiền thực thu người bệnh thanh toán = `Tổng giá gốc - Quỹ BHYT trả`.
4. Bấm **Xác nhận thanh toán** (Tiền mặt hoặc Chuyển khoản QR). In phiếu thu.

#### Bước 6: Nhà thuốc cấp phát thuốc tự động trừ kho
1. Đăng nhập tài khoản Dược sĩ: `duocsi_1` / `123`.
2. Truy cập phân hệ **Quầy thuốc** (`/admin/pharmacy`).
3. Đơn thuốc của bệnh nhân lúc này đã chuyển sang trạng thái xanh: `Đã đóng viện phí - Đủ điều kiện phát thuốc`.
4. Bấm **Xác nhận phát thuốc**.
5. Hệ thống cập nhật trạng thái đơn thuốc hoàn tất và tự động trừ số lượng tồn kho tương ứng trong bảng `thuoc`.

---

## VI. BẬT/TẮT CHẾ ĐỘ BẢO TRÌ & SAO LƯU CƠ SỞ DỮ LIỆU

### 1. Bật/Tắt Chế Độ Bảo Trì Độc Lập
1. Đăng nhập tài khoản Admin: `admin` / `123456`.
2. Vào mục **Sao lưu & Bảo trì** (`/admin/backups`).
3. Tại khối **Cài đặt chế độ bảo trì hệ thống**:
   - Gạt nút **Bảo trì Cổng Bệnh nhân (`maintenance_patient`)**: Bệnh nhân vẫn xem được trang chủ, nhưng khi bấm Đặt khám, Bệnh án hoặc Viện phí sẽ nhận thông báo hệ thống đang bảo trì.
   - Gạt nút **Bảo trì Cổng Nhân viên (`maintenance_staff`)**: Nhân viên y tế tạm thời không thao tác phân hệ nghiệp vụ để bảo trì kỹ thuật.
4. Sau khi hoàn thành nâng cấp, gạt tắt để mở lại bình thường.

### 2. Sao Lưu & Phục Hồi CSDL
- **Tạo bản sao lưu tức thì**: Bấm nút **Sao lưu CSDL ngay** trên giao diện `/admin/backups`. File `.bak` sẽ được lưu tự động vào thư mục `backups/`.
- **Tải file sao lưu**: Bấm biểu tượng download để lưu trữ offline.
- **Phục hồi CSDL**: Chọn bản backup mong muốn và bấm **Phục hồi CSDL** để đưa toàn bộ dữ liệu về trạng thái sao lưu tương ứng.

---

## VII. BỘ KIỂM THỬ TỰ ĐỘNG (AUTOMATED TEST SUITE)

Hệ thống tích hợp sẵn 33 bộ unit test hồi quy kiểm tra toàn diện:
```powershell
python -m unittest discover tests
```

Kết quả mong đợi:
```text
Ran 33 tests in 1.962s
OK
```

Chạy toàn bộ bộ kiểm thử tự động (bao gồm kiểm tra BHYT, thanh toán VietQR, phân quyền và bảo mật):
```powershell
python -m unittest discover -s tests -v
```

---

## VIII. XỬ LÝ SỰ CỐ THƯỜNG GẶP (TROUBLESHOOTING)

1. **Lỗi `Login failed for user` hoặc `Cannot connect to SQL Server`**:
   - Mở `SQL Server Configuration Manager`, kiểm tra dịch vụ `SQL Server (MSSQLSERVER)` hoặc `SQL Server (SQLEXPRESS)` đã ở trạng thái **Running**.
   - Kiểm tra giao thức `TCP/IP` đã được **Enabled**.
   - Mở file `config.py` và đảm bảo tên server trong `'server'` khớp với tên SQL instance trên máy của bạn (ví dụ `localhost` hoặc `.\SQLEXPRESS`).

2. **Lỗi `Can't open lib 'ODBC Driver 18 for SQL Server'` hoặc không tìm thấy driver ODBC**:
   - Hệ thống tự động fallback giữa Driver 18 và Driver 17; nếu máy chưa cài cả hai, tải và cài đặt miễn phí từ trang chủ Microsoft *"Microsoft ODBC Driver 18 for SQL Server"* (hoặc Driver 17).
   - Bạn cũng có thể cấu hình biến môi trường `SQL_ODBC_DRIVER` (tham khảo `.env.example`).

3. **Cổng 5000 bị chiếm dụng (Port 5000 in use)**:
   - Chạy ứng dụng trên cổng khác:
     ```powershell
     python -c "from app import app; app.run(port=5050, debug=True)"
     ```
   - Truy cập: `http://localhost:5050`.
