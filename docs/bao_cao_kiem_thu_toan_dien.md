# Báo Cáo Kiểm Thử Toàn Diện và Danh Mục Tính Năng H2T Healthcare

Kiểm thử trực tiếp trên máy chủ cục bộ `http://127.0.0.1:5000` (viewport `1280x800`) kết nối Microsoft SQL Server (`34` bảng dữ liệu, `82` tài khoản), kết hợp xác minh trạng thái cơ sở dữ liệu và bộ kiểm thử tự động `unittest`. Ngoại trừ xác nhận chuyển khoản VietQR (được loại trừ theo yêu cầu), toàn bộ các phân hệ, luồng nghiệp vụ, tính năng lưu trữ ảnh y tế, sao lưu phục hồi CSDL và nhập xuất CSV đã được rà soát và kiểm chứng sau đợt cập nhật tháng 12/2026.

## 1. Tổng Kết Nhanh

| Hạng mục kiểm tra | Phạm vi thực hiện | Kết quả | Ghi chú trọng tâm |
| :--- | :--- | :--- | :--- |
| **Wave 1 — Công khai, Kiosk, Xác thực và Bệnh nhân** | `/`, `/home`, `/departments`, `/doctors`, `/pricing`, `/articles`, `/privacy-policy`, `/kiosk`, `/register`, `/forgot-password`, `/login`, `/patient/*`, `/logout` | **ĐẠT** | Sau cập nhật Giai đoạn 1: đăng nhập `hoangbaonam` chuyển thẳng vào `/patient/dashboard`, hết lặp `"BS. BS."`, hết `DA_DUYET`, hết `[KhamBenh]`, ẩn microsecond |
| **Wave 2 — Quy trình Khám, Cận lâm sàng, Nhà thuốc và Thu ngân** | Chu trình khép kín 8 chặng qua `letan_1`, `bs_noi_2`, `ktv_1`, `hoangbaonam`, `duocsi_1` (tạo mới `LH2609393`, `PK2609259`, `CD2609081`, `DT2609106`, `HD2609295`, `HDT2609296`, xuất PDF, thu tiền mặt, phát thuốc và nhập hoàn kho) | **ĐẠT** | Toàn bộ 8 chặng chạy thông suốt, tải PDF HTTP 200 (`PhieuChiDinh_81.pdf`, `DonThuoc_106.pdf`), cân đối tồn kho `TH001`: `200 -> 198 -> 200` |
| **Wave 3 — Quản trị Hệ thống và Phân quyền RBAC** | 15 màn hình quản trị của `admin`, modal `"Chi tiết"` / `"Đặt lại MK"`, xuất CSV, và kiểm tra chéo `bs_noi_2`, `ktv_1`, `duocsi_1`, `hoangbaonam` | **ĐẠT** | Sửa giao diện nhân viên không phải bác sĩ thành nút `"Chi tiết"` (`staffDetailModal`) và nút `"Đặt lại MK"` (`doctorResetPasswordModal`, `resetPasswordModal`), tải CSV HTTP 200 |
| **Xác minh sau cập nhật Tháng 12/2026** | Kiểm tra lại chuyển hướng `/login`, `/kiosk`, `/patient/*`, `/admin/emr`, `/admin/pharmacy` (`45` thuốc, `82` giao dịch kho), `/admin/staff` và `/admin/appointments` (`2026-12-08`–`2026-12-22`) | **ĐẠT** | Toàn bộ màn hình sửa giao diện, điều hướng bệnh nhân và dữ liệu 2 tuần tới tháng 12 đều hiển thị đúng |
| **Kiểm thử tự động (`unittest`)** | `python -m unittest discover -s tests -v` | **102 / 102 ĐẠT** | Chạy trong `9.159s` sau khi chỉnh sửa controller và template |
| **Xác minh Cơ sở Dữ liệu SQL Server** | Dọn dữ liệu cũ, chạy seeder tháng 12 và kiểm tra `fix_legacy_seed_data.py` | **39 / 39 HĐ hợp lệ** | `45` thuốc, `6.062` lịch làm việc, `311` lịch hẹn, `60` đơn thuốc, `0` chuỗi `"BS. BS."` hay `DA_DUYET`, `maintenance = 0` |

## 2. Danh Mục Toàn Bộ Tính Năng Hiện Có Của Hệ Thống

### 2.1. Cổng Thông Tin Công Khai và Màn Hình Sảnh (Public và Kiosk)
- **Trang chủ (`/`, `/home`)**: Banner trình chiếu động, danh sách chuyên khoa nổi bật (`8` chuyên khoa), đội ngũ bác sĩ tiêu biểu, tin tức sức khỏe, chân trang thông tin phòng khám và điều hướng nhanh.
- **Chuyên khoa (`/departments`, `/chuyen-khoa`)**: Hiển thị `8` chuyên khoa, `61` phòng khám, thông tin bác sĩ phụ trách và liên kết sang bảng giá và đặt lịch.
- **Đội ngũ bác sĩ (`/doctors`, `/doi-ngu-bac-si`)**: Lọc theo chuyên khoa và tìm kiếm bác sĩ, hiển thị học hàm, chức danh và lịch giới thiệu (`35` ảnh tải đầy đủ).
- **Bảng giá dịch vụ (`/services`, `/pricing`, `/bang-gia`)**: Tra cứu giá khám, dịch vụ kỹ thuật, cận lâm sàng, tỷ lệ hỗ trợ BHYT theo từng dịch vụ và nút nhảy nhanh theo chuyên khoa.
- **Tin tức y tế (`/articles`, `/tin-tuc`, `/articles/<slug>`)**: Danh sách bài viết và trang chi tiết bài viết chuẩn SEO kèm hình ảnh.
- **Chính sách bảo mật (`/privacy-policy`, `/chinh-sach-bao-mat`)**: Trang thông tin quy định bảo vệ dữ liệu bệnh nhân.
- **Màn hình Kiosk TV (`/kiosk`)**: Hiển thị hàng đợi phòng khám trực tiếp không cần đăng nhập để trình chiếu tại sảnh chờ với nhãn `"ĐANG KHÁM"` / `"SẴN SÀNG"` cố định 1 dòng.
- **Trang thông báo bảo trì (`/maintenance/patient`, `/maintenance/staff`)**: Tách biệt thông điệp bảo trì và đường dây nóng cho bệnh nhân và nhân viên khi bật cờ bảo trì.

