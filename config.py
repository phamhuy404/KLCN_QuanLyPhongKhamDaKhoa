import secrets
import os


def _load_dotenv():
    """Nạp biến môi trường từ tệp .env cục bộ (nếu có) mà không ghi đè biến đã đặt sẵn."""
    env_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), '.env')
    if not os.path.isfile(env_path):
        return
    try:
        with open(env_path, 'r', encoding='utf-8') as f:
            for raw_line in f:
                line = raw_line.strip()
                if not line or line.startswith('#') or '=' not in line:
                    continue
                key, val = line.split('=', 1)
                key = key.strip()
                val = val.strip().strip('"').strip("'")
                if key and not os.environ.get(key):
                    os.environ[key] = val
    except OSError:
        pass


_load_dotenv()

# Cấu hình ứng dụng Flask
SECRET_KEY = os.environ.get('SECRET_KEY') or secrets.token_hex(32)
DEBUG = os.environ.get('FLASK_DEBUG', 'true').lower() in ('true', '1', 'yes')

# Cấu hình VietQR (đọc từ biến môi trường, không lưu thông tin cá nhân mặc định)
BANK_ID = os.environ.get('BANK_ID', '').strip().upper()
BANK_ACCOUNT_NO = os.environ.get('BANK_ACCOUNT_NO', '').strip()
BANK_ACCOUNT_NAME = os.environ.get('BANK_ACCOUNT_NAME', '').strip()
PAYMENT_WEBHOOK_SECRET = os.environ.get('PAYMENT_WEBHOOK_SECRET', '').strip()
SEPAY_API_TOKEN = os.environ.get('SEPAY_API_TOKEN', '').strip()

MOBILE_TOKEN_TTL_SECONDS = 3600
MOBILE_TOKEN_SECRET = os.environ.get('MOBILE_TOKEN_SECRET')

# The simulated fixed VND insurance reduction is managed through Admin settings.

# Optional, exact HTTPS host allowlist for server-side image imports. Empty disables remote imports.
IMAGE_DOWNLOAD_ALLOWED_HOSTS = tuple(host.strip().lower() for host in
                                    os.environ.get('IMAGE_DOWNLOAD_ALLOWED_HOSTS', '').split(',') if host.strip())

# Cấu hình hệ quản trị CSDL duy nhất: Microsoft SQL Server
DB_ENGINE = 'sqlserver'

# Cấu hình kết nối Microsoft SQL Server
SQLSERVER_CONFIG = {
    'driver': os.environ.get('SQL_ODBC_DRIVER', '{ODBC Driver 18 for SQL Server}'),
    'server': os.environ.get('SQL_SERVER_NAME', 'localhost'),
    'database': os.environ.get('SQL_DATABASE', 'quan_ly_phong_kham'),
    'trusted_connection': os.environ.get('SQL_TRUSTED_CONNECTION', 'yes'),
    'TrustServerCertificate': os.environ.get('SQL_TRUST_SERVER_CERT', 'yes'),
    'uid': os.environ.get('SQL_UID', 'sa'),
    'pwd': os.environ.get('SQL_PWD', 'your_password')
}

# Cấu hình thư mục sao lưu dữ liệu
BACKUP_DIR = os.environ.get('BACKUP_DIR') or os.path.join(os.path.dirname(os.path.abspath(__file__)), 'backups')
AUTO_RESTORE_ON_STARTUP = os.environ.get('AUTO_RESTORE_ON_STARTUP', 'false').lower() in ('true', '1', 'yes')
AUTO_BACKUP_INTERVAL_HOURS = int(os.environ.get('AUTO_BACKUP_INTERVAL_HOURS', '2'))
AUTO_BACKUP_MAX_KEEP = int(os.environ.get('AUTO_BACKUP_MAX_KEEP', '5'))

# Cấu hình Email SMTP (Đọc từ biến môi trường, không lưu cứng mật khẩu thật)
SMTP_SERVER = os.environ.get('SMTP_SERVER', 'smtp.gmail.com')
SMTP_PORT = int(os.environ.get('SMTP_PORT', '587'))
SMTP_USERNAME = os.environ.get('SMTP_USERNAME', '')
SMTP_PASSWORD = os.environ.get('SMTP_PASSWORD', '')
SMTP_USE_TLS = os.environ.get('SMTP_USE_TLS', 'true').lower() in ('true', '1', 'yes')
SMTP_SENDER_EMAIL = os.environ.get('SMTP_SENDER_EMAIL', SMTP_USERNAME)
SMTP_SENDER_NAME = os.environ.get('SMTP_SENDER_NAME', 'Phòng Khám Đa Khoa H2T Healthcare')

# Múi giờ hệ thống (Việt Nam UTC+7)
TIMEZONE = 'Asia/Ho_Chi_Minh'

# Cấu hình vị trí phòng khám và Google Maps
CLINIC_ADDRESS = os.environ.get('CLINIC_ADDRESS', '140 Lê Trọng Tấn, Phường Tây Thạnh, Quận Tân Phú, TP. Hồ Chí Minh')
CLINIC_LATITUDE = float(os.environ.get('CLINIC_LATITUDE', '10.806689'))
CLINIC_LONGITUDE = float(os.environ.get('CLINIC_LONGITUDE', '106.628581'))
GOOGLE_MAPS_API_KEY = os.environ.get('GOOGLE_MAPS_API_KEY', '')
