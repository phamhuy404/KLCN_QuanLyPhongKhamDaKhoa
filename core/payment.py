"""VietQR presentation, EMVCo payload generation, and authenticated webhook parsing."""
import base64
import hmac
import hashlib
import io
import json
import logging
import re
import threading
import time
import urllib.request
from decimal import Decimal
from urllib.parse import quote, urlencode

from flask import current_app, request

from core.billing_policy import money

logger = logging.getLogger(__name__)


REFERENCE = re.compile(r'(?<![A-Z0-9])H2T([1-9][0-9]*)(?![A-Z0-9])', re.I)

# Bảng ánh xạ mã viết tắt ngân hàng sang mã BIN 6 số chuẩn NAPAS/VietQR (đồng bộ với App Mobile).
BANK_BINS = {
    'MB': '970422',
    'MBBANK': '970422',
    'VCB': '970436',
    'VIETCOMBANK': '970436',
    'TCB': '970407',
    'TECHCOMBANK': '970407',
    'BIDV': '970418',
    'ICB': '970415',
    'CTG': '970415',
    'VIETINBANK': '970415',
    'ACB': '970416',
    'VPB': '970432',
    'VPBANK': '970432',
    'TPB': '970423',
    'TPBANK': '970423',
    'STB': '970403',
    'SACOMBANK': '970403',
    'VIB': '970441',
    'SHB': '970443',
    'MSB': '970426',
    'HDB': '970437',
    'OCB': '970448',
    'AGRIBANK': '970405',
    'VBA': '970405',
}


def bank_bin(bank_id):
    """Ánh xạ mã ngân hàng hoặc BIN 6 chữ số sang chuẩn NAPAS BIN."""
    normalized = str(bank_id or '').strip().upper()
    if re.fullmatch(r'\d{6}', normalized):
        return normalized
    return BANK_BINS.get(normalized, '')


def _tlv(tag, value):
    return f'{tag}{len(value):02d}{value}'


def crc16_ccitt(payload):
    """Tính CRC16-CCITT (đa thức 0x1021, khởi tạo 0xFFFF) chuẩn EMVCo/VietQR."""
    crc = 0xFFFF
    for byte in payload.encode('utf-8'):
        crc ^= (byte & 0xFF) << 8
        for _ in range(8):
            crc = ((crc << 1) ^ 0x1021) & 0xFFFF if (crc & 0x8000) else (crc << 1) & 0xFFFF
    return f'{crc:04X}'


def build_vietqr_payload(bank_id, account_no, amount, reference=''):
    """Sinh chuỗi QR chuẩn EMVCo/NAPAS VietQR khớp _buildVietQrPayload trên App Mobile."""
    bin_code = bank_bin(bank_id)
    acc = str(account_no or '').strip()
    if not bin_code or not acc:
        return ''
    beneficiary = _tlv('00', bin_code) + _tlv('01', acc)
    merchant_info = _tlv('00', 'A000000727') + _tlv('01', beneficiary) + _tlv('02', 'QRIBFTTA')
    amt = int(money(amount))
    amount_field = _tlv('54', str(amt)) if amt > 0 else ''
    ref = str(reference or '').strip()
    extra = _tlv('62', _tlv('08', ref)) if ref else ''
    unsigned = (
        f"{_tlv('00', '01')}"
        f"{_tlv('01', '12' if amt > 0 else '11')}"
        f"{_tlv('38', merchant_info)}"
        f"{_tlv('53', '704')}"
        f"{amount_field}"
        f"{_tlv('58', 'VN')}"
        f"{extra}6304"
    )
    return f'{unsigned}{crc16_ccitt(unsigned)}'


def qr_fallback_data_uri(payload):
    """Tạo ảnh PNG data URI từ chuỗi EMVCo qr_payload làm fallback nội bộ khi ảnh từ xa lỗi."""
    if not payload:
        return ''
    try:
        import qrcode
        qr = qrcode.QRCode(
            error_correction=qrcode.constants.ERROR_CORRECT_M,
            box_size=6,
            border=2,
        )
        qr.add_data(payload)
        qr.make(fit=True)
        img = qr.make_image(fill_color='black', back_color='white')
        buf = io.BytesIO()
        img.save(buf, format='PNG')
        encoded = base64.b64encode(buf.getvalue()).decode('ascii')
        return f'data:image/png;base64,{encoded}'
    except Exception as exc:
        logger.warning('Không tạo được QR fallback data URI: %s', exc)
        return ''