### 2.2. Xác Thực và Bảo Mật Tài Khoản
- **Đăng nhập (`/login`)**: Chống vét cạn mật khẩu (rate limit khóa sau 5 lần nhập sai), nâng cấp mật khẩu legacy sang hash an toàn, chuyển hướng theo vai trò (`ADMIN` vào `/admin/dashboard`, `BENHNHAN` đã hoàn thiện hồ sơ vào thẳng `/patient/dashboard`, nhân sự y tế vào `/home` và bắt buộc đổi mật khẩu `/force-change-password` nếu được cấp lại mật khẩu mặc định).
- **Đăng ký bệnh nhân (`/register`)**: Tạo mới tài khoản bệnh nhân với kiểm tra ràng buộc trường bắt buộc (`ho_ten`, `sdt`, `password`, `confirm_password`, đồng ý điều khoản).
- **Quên mật khẩu (`/forgot-password`)**: Luồng khôi phục 3 bước qua OTP email (`password_reset_otp`), giới hạn thời gian gửi lại và hết hạn OTP.
- **Đăng xuất (`/logout`)**: Hủy phiên đăng nhập và bảo toàn CSRF token cho phiên kế tiếp.

### 2.3. Cổng Dịch Vụ Bệnh Nhân (`H2T Care+` — `/patient/*`)
- **Bảng điều khiển (`/patient/dashboard`)**: Hiển thị mã bệnh nhân, thẻ BHYT, tóm tắt lịch hẹn sắp tới, hồ sơ khám gần đây, thẻ hội viên và lối tắt thao tác nhanh.
- **Hoàn thiện hồ sơ (`/patient/complete-profile`) và Hồ sơ cá nhân (`/patient/profile`, `/patient/profile/avatar`)**: Cập nhật thông tin hành chính, tải lên hoặc dán link ảnh đại diện (nén chuẩn WebP) và đổi mật khẩu bảo mật.
- **Đặt lịch khám trực tuyến (`/patient/booking`)**: Chọn chuyên khoa, dịch vụ khám, ngày khám, khung giờ, bác sĩ, nhập triệu chứng và xem tạm tính khấu trừ BHYT trước khi gửi.
- **Quản lý lịch hẹn (`/patient/appointments`)**: Lọc theo trạng thái (`Chờ xét duyệt`, `Đã duyệt`, `Đã hủy`, ...), tìm kiếm mã lịch hẹn, xem chi tiết STT/phòng khám/bác sĩ và hủy lịch hẹn.
- **Hồ sơ khám bệnh (`/patient/records`)**: Xem lại chẩn đoán, sinh hiệu, lịch sử khám, đơn thuốc đi kèm và chọn nơi nhận thuốc (`"Mua tại bệnh viện"` hoặc `"Tự mua ngoài"`).
- **Đơn thuốc (`/patient/prescriptions`) và Tải PDF (`/patient/prescription/<id>/pdf`)**: Xem chi tiết liều dùng, chọn phương thức nhận thuốc và xuất file PDF đơn thuốc.
- **Kết quả Cận lâm sàng (`/patient/lab-results`) và Tải PDF (`/patient/lab-order/<id>/pdf`)**: Theo dõi tiến độ chỉ định CLS theo số lượng thực tế (`Đã duyệt X/Y chỉ định` hoặc `Đã có kết quả đầy đủ`), xem ảnh và kết quả KTV nhập đã được bác sĩ ký duyệt và tải phiếu PDF.
- **Hóa đơn và Thanh toán (`/patient/billing`, `/patient/invoices`, `/patient/invoices/<id>/preview`)**: Danh sách hóa đơn dịch vụ và thuốc, tách rõ tổng tiền, cột `"Quỹ BHYT chi trả (khấu trừ)"`, phần bệnh nhân thanh toán và biên lai xem trước (hỗ trợ đối soát mã QR VietQR theo từng hóa đơn).
- **Góp ý (`/patient/feedbacks`) và Thông báo (`/patient/notifications`)**: Gửi đánh giá theo chủ đề, chấm sao, xem phản hồi của phòng khám và lọc 50 thông báo gần nhất theo nhóm nghiệp vụ (`Lịch hẹn và Tái khám`, `Kết quả và Khám bệnh`, `Viện phí và Đơn thuốc`).

