# HỆ THỐNG QUẢN LÝ PHÒNG KHÁM ĐA KHOA H2T HEALTHCARE

[![Python Version](https://img.shields.io/badge/Python-3.9%20%7C%203.10%20%7C%203.11%20%7C%203.12-blue.svg)](https://www.python.org/)
[![Framework](https://img.shields.io/badge/Framework-Flask%203.0+-green.svg)](https://flask.palletsprojects.com/)
[![Architecture](https://img.shields.io/badge/Architecture-MVC%20Pattern-orange.svg)]()
[![Database Support](https://img.shields.io/badge/Database-Microsoft%20SQL%20Server%20(100%25%20T--SQL)-red.svg)]()
[![Frontend](https://img.shields.io/badge/Frontend-TailwindCSS%20%7C%20HTML5-teal.svg)]()
[![Security](https://img.shields.io/badge/Security-RBAC%20%7C%20CSRF%20%7C%20Audit%20Log-purple.svg)]()
[![Unit Tests](https://img.shields.io/badge/Tests-93%20Passed%20(100%25)-success.svg)]()

Hệ thống ứng dụng Web quản lý phòng khám đa khoa theo mô hình kiến trúc MVC (Model - View - Controller), vận hành cục bộ (local Windows) trên nền tảng **Microsoft SQL Server**. Hệ thống số hóa trọn vẹn quy trình y tế khép kín: từ cổng thông tin công khai, đặt lịch khám ma trận hai chiều, bàn tiếp đón cấp số thứ tự và Kiosk sảnh chờ, bệnh án điện tử EMR 4 bước, điều phối cận lâm sàng và hình ảnh y tế, nhà thuốc và tồn kho dược phẩm, quyết toán viện phí có khấu trừ BHYT theo tỷ lệ dịch vụ và VietQR, sao lưu và phục hồi CSDL (`.bak`/`.zip`), bảo trì độc lập theo phân hệ, đến bộ REST API cho ứng dụng di động.

---

## MỤC LỤC
1. [Sơ Đồ Kiến Trúc và Luồng Vận Hành](#1-sơ-đồ-kiến-trúc-và-luồng-vận-hành)
2. [Cấu Trúc Thư Mục Dự Án](#2-cấu-trúc-thư-mục-dự-án)
3. [Hướng Dẫn Cài Đặt và Khởi Chạy Local (Windows)](#3-hướng-dẫn-cài-đặt-và-khởi-chạy-local-windows)
4. [Ma Trận Phân Quyền và Quản Trị Tài Khoản](#4-ma-trận-phân-quyền-và-quản-trị-tài-khoản)
5. [Danh Sách Đầy Đủ 82 Tài Khoản Hiện Có](#5-danh-sách-đầy-đủ-82-tài-khoản-hiện-có)
6. [Chi Tiết 34 Bảng Cơ Sở Dữ Liệu SQL Server](#6-chi-tiết-34-bảng-cơ-sở-dữ-liệu-sql-server)
7. [Các Phân Hệ Chức Năng Nòng Cốt](#7-các-phân-hệ-chức-năng-nòng-cốt)
8. [Kiểm Thử và Đảm Bảo Chất Lượng](#8-kiểm-thử-và-đảm-bảo-chất-lượng)

---

## 1. SƠ ĐỒ KIẾN TRÚC VÀ LUỒNG VẬN HÀNH

### Kiến Trúc Hệ Thống (MVC và Bảo Mật Phân Tầng)
```mermaid
flowchart TD
    Client["Client (Trình duyệt Web Desktop/Mobile và Mobile App)"] --> AppGateway["Flask Application Gateway (app.py)"]

    subgraph SecurityLayer["Tầng Bảo Mật và Kiểm Soát Truy Cập (core/security.py)"]
        RBAC["Kiểm soát quyền truy cập 6 vai trò (RBAC Decorators)"]
        Sanitize["Làm sạch HTML đầu vào và Chống XSS / CSRF / Rate Limit"]
        MaintEngine["Động cơ Bảo trì Độc lập (Bệnh nhân / Nhân viên / Từng trang)"]
    end

    AppGateway --> SecurityLayer

    subgraph ControllerLayer["Tầng Điều Khiển Nghiệp Vụ (controllers/)"]
        AuthController["auth_controller.py (Đăng nhập, Đăng ký, Quên mật khẩu OTP)"]
        HomeController["home_controller.py (Trang chủ, Bảng giá, Chuyên khoa, Bác sĩ, Kiosk)"]
        PatientController["patient_controller.py (Đặt lịch ma trận, Bệnh án, Kết quả CLS, Viện phí)"]
        AdminController["admin_controller.py (EMR, Tiếp đón, Kho dược, Viện phí, Báo cáo, Sao lưu)"]
        ApiController["controllers/api/ (REST API nội bộ theo 9 phân hệ)"]
        PaymentController["payment_controller.py (VietQR và Webhook SePay/Casso)"]
        MobileController["mobile_auth_controller.py và mobile_patient_controller.py"]
    end

    SecurityLayer --> ControllerLayer

    subgraph ModelLayer["Tầng Mô Hình Dữ Liệu Thực Thể (models/)"]
        UserModel["UserModel và PatientModel"]
        AppointmentModel["AppointmentModel (Ma trận ca trực hai chiều)"]
        MedicalRecordModel["MedicalRecordModel (EMR lâm sàng 4 bước)"]
        PharmacyModel["PharmacyModel (Duyệt đơn, cấp phát và tồn kho)"]
        BillingModel["BillingModel (Hóa đơn và Khấu trừ BHYT)"]
        ClinicModel["ClinicModel, ScheduleModel và BackupModel"]
    end

    ControllerLayer --> ModelLayer

    subgraph DatabaseLayer["Hệ Quản Trị CSDL Microsoft SQL Server"]
        SQL[(Database: quan_ly_phong_kham<br>34 Bảng Thực Thể Chuẩn T-SQL)]
    end

    ModelLayer -->|pyodbc + Parameterized SQL| DatabaseLayer
```

### Luồng Vận Hành Y Tế Khép Kín
```mermaid
sequenceDiagram
    autonumber
    actor BN as Bệnh Nhân
    actor LT as Lễ Tân / Thu Ngân
    actor BS as Bác Sĩ Chuyên Khoa
    actor KTV as Kỹ Thuật Viên CLS
    actor DS as Dược Sĩ Quầy Thuốc

    BN->>LT: 1. Đặt lịch trực tuyến (hoặc tiếp đón trực tiếp tại quầy)
    LT->>LT: 2. Tiếp nhận, ghi sinh hiệu, cấp STT và gọi khám
    LT->>BS: 3. Chuyển hồ sơ vào hàng đợi buồng khám trên Kiosk/EMR
    BS->>BS: 4. Khám lâm sàng và chẩn đoán ICD-10
    BS->>KTV: 5. Chỉ định Cận lâm sàng (Xét nghiệm, Siêu âm, X-Quang)
    KTV->>KTV: 6. Nhập kết quả, tải ảnh chụp y tế
    KTV-->>BS: 7. Gửi kết quả CLS về EMR để Bác sĩ duyệt
    BS->>BS: 8. Kê đơn thuốc (kiểm tra dị ứng), hẹn tái khám và hoàn tất khám
    BN->>DS: 9. Chọn Mua tại bệnh viện (hoặc Tự mua ngoài)
    DS->>DS: 10. Duyệt đơn thuốc và xuất PDF đơn thuốc / phiếu chỉ định
    BN->>LT: 11. Thanh toán Tiền mặt hoặc VietQR (tự động trừ BHYT theo dịch vụ)
    DS->>DS: 12. Xuất kho cấp phát thuốc và trừ tồn kho thực tế
```

---

## 2. CẤU TRÚC THƯ MỤC DỰ ÁN

```text
KLCN_QuanLyPhongKhamDaKhoa/
├── app.py                         # Điểm khởi chạy ứng dụng Flask local, Blueprints và Scheduler nền
├── config.py                      # Cấu hình kết nối SQL Server, SMTP, VietQR, Auto-backup và Google Maps
├── sync_db.py                     # Công cụ tự động phát hiện SQL Server và đồng bộ CSDL an toàn
├── .env.example                   # Mẫu cấu hình biến môi trường chạy local trên Windows
├── requirements.txt               # Thư viện Python (flask, pyodbc, pillow, reportlab, qrcode)
├── README.md                      # Tài liệu tổng quan và danh sách tài khoản hệ thống
│
├── controllers/                   # Tầng điều khiển (Thin Controllers)
│   ├── api/                       # REST API nội bộ chia theo 9 phân hệ (admin_system, appointments, billing, catalog, emr, lab, patients, pharmacy, staff_schedule)
│   ├── admin_controller.py        # Nghiệp vụ quản trị, EMR, tiếp đón, dược, viện phí, báo cáo, sao lưu
│   ├── api_controller.py          # Facade tương thích ngược cho api_bp
│   ├── auth_controller.py         # Đăng nhập, đăng ký, đổi mật khẩu, quên mật khẩu OTP
│   ├── home_controller.py         # Trang chủ, bảng giá, chuyên khoa, bác sĩ, Kiosk sảnh chờ
│   ├── mobile_auth_controller.py  # API xác thực Bearer Token cho ứng dụng di động
│   ├── mobile_patient_controller.py # API bệnh nhân cho ứng dụng di động
│   ├── patient_controller.py      # Cổng bệnh nhân trực tuyến
│   └── payment_controller.py      # Thanh toán VietQR và Webhook
│
├── models/                        # Tầng mô hình dữ liệu và nghiệp vụ SQL Server
│   ├── appointment_model.py       # Lịch hẹn, tiếp đón, hàng chờ và gợi ý giờ khám
│   ├── article_model.py           # Bài viết y tế và làm sạch HTML
│   ├── backup_model.py            # Sao lưu và phục hồi CSDL (.bak và gói .zip)
│   ├── banner_model.py            # Banner trang chủ
│   ├── billing_model.py           # Hóa đơn, chi tiết hóa đơn và đối soát doanh thu
│   ├── clinic_model.py            # Chuyên khoa, phòng khám, dịch vụ và thống kê báo cáo
│   ├── feedback_model.py          # Phản hồi, đánh giá sao và hòm thư góp ý
│   ├── medical_record_model.py    # Hồ sơ khám EMR, cận lâm sàng và kê đơn
│   ├── notification_model.py      # Thông báo in-app và SSE
│   ├── patient_model.py           # Hồ sơ bệnh nhân, sinh hiệu, dị ứng và tiền sử bệnh
│   ├── pharmacy_model.py          # Kho dược phẩm, duyệt đơn, xuất kho và nhập kho
│   ├── schedule_model.py          # Lịch làm việc, ca trực và giờ công nhân sự
│   ├── system_setting_model.py    # Cấu hình hệ thống và chế độ bảo trì độc lập
│   └── user_model.py              # Tài khoản, phân quyền RBAC, đổi và đặt lại mật khẩu
│
├── core/                          # Thư viện lõi và bảo mật
│   ├── audit.py                   # Nhật ký kiểm toán (audit_log)
│   ├── billing_policy.py          # Quy tắc tính tiền và khấu trừ BHYT theo tỷ lệ dịch vụ
│   ├── catalog.py                 # Danh mục y tế chuẩn hóa
│   ├── clinical_data.py           # Chuẩn hóa hiển thị dữ liệu lâm sàng
│   ├── csrf.py                    # Bảo vệ CSRF cho form và API web
│   ├── csv_service.py             # Xuất và nhập dữ liệu CSV
│   ├── database.py                # Kết nối SQL Server (tự nhận diện instance/ODBC Driver 17 và 18)
│   ├── emr_workflow.py            # Kiểm tra luồng EMR và đơn thuốc
│   ├── exam_services.py           # Ánh xạ dịch vụ khám theo chuyên khoa
│   ├── formatters.py              # Bộ lọc định dạng tiền tệ và ngày giờ Jinja2
│   ├── html_sanitizer.py          # Bộ lọc chống XSS cho nội dung bài viết
│   ├── image_service.py           # Xử lý ảnh tải lên
│   ├── medical_media.py           # Lưu trữ và phân phối ảnh cận lâm sàng
│   ├── mobile_auth.py             # Xác thực và thu hồi token Mobile
│   ├── notification_service.py    # Nhắc lịch nền và gửi email SMTP
│   ├── password_reset.py          # Tạo và xác thực OTP quên mật khẩu
│   ├── payment.py                 # Tạo VietQR EMVCo và xác thực chữ ký Webhook
│   ├── pdf_service.py             # Xuất PDF phiếu chỉ định và đơn thuốc bằng ReportLab
│   ├── pharmacy_safety.py         # Kiểm tra tồn kho, dị ứng chéo và trạng thái đơn thuốc
│   ├── rate_limit.py              # Giới hạn đăng nhập sai và chống brute-force
│   ├── scheduling.py              # Khóa giao dịch sp_getapplock và kiểm tra ca trực
│   ├── security.py                # Băm mật khẩu scrypt, RBAC và kiểm tra phạm vi dữ liệu
│   ├── specialty_catalog.py       # Đồng bộ dịch vụ chuyên ngành
│   └── validators.py              # Kiểm tra hợp lệ dữ liệu đầu vào
│
├── database/                      # Script T-SQL khởi tạo và nâng cấp an toàn
│   ├── cosodulieu.sql             # Toàn bộ schema và dữ liệu gốc SQL Server
│   ├── legacy_bridge.py           # Cầu nối tương thích khởi tạo CSDL
│   └── migrations/                # Các bản migration tăng dần an toàn
│
├── docs/                          # Bộ tài liệu trọng tâm của hệ thống
│   ├── HUONG_DAN_CHAY_DEMO.md     # Hướng dẫn cài đặt, phục hồi sao lưu và chạy demo
│   ├── HUONG_DAN_VIETQR.md        # Hướng dẫn cấu hình VietQR, mã BIN và Webhook
│   ├── QUY_TRINH_NGHIEP_VU_HE_THONG.md # Đặc tả 10 quy trình nghiệp vụ y tế khép kín
│   └── bao_cao_kiem_thu_toan_dien.md   # Danh mục tính năng và báo cáo kiểm thử E2E
├── templates/                     # Giao diện HTML Jinja2 (Public, Patient, Admin, Auth, Errors, Maintenance)
├── static/                        # Tài nguyên tĩnh (CSS, JS, Ảnh)
├── backups/                       # Lưu trữ file sao lưu .bak và .zip cục bộ
└── tests/                         # Bộ kiểm thử tự động cô lập (7 file test, 93 test cases)
```

---

## 3. HƯỚNG DẪN CÀI ĐẶT VÀ KHỞI CHẠY LOCAL (WINDOWS)

### Bước 1: Cài đặt thư viện Python
```powershell
pip install -r requirements.txt
```
Yêu cầu máy Windows đã cài:
- Python 3.9 đến 3.12
- Microsoft SQL Server (Bản Express hoặc Developer) và **ODBC Driver 17** hoặc **18 for SQL Server**

### Bước 2: Cấu hình biến môi trường (tùy chọn)
Sao chép `.env.example` thành `.env` nếu bạn muốn tùy chỉnh `SECRET_KEY`, VietQR hoặc SMTP gửi email OTP:
```powershell
copy .env.example .env
```
Mặc định trên Windows sử dụng `Windows Authentication` (`SQL_TRUSTED_CONNECTION=yes`) và `sync_db.py` tự động dò instance SQL Server (`localhost` hoặc `.\SQLEXPRESS`) cùng ODBC Driver phù hợp.

### Bước 3: Đồng bộ Cơ sở dữ liệu
```powershell
python sync_db.py
```
- **Mặc định (`python sync_db.py`)**: Giữ nguyên dữ liệu hiện có, chỉ bổ sung bảng/cột mới từ `database/migrations/`.
- **Phục hồi từ bản `.bak` (`python sync_db.py --restore`)**: Khôi phục từ file `.bak` mới nhất trong thư mục `backups/`.
- **Khởi tạo lại từ đầu (`python sync_db.py --fresh`)**: Tạo lại toàn bộ CSDL từ `database/cosodulieu.sql` (chỉ dùng khi muốn reset về dữ liệu gốc).

### Bước 4: Khởi chạy ứng dụng
```powershell
python app.py
```
Mở trình duyệt truy cập địa chỉ: **`http://127.0.0.1:5000`**

---

## 4. MA TRẬN PHÂN QUYỀN VÀ QUẢN TRỊ TÀI KHOẢN

### 4.1 Ma Trận Phân Quyền 6 Vai Trò (`RBAC`)

| Phân Hệ và Hành Động Nghiệp Vụ | ADMIN | BACSI | LETAN | DUOCSI | KTV | BENHNHAN | Khách chưa đăng nhập |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **Xem Trang chủ, Bảng giá, Chuyên khoa, Bác sĩ, Kiosk** | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ |
| **Đặt lịch khám trực tuyến (Ma trận 2 chiều)** | ✓ | — | — | — | — | ✓ | Chuyển Login |
| **Xem Bệnh án cá nhân, Đơn thuốc, Kết quả CLS, Viện phí** | ✓ | — | — | — | — | ✓ | — |
| **Tiếp đón tại sảnh, Đo sinh hiệu, Cấp STT, Gọi khám** | ✓ | — | ✓ | — | — | — | — |
| **Quản lý Lịch hẹn (Duyệt / Hủy / Đổi giờ)** | ✓ | ✓ | ✓ | — | — | — | — |
| **Khám bệnh EMR 4 bước, Chỉ định CLS, Kê đơn, Duyệt CLS** | ✓ | ✓ | — | — | — | — | — |
| **Thực hiện CLS, Nhập kết quả và Tải ảnh y tế** | ✓ | — | — | — | ✓ | — | — |
| **Quản lý kho dược, Duyệt đơn, Xuất kho và Từ chối đơn** | ✓ | — | — | ✓ | — | — | — |
| **Thu ngân, Quyết toán Viện phí, Chiết khấu BHYT, In hóa đơn** | ✓ | — | ✓ | — | — | — | — |
| **Xem chi tiết đội ngũ nhân sự và Đặt lại mật khẩu tài khoản** | ✓ | — | Theo phạm vi (không đụng ADMIN) | — | — | — | — |
| **Báo cáo thống kê, Danh mục, Bài viết, Banner, Sao lưu và Bảo trì** | ✓ | Bài viết | Phản hồi | — | — | — | — |

### 4.2 Vị Trí Quản Lý Tài Khoản và Đặt Lại Mật Khẩu Cho Admin
1. **Đội ngũ Nhân viên (`/admin/doctors`)**:
   - Xem toàn bộ danh sách Bác sĩ, Tiếp tân, Dược sĩ, KTV và Quản trị viên.
   - Nút **Chi tiết**: Mở hồ sơ chi tiết cho từng nhân sự (Bác sĩ mở trang hồ sơ chuyên môn, Tiếp tân/Dược sĩ/KTV/Admin mở modal thông tin tài khoản và liên hệ đầy đủ).
   - Nút **Đặt lại MK**: Cho phép Admin đặt về mật khẩu mặc định `123` (bắt buộc đổi khi đăng nhập) hoặc nhập trực tiếp mật khẩu mới từ 6 ký tự trở lên cho bất kỳ tài khoản nhân sự nào.
2. **Nhân sự và Lịch trực (`/admin/staff?tab=staff`)**:
   - Đầy đủ chức năng xem chi tiết, thêm/sửa/xóa nhân sự, khóa/mở khóa tài khoản và **Cấp lại mật khẩu mới** (hỗ trợ cả đặt nhanh về `123` lẫn đặt mật khẩu tùy chọn).
   - Lưu ý: Đường dẫn `/admin/accounts` tự động chuyển hướng hợp nhất về `/admin/staff?tab=staff`.
3. **Quản lý Bệnh nhân (`/admin/patients`)**:
   - Cho phép Admin và Lễ tân cấp lại mật khẩu mặc định `123` trực tiếp cho từng tài khoản bệnh nhân.

---

## 5. DANH SÁCH ĐẦY ĐỦ 82 TÀI KHOẢN HIỆN CÓ

Hệ thống hỗ trợ đăng nhập bằng **Tên đăng nhập (Username)**, **Số điện thoại (SĐT)** hoặc **Mã định danh (`BN...` / `NV...`)**.

### 5.1 Quản Trị Viên (`ADMIN`) — 1 Tài khoản (Mật khẩu: `123456`)
| STT | Tên đăng nhập | Số điện thoại | Họ và tên | Chức vụ |
| :---: | :--- | :--- | :--- | :--- |
| 1 | `admin` | `0999999999` | Quản Trị Viên Hệ Thống | Giám đốc Điều hành và Quản trị Hệ thống |

### 5.2 Nhân Viên Lễ Tân và Thu Ngân (`LETAN`) — 5 Tài khoản (Mật khẩu: `123`)
| STT | Tên đăng nhập | Số điện thoại | Họ và tên | Vị trí phân công |
| :---: | :--- | :--- | :--- | :--- |
| 1 | `letan_1` | `0908111221` | Nguyễn Thị Lan | Lễ tân trưởng - Quầy tiếp đón Tầng 1 |
| 2 | `letan_2` | `0908111222` | Trần Thu Huyền | Tiếp đón và Điều phối lịch hẹn - Quầy A |
| 3 | `letan_3` | `0908111223` | Lê Phương Thảo | Thu ngân viện phí và Tiếp nhận BHYT - Quầy B |
| 4 | `letan_4` | `0908111224` | Phạm Ngọc Bích | Chăm sóc khách hàng và Hướng dẫn khám |
| 5 | `letan_5` | `0908111225` | Đỗ Thu Hà | Lễ tân ca trực và Điều phối bệnh nhân cấp cứu |

### 5.3 Bác Sĩ Chuyên Khoa (`BACSI`) — 35 Tài khoản (Mật khẩu: `123`)

#### Khoa Nội Tổng Quát
| STT | Tên đăng nhập | Số điện thoại | Họ và tên bác sĩ | Phòng khám chính |
| :---: | :--- | :--- | :--- | :--- |
| 1 | `bs_noi_1` | `0912111001` | BS. Trần Minh Quân | Phòng Khám Nội 1 |
| 2 | `bs_noi_2` | `0912111002` | BS. Phạm Anh Tuấn | Phòng Khám Nội 2 |
| 3 | `bs_noi_3` | `0912111003` | BS. Nguyễn Thu Trang | Phòng Khám Nội 3 |
| 4 | `bs_noi_4` | `0912111004` | BS. Vũ Quốc Hưng | Phòng Khám Nội 4 |
| 5 | `bs_noi_5` | `0912111005` | BS. Lê Hoài An | Phòng Khám Nội 5 |

#### Khoa Ngoại Tổng Quát
| STT | Tên đăng nhập | Số điện thoại | Họ và tên bác sĩ | Phòng khám chính |
| :---: | :--- | :--- | :--- | :--- |
| 6 | `bs_ngoai_1` | `0912222001` | BS. Nguyễn Hoàng Nam | Phòng Khám Ngoại và Tiểu Phẫu 1 |
| 7 | `bs_ngoai_2` | `0912222002` | BS. Phan Thanh Phong | Phòng Khám Ngoại và Tiểu Phẫu 2 |
| 8 | `bs_ngoai_3` | `0912222003` | BS. Đinh Văn Hùng | Phòng Khám Ngoại và Tiểu Phẫu 3 |
| 9 | `bs_ngoai_4` | `0912222004` | BS. Hoàng Đức Lâm | Phòng Khám Ngoại và Tiểu Phẫu 4 |
| 10 | `bs_ngoai_5` | `0912222005` | BS. Trịnh Văn Long | Phòng Khám Ngoại và Tiểu Phẫu 5 |

#### Khoa Nhi
| STT | Tên đăng nhập | Số điện thoại | Họ và tên bác sĩ | Phòng khám chính |
| :---: | :--- | :--- | :--- | :--- |
| 11 | `bs_nhi_1` | `0912333001` | BS. Lê Thị Mai | Phòng Khám Nhi Khoa 1 |
| 12 | `bs_nhi_2` | `0912333002` | BS. Dương Diệu Linh | Phòng Khám Nhi Khoa 2 |
| 13 | `bs_nhi_3` | `0912333003` | BS. Ngô Đình Quân | Phòng Khám Nhi Khoa 3 |
| 14 | `bs_nhi_4` | `0912333004` | BS. Phạm Thúy Hằng | Phòng Khám Nhi Khoa 4 |
| 15 | `bs_nhi_5` | `0912333005` | BS. Đỗ Tuấn Nghĩa | Phòng Khám Nhi Khoa 5 |

#### Khoa Răng Hàm Mặt
| STT | Tên đăng nhập | Số điện thoại | Họ và tên bác sĩ | Phòng khám chính |
| :---: | :--- | :--- | :--- | :--- |
| 16 | `bs_rhm_1` | `0912444001` | BS. Hoàng Đức Duy | Phòng Khám Nha Khoa Kỹ Thuật Cao 1 |
| 17 | `bs_rhm_2` | `0912444002` | BS. Đoàn Minh Khang | Phòng Khám Nha Khoa Kỹ Thuật Cao 2 |
| 18 | `bs_rhm_3` | `0912444003` | BS. Vũ Hồng Loan | Phòng Khám Nha Khoa Kỹ Thuật Cao 3 |
| 19 | `bs_rhm_4` | `0912444004` | BS. Mai Văn Trọng | Phòng Khám Nha Khoa Kỹ Thuật Cao 4 |
| 20 | `bs_rhm_5` | `0912444005` | BS. Nguyễn Bích Thủy | Phòng Khám Nha Khoa Kỹ Thuật Cao 5 |

#### Khoa Sản - Phụ Khoa
| STT | Tên đăng nhập | Số điện thoại | Họ và tên bác sĩ | Phòng khám chính |
| :---: | :--- | :--- | :--- | :--- |
| 21 | `bs_san_1` | `0912555001` | BS. Đặng Thu Hương | Phòng Khám Sản Phụ Khoa 1 |
| 22 | `bs_san_2` | `0912555002` | BS. Trần Kiều Nga | Phòng Khám Sản Phụ Khoa 2 |
| 23 | `bs_san_3` | `0912555003` | BS. Nguyễn Thanh Huyền | Phòng Khám Sản Phụ Khoa 3 |
| 24 | `bs_san_4` | `0912555004` | BS. Bùi Thị Minh Tâm | Phòng Khám Sản Phụ Khoa 4 |
| 25 | `bs_san_5` | `0912555005` | BS. Lê Tuyết Lan | Phòng Khám Sản Phụ Khoa 5 |

#### Khoa Tai Mũi Họng
| STT | Tên đăng nhập | Số điện thoại | Họ và tên bác sĩ | Phòng khám chính |
| :---: | :--- | :--- | :--- | :--- |
| 26 | `bs_tmh_1` | `0912666001` | BS. Võ Thanh Bình | Phòng Khám Tai Mũi Họng và Nội Soi 1 |
| 27 | `bs_tmh_2` | `0912666002` | BS. Hoàng Quốc Tuấn | Phòng Khám Tai Mũi Họng và Nội Soi 2 |
| 28 | `bs_tmh_3` | `0912666003` | BS. Nguyễn Thị Thục Anh | Phòng Khám Tai Mũi Họng và Nội Soi 3 |
| 29 | `bs_tmh_4` | `0912666004` | BS. Trương Hoài Nam | Phòng Khám Tai Mũi Họng và Nội Soi 4 |
| 30 | `bs_tmh_5` | `0912666005` | BS. Chu Đức Cảnh | Phòng Khám Tai Mũi Họng và Nội Soi 5 |

#### Khoa Mắt
| STT | Tên đăng nhập | Số điện thoại | Họ và tên bác sĩ | Phòng khám chính |
| :---: | :--- | :--- | :--- | :--- |
| 31 | `bs_mat_1` | `0912777001` | BS. Đỗ Viết Thắng | Phòng Khám Mắt và Khúc Xạ 1 |
| 32 | `bs_mat_2` | `0912777002` | BS. Lê Khánh Linh | Phòng Khám Mắt và Khúc Xạ 2 |
| 33 | `bs_mat_3` | `0912777003` | BS. Nguyễn Hữu Đạt | Phòng Khám Mắt và Khúc Xạ 3 |
| 34 | `bs_mat_4` | `0912777004` | BS. Phạm Hồng Nhung | Phòng Khám Mắt và Khúc Xạ 4 |
| 35 | `bs_mat_5` | `0912777005` | BS. Vũ Văn Hải | Phòng Khám Mắt và Khúc Xạ 5 |

### 5.4 Dược Sĩ Quản Lý Kho Dược (`DUOCSI`) — 5 Tài khoản (Mật khẩu: `123`)
| STT | Tên đăng nhập | Số điện thoại | Họ và tên | Chức năng phụ trách |
| :---: | :--- | :--- | :--- | :--- |
| 1 | `duocsi_1` | `0908222331` | Dược sĩ Phạm Hoàng Minh | Dược sĩ trưởng - Trưởng kho Dược chính |
| 2 | `duocsi_2` | `0908222332` | Dược sĩ Nguyễn Thị Kim Oanh | Dược sĩ cấp phát thuốc ngoại trú và BHYT |
| 3 | `duocsi_3` | `0908222333` | Dược sĩ Vũ Đình Trọng | Dược sĩ quản lý tồn kho và Kiểm kê định kỳ |
| 4 | `duocsi_4` | `0908222334` | Dược sĩ Hoàng Thanh Trúc | Dược sĩ tư vấn sử dụng thuốc và tương tác thuốc |
| 5 | `duocsi_5` | `0908222335` | Dược sĩ Trần Văn Phúc | Dược sĩ phụ trách nhà thuốc bệnh viện |

### 5.5 Kỹ Thuật Viên Cận Lâm Sàng (`KTV`) — 14 Tài khoản (Mật khẩu: `123`)
| STT | Tên đăng nhập | Số điện thoại | Họ và tên | Khoa và Phòng làm việc |
| :---: | :--- | :--- | :--- | :--- |
| 1 | `ktv_1` | `0908333441` | KTV. Võ Anh Đức | Khoa Cận Lâm Sàng và CĐHA — Phòng Xét Nghiệm Huyết Học - Hóa Sinh Tự Động |
| 2 | `ktv_2` | `0908333442` | KTV. Hoàng Văn Cường | Khoa Cận Lâm Sàng và CĐHA — Phòng Chụp X-Quang Kỹ Thuật Số DR |
| 3 | `ktv_3` | `0908333443` | KTV. Đặng Mỹ Linh | Khoa Cận Lâm Sàng và CĐHA — Phòng Siêu Âm Màu 4D và Doppler Tim Mạch |
| 4 | `ktv_4` | `0908333444` | KTV. Bùi Quốc Tuấn | Khoa Cận Lâm Sàng và CĐHA — Phòng Thăm Dò Chức Năng và Điện Tim ECG |
| 5 | `ktv_5` | `0908333445` | KTV. Lê Thùy Trang | Khoa Cận Lâm Sàng và CĐHA — Phòng Xét Nghiệm Vi Sinh - Nước Tiểu |
| 6 | `ktv_6` | `0908333446` | KTV. Nguyễn Minh Khôi | Khoa Ngoại Tổng Quát — Phòng Khám Ngoại và Tiểu Phẫu 1.2 |
| 7 | `ktv_7` | `0908333447` | KTV. Phan Thanh Trúc | Khoa Ngoại Tổng Quát — Phòng Khám Ngoại và Tiểu Phẫu 1.3 |
| 8 | `ktv_8` | `0908333448` | KTV. Trần Bảo Vy | Khoa Nhi — Phòng Khám Nhi Khoa 1.1 |
| 9 | `ktv_9` | `0908333449` | KTV. Trương Gia Huy | Khoa Nhi — Phòng Khám Nhi Khoa 1.2 |
| 10 | `ktv_10` | `0908333450` | KTV. Vũ Ngọc Diệp | Khoa Răng Hàm Mặt — Phòng Khám Nha Khoa Kỹ Thuật Cao 1.1 |
| 11 | `ktv_11` | `0908333451` | KTV. Lý Hữu Nghĩa | Khoa Răng Hàm Mặt — Phòng Khám Nha Khoa Kỹ Thuật Cao 1.2 |
| 12 | `ktv_12` | `0908333452` | KTV. Huỳnh Mai Phương | Khoa Sản - Phụ Khoa — Phòng Khám Sản Phụ Khoa 1.2 |
| 13 | `ktv_13` | `0908333453` | KTV. Đỗ Quang Khải | Khoa Tai Mũi Họng — Phòng Khám Tai Mũi Họng và Nội Soi 1.1 |
| 14 | `ktv_14` | `0908333454` | KTV. Mai Xuân Nhi | Khoa Mắt — Phòng Khám Mắt và Khúc Xạ 1.1 |

### 5.6 Khách Hàng và Bệnh Nhân (`BENHNHAN`) — 22 Tài khoản (cộng 1 hồ sơ vãng lai trong bảng `benh_nhan`)
| STT | Tên đăng nhập | Mã BN | Số điện thoại | Họ và tên | Mật khẩu | Tình trạng BHYT |
| :---: | :--- | :--- | :--- | :--- | :--- | :--- |
| 1 | `hoangbaonam` | `BN0001` | `0901234561` | Hoàng Bảo Nam | `123` | Đã có (`0790900001`) |
| 2 | `0901234562` | `BN0002` | `0901234562` | Trần Thị Thu Hà | `123` | Đã có (`0791950002`) |
| 3 | `0901234563` | `BN0003` | `0901234563` | Nguyễn Văn Hùng | `123` | Đã có (`0791860003`) |
| 4 | `0901234564` | `BN0004` | `0901234564` | Lê Minh Anh | `123` | Đã có (`0792010004`) |
| 5 | `0901234565` | `BN0005` | `0901234565` | Phạm Đức Trọng | `123` | Đã có (`0791780005`) |
| 6 | `0901234566` | `BN0006` | `0901234566` | Đỗ Thị Bích Ngân | `123` | Đã có (`0791930006`) |
| 7 | `0901234567` | `BN0007` | `0901234567` | Vũ Đình Khang | `123` | Đã có (`0791680007`) |
| 8 | `0901234568` | `BN0008` | `0901234568` | Bùi Tuyết Mai | `123` | Đã có (`0791880008`) |
| 9 | `0901234569` | `BN0009` | `0901234569` | Đặng Quốc Bảo | `123` | Đã có (`0792040009`) |
| 10 | `0901234570` | `BN0010` | `0901234570` | Phan Mỹ Duyên | `123` | Đã có (`0791970010`) |
| 11 | `0981122334` | `BN2609024` | `0981122334` | Lê Hoàng Long | `123` | Chưa có BHYT |
| 12 | `0972233445` | `BN2609025` | `0972233445` | Vũ Thị Bích Ngọc | `123` | Đã có (`4790112233`) |
| 13 | `0963344556` | `BN2609026` | `0963344556` | Đặng Quốc Bảo | `123` | Chưa có BHYT |
| 14 | `0944455667` | `BN2609027` | `0944455667` | Phạm Thanh Thảo | `123` | Chưa có BHYT |
| 15 | `0935566778` | `BN2609028` | `0935566778` | Trịnh Đình Trọng | `123` | Chưa có BHYT |
| 16 | `0926677889` | `BN2609029` | `0926677889` | Hoàng Mỹ Duyên | `123` | Đã có (`4790445566`) |
| 17 | `0917788990` | `BN2609030` | `0917788990` | Bùi Hải Đăng | `123` | Chưa có BHYT |
| 18 | `0908899001` | `BN2609031` | `0908899001` | Nguyễn Khánh Vy | `123` | Chưa có BHYT |
| 19 | `0989900112` | `BN2609032` | `0989900112` | Mai Văn Khiêm | `123` | Chưa có BHYT |
| 20 | `0970011223` | `BN2609033` | `0970011223` | Đỗ Thị Kim Chi | `123` | Chưa có BHYT |
| 21 | `0987652201` | `BN2609036` | `0987652201` | Nguyễn Minh Khôi | Đã đổi | Chưa có BHYT |
| 22 | `0987654329` | `BN2609050` | `0987654329` | Nguyễn Minh Khoa | `FinalPass@2026` | Chưa có BHYT |

---

## 6. CHI TIẾT 34 BẢNG CƠ SỞ DỮ LIỆU SQL SERVER

Cơ sở dữ liệu `quan_ly_phong_kham` hiện gồm **34 bảng** chuẩn T-SQL:

| STT | Tên bảng | Số bản ghi | Vai trò chính |
| :---: | :--- | :---: | :--- |
| 1 | `audit_log` | 646 | Nhật ký kiểm toán thay đổi dữ liệu và đăng xuất Mobile |
| 2 | `bac_si` | 35 | Học vị, kinh nghiệm, giá khám và phòng chính của bác sĩ |
| 3 | `bai_viet` | 38 | Bài viết tin tức và cẩm nang y tế |
| 4 | `banner` | 20 | Banner truyền thông trang chủ |
| 5 | `benh_nhan` | 23 | Hồ sơ hành chính bệnh nhân, BHYT và CCCD |
| 6 | `benh_nhan_di_ung` | 11 | Liên kết dị ứng chuẩn hóa của bệnh nhân |
| 7 | `benh_nhan_tien_su` | 24 | Liên kết tiền sử bệnh nền của bệnh nhân |
| 8 | `cai_dat_he_thong` | 8 | Cấu hình bảo trì độc lập và thiết lập hệ thống |
| 9 | `chi_so_sinh_ton` | 34 | Mạch, nhiệt độ, huyết áp, SpO2, nhịp thở và BMI |
| 10 | `chi_tiet_chi_dinh` | 57 | Kết quả định lượng, ảnh chụp và trạng thái duyệt CLS |
| 11 | `chi_tiet_don_thuoc` | 92 | Thuốc kê trong đơn, số lượng, liều dùng và cách dùng |
| 12 | `chi_tiet_hoa_don` | 273 | Chi tiết từng khoản thu (khám, CLS, thuốc) |
| 13 | `chuyen_khoa` | 8 | 8 chuyên khoa phòng khám |
| 14 | `danh_muc_di_ung` | 19 | Danh mục dị ứng chuẩn |
| 15 | `danh_muc_tien_su` | 21 | Danh mục tiền sử bệnh chuẩn |
| 16 | `dich_vu` | 66 | Danh mục 66 dịch vụ khám và CLS kèm tỷ lệ BHYT chi trả |
| 17 | `don_thuoc` | 60 | Đơn thuốc điện tử, hình thức mua và trạng thái duyệt |
| 18 | `hoa_don` | 184 | Hóa đơn khám/CLS (`HD*`) và hóa đơn thuốc (`HDT*`) |
| 19 | `hom_thu_gop_y` | 13 | Ý kiến đóng góp qua hòm thư công khai |
| 20 | `lich_hen` | 311 | Lịch hẹn đặt online, tại quầy và tái khám |
| 21 | `lich_lam_viec` | 6,062 | Lịch trực 3 ca (Sáng/Chiều/Tối) của nhân sự |
| 22 | `lich_su_nhac_nho` | 126 | Nhật ký nhắc lịch hẹn và tái khám |
| 23 | `lich_su_sao_luu` | 32 | Lịch sử các bản sao lưu và phục hồi CSDL |
| 24 | `nhan_vien` | 60 | Hồ sơ 60 nhân sự nội bộ toàn phòng khám |
| 25 | `password_reset_otp` | 0 | Lưu mã OTP khôi phục mật khẩu |
| 26 | `payment_events` | 1 | Chống trùng lặp giao dịch Webhook VietQR |
| 27 | `phan_hoi` | 69 | Đánh giá sao (1-5) và phản hồi sau khám |
| 28 | `phieu_chi_dinh` | 42 | Phiếu chỉ định cận lâm sàng |
| 29 | `phieu_kham` | 150 | Bệnh án điện tử EMR |
| 30 | `phong_kham` | 61 | Danh sách 61 buồng khám và phòng kỹ thuật |
| 31 | `tai_khoan` | 82 | Tài khoản đăng nhập toàn hệ thống (mã hóa `scrypt`) |
| 32 | `thong_bao` | 1,656 | Thông báo in-app theo thời gian thực |
| 33 | `thuoc` | 170 | Danh mục kho thuốc và tồn kho |
| 34 | `vai_tro` | 6 | 6 vai trò phân quyền RBAC |

---

## 7. CÁC PHÂN HỆ CHỨC NĂNG NÒNG CỐT

- **Cổng Công Khai và Kiosk (`/`, `/pricing`, `/departments`, `/doctors`, `/kiosk`)**: Hiển thị bảng giá 4 cột kèm tỷ lệ BHYT từng dịch vụ, danh mục chuyên khoa, đội ngũ bác sĩ và màn hình gọi số Kiosk trực tiếp tại sảnh.
- **Cổng Bệnh Nhân (`/patient/*`)**: Đặt lịch ma trận ca trực 2 chiều, xem lịch sử khám EMR, kết quả CLS, chọn mua thuốc tại bệnh viện hoặc tự mua ngoài, thanh toán VietQR và gửi phản hồi.
- **Tiếp Đón và Thu Ngân (`/admin/reception`, `/admin/appointments`, `/admin/billing`)**: Tiếp nhận đặt hẹn và đăng ký tại quầy, gọi số khám, thu tiền mặt hoặc VietQR, in phiếu thu và tự động khấu trừ BHYT theo từng dịch vụ.
- **Khám Bệnh EMR và Cận Lâm Sàng (`/admin/emr`, `/admin/lab`)**: Khám 4 bước liên hoàn, kiểm tra dị ứng thuốc chéo, chỉ định CLS theo phòng KTV, duyệt kết quả, xuất PDF phiếu chỉ định và tự động tạo lịch tái khám.
- **Nhà Thuốc và Kho Dược (`/admin/pharmacy`)**: Duyệt hoặc từ chối đơn mua tại bệnh viện, xuất kho trừ tồn tự động sau khi thu tiền, nhập kho trực tiếp/CSV và theo dõi lịch sử biến động tồn kho, xuất PDF đơn thuốc.
- **Nhân Sự, Báo Cáo và Sao Lưu (`/admin/doctors`, `/admin/staff`, `/admin/reports`, `/admin/backups`)**: Quản lý hồ sơ chi tiết, phân phòng, đặt lại mật khẩu tài khoản, phân ca trực và giờ công, thống kê doanh thu và sao lưu/phục hồi dữ liệu cục bộ.
- **Tối Ưu Ảnh WebP, Bảo Mật Media và Chuẩn Hóa Dữ Liệu (`core/image_service.py`, `core/medical_media.py`, `core/csv_service.py`, `core/catalog.py`)**: Tự động nén ảnh sang WebP (`quality=82–85`), bảo vệ ảnh CLS và bệnh án trong `private_uploads/` theo quyền truy cập, hỗ trợ nhập xuất CSV cho 8 phân hệ và chuẩn hóa danh mục nhóm máu, biến thể máu, dị ứng, tiền sử bệnh, triệu chứng và gợi ý mã bệnh ICD-10.

---

## 8. KIỂM THỬ VÀ ĐẢM BẢO CHẤT LƯỢNG

Chạy toàn bộ bộ kiểm thử tự động (**93 test cases** trên 7 file test cô lập: nghiệp vụ BHYT, thanh toán VietQR, Mobile Patient API, khôi phục mật khẩu OTP, bảo mật CSRF/XSS/Rate Limit, phân quyền RBAC và cấu hình sao lưu cục bộ):

```powershell
python -m unittest discover -s tests -v
```

### Tài Liệu Quan Trọng Trong `docs/`

| Tài liệu | Nội dung chính |
| :--- | :--- |
| [HUONG_DAN_CHAY_DEMO.md](docs/HUONG_DAN_CHAY_DEMO.md) | Hướng dẫn dựng môi trường, phục hồi CSDL mẫu và chạy demo nhanh |
| [HUONG_DAN_VIETQR.md](docs/HUONG_DAN_VIETQR.md) | Cấu hình tài khoản nhận tiền VietQR, bảng mã BIN, Webhook và kiểm thử localhost |
| [QUY_TRINH_NGHIEP_VU_HE_THONG.md](docs/QUY_TRINH_NGHIEP_VU_HE_THONG.md) | Đặc tả 10 quy trình nghiệp vụ y tế khép kín từ tiếp đón đến thu ngân và dược |
| [bao_cao_kiem_thu_toan_dien.md](docs/bao_cao_kiem_thu_toan_dien.md) | Tổng hợp toàn bộ tính năng hệ thống và kết quả kiểm thử trình duyệt E2E |

---

## THÔNG TIN ĐỒ ÁN VÀ KHÓA LUẬN
- **Đề tài**: Xây dựng Hệ thống Quản lý Phòng khám Đa khoa H2T Healthcare
- **Nền tảng**: Python Flask và Microsoft SQL Server (chạy cục bộ trên Windows)
- **Bản quyền**: © 2026 H2T Healthcare Team. Toàn bộ mã nguồn và tài liệu thuộc đồ án Khóa Luận Tốt Nghiệp.
