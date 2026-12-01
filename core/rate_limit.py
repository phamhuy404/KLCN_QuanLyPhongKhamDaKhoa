"""Giới hạn tần suất thử đăng nhập sai theo cửa sổ trượt trong bộ nhớ."""
import threading
import time
from flask import current_app, has_app_context

_LOCK = threading.Lock()
_ATTEMPTS = {}

WINDOW_SECONDS = 300
MAX_USER_FAILURES = 5
MAX_IP_FAILURES = 20


def _enabled():
    if has_app_context():
        return bool(current_app.config.get('RATE_LIMIT_ENABLED', True))
    return True


def _prune(bucket, now):
    cutoff = now - WINDOW_SECONDS
    while bucket and bucket[0] < cutoff:
        bucket.pop(0)


def _keys(ip, identifier):
    clean_ip = (ip or 'unknown').strip() or 'unknown'
    clean_id = (identifier or '').strip().lower()
    keys = [f'ip:{clean_ip}']
    if clean_id:
        keys.append(f'acct:{clean_ip}:{clean_id}')
    return keys


def check_limit(ip, identifier=''):
    """Kiểm tra cặp (IP, tài khoản) có bị tạm khóa do thử sai quá nhiều lần hay không."""
    if not _enabled():
        return True, 0
    now = time.monotonic()
    clean_ip = (ip or 'unknown').strip() or 'unknown'
    clean_id = (identifier or '').strip().lower()
    with _LOCK:
        ip_key = f'ip:{clean_ip}'
        ip_bucket = _ATTEMPTS.get(ip_key, [])
        _prune(ip_bucket, now)
        if len(ip_bucket) >= MAX_IP_FAILURES:
            retry_after = max(1, int(WINDOW_SECONDS - (now - ip_bucket[0])))
            return False, retry_after

        if clean_id:
            acct_key = f'acct:{clean_ip}:{clean_id}'
            acct_bucket = _ATTEMPTS.get(acct_key, [])
            _prune(acct_bucket, now)
            if len(acct_bucket) >= MAX_USER_FAILURES:
                retry_after = max(1, int(WINDOW_SECONDS - (now - acct_bucket[0])))
                return False, retry_after
    return True, 0


def record_failure(ip, identifier=''):
    """Ghi nhận một lần đăng nhập thất bại."""
    if not _enabled():
        return
    now = time.monotonic()
    with _LOCK:
        for key in _keys(ip, identifier):
            bucket = _ATTEMPTS.setdefault(key, [])
            _prune(bucket, now)
            bucket.append(now)


def clear_failures(ip, identifier=''):
    """Xóa bộ đếm thất bại sau khi đăng nhập thành công."""
    clean_ip = (ip or 'unknown').strip() or 'unknown'
    clean_id = (identifier or '').strip().lower()
    with _LOCK:
        if clean_id:
            _ATTEMPTS.pop(f'acct:{clean_ip}:{clean_id}', None)


def reset_all():
    """Xóa toàn bộ trạng thái giới hạn tần suất (dùng cho kiểm thử)."""
    with _LOCK:
        _ATTEMPTS.clear()