### 2.4. Phân Hệ Nội Bộ Theo Vai Trò (`/admin/*`)
1. **Tiếp tân và Thu ngân (`LETAN`)**:
   - **Tiếp nhận tại quầy (`/admin/reception`)**: Đăng ký khám trực tiếp cho bệnh nhân đã có hồ sơ hoặc bệnh nhân mới, phân chuyên khoa/bác sĩ/phòng khám và cấp STT ngay.
   - **Điều phối lịch hẹn (`/admin/appointments`)**: Duyệt, lọc theo ngày/trạng thái, tra cứu lịch hẹn và xử lý tiếp nhận.
   - **Kiosk nhân viên (`/admin/kiosk`)**: Theo dõi bảng hàng đợi phòng khám phía nhân viên.
   - **Thu ngân và Hóa đơn (`/admin/billing`, `/admin/billing/<id>/preview`)**: Thu tiền mặt tại quầy cho hóa đơn dịch vụ (`HD*`) và hóa đơn thuốc (`HDT*`), hiển thị KPI `"Quỹ BHYT chi trả"`, in/xem trước hóa đơn và hỗ trợ VietQR.
2. **Bác sĩ (`BACSI`)**:
   - **Khám bệnh và Bệnh án điện tử (`/admin/emr`)**: Split view hàng đợi khám, sinh hiệu, hộp cảnh báo dị ứng (`"TIỀN SỬ DỊ ỨNG THUỐC: AN TOÀN"` hoặc cảnh báo dị ứng), ghi triệu chứng, chỉ định dịch vụ CLS (`CD*`), tải lên ảnh lâm sàng bảo mật, ký duyệt kết quả CLS, xuất PDF CLS, chẩn đoán ICD-10/lâm sàng, kê đơn thuốc (`DT*`) với tính thành tiền và đặt lịch tái khám.
   - **Hồ sơ bác sĩ cá nhân (`/admin/my-doctor-profile`)** và **Lịch trực khoa mình (`/admin/staff`, `/admin/doctors`)**: Xem lịch trực chuyên khoa của mình, đăng ký ca làm và theo dõi giờ công (controller chủ động ẩn username đồng nghiệp và giới hạn trong phạm vi chuyên khoa).
3. **Kỹ thuật viên Cận lâm sàng (`KTV`)**:
   - **Phòng Xét nghiệm và CLS (`/admin/lab`)**: Tra cứu theo mã phiếu chỉ định (`CD*`), nhập chỉ số kết quả, đính kèm ảnh kết quả y tế và kết luận chuyên môn để chuyển bác sĩ duyệt.
4. **Dược sĩ và Thủ kho (`DUOCSI`)**:
   - **Kho Dược và Nhà thuốc (`/admin/pharmacy`)**: Quản lý danh mục thuốc (`45` loại thuốc sau mở rộng) và cảnh báo tồn tối thiểu/hết hàng, duyệt và cấp phát đơn thuốc có trừ kho tự động (`?tab=dispensing`, xuất PDF đơn thuốc), cùng nhập kho trực tiếp ghi nhận lịch sử tăng/giảm kho nhiều ngày (`Phiếu nhập kho trực tiếp` trong Tab 3).
5. **Quản trị viên (`ADMIN`)**:
   - **Tổng quan điều hành (`/admin/dashboard`)**: Thống kê nhanh 4 chỉ số KPI, hàng đợi phòng khám thời gian thực và lịch hẹn sắp tới.
   - **Nhân sự và Bác sĩ (`/admin/doctors`, `/admin/doctors/<id>`, `/admin/accounts`, `/admin/staff`)**:
     - `/admin/doctors` tách nút `"Quản lý"` cho bác sĩ và `"Chi tiết"` (`staffDetailModal`) cho nhân viên không phải bác sĩ (`LETAN`, `KTV`, `DUOCSI`, `ADMIN`), kèm nút `"Đặt lại MK"` (`doctorResetPasswordModal` có lựa chọn `"Đặt về mặc định (123)"` và nhập mật khẩu mới).
     - `/admin/accounts` chuyển hướng thống nhất về `/admin/staff?tab=staff`.
     - `/admin/staff` gồm `6` tab (`schedules`, `register`, `approvals`, `rooms`, `workstats`, `staff`) với modal `"Cấp lại mật khẩu mới"` (`resetPasswordModal`) có nút `"Đặt về mặc định (123)"`.
   - **Bệnh nhân 360° (`/admin/patients`, `/admin/patients/<id>`)**: Tìm kiếm bệnh nhân, xem lịch sử khám, bệnh án, CLS, đơn thuốc và hóa đơn.
   - **Báo cáo thống kê (`/admin/reports`)**: Phân tích doanh thu theo kỳ (`?range=month`), tỷ trọng BHYT, phân bố 6 kênh thanh toán, nhóm bệnh phổ biến và hiệu suất bác sĩ.
   - **Danh mục Y tế (`/admin/catalogs`)**: Quản lý 3 tab (Chuyên khoa, Phòng khám, Dịch vụ và Kỹ thuật) với cấu hình tỷ lệ phần trăm hỗ trợ BHYT theo từng dịch vụ.
   - **Nội dung và Tương tác (`/admin/articles`, `/admin/articles/create`, `/admin/banners`, `/admin/feedbacks`, `/admin/notifications`)**: Quản lý bài viết soạn thảo chuẩn hóa XSS, banner trang chủ, xử lý góp ý bệnh nhân và thông báo nhắc nhở.
   - **Hồ sơ cá nhân (`/admin/profile`, `/admin/my-profile`)**: Cập nhật thông tin tài khoản và đổi mật khẩu.
   - **Sao lưu và Cài đặt hệ thống (`/admin/backups`)**: Sao lưu/phục hồi SQL Server kèm thư mục ảnh y tế, xem `audit_log`, cấu hình `"Mức hỗ trợ BHYT mặc định (VNĐ)"`, bật/tắt bảo trì theo từng phân hệ hoặc từng trang con, và xuất/nhập dữ liệu CSV.

