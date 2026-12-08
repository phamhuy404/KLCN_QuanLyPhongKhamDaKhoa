# Hướng Dẫn Cài Đặt và Chạy Demo H2T Healthcare

Tài liệu này hướng dẫn từng bước dựng lại hệ thống **H2T Healthcare** cùng đầy đủ Cơ sở Dữ liệu mẫu tháng 12/2026 và kho ảnh y tế trên máy Windows khác để chạy demo cục bộ.

## 1. Yêu cầu môi trường trên máy chạy demo
- **Hệ điều hành**: Windows 10 hoặc Windows 11.
- **Python**: Phiên bản `3.10` trở lên (nhớ tích chọn `Add Python to PATH` khi cài).
- **Microsoft SQL Server**: Bản Express hoặc Developer đang bật dịch vụ SQL Server (ví dụ `.\SQLEXPRESS` hoặc `localhost`).
- **ODBC Driver**: `ODBC Driver 17 for SQL Server` hoặc `ODBC Driver 18 for SQL Server`.

## 2. Các bước cài đặt và phục hồi dữ liệu demo
1. **Giải nén gói dự án** (`H2T_Healthcare_Demo_Package_20261208.zip`) vào một thư mục trên máy (ví dụ `D:\H2T_Healthcare`).
2. **Mở PowerShell hoặc Terminal tại thư mục dự án** và cài thư viện Python:
   ```powershell
   pip install -r requirements.txt
   ```
3. **Tạo file cấu hình `.env`** (nếu chưa có) bằng cách sao chép từ `.env.example`:
   ```powershell
   Copy-Item .env.example .env
   ```
   *(Mặc định kết nối `localhost` / `.\SQLEXPRESS` bằng Windows Authentication vào database `quan_ly_phong_kham`.)*
4. **Dò kết nối SQL Server và tạo database đích**:
   ```powershell
   python sync_db.py
   ```
5. **Phục hồi bản sao lưu CSDL và ảnh y tế demo**:
   ```powershell
   python scripts/restore_demo_backup.py
   ```
   Lệnh này tự động tìm bản `backups/backup_full_system_*.zip` mới nhất, giải nén ảnh vào `private_uploads/` và phục hồi trọn vẹn `34` bảng SQL Server (`82` tài khoản, `170` loại thuốc, `20` banner, `38` bài viết y khoa cùng dữ liệu lịch trực và lịch khám đến `22/12/2026`).
   - *Lưu ý*: Nếu SQL Server báo thiếu quyền ghi vào thư mục `backups/`, hãy mở **SSMS** hoặc cấp quyền đọc/ghi thư mục `backups\` cho tài khoản dịch vụ `NT Service\MSSQL$SQLEXPRESS` (hoặc `MSSQLSERVER`).
6. **Khởi động máy chủ web cục bộ**:
   ```powershell
   python app.py
   ```
   Sau khi thấy thông báo `Running on http://127.0.0.1:5000`, mở trình duyệt và truy cập `http://127.0.0.1:5000`.

## 3. Tài khoản đăng nhập nhanh để trình diễn (Demo)

| Vai trò | Tên đăng nhập | Mật khẩu | Chức năng trọng tâm khi demo |
| :--- | :--- | :--- | :--- |
| **Quản trị viên (`ADMIN`)** | `admin` | `123456` | Dashboard KPI, nhân sự và đặt lại mật khẩu, lịch làm `08/12`–`22/12`, báo cáo doanh thu, sao lưu/xuất CSV |
| **Tiếp tân và Thu ngân (`LETAN`)** | `letan_1` | `123` | Tiếp nhận trực tiếp tại quầy, duyệt lịch hẹn `2` tuần tới, thu tiền mặt hoặc xem trước VietQR |
| **Bác sĩ Nội Tổng Quát (`BACSI`)** | `bs_noi_2` | `123` | Khám bệnh EMR, cảnh báo dị ứng, chỉ định CLS, duyệt kết quả CLS và xuất PDF, kê đơn và tái khám |
| **Kỹ thuật viên CLS (`KTV`)** | `ktv_1` | `123` | Tra cứu mã `CD*`, nhập kết quả xét nghiệm/CĐHA và gửi bác sĩ ký duyệt |
| **Dược sĩ và Thủ kho (`DUOCSI`)** | `duocsi_1` | `123` | Danh mục `170` thuốc và `20` cảnh báo sắp hết, duyệt đơn `DT2612D06`, cấp phát trừ kho và nhập kho trực tiếp |
| **Bệnh nhân (`BENHNHAN`)** | `hoangbaonam` | `123` | Đăng nhập thẳng vào `/patient/dashboard`, đặt/hủy lịch khám, xem kết quả CLS, chọn `"Mua tại bệnh viện"` / `"Tự mua ngoài"` trên đơn `DT2612D08` |

## 4. Điểm nhấn dữ liệu sẵn sàng trong bản demo tháng 12/2026
- **Lịch làm việc và Lịch khám 2 tuần tiếp theo (`08/12/2026` đến `22/12/2026`)**: Phủ đều mọi ngày (`5`–`9` lịch hẹn mỗi ngày), đủ cả ca đã duyệt và ca chờ duyệt để tiếp tân và quản trị viên thao tác trực tiếp.
- **Kho dược và Nhập xuất đa ngày**: `170` loại thuốc chuyên khoa, `20` thuốc dưới ngưỡng tồn tối thiểu (`TH_TOBRADEX`, `TH_EMPAGLIFLOZIN`, `TH_ROSUVASTATIN`, `TH_SYMBICORT`, ...), kèm `112` giao dịch nhập/xuất kho trong Tab 3 từ `15/11` đến `08/12/2026`.
- **Banner và Bài viết Y khoa phong phú**: `20` banner trang chủ (`14` đang hiển thị và `6` bản tạm ẩn) cùng `38` bài viết y khoa (`35` xuất bản phủ đều `10` chuyên mục và `3` bản nháp).
- **Đầy đủ luồng mua thuốc trong viện và mua ngoài**: Có sẵn ca bệnh nhân chưa chọn nơi mua (`DT2612D08` của `hoangbaonam`), ca chờ dược sĩ duyệt (`DT2612D06`), ca chờ thanh toán (`DT2612D07`), ca đã phát (`DT2612D01`–`04`) và ca tự mua ngoài (`DT2612D03`, `DT2612D05`).
