"""Patient-only mobile contract; independent of Flask web cookie sessions."""
from datetime import date
from flask import Blueprint, request, jsonify
from core.security import is_password_hashed, verify_password
from core.validators import validate_name, VN_PHONE_PATTERN, EMAIL_PATTERN
from core.mobile_auth import (
    contract,
    mutation,
    fail,
    issue_current,
    verify_bearer_session,
    bearer,
    public_user,
)
from models.user_model import UserModel
from core.password_reset import ResetError, send_otp, verify_otp, reset_password
from core.rate_limit import check_limit, record_failure, clear_failures

mobile_auth_bp = Blueprint('mobile_auth', __name__, url_prefix='/api/v1/mobile/auth')


def _reset_response(action):
    try:
        return jsonify(action())
    except ResetError as exc:
        return jsonify(success=False, error_code=exc.code, message=exc.message), exc.status


@mobile_auth_bp.post('/forgot-password/send-otp')
@contract
def forgot_send_otp():
    data = body()
    return _reset_response(lambda: send_otp(data.get('email', data.get('identifier'))))


@mobile_auth_bp.post('/forgot-password/verify-otp')
@contract
def forgot_verify_otp():
    data = body()
    return _reset_response(lambda: verify_otp(data.get('email', data.get('identifier')), data.get('otp_code')))


@mobile_auth_bp.post('/forgot-password/reset')
@contract
def forgot_reset():
    data = body()
    return _reset_response(lambda: reset_password(
        data.get('email', data.get('identifier')), data.get('otp_code'),
        data.get('new_password'), data.get('confirm_password')))


def body():
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        fail('VALIDATION_ERROR', 'Cần JSON object hợp lệ.', 400)
    return data


def text(data, key, maximum, required=True, trim=True):
    value = data.get(key, '')
    if not isinstance(value, str) or len(value) > maximum or (required and not value.strip()):
        fail('VALIDATION_ERROR', 'Trường '+key+' không hợp lệ.', 400)
    return value.strip() if trim else value


@mobile_auth_bp.post('/login')
@contract
def login():
    data = body()
    identifier, password = text(data, 'identifier', 254), text(data, 'password', 128, trim=False)
    client_ip = request.remote_addr or 'unknown'
    allowed, retry_after = check_limit(client_ip, identifier)
    if not allowed:
        fail('RATE_LIMITED', f'Thử đăng nhập sai quá nhiều lần. Vui lòng thử lại sau {retry_after} giây.', 429)

    def operation():
        accounts = UserModel.find_accounts_by_identifier(identifier, include_role=False)
        if len(accounts) != 1 or not verify_password(accounts[0]['password'], password):
            record_failure(client_ip, identifier)
            fail('INVALID_CREDENTIALS', 'Thông tin đăng nhập không chính xác.')
        if not is_password_hashed(accounts[0]['password']):
            UserModel.upgrade_password_hash(accounts[0]['id'], password)
        result = issue_current(accounts[0]['id'])
        UserModel.record_last_login(accounts[0]['id'])
        clear_failures(client_ip, identifier)
        return result
    return jsonify(mutation(operation))


@mobile_auth_bp.post('/register')
@contract
def register():
    data = body()
    name, phone = text(data, 'ho_ten', 100), text(data, 'sdt', 10)
    email, password = text(data, 'email', 254, required=False).lower(), text(data, 'password', 128, trim=False)
    birth, gender = text(data, 'ngay_sinh', 10), text(data, 'gioi_tinh', 10)
    valid, normalized = validate_name(name)
    if not valid or not VN_PHONE_PATTERN.fullmatch(phone) or (email and not EMAIL_PATTERN.fullmatch(email)):
        fail('VALIDATION_ERROR', 'Họ tên, số điện thoại hoặc email không hợp lệ.', 400)
    if len(password) < 6 or password != password.strip() or gender not in {'Nam','Nữ'}:
        fail('VALIDATION_ERROR', 'Mật khẩu tối thiểu 6 ký tự, không có khoảng trắng đầu/cuối; giới tính không hợp lệ.', 400)
    try:
        birthday = date.fromisoformat(birth)
        if birthday.isoformat() != birth or birthday > date.today() or birthday.year < 1900:
            raise ValueError()
    except ValueError:
        fail('VALIDATION_ERROR', 'Ngày sinh phải là YYYY-MM-DD hợp lệ, không ở tương lai.', 400)
    def operation():
        if UserModel.check_mobile_account_exists(phone, email):
            fail('ACCOUNT_EXISTS', 'Số điện thoại hoặc email đã tồn tại. Vui lòng đăng nhập hoặc liên hệ phòng khám.', 409)
        success, _ = UserModel.register_patient(normalized, phone, password, email or None,
                                              ngay_sinh=birth, gioi_tinh=gender)
        if not success:
            fail('REGISTRATION_FAILED', 'Không thể tạo tài khoản/hồ sơ bệnh nhân.', 503)
        account_id = UserModel.get_unique_account_id_by_username(phone)
        if account_id is None:
            fail('REGISTRATION_FAILED', 'Không xác định được tài khoản vừa tạo.', 503)
        return issue_current(account_id)
    return jsonify(mutation(operation)), 201


@mobile_auth_bp.get('/me')
@contract
def me():
    token = bearer()
    user, claims, _ = verify_bearer_session(token)
    return jsonify(success=True, user=public_user(user), token_type='Bearer', expires_at=claims['exp'])


@mobile_auth_bp.post('/change-password')
@contract
def change_password():
    data = body()
    identifier = text(data, 'identifier', 254)
    current_password = text(data, 'current_password', 128, trim=False)
    new_password = text(data, 'new_password', 128, trim=False)
    if len(new_password) < 6 or new_password != new_password.strip():
        fail('VALIDATION_ERROR', 'Mật khẩu mới tối thiểu 6 ký tự và không có khoảng trắng đầu hoặc cuối.', 400)
    if new_password == current_password:
        fail('VALIDATION_ERROR', 'Mật khẩu mới không được trùng với mật khẩu hiện tại.', 400)

    def operation():
        accounts = UserModel.find_accounts_by_identifier(identifier, include_role=True)
        if len(accounts) != 1 or not verify_password(accounts[0]['password'], current_password):
            fail('INVALID_CREDENTIALS', 'Tài khoản hoặc mật khẩu hiện tại không chính xác.', 401)
        account = accounts[0]
        if account.get('trang_thai') in (0, False):
            fail('ACCOUNT_UNAVAILABLE', 'Tài khoản không tồn tại hoặc đã bị khóa.', 401)
        if account.get('ma_vai_tro') and account.get('ma_vai_tro') != 'BENHNHAN':
            fail('ROLE_NOT_ALLOWED', 'Chỉ tài khoản bệnh nhân được sử dụng Mobile.', 403)
        ok, msg = UserModel.change_own_password(account['id'], current_password, new_password)
        if not ok:
            fail('CHANGE_PASSWORD_FAILED', msg, 400)
        return dict(success=True, message=msg)

    return jsonify(mutation(operation))


@mobile_auth_bp.post('/logout')
@contract
def logout():
    token = bearer()
    def operation():
        user, claims, revoked = verify_bearer_session(token, for_logout=True)
        if not revoked:
            UserModel.record_mobile_logout(user['id'], claims['jti'], claims['exp'])
        return dict(success=True, message='Đã vô hiệu hóa phiên Mobile.')
    return jsonify(mutation(operation))