### 2.5. Lưu Trữ Ảnh Tối Ưu WebP, Bảo Mật Ảnh Y Tế, Sao Lưu CSDL và Nhập Xuất CSV
1. **Tối ưu lưu trữ bằng định dạng WebP và Bảo mật Ảnh Y tế (`core/image_service.py`, `core/medical_media.py`, `core/emr_workflow.py`)**:
   - **Tự động nén WebP đa kích thước**: Mọi ảnh tải lên hoặc nhập qua URL (hỗ trợ `14` định dạng raster đầu vào: `png`, `jpg`, `jpeg`, `jpe`, `jfif`, `webp`, `gif`, `bmp`, `tiff`, `tif`, `ico`, `avif`, `heic`, `heif`) đều được kiểm tra dung lượng (tối đa `8 MiB`, `24.000.000` pixel), chặn file `.svg`/`.svgz` và chống SSRF qua `PinnedHTTPSConnection`, tự động xoay EXIF, thu nhỏ theo từng danh mục (`benh_nhan` `400x400`, `bac_si` `500x500`, `bai_viet` `1200x800`, `banners` `1920x800`, `can_lam_sang` `1600x1200`, `kham_benh` `1600x1200`) và **chuyển đổi sang chuẩn `.webp`** (`format='WEBP'`, `quality=82`–`85`, `optimize=True`, `LANCZOS`) nhằm giảm mạnh dung lượng lưu trữ và băng thông tải trang.
   - **Cách ly ảnh công khai và ảnh y tế riêng tư**: Ảnh đại diện bệnh nhân/bác sĩ, bài viết và banner lưu trong `static/uploads/`; toàn bộ ảnh khám bệnh (`kham_benh`) và cận lâm sàng (`can_lam_sang`) lưu trong thư mục riêng tư `private_uploads/`, phục vụ qua route xác thực `/medical-images/...` và endpoint mobile `/api/v1/mobile/patient/lab-results/<id>/image` kiểm tra đúng quyền bệnh nhân/bác sĩ/KTV trước khi trả tệp.
   - **Dọn ảnh mồ côi**: Giao dịch EMR (`core/emr_workflow.py`) theo dõi ảnh mới tạo qua `track_new_image` để xóa sạch nếu giao dịch lưu bệnh án thất bại.
2. **Sao lưu, Phục hồi CSDL SQL Server và Tự động hóa (`models/backup_model.py`, `sync_db.py`, `app.py`)**:
   - **Sao lưu (`create_backup`)**: Thực thi T-SQL `BACKUP DATABASE [quan_ly_phong_kham] ... WITH INIT, FORMAT, COMPRESSION`, sau đó đóng gói thành tệp `.zip` duy nhất chứa cả tệp `.bak` và toàn bộ thư mục `private_uploads/` để không mất ảnh y tế khi khôi phục.
   - **Tự động sao lưu định kỳ và xoay vòng**: Khởi chạy nền mỗi `2` giờ khi mở ứng dụng (`app.py`), tự động xoay vòng xóa bản cũ vượt quá `AUTO_BACKUP_MAX_KEEP` (`cleanup_old_backups`), ghi nhận toàn bộ lịch sử vào bảng `lich_su_sao_luu`.
   - **Phục hồi an toàn (`restore_backup`)**: Hỗ trợ khôi phục từ `.zip` hoặc `.bak`, kiểm tra chống tấn công Zip Slip khi giải nén, tạo bản sao lưu an toàn trước khi ghi đè (`create_safety_copy`), đọc `RESTORE FILELISTONLY` kết hợp `sys.master_files` để tự ánh xạ `RESTORE ... WITH MOVE` sang đường dẫn `.mdf`/`.ldf` hợp lệ trên máy đích.
   - **Đồng bộ khởi tạo (`sync_db.py`)**: Tự dò SQL Server instance và ODBC Driver (`17`/`18`), khởi tạo CSDL nếu chưa có và chạy script migration trong `database/migrations/` mà không làm mất dữ liệu hiện có.
3. **Nhập Xuất Dữ liệu CSV Chuẩn Excel (`core/csv_service.py`)**:
   - Hỗ trợ tải file CSV mẫu (`/admin/sample-csv/<module>`), xuất CSV thực tế (`/admin/export-csv/<module>`) và nhập hàng loạt CSV (`/admin/import-csv/<module>`) với mã hóa **UTF-8-SIG** tương thích Microsoft Excel cho đầy đủ `8` phân hệ: `rooms` (phòng khám), `medicines` (thuốc và vật tư y tế, dùng khóa đồng bộ `stock_import`), `services` (dịch vụ kỹ thuật), `articles` (bài viết), `accounts` (tài khoản và nhân sự), `appointments` (lịch hẹn), `patients` (bệnh nhân) và `doctors` (bác sĩ).