def bank_ready():
    settings = current_app.config
    if not all(str(settings.get(key) or '').strip() for key in
               ('BANK_ID', 'BANK_ACCOUNT_NO', 'BANK_ACCOUNT_NAME')):
        return False
    return (re.fullmatch(r'[A-Z0-9]{2,12}', str(settings['BANK_ID']).strip().upper()) is not None
            and re.fullmatch(r'[0-9]{6,25}', str(settings['BANK_ACCOUNT_NO']).strip()) is not None)


def payment_details(bill):
    if not bank_ready():
        raise ValueError('Chưa cấu hình tài khoản ngân hàng nhận chuyển khoản.')
    amount = money(bill['thanh_tien'])
    if amount <= 0 or amount != amount.to_integral_value():
        raise ValueError('VietQR chỉ hỗ trợ hóa đơn có số tiền VND nguyên dương.')
    settings = current_app.config
    bank_id = str(settings['BANK_ID']).strip().upper()
    account = str(settings['BANK_ACCOUNT_NO']).strip()
    name = str(settings['BANK_ACCOUNT_NAME']).strip()
    reference = f"H2T{bill['id']}"
    bin_code = bank_bin(bank_id)
    qr_payload = build_vietqr_payload(bank_id, account, amount, reference)
    qr_fallback_url = qr_fallback_data_uri(qr_payload)
    query = urlencode({'amount': int(amount), 'addInfo': reference, 'accountName': name})
    return {
        'invoice_id': bill['id'],
        'ma_hoa_don': bill['ma_hoa_don'],
        'amount': int(amount),
        'status': 'PENDING',
        'reference': reference,
        'bank_id': bank_id,
        'bank_bin': bin_code,
        'bank_account_no': account,
        'bank_account_name': name,
        'qr_url': f'https://img.vietqr.io/image/{quote(bank_id)}-{quote(account)}-compact2.png?{query}',
        'qr_payload': qr_payload,
        'qr_fallback_url': qr_fallback_url,
        'expires_in_seconds': 600,
    }


def webhook_authorized():
    secret = str(current_app.config.get('PAYMENT_WEBHOOK_SECRET') or '')
    if not secret:
        return False
    signature = request.headers.get('X-Casso-Signature', '')
    if signature:
        try:
            parts = dict(part.split('=', 1) for part in signature.split(','))
            timestamp = parts['t']
            provided = parts['v1']
            if not timestamp.isdigit() or len(provided) != 128:
                return False
            payload = request.get_json(silent=True)
            if not isinstance(payload, dict):
                return False
            signed = f"{timestamp}.{json.dumps(payload, sort_keys=True, separators=(',', ':'))}"
            expected = hmac.new(secret.encode(), signed.encode(), hashlib.sha512).hexdigest()
            return hmac.compare_digest(provided, expected)
        except (KeyError, ValueError, TypeError):
            return False
    # SePay API Key, Casso legacy secure-token, or an explicitly configured shared key.
    candidates = (request.headers.get('Authorization', ''),
                  request.headers.get('secure-token', ''),
                  request.headers.get('X-Payment-Webhook-Secret', ''))
    return any(hmac.compare_digest(value, expected) for value in candidates for expected in
               (secret, f'Apikey {secret}', f'Bearer {secret}'))


