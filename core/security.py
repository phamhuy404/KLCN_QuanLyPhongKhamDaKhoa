from functools import wraps
import hmac
from flask import session, redirect, url_for, request, abort, jsonify, g
from werkzeug.security import generate_password_hash, check_password_hash

def hash_password(password):
    """Mã hóa mật khẩu bằng thuật toán scrypt an toàn."""
    return generate_password_hash(password)

def is_password_hashed(stored_hash):
    """Kiểm tra chuỗi mật khẩu đã được băm theo định dạng chuẩn (scrypt/pbkdf2) chưa."""
    return isinstance(stored_hash, str) and stored_hash.startswith(('scrypt:', 'pbkdf2:'))

def verify_password(stored_hash, password):
    """Kiểm tra mật khẩu nhập vào so với mật khẩu lưu trong CSDL."""
    if not stored_hash or not isinstance(password, str):
        return False
    if is_password_hashed(stored_hash):
        try:
            return check_password_hash(stored_hash, password)
        except Exception:
            return False
    # Chỉ fallback so sánh hằng thời gian cho dữ liệu legacy chưa băm để re-hash khi đăng nhập
    return hmac.compare_digest(str(stored_hash), password)


STAFF_ROLES = frozenset({'ADMIN', 'LETAN', 'BACSI', 'DUOCSI', 'KTV'})


def positive_id(value):
    if isinstance(value, bool):
        return None
    try:
        parsed = int(str(value))
        return parsed if parsed > 0 else None
    except (ValueError, TypeError):
        return None


def deny(status=403, message='Bạn không có quyền truy cập hồ sơ này!'):
    if request.path.startswith('/api/'):
        response = jsonify(success=False, message=message)
        response.status_code = status
        abort(response)
    abort(status)


def refresh_session_user():
    """Read current database identity once per request."""
    if hasattr(g, 'authenticated_user'):
        return g.authenticated_user
    user = session.get('user')
    account_id = positive_id(user.get('id')) if isinstance(user, dict) else None
    identity = None
    if session.get('logged_in') and account_id:
        from models.user_model import UserModel
        identity = UserModel.get_session_user(account_id)
    g.authenticated_user = identity
    if identity is None:
        if any(k in session for k in ('logged_in', 'user', 'force_change_password')):
            csrf_token = session.get('_csrf_token')
            session.clear()
            if csrf_token:
                session['_csrf_token'] = csrf_token
    else:
        session['user'] = identity
        session['force_change_password'] = bool(identity.get('yeu_cau_doi_mat_khau'))
    return identity


def login_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if refresh_session_user() is None:
            if request.path.startswith('/api/'):
                deny(401, 'Tài khoản không tồn tại, bị khóa hoặc thiếu hồ sơ phù hợp!')
            next_url = request.full_path.rstrip('?') if request.query_string else request.path
            return redirect(url_for('auth.login', next=next_url))
        if session.get('force_change_password') and request.endpoint not in (
                'auth.force_change_password', 'auth.logout'):
            if request.path.startswith('/api/'):
                deny(403, 'Bắt buộc đổi mật khẩu mới!')
            return redirect(url_for('auth.force_change_password'))
        return f(*args, **kwargs)
    return decorated_function


def roles_required(*allowed_roles):
    def decorator(f):
        @login_required
        @wraps(f)
        def decorated_function(*args, **kwargs):
            if session['user']['vai_tro'] not in allowed_roles:
                deny()
            return f(*args, **kwargs)
        return decorated_function
    return decorator


def current_patient_id():
    user = refresh_session_user()
    if not user or user.get('vai_tro') not in ('BENHNHAN', 'ADMIN'):
        deny()
    patient_id = positive_id(user.get('patient_id'))
    if patient_id is None:
        deny()
    return patient_id


def require_own_patient(target=None):
    patient_id = current_patient_id()
    if target is not None and positive_id(target) != patient_id:
        deny()
    return patient_id


def patient_scope_ids():
    """Phạm vi hồ sơ bệnh nhân theo vai trò; chỉ ADMIN và LETAN có phạm vi toàn viện."""
    user = refresh_session_user()
    if not user:
        deny(401)
    role = user['vai_tro']
    if role == 'BENHNHAN':
        return {current_patient_id()}
    if role not in STAFF_ROLES:
        deny()
    if role in ('ADMIN', 'LETAN'):
        return None
    if not hasattr(g, 'patient_scope_ids'):
        if role == 'BACSI':
            from models.patient_model import PatientModel
            department_id = positive_id(user.get('chuyen_khoa_id'))
            rows = PatientModel.get_by_department(department_id) if department_id else []
            g.patient_scope_ids = {positive_id(row.get('id')) for row in rows if positive_id(row.get('id'))}
        elif role == 'KTV':
            from models.medical_record_model import MedicalRecordModel
            orders = filter_lab_orders_for_user(MedicalRecordModel.get_all_lab_orders(), user)
            g.patient_scope_ids = {
                pid for o in orders
                for pid in (positive_id(o.get('patient_id') or o.get('benh_nhan_id')),)
                if pid
            }
        elif role == 'DUOCSI':
            from models.medical_record_model import MedicalRecordModel
            prescriptions = MedicalRecordModel.get_all_prescriptions()
            g.patient_scope_ids = {
                pid for p in prescriptions
                for pid in (positive_id(p.get('patient_id') or p.get('benh_nhan_id')),)
                if pid
            }
        else:
            g.patient_scope_ids = set()
    return g.patient_scope_ids