### 2.6. Danh Mục Y Tế Chuẩn Hóa: Nhóm Máu, Dị Ứng, Tiền Sử, Triệu Chứng và Mã Bệnh ICD-10
1. **Nhóm máu và Biến thể nhóm máu (`core/catalog.py`, `data/catalogs/nhom_mau.txt`, `data/catalogs/bien_the_nhom_mau.txt`)**:
   - **`9` nhóm máu chuẩn**: `Chưa rõ`, `O+`, `O-`, `A+`, `A-`, `B+`, `B-`, `AB+`, `AB-`, tích hợp trên hồ sơ bệnh nhân (`/patient/profile`, `/patient/complete-profile`), hồ sơ 360° quản trị (`/admin/patients/<id>`), phiếu kết quả CLS và nhập xuất CSV bệnh nhân.
   - **`12` biến thể nhóm máu và kháng thể bất thường**: `Weak D (D yếu)`, `Partial D (D bán phần)`, `Bombay (Nhóm máu Oh)`, `Para-Bombay`, `Kháng thể bất thường chống Kell (Anti-K)`, `Anti-Fya`, `Anti-Jka`, `Anti-E/Anti-c`, `Anti-M`, `Rh-null`, `Tự kháng thể ấm (Warm autoantibodies)`, `Bất đồng kháng thể lạnh (Cold agglutinin)`, có công tắc bật/tắt `toggle-has-blood-variant` và gợi ý chọn nhanh khi cập nhật hồ sơ.
2. **Danh mục Dị ứng và Tiền sử bệnh chuẩn hóa (`data/catalogs/di_ung.txt`, `data/catalogs/tien_su_benh.txt`, `danh_muc_di_ung`, `danh_muc_tien_su`)**:
   - **`19` loại dị ứng chuẩn** (`7` nhóm thuốc như `Penicillin`, `Cephalosporin`, `Aspirin`, `Paracetamol / NSAIDs`, `Sulfonamide`, `Iod`, `Lidocaine/Novocaine` và `12` nhóm thực phẩm/môi trường như hải sản, đậu phộng, sữa bò, trứng, phấn hoa, lông thú, latex...), lưu quan hệ chuẩn hóa ở bảng `benh_nhan_di_ung` và tự động đối chiếu chéo (`ALLERGY_GROUPS`, `allergy_conflicts` trong `core/pharmacy_safety.py`) để bật cảnh báo bác sĩ khi kê đơn thuốc xung đột.
   - **`21` bệnh lý nền và tiền sử chuẩn** (`Tăng huyết áp`, `Đái tháo đường type 1/2`, `Bệnh tim thiếu máu cục bộ`, `Mỡ máu cao`, `Hen phế quản`, `COPD`, `Viêm loét dạ dày`, `GERD`, `Viêm gan B/C`, `Gan nhiễm mỡ`, `Bệnh thận mạn`, `Gout`, `Thoái hóa khớp`, `Tuyến giáp`, `Viêm xoang mạn`, `Đột quỵ cũ`, `Động kinh`, `Lo âu/mất ngủ`, `Thiếu máu mạn`), lưu bảng `benh_nhan_tien_su`, cho phép tìm kiếm không dấu và chọn nhiều qua `catalog-selector-modal` (`/patient/profile`) và tag chọn nhanh (`/admin/emr`).
3. **Triệu chứng lâm sàng, Bộ gợi ý ICD-10 và Sinh hiệu số học (`templates/admin/emr.html`, `chi_so_sinh_ton`, `core/clinical_data.py`)**:
   - **Luồng triệu chứng liên thông**: Bệnh nhân nhập lý do khám và triệu chứng ở Bước 4 đặt lịch (`/patient/booking`), dữ liệu được đồng bộ sang tiếp nhận (`/admin/reception`), tự điền vào vùng bệnh sử và triệu chứng lâm sàng (`#emr-symptoms`) của bác sĩ ở `/admin/emr` và hiển thị sạch qua bộ lọc `clinical` ở `/patient/records`.
   - **Bộ gợi ý `24` mã bệnh ICD-10 chuẩn (`#icd-common-datalist`)**: Gợi ý tức thì khi bác sĩ nhập chẩn đoán (`I10`, `I20`, `I25`, `J00`, `J02`, `J03`, `J06`, `J20`, `J45`, `K21`, `K29.0`, `K29.5`, `K30`, `E11`, `E78`, `M54.5`, `M17`, `L20`, `L70`, `H10`, `H52.1`, `N39.0`, `R50`, `R51`) và tự động tổng hợp Top 5 mô hình bệnh tật trên `/admin/reports`.
   - **Chỉ số sinh hiệu số học (`chi_so_sinh_ton`)**: Lưu đồng thời giá trị hiển thị và cột số thực/nguyên (`huyet_ap_tam_thu`, `huyet_ap_tam_truong`, `mach_num`, `nhiet_do_num`, `spo2_num`, `nhip_tho_num`, `chieu_cao_num`, `can_nang_num`, `bmi_num`) phục vụ truy vấn ngưỡng cảnh báo lâm sàng.