def parse_transactions(payload):
    """Normalize SePay JSON and Casso legacy/V2 JSON; reject ambiguous entries."""
    if not isinstance(payload, dict):
        raise ValueError('Webhook phải là JSON object.')
    if 'data' in payload and payload.get('error') not in (None, 0):
        raise ValueError('Webhook Casso báo lỗi.')
    data = payload.get('data', payload)
    provider = 'CASSO' if 'data' in payload else 'SEPAY'
    entries = data if isinstance(data, list) else [data]
    if not entries or len(entries) > 100:
        raise ValueError('Danh sách giao dịch không hợp lệ.')
    result = []
    for entry in entries:
        if not isinstance(entry, dict):
            raise ValueError('Giao dịch không hợp lệ.')
        event_id = entry.get('id')
        content = str(entry.get('content') or entry.get('description') or '')
        match = REFERENCE.search(content.upper())
        if not match and entry.get('code'):
            match = REFERENCE.fullmatch(str(entry['code']).strip().upper())
        amount = money(entry.get('transferAmount') if provider == 'SEPAY' else entry.get('amount'))
        transfer_type = str(entry.get('transferType') or '').lower()
        account = str(entry.get('accountNumber') or entry.get('bank_sub_acc_id') or
                      entry.get('subAccId') or '').strip()
        if event_id is None or not str(event_id).strip() or len(str(event_id)) > 100:
            raise ValueError('Giao dịch thiếu ID để chống xử lý lặp.')
        if not account:
            raise ValueError('Giao dịch thiếu tài khoản nhận.')
        result.append({'provider': provider, 'event_id': str(event_id),
                       'invoice_id': int(match.group(1)) if match else None,
                       'amount': amount, 'account': account,
                       'incoming': transfer_type in ('', 'in') and amount > Decimal(0),
                       'content': content[:1000]})
    return result


_SEPAY_POLL_LOCK = threading.Lock()
_SEPAY_LAST_FETCH_AT = 0.0
_SEPAY_MIN_INTERVAL_SECONDS = 2.5


def sync_pending_invoices_from_sepay(invoices):
    """Chủ động đối soát hóa đơn chưa thanh toán qua SePay User API (hỗ trợ chạy localhost không cần webhook)."""
    global _SEPAY_LAST_FETCH_AT
    if current_app.testing or current_app.config.get('DATABASE_ACCESS_ENABLED') is False:
        return False
    token = str(current_app.config.get('SEPAY_API_TOKEN') or '').strip()
    if not token or not bank_ready():
        return False

    pending_by_id = {}
    for inv in (invoices or []):
        if isinstance(inv, dict) and inv.get('trang_thai') == 'Chưa thanh toán' and inv.get('id') is not None:
            pending_by_id[int(inv['id'])] = inv
    if not pending_by_id:
        return False

    now = time.monotonic()
    with _SEPAY_POLL_LOCK:
        if now - _SEPAY_LAST_FETCH_AT < _SEPAY_MIN_INTERVAL_SECONDS:
            return False
        _SEPAY_LAST_FETCH_AT = now

    account = str(current_app.config['BANK_ACCOUNT_NO']).strip()
    url = f'https://my.sepay.vn/userapi/transactions/list?{urlencode({"account_number": account, "limit": 20})}'
    req = urllib.request.Request(
        url,
        headers={
            'Authorization': f'Bearer {token}',
            'Accept': 'application/json',
            'User-Agent': 'H2T-Healthcare/1.0',
        },
        method='GET',
    )
    try:
        with urllib.request.urlopen(req, timeout=4) as resp:
            if getattr(resp, 'status', 200) != 200:
                return False
            payload = json.loads(resp.read().decode('utf-8'))
    except Exception as exc:
        logger.warning('Lỗi đối soát giao dịch SePay: %s', exc)
        return False

    transactions = payload.get('transactions') if isinstance(payload, dict) else None
    if not isinstance(transactions, list):
        return False

    from models.billing_model import BillingModel
    updated = False
    for entry in transactions:
        if not isinstance(entry, dict):
            continue
        tx_id = entry.get('id')
        tx_account = str(entry.get('account_number') or '').strip()
        if not tx_id or not tx_account or not hmac.compare_digest(tx_account, account):
            continue
        try:
            amount_in = money(entry.get('amount_in') or 0)
        except Exception:
            continue
        if amount_in <= Decimal(0):
            continue
        content = str(entry.get('transaction_content') or entry.get('content') or '')
        match = REFERENCE.search(content.upper())
        if not match and entry.get('code'):
            match = REFERENCE.fullmatch(str(entry['code']).strip().upper())
        if not match:
            continue
        inv_id = int(match.group(1))
        inv = pending_by_id.get(inv_id)
        if not inv or money(inv['thanh_tien']) != amount_in:
            continue
        ok, _ = BillingModel.pay_invoice(
            inv_id,
            payment_method='Chuyển khoản VietQR',
            expected_amount=amount_in,
            payment_event={
                'provider': 'SEPAY',
                'event_id': str(tx_id),
                'amount': amount_in,
                'content': content[:1000],
            },
        )
        if ok:
            updated = True
    return updated