def require_patient_access(target):
    patient_id = positive_id(target)
    if patient_id is None:
        deny(400, 'Mã bệnh nhân không hợp lệ!')
    scope = patient_scope_ids()
    if scope is not None and patient_id not in scope:
        deny()
    from core.database import get_db
    conn = get_db()
    try:
        cursor = conn.cursor()
        cursor.execute('SELECT id FROM benh_nhan WHERE id = ?', (patient_id,))
        if not cursor.fetchone():
            deny(404, 'Không tìm thấy hồ sơ bệnh nhân!')
    finally:
        conn.close()
    return patient_id


def filter_patient_records(rows, key='benh_nhan_id'):
    scope = patient_scope_ids()
    return rows if scope is None else [r for r in rows if positive_id(r.get(key)) in scope]


def filter_department_records(rows, dept_key='chuyen_khoa_id', patient_key='benh_nhan_id'):
    """Lọc bản ghi theo đúng chuyên khoa của Bác sĩ để tránh rò rỉ dữ liệu liên khoa."""
    user = refresh_session_user()
    if not user or user.get('vai_tro') != 'BACSI':
        return filter_patient_records(rows, key=patient_key)
    dept_id = positive_id(user.get('chuyen_khoa_id'))
    if not dept_id:
        return []
    return [r for r in rows if positive_id(r.get(dept_key)) == dept_id]


def filter_lab_orders_for_user(orders, user=None):
    """Lọc chỉ định cận lâm sàng theo chuyên khoa của Bác sĩ hoặc bộ phận/phòng của KTV."""
    if user is None:
        user = refresh_session_user()
    if not user:
        return []
    role = user.get('vai_tro')
    if role == 'ADMIN':
        return orders
    dept_id = positive_id(user.get('chuyen_khoa_id'))
    if role == 'BACSI':
        if not dept_id:
            return []
        return [
            o for o in orders
            if positive_id(o.get('bac_si_chuyen_khoa_id')) == dept_id
        ]
    if role == 'KTV':
        from core.clinical_data import infer_service_room_code
        staff_id = positive_id(user.get('staff_id'))
        room_id = positive_id(user.get('phong_kham_id'))
        room_code = str(user.get('ma_phong') or '').strip().upper()
        filtered = []
        for o in orders:
            assigned_ktv = positive_id(o.get('ktv_duoc_chon_id'))
            assigned_room = positive_id(o.get('phong_ktv_id'))
            svc_dept = positive_id(o.get('dich_vu_chuyen_khoa_id'))
            if assigned_ktv is not None:
                if staff_id and assigned_ktv == staff_id:
                    filtered.append(o)
                continue
            if assigned_room is not None:
                if room_id and assigned_room == room_id:
                    filtered.append(o)
                continue
            inferred_code = infer_service_room_code(o)
            if room_code and inferred_code:
                if room_code == inferred_code:
                    filtered.append(o)
                continue
            if dept_id and svc_dept == dept_id:
                filtered.append(o)
        return filtered
    return []


def visible_patients(include_history=False):
    from models.patient_model import PatientModel
    user = refresh_session_user()
    if not user:
        deny(401)
    scope = patient_scope_ids()
    role = user['vai_tro']
    if role == 'BACSI':
        department_id = positive_id(user.get('chuyen_khoa_id'))
        return PatientModel.get_by_department(department_id, include_history=include_history) if department_id else []
    if scope is None:
        return PatientModel.get_all(include_history=include_history)
    if role == 'BENHNHAN':
        patient = PatientModel.get_by_id(current_patient_id())
        return [patient] if patient else []
    if not scope:
        return []
    return PatientModel.get_all(include_history=include_history, patient_ids=scope)


def safe_next_url(value):
    """Accept only local absolute paths, including after percent decoding."""
    from urllib.parse import urlsplit, unquote
    if not isinstance(value, str) or not value:
        return None
    decoded = value
    for _ in range(10):
        if any(ord(c) < 32 or ord(c) == 127 for c in decoded) or chr(92) in decoded:
            return None
        try:
            parts = urlsplit(decoded)
        except ValueError:
            return None
        if parts.scheme or parts.netloc or not decoded.startswith('/') or decoded.startswith('//'):
            return None
        next_decoded = unquote(decoded)
        if next_decoded == decoded:
            return value
        decoded = next_decoded
    return None