### 2.7. Các Dịch Vụ Nền Tảng và Tích Hợp Mở Rộng
- **Xuất PDF chuyên nghiệp (`core/pdf_service.py`)**: Tạo phiếu chỉ định cận lâm sàng (`/admin/lab-order/<id>/pdf`, `/patient/lab-order/<id>/pdf`) và đơn thuốc điện tử (`/admin/prescription/<id>/pdf`, `/patient/prescription/<id>/pdf`) theo mẫu bệnh viện chuẩn.
- **Thanh toán VietQR EMVCo và Đối soát Webhook (`core/payment.py`)**: Tạo chuỗi QR chuẩn EMVCo/CRC16 theo từng mã hóa đơn và hỗ trợ đối soát tự động qua webhook chữ ký SePay / Casso v2 (`payment_events`).
- **Tự động nhắc lịch và Thông báo nền (`core/notification_service.py`)**: Worker nền tự động gửi nhắc lịch hẹn và tái khám (lưu vết chống gửi trùng trong `lich_su_nhac_nho`).
- **Làm sạch HTML và Nhật ký Kiểm toán (`core/html_sanitizer.py`, `core/audit.py`)**: Chống XSS cho nội dung bài viết rich-text (`Quill`) chỉ cho phép ảnh raster an toàn, và ghi vết mọi thao tác nhạy cảm (tài khoản, phân ca, bệnh án, kho thuốc) vào bảng `audit_log`.
- **REST API cho Ứng dụng Di động (`/api/v1/mobile/*`)**: Bộ endpoint xác thực Bearer Token độc lập (`core/mobile_auth.py`), trang chủ công khai, đặt/hủy lịch, hồ sơ khám, ảnh CLS có xác thực, hóa đơn và xuất CSV viện phí.

## 3. Chi Tiết Kịch Bản Kiểm Thử Đã Thực Thi

### 3.1. Wave 1 — Công Khai, Kiosk, Xác Thực và Cổng Bệnh Nhân

| Kịch bản / Tuyến đường | Tài khoản | Thao tác kiểm thử thực tế | Kết quả xác minh |
| :--- | :--- | :--- | :--- |
| `TC-W1-01`: Trang chủ `/` và `/home` | Khách | Kiểm tra tải trang, banner, `8` chuyên khoa, bác sĩ, tin tức, chân trang, kiểm tra tràn ngang (`1280x800`) | **ĐẠT** (HTTP 200, không cụm từ thừa) |
| `TC-W1-02`: `/departments`, `/doctors`, `/pricing` | Khách | Kiểm tra danh sách `8` chuyên khoa, `61` phòng, bộ lọc bác sĩ (`35` ảnh), bảng giá BHYT/dịch vụ | **ĐẠT** (HTTP 200, không lỗi ảnh, không `"BS. BS."` hay `"NV. Dược sĩ"`) |
| `TC-W1-03`: `/articles`, `/articles/benh-cam-cum-mua-giao-mua`, `/privacy-policy` | Khách | Duyệt danh sách bài viết, mở trang chi tiết bài viết và trang chính sách bảo mật | **ĐẠT** (HTTP 200, hiển thị sạch, không tràn ngang) |
| `TC-W1-04`: `/kiosk` | Khách | Mở màn hình sảnh chờ công khai | **ĐẠT** (HTTP 200, badge `"ĐANG KHÁM"` / `"SẴN SÀNG"` giữ trên 1 dòng) |
| `TC-W1-05`: `/register` và `/forgot-password` | Khách | Kiểm tra trường bắt buộc và kiểm định biểu mẫu (không tạo tài khoản rác) | **ĐẠT** (HTTP 200, kiểm định biểu mẫu chặn gửi rỗng) |
| `TC-W1-06`: `/login` (sai và đúng mật khẩu) | `hoangbaonam` | Nhập sai `wrongpass` kiểm tra cảnh báo; nhập đúng `123` xác nhận chuyển thẳng `/patient/dashboard` (kể cả khi truy cập lại `/login` hoặc `/register`) | **ĐẠT** |
| `TC-W1-07`: `/patient/dashboard` | `hoangbaonam` | Kiểm tra thông tin `Hoàng Bảo Nam`, `BN0001`, thẻ BHYT `0790900001`, lịch hẹn, hóa đơn | **ĐẠT** (HTTP 200, không `"mô phỏng"`) |
| `TC-W1-08`: Đặt và Hủy lịch (`/patient/booking` -> `/patient/appointments`) | `hoangbaonam` | Đặt lịch ngày `2026-12-08 10:00` (`#LH2609392`), lọc `Chờ xét duyệt`, mở chi tiết `STT #002`, sau đó bấm `Hủy hẹn` để giữ dữ liệu gọn | **ĐẠT** (`POST /api/appointment/book` HTTP 200, chuyển trạng thái `Đã hủy`) |
| `TC-W1-09`: `/patient/records`, `/patient/prescriptions`, PDF và `/patient/lab-results` | `hoangbaonam` | Kiểm tra hồ sơ khám, trạng thái CLS động (`Đã duyệt 12/14 chỉ định`), đơn chờ chọn nơi mua `PK2612D08` và mở `/patient/prescription/105/pdf` | **ĐẠT** (HTTP 200, không còn `DA_DUYET`, `None` hay `"Chuyên khoa Khoa"`) |
| `TC-W1-10`: `/patient/billing`, `/patient/invoices` và `/patient/invoices/293/preview` | `hoangbaonam` | Kiểm tra cột `"Quỹ BHYT chi trả (khấu trừ)"`, mốc thời gian không có microsecond, không `[KhamBenh]`, xem trước `HD2609293` (không bấm nút VietQR) | **ĐẠT** (HTTP 200) |
| `TC-W1-11`: `/patient/profile`, `/patient/feedbacks`, `/patient/notifications` và `/logout` | `hoangbaonam` | Mở 3 trang cá nhân, kiểm tra nhãn `"Hiển thị: 50 thông báo gần nhất"` và 3 tab đã đổi sang `"và"`, bấm `"Đăng xuất"`, truy cập lại `/patient/dashboard` | **ĐẠT** (Đăng xuất về `/home`, truy cập lại chuyển `/login?next=/patient/dashboard`) |

