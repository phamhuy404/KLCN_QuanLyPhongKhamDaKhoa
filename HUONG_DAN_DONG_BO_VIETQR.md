# Hướng Dẫn Đồng Bộ VietQR Giữa Web Flask Và App Mobile

Tài liệu này hướng dẫn chi tiết cách cấu hình, thay đổi nguồn tài khoản nhận tiền VietQR đồng bộ hai chiều giữa hệ thống **Web Flask** (`KLCN_QuanLyPhongKhamDaKhoa`) và **Ứng dụng Di động Flutter** (`appmobi_KLCN`), kèm cấu hình Webhook đối soát, kiểm thử cục bộ và quy tắc trạng thái hóa đơn.

## 1. Cấu Hình Mặc Định Hiện Tại

Hệ thống lấy cấu hình từ **Backend Flask** qua biến môi trường (tham khảo [.env.example](file:///d:/baitap/Khoa%20Luan/KLCN_QuanLyPhongKhamDaKhoa/.env.example)), không lưu cứng thông tin tài khoản ngân hàng cá nhân trong [config.py](file:///d:/baitap/Khoa%20Luan/KLCN_QuanLyPhongKhamDaKhoa/config.py):

* **Ngân hàng (`BANK_ID`)**: Đọc từ biến môi trường `BANK_ID` (ví dụ `MB`, `VCB`, `TCB`...)
* **Số tài khoản (`BANK_ACCOUNT_NO`)**: Đọc từ biến môi trường `BANK_ACCOUNT_NO` (để trống theo mặc định cho đến khi quản trị viên cấu hình)
* **Chủ tài khoản (`BANK_ACCOUNT_NAME`)**: Đọc từ biến môi trường `BANK_ACCOUNT_NAME` (chữ in hoa không dấu)
* **Nội dung chuyển khoản (`reference`)**: `H2T<id_hoa_don>` (ví dụ `H2T105`)
* **Thời gian đếm ngược mặc định (`expires_in_seconds`)**: `600` giây (10 phút)

Các endpoint cung cấp thông tin tạo mã QR:

* **Web Bệnh nhân và Thu ngân**: `POST /api/billing/request` tại [controllers/api/billing_api.py](file:///d:/baitap/Khoa%20Luan/KLCN_QuanLyPhongKhamDaKhoa/controllers/api/billing_api.py)
* **App Mobile Bệnh nhân**: `POST /api/v1/mobile/patient/billing/<invoice_id>/instructions` tại [controllers/mobile_patient_controller.py](file:///d:/baitap/Khoa%20Luan/KLCN_QuanLyPhongKhamDaKhoa/controllers/mobile_patient_controller.py)
* **Thăm dò trạng thái chung (3 giây/lần)**: `GET /api/payment/status/<invoice_id>` tại [controllers/payment_controller.py](file:///d:/baitap/Khoa%20Luan/KLCN_QuanLyPhongKhamDaKhoa/controllers/payment_controller.py)

Hàm `payment_details()` tại [core/payment.py](file:///d:/baitap/Khoa%20Luan/KLCN_QuanLyPhongKhamDaKhoa/core/payment.py) trả về đồng bộ cả:

* `qr_url`: đường dẫn ảnh từ `img.vietqr.io`
* `bank_bin`: mã BIN 6 chữ số theo chuẩn NAPAS
* `qr_payload`: chuỗi chuẩn EMVCo/NAPAS VietQR kèm mã kiểm tra CRC16-CCITT khớp hoàn toàn với hàm `_buildVietQrPayload` trên App Mobile
* `qr_fallback_url`: ảnh PNG data URI sinh cục bộ từ `qr_payload` để Web hiển thị ngay khi không tải được ảnh từ máy chủ `img.vietqr.io`

## 2. Cách 1: Đổi Nhanh Bằng Biến Môi Trường (Không Sửa Mã Nguồn)

Để đổi tài khoản nhận tiền tạm thời trên máy chạy Backend Flask, đặt 3 biến môi trường trước khi khởi động máy chủ:

### Trên PowerShell

```powershell
cd "d:\baitap\Khoa Luan\KLCN_QuanLyPhongKhamDaKhoa"
$env:BANK_ID = "VCB"
$env:BANK_ACCOUNT_NO = "0123456789"
$env:BANK_ACCOUNT_NAME = "NGUYEN VAN A"
python app.py
```

### Trên Command Prompt (CMD)

```bat
cd /d "d:\baitap\Khoa Luan\KLCN_QuanLyPhongKhamDaKhoa"
set BANK_ID=VCB
set BANK_ACCOUNT_NO=0123456789
set BANK_ACCOUNT_NAME=NGUYEN VAN A
python app.py
```

Khi khởi động lại Flask, cả giao diện Web (`templates/patient/billing.html`, `templates/admin/billing.html`) và App Mobile (khi gọi API `/instructions`) đều nhận nguồn tài khoản và mã QR mới ngay lập tức mà không cần biên dịch lại ứng dụng Flutter.

## 3. Cách 2: Đổi Mặc Định Đồng Bộ Hai Chiều Trong Mã Nguồn

Để thay đổi lâu dài cho cả Web và App Mobile, cần cập nhật đồng bộ cả hai kho mã nguồn:

### Bước 1: Cập nhật Backend Flask (`config.py`)

Mở [config.py](file:///d:/baitap/Khoa%20Luan/KLCN_QuanLyPhongKhamDaKhoa/config.py#L8-L12) và sửa giá trị mặc định:

```python
BANK_ID = os.environ.get('BANK_ID', 'VCB').strip().upper()
BANK_ACCOUNT_NO = os.environ.get('BANK_ACCOUNT_NO', '0123456789').strip()
BANK_ACCOUNT_NAME = os.environ.get('BANK_ACCOUNT_NAME', 'NGUYEN VAN A').strip()
```

Quy chuẩn bắt buộc trong hàm `bank_ready()` tại [core/payment.py](file:///d:/baitap/Khoa%20Luan/KLCN_QuanLyPhongKhamDaKhoa/core/payment.py):

* `BANK_ID`: Chữ in hoa hoặc mã BIN 6 chữ số, độ dài từ 2 đến 12 ký tự (`[A-Z0-9]{2,12}`).
* `BANK_ACCOUNT_NO`: Chỉ gồm chữ số từ 6 đến 25 ký tự (`[0-9]{6,25}`), giữ nguyên số `0` ở đầu nếu có và không chứa dấu cách hoặc gạch ngang.
* `BANK_ACCOUNT_NAME`: Chữ in hoa không dấu tiếng Việt để tương thích tốt trên các ứng dụng ngân hàng.

### Bước 2: Cập nhật hằng số dự phòng trên App Mobile (`payment_qr_screen.dart`)

Mở [lib/screens/payment_qr_screen.dart](file:///d:/baitap/Khoa%20Luan/appmobi_KLCN/lib/screens/payment_qr_screen.dart#L35-L37) và cập nhật 3 hằng số cho khớp với `config.py`:

```dart
static const String _fallbackBankId = 'VCB';
static const String _fallbackAccountNo = '0123456789';
static const String _fallbackAccountName = 'NGUYEN VAN A';
```

Sau khi sửa mã nguồn Flutter, cần biên dịch lại ứng dụng theo nền tảng sử dụng (Windows, Web hoặc Android):

```powershell
cd "d:\baitap\Khoa Luan\appmobi_KLCN"
flutter build windows --dart-define=API_BASE_URL=http://127.0.0.1:5000
flutter build web --dart-define=API_BASE_URL=http://127.0.0.1:5000
```

## 4. Bảng Mã Ngân Hàng Và Mã BIN Hỗ Trợ Sẵn

Bảng dưới đây đang được đồng bộ giữa `BANK_BINS` tại [core/payment.py](file:///d:/baitap/Khoa%20Luan/KLCN_QuanLyPhongKhamDaKhoa/core/payment.py) và hàm `_bankBin` tại [lib/screens/payment_qr_screen.dart](file:///d:/baitap/Khoa%20Luan/appmobi_KLCN/lib/screens/payment_qr_screen.dart):

| Ngân hàng | Mã viết tắt (`BANK_ID`) | Mã BIN (6 chữ số) |
| :--- | :--- | :--- |
| MB Bank (Quân đội) | `MB` hoặc `MBBANK` | `970422` |
| Vietcombank | `VCB` hoặc `VIETCOMBANK` | `970436` |
| Techcombank | `TCB` hoặc `TECHCOMBANK` | `970407` |
| BIDV | `BIDV` | `970418` |
| VietinBank | `ICB`, `CTG` hoặc `VIETINBANK` | `970415` |
| ACB | `ACB` | `970416` |
| VPBank | `VPB` hoặc `VPBANK` | `970432` |
| TPBank | `TPB` hoặc `TPBANK` | `970423` |
| Sacombank | `STB` hoặc `SACOMBANK` | `970403` |
| VIB | `VIB` | `970441` |
| SHB | `SHB` | `970443` |
| MSB | `MSB` | `970426` |
| HDBank | `HDB` | `970437` |
| OCB | `OCB` | `970448` |
| Agribank | `AGRIBANK` hoặc `VBA` | `970405` |

Nếu sử dụng ngân hàng ngoài danh sách trên (ví dụ muốn dùng HDBank với tên đầy đủ thay vì `HDB`):

1. Cách nhanh nhất: gán trực tiếp `BANK_ID` bằng mã BIN 6 chữ số (cả `core/payment.py` và `_bankBin` trên App đều nhận diện trực tiếp mọi mã 6 chữ số).
2. Hoặc thêm cặp `'MA_VIET_TAT': 'MA_BIN_6_SO'` vào cả `BANK_BINS` trong `core/payment.py` và `bins` trong `payment_qr_screen.dart`.

## 5. Cấu Hình Webhook Đối Soát Tự Động (SePay Và Casso)

Để hệ thống tự động gạch nợ khi có tiền chuyển khoản về tài khoản phòng khám:

1. Đặt biến môi trường khóa bí mật `PAYMENT_WEBHOOK_SECRET` trên máy chủ Flask (khi biến này rỗng, cổng `POST /api/payment/webhook` luôn từ chối với mã `401` để bảo vệ hệ thống):

```powershell
$env:PAYMENT_WEBHOOK_SECRET = "khoa_bi_mat_webhook_cua_ban"
```

2. Trỏ Webhook trên SePay hoặc Casso về địa chỉ công khai của phòng khám:
   `https://<ten-mien-cong-khai>/api/payment/webhook`
3. Cơ chế xác thực hỗ trợ trong `webhook_authorized()` tại [core/payment.py](file:///d:/baitap/Khoa%20Luan/KLCN_QuanLyPhongKhamDaKhoa/core/payment.py):
   * **Casso V2**: kiểm tra chữ ký HMAC-SHA512 trong header `X-Casso-Signature` (`t=<timestamp>,v1=<hmac>` ký trên chuỗi `<timestamp>.<json_sap_xep_rut_gon>`).
   * **SePay hoặc Casso bản cũ**: kiểm tra header `Authorization: Apikey <secret>`, `Authorization: Bearer <secret>`, `secure-token` hoặc `X-Payment-Webhook-Secret`.
4. Điều kiện đối soát bắt buộc trước khi đánh dấu `Đã thanh toán`:
   * Giao dịch là tiền vào (`transferType` rỗng hoặc `'in'`) và số tiền lớn hơn `0`.
   * Số tài khoản nhận trong giao dịch trùng khớp hoàn toàn với `BANK_ACCOUNT_NO`.
   * Nội dung chuyển khoản (`content`/`description`) hoặc `code` chứa đúng mã tham chiếu `H2T<id>` (không khớp nhầm chuỗi mở rộng như `H2T105ABC`).
   * Số tiền chuyển vào bằng đúng `thanh_tien` của hóa đơn trong CSDL.
   * Mã giao dịch `(provider, event_id)` chưa từng được ghi nhận trước đó trong bảng `payment_events`.

## 6. Kiểm Thử Cục Bộ Với `simulate-confirm` Và Unit Test

### Kiểm thử giả lập xác nhận giao dịch trên máy phát triển

Endpoint `POST /api/payment/simulate-confirm/<invoice_id>` tại [controllers/payment_controller.py](file:///d:/baitap/Khoa%20Luan/KLCN_QuanLyPhongKhamDaKhoa/controllers/payment_controller.py) dùng để kiểm thử luồng polling Web và App Mobile mà không cần chuyển tiền thật. Endpoint này chỉ hoạt động khi thỏa mãn đủ cả 3 điều kiện:

1. Flask chạy ở chế độ `DEBUG = True`.
2. Yêu cầu gửi từ địa chỉ cục bộ (`127.0.0.1` hoặc `::1`).
3. Phiên đăng nhập Web thuộc vai trò `ADMIN` hoặc `LETAN`.

Ví dụ gọi nhanh trên PowerShell (sau khi đã đăng nhập tài khoản `ADMIN` hoặc `LETAN` và lưu cookie vào `$session`):

```powershell
Invoke-RestMethod -Method Post `
  -Uri "http://127.0.0.1:5000/api/payment/simulate-confirm/105" `
  -WebSession $session
```

Ngay sau lệnh trên, màn hình VietQR đang mở trên Web hoặc App Mobile sẽ nhận trạng thái `PAID` ở lần thăm dò kế tiếp (tối đa 3 giây) và tự động cập nhật giao diện sang `Đã thanh toán`.

### Chạy bộ kiểm thử tự động VietQR

```powershell
cd "d:\baitap\Khoa Luan\KLCN_QuanLyPhongKhamDaKhoa"
python -m unittest tests/test_vietqr_payment.py -v
```

## 7. Quy Tắc Trạng Thái Hóa Đơn Và Bảo Mật Thanh Toán

Ánh xạ trạng thái từ bảng `hoa_don` sang JSON của `GET /api/payment/status/<invoice_id>`:

| Trạng thái trong CSDL (`trang_thai`) | Giá trị `status` trả về từ API | Hành vi trên Web và App Mobile |
| :--- | :--- | :--- |
| `Chưa thanh toán` | `PENDING` | Tiếp tục hiển thị QR, đếm ngược và thăm dò mỗi 3 giây |
| `Đã thanh toán` | `PAID` | Dừng thăm dò, cập nhật badge thành `Đã thanh toán`, cập nhật thống kê và mở xem/in Bill |
| `Đã hủy` | `CANCELED` | Dừng thăm dò, cập nhật trạng thái thành `Đã hủy` và khóa thao tác thanh toán |

Các nguyên tắc bất biến không được phá vỡ:

* **Không tự xác nhận chuyển khoản thủ công**: Thu ngân (`ADMIN`, `LETAN`) chỉ được xác nhận thu **Tiền mặt** qua `POST /api/billing/pay` kèm xác nhận đã nhận đủ tiền (`confirm_received: true`, `expected_amount`). Giao dịch `Chuyển khoản VietQR` bắt buộc đi qua webhook đối soát (hoặc `simulate-confirm` khi `DEBUG=True` tại localhost).
* **Đồng bộ đơn thuốc (`HDT...`)**: Khi hóa đơn thuốc chuyển sang `Đã thanh toán`, `BillingModel.pay_invoice()` tự động cập nhật `trang_thai_nhan_thuoc = N'Chưa nhận thuốc'`, chuyển trạng thái đơn thuốc sang `Chờ nhận thuốc`, gửi thông báo cho Dược sĩ và Bệnh nhân, đồng thời khóa nút đổi hình thức nhận thuốc trên cả Web và App Mobile.
* **Không tính lại giá hóa đơn khi thu tiền**: Số tiền QR và đối soát luôn lấy đúng theo `thanh_tien` đã lưu trên hóa đơn khi phát hành.

## 8. Lưu Ý Tránh Lệch Giữa Web Và App Mobile

* **Giữ nguyên chuẩn dữ liệu EMVCo/NAPAS**: Khi chỉnh sửa thuật toán QR nội bộ, phải đảm bảo cả `build_vietqr_payload()` trong `core/payment.py` và `_buildVietQrPayload()` trong `payment_qr_screen.dart` dùng chung mã tổ chức `A000000727`, mã dịch vụ `QRIBFTTA`, tiền tệ `704`, quốc gia `VN`, tag `62/08` chứa `H2T<id>` và CRC16-CCITT (`0x1021`, khởi tạo `0xFFFF`).
* **Không mất số `0` đầu của số tài khoản**: Luôn lưu `BANK_ACCOUNT_NO` ở dạng chuỗi (`str`) trong cả biến môi trường, `config.py` và Dart.
* **Đồng bộ tên cấu hình khi triển khai Flutter Web**: Nếu chạy Flutter Web ở cổng hoặc tên miền khác `localhost`, cấu hình thêm biến môi trường `MOBILE_ALLOWED_ORIGINS` ở Backend để trình duyệt không bị chặn CORS khi gọi `/api/v1/mobile/` và `/api/payment/status/`.
* **Kiểm tra hai chiều sau mỗi lần đổi nguồn tài khoản**: Mở cùng một hóa đơn `Chưa thanh toán` trên cả Web (`/patient/billing` hoặc `/admin/billing`) và App Mobile (`BillingScreen` -> `PaymentQrScreen`), đối chiếu mã ngân hàng, số tài khoản, tên chủ tài khoản, số tiền và nội dung `H2T<id>` rồi quét thử bằng ứng dụng ngân hàng trước khi đưa vào vận hành.