### 3.2. Wave 2 — Quy Trình Khám Chữa Bệnh Khép Kín (8 Chặng)

| Chặng | Vai trò | Thao tác thực hiện và Định danh bản ghi phát sinh | Kết quả |
| :--- | :--- | :--- | :--- |
| `TC-W2-01` | `letan_1` | Đăng nhập `/admin/reception`, tiếp nhận trực tiếp cho `BN0001` (`Hoàng Bảo Nam`) vào Khoa Nội Tổng Quát / BS. Phạm Anh Tuấn (`Phòng Khám Nội 2`) -> sinh **`LH2609393`** (STT `#008`); kiểm tra lọc trên `/admin/appointments` và mở `/admin/kiosk` | **ĐẠT** |
| `TC-W2-02` | `bs_noi_2` | Vào `/admin/emr`, chọn `LH2609393`, kiểm tra sinh hiệu và hộp `"TIỀN SỬ DỊ ỨNG THUỐC: AN TOÀN (Không có)"`, chỉ định xét nghiệm `CBC 18 chỉ số` cho KTV. Võ Anh Đức -> sinh **`PK2609259`** (`record_id=259`) và **`CD2609081`** (`id=81`) | **ĐẠT** |
| `TC-W2-03` | `ktv_1` | Vào `/admin/lab`, tìm đúng mã `CD2609081`, nhập chỉ số huyết học và kết luận, lưu kết quả -> chuyển trạng thái `Chờ duyệt` (`Đã có kết quả`) | **ĐẠT** |
| `TC-W2-04` | `bs_noi_2` | Quay lại `/admin/emr` (giữ trạng thái `PK2609259`), duyệt kết quả `CD2609081` (`Ký duyệt` -> `Đã duyệt`), tải `/admin/lab-order/81/pdf` (HTTP 200, `116,280 bytes`), ghi chẩn đoán `"Kiểm thử Wave 2 Viêm họng"`, kê `2 Viên Paracetamol 500mg` (`TH001`), hẹn tái khám `7` ngày (`2026-12-14`), hoàn tất (`/api/emr/finish`) -> sinh **`DT2609106`** (`id=106`) | **ĐẠT** |
| `TC-W2-05` | `hoangbaonam` | Kiểm tra `/patient/records`, `/patient/lab-results`, `/patient/prescriptions` thấy `PK2609259`, kết quả CLS đã duyệt, lịch tái khám `2026-12-14` và đơn thuốc `DT2609106`; bấm chọn `"Mua tại bệnh viện"` (`/api/prescription/choose-buying-option` HTTP 200) | **ĐẠT** |
| `TC-W2-06` | `duocsi_1` | Mở `/admin/pharmacy`, ghi nhận tồn kho `TH001` là **`200 Viên`**; chuyển Tab 2 (`?tab=dispensing`), duyệt `DT2609106` (URL giữ nguyên `?tab=dispensing`, modal hiển thị mốc giờ sạch `"2026-12-07 23:37:34"`), mở `/admin/prescription/106/pdf` (HTTP 200, `117,349 bytes`) | **ĐẠT** |
| `TC-W2-07` | `letan_1` | Vào `/admin/billing`, kiểm tra KPI `"Quỹ BHYT chi trả"`, thu **Tiền mặt** hóa đơn thuốc **`HDT2609296`** (`3,000 đ`) và hóa đơn khám + CLS **`HD2609295`** (`330,000 đ`, BHYT `-264,000 đ`, thực thu `66,000 đ`), xem trước `/admin/billing/295/preview` | **ĐẠT** |
| `TC-W2-08` | `duocsi_1` | Cấp phát đơn `DT2609106` (`/api/pharmacy/dispense` HTTP 200) -> tồn kho `TH001` giảm **`200 -> 198 Viên`**; thực hiện `"Nhập tồn"` trực tiếp `+2 Viên` -> hoàn về **`200 Viên`**; Tab 3 ghi nhận `"Phiếu nhập kho trực tiếp"` bởi `Dược sĩ Phạm Hoàng Minh` | **ĐẠT** |

### 3.3. Wave 3 và Xác Minh Dữ Liệu Tháng 12/2026

| Kịch bản | Vai trò | Thao tác và Kết quả xác minh | Trạng thái |
| :--- | :--- | :--- | :--- |
| `TC-W3-01` | `admin` | `/admin/dashboard`: 4 KPI, 20 liên kết sidebar, lọc phòng chờ | **ĐẠT** |
| `TC-W3-02` | `admin` | `/admin/doctors` (`60` nhân sự) và `/admin/doctors/1`: `letan_1`, `duocsi_1`, `ktv_1` hiện nút `"Chi tiết"`, mở `staffDetailModal` và `doctorResetPasswordModal` (`"Đặt về mặc định (123)"` + form mật khẩu mới) hoạt động sạch | **ĐẠT** |
| `TC-W3-03` | `admin` | `/admin/accounts` chuyển hướng về `/admin/staff?tab=staff`; đủ 6 tab (`schedules`, `register`, `approvals`, `rooms`, `workstats`, `staff`) với `327` lịch trực đã duyệt phủ 2 tuần tới (`2026-12-08` đến `2026-12-22`) và `81` yêu cầu chờ duyệt; mở `resetPasswordModal` ổn định | **ĐẠT** |
| `TC-W3-04` | `admin` | `/admin/patients`, `/admin/patients/1`, `/admin/patients/50`, `/admin/appointments` (hiển thị lịch khám phủ liên tục từ `2026-12-01` đến `2026-12-22`, 0 `"BS. BS."`) và `/admin/reports?range=month` | **ĐẠT** |
| `TC-W3-05` | `admin` | `/admin/catalogs` (3 tab: `8` khoa, `61` phòng, `66` dịch vụ) và modal `"Thêm Dịch Vụ Mới"` hiển thị `"MỨC HƯỞNG BHYT: ÁP DỤNG THEO TỶ LỆ % DỊCH VỤ"` | **ĐẠT** |
| `TC-W3-06` | `admin` | `/admin/articles`, `/admin/articles/create`, `/admin/banners`, `/admin/feedbacks`, `/admin/notifications`, `/admin/profile` | **ĐẠT** |
| `TC-W3-07` | `admin` | `/admin/backups` (`"Mức hỗ trợ BHYT mặc định (VNĐ)"`, toàn bộ `16` công tắc bảo trì tắt), tải `/admin/export-csv/patients` (`5,037 bytes`) và `/admin/sample-csv/patients` (`446 bytes`) | **ĐẠT** |
| `TC-W3-08` | `duocsi_1` | `/admin/pharmacy` sau mở rộng: hiển thị đủ `45` thuốc (kèm `8` thuốc cảnh báo sắp hết như `TH_TOBRADEX` tồn `7`, `TH_EMPAGLIFLOZIN` tồn `9`, `TH_MYONAL` tồn `11`), Tab 2 có đủ đơn mua tại viện (`Chờ duyệt` `DT2612D06`, `Đã duyệt` `DT2612D07`, `Đã nhận thuốc` `DT2612D01`/`02`/`04`), đơn tự mua ngoài (`DT2612D03`, `DT2612D05`) và Tab 3 hiển thị `82` giao dịch nhập xuất kho nhiều ngày (`2026-11-15` đến `2026-12-08`) | **ĐẠT** |
| `TC-W3-09` | `bs_noi_2` | `/admin/my-doctor-profile` chuyển về `/admin/doctors/2` (**HTTP 200**); `/admin/emr` hết lặp `"BS: BS."` trong danh sách ca khám; `/admin/backups` và `/admin/catalogs` bị chặn (**HTTP 403**) | **ĐẠT** |
| `TC-W3-10` | `ktv_1`, `duocsi_1`, `hoangbaonam` | `ktv_1` vào `/admin/lab` và bị chặn `/admin/billing`, `/admin/backups` (`403`); `duocsi_1` vào `/admin/pharmacy` và bị chặn `/admin/emr`, `/admin/backups` (`403`); `hoangbaonam` bị chặn `/admin/dashboard`, `/admin/patients` (`403`) | **ĐẠT** |

## 4. Tóm Tắt Dữ Liệu Demo Tháng 12/2026 Sau Cập Nhật

1. **Dữ liệu đã làm sạch**: Đã loại bỏ hoàn toàn các chuỗi cũ còn sót trong SQL Server (`7` lý do lịch hẹn và `17` thông báo `"BS. BS."`, `18` trạng thái `"DA_DUYET"`, `1` KTV thiếu tên, `18` dòng chi tiết hóa đơn `"KhamBenh"` / `"Thuoc"`, `18` phiếu khám cũ thiếu triệu chứng).
2. **Kho thuốc và Nhập xuất nhiều ngày**: Tổng cộng **`45` loại thuốc** chuyên khoa (bổ sung `24` thuốc tim mạch, nội tiết, hô hấp, tiêu hóa, cơ xương khớp, da liễu, mắt, nhi khoa), trong đó `8` thuốc cảnh báo sắp hết; **`20` giao dịch nhập/xuất kho** bổ sung trải dài `15/11/2026` – `08/12/2026` (`82` giao dịch kho tổng cộng).
3. **Lịch trực và Lịch hẹn 2 tuần tiếp theo (`08/12/2026` – `22/12/2026`)**: Tổng **`6.062` ca trực** (`lich_lam_viec` phủ đến `2026-12-22` với đầy đủ ca `DA_DUYET` và `CHO_DUYET`) và **`311` lịch hẹn** (mọi ngày từ `2026-12-08` đến `2026-12-22` có từ `5` đến `9` lịch khám rải đều chuyên khoa).
4. **Hồ sơ khám và Đơn thuốc đa kịch bản đầu tháng 12 (`PK2612D01`..`PK2612D08`)**: Đầy đủ các trạng thái `Đã nhận thuốc` (`18`), `Đã phát` (`14`), `Tự mua ngoài` (`10`), `Chờ duyệt` (`DT2612D06`), `Đã duyệt` (`DT2612D07`) và `Chờ bệnh nhân xác nhận mua` (`DT2612D08` trên tài khoản `hoangbaonam`), cùng **`39/39` hóa đơn chưa thanh toán hợp lệ** theo chuẩn `validate_invoice`.
