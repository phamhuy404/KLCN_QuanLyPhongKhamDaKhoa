from flask import Blueprint, render_template, request, redirect, url_for, session, flash
from models.user_model import UserModel
from core.security import login_required, refresh_session_user, safe_next_url
from core.validators import VIETNAMESE_NAME_PATTERN, VN_PHONE_PATTERN, FORBIDDEN_CHARS_PATTERN, sanitize_text, validate_email
from core.password_reset import ResetError, send_otp, verify_otp, reset_password
from core.rate_limit import check_limit, record_failure, clear_failures
import secrets
import time

auth_bp = Blueprint('auth', __name__)


@auth_bp.route('/forgot-password', methods=['GET', 'POST'])
def forgot_password():
    """Three-step recovery page; the server verifies every transition."""
    if request.method == 'GET':
        session['password_reset_csrf'] = secrets.token_urlsafe(32)
        return render_template('auth/forgot_password.html', step=1)
    token = session.get('password_reset_csrf')
    if not token or not secrets.compare_digest(token, request.form.get('csrf_token', '')):
        return render_template('auth/forgot_password.html', step=1, error='Phiên biểu mẫu không hợp lệ. Vui lòng tải lại trang.'), 400
    step = request.form.get('action')
    email = request.form.get('email', '').strip().lower()
    otp = request.form.get('otp_code', '').strip()
    try:
        if step in ('send', 'resend'):
            result = send_otp(email)
            session['password_reset_deadline'] = time.time() + 300
            return render_template('auth/forgot_password.html', step=2, email=email, info=result['message'], seconds=300)
        if step == 'verify':
            verify_otp(email, otp)
            return render_template('auth/forgot_password.html', step=3, email=email, otp=otp)
        if step == 'reset':
            reset_password(email, otp, request.form.get('new_password'), request.form.get('confirm_password'))
            session.pop('password_reset_csrf', None)
            session.pop('password_reset_deadline', None)
            return render_template('auth/login.html', success='Đặt lại mật khẩu thành công. Vui lòng đăng nhập.')
        raise ResetError('INVALID_ACTION', 'Bước khôi phục không hợp lệ.')
    except ResetError as exc:
        current_step = 1 if step == 'send' else 2 if step in ('verify', 'resend') else 3
        return render_template('auth/forgot_password.html', step=current_step, email=email, otp=otp,
                               error=exc.message,
                               seconds=max(0, int(session.get('password_reset_deadline', 0) - time.time()))), exc.status

@auth_bp.route('/login', methods=['GET', 'POST'])
def login():
    """Xử lý đăng nhập tự động nhận diện vai trò người dùng và trạng thái hồ sơ."""
    if refresh_session_user():
        user = session['user']
        if user.get('vai_tro') == 'BACSI' and not user.get('da_hoan_thien_ho_so'):
            return redirect(url_for('admin.doctor_complete_profile'))
        if user.get('vai_tro') == 'BENHNHAN' and not user.get('da_hoan_thien_ho_so'):
            return redirect(url_for('patient.complete_profile'))
        next_target = safe_next_url(request.args.get('next'))
        if next_target and user.get('vai_tro') == 'BENHNHAN':
            return redirect(next_target)
        # Riêng Quản trị viên (ADMIN) chuyển hướng vào Dashboard Admin
        if user.get('vai_tro') == 'ADMIN':
            return redirect(url_for('admin.dashboard'))
        return redirect(url_for('home.home'))

    if request.method == 'POST':
        username = sanitize_text(request.form.get('username', ''))
        password = request.form.get('password', '').strip()
        client_ip = request.remote_addr or 'unknown'
        allowed, retry_after = check_limit(client_ip, username)
        if not allowed:
            return render_template(
                'auth/login.html',
                error=f'Bạn đã nhập sai mật khẩu quá nhiều lần. Vui lòng thử lại sau {retry_after} giây.'
            ), 429

        clean_phone = username.replace(' ', '').replace('.', '').replace('-', '')
        if clean_phone.startswith('+84'):
            clean_phone = '0' + clean_phone[3:]
        elif clean_phone.startswith('84') and len(clean_phone) == 11:
            clean_phone = '0' + clean_phone[2:]
        user = UserModel.authenticate(username, password, clean_phone=clean_phone)
        if not user:
            record_failure(client_ip, username)
            return render_template('auth/login.html', error='Tên đăng nhập hoặc mật khẩu không chính xác!')

        clear_failures(client_ip, username)
        session.clear()
        session['logged_in'] = True
        session['user'] = user

        # Nếu tài khoản vừa được cấp lại mật khẩu mặc định 123 thì bắt buộc đổi mật khẩu mới
        if user.get('yeu_cau_doi_mat_khau') in (1, True, '1'):
            session['force_change_password'] = True
            return redirect(url_for('auth.force_change_password'))

        # Nếu là Bác sĩ mới tạo và chưa hoàn thiện hồ sơ lần đầu
        if user['vai_tro'] == 'BACSI' and not user.get('da_hoan_thien_ho_so'):
            return redirect(url_for('admin.doctor_complete_profile'))

        # Nếu là Bệnh nhân và chưa hoàn thiện hồ sơ lần đầu
        if user['vai_tro'] == 'BENHNHAN' and not user.get('da_hoan_thien_ho_so'):
            return redirect(url_for('patient.complete_profile'))

        next_target = safe_next_url(request.args.get('next') or request.form.get('next'))
        if next_target and user.get('vai_tro') == 'BENHNHAN':
            return redirect(next_target)
        # Riêng Quản trị viên (ADMIN) khi đăng nhập sẽ bắt đầu ở Dashboard Admin
        if user.get('vai_tro') == 'ADMIN':
            return redirect(url_for('admin.dashboard'))
        # Bệnh nhân và nhân viên y tế khi đăng nhập bắt đầu ở trang Home
        return redirect(url_for('home.home'))

    return render_template('auth/login.html')

@auth_bp.route('/register', methods=['GET', 'POST'])
def register():
    """Đăng ký tài khoản bệnh nhân mới trực tuyến với kiểm tra ràng buộc an toàn."""
    if refresh_session_user():
        user = session['user']
        if user.get('vai_tro') == 'BACSI' and not user.get('da_hoan_thien_ho_so'):
            return redirect(url_for('admin.doctor_complete_profile'))
        if user.get('vai_tro') == 'BENHNHAN' and not user.get('da_hoan_thien_ho_so'):
            return redirect(url_for('patient.complete_profile'))
        return redirect(url_for('home.home'))

    if request.method == 'POST':
        ho_ten = sanitize_text(request.form.get('ho_ten', ''))
        sdt = sanitize_text(request.form.get('sdt', ''))
        email = sanitize_text(request.form.get('email', ''))
        password = request.form.get('password', '').strip()
        confirm_password = request.form.get('confirm_password', '').strip()

        # Kiểm tra ký tự lạ cấm
        if FORBIDDEN_CHARS_PATTERN.search(ho_ten) or FORBIDDEN_CHARS_PATTERN.search(sdt):
            return render_template('auth/register.html', error='Dữ liệu nhập vào chứa ký tự đặc biệt không an toàn!', form=request.form)

        # Ràng buộc họ tên
        if not ho_ten or len(ho_ten) < 2 or len(ho_ten) > 100:
            return render_template('auth/register.html', error='Họ và tên phải có độ dài từ 2 đến 100 ký tự!', form=request.form)
        if not VIETNAMESE_NAME_PATTERN.match(ho_ten):
            return render_template('auth/register.html', error='Họ và tên chỉ được chứa chữ cái tiếng Việt và khoảng trắng, không chứa số hay ký tự lạ!', form=request.form)

        # Ràng buộc số điện thoại
        if not sdt or not VN_PHONE_PATTERN.match(sdt):
            return render_template('auth/register.html', error='Số điện thoại không đúng định dạng (10 số, bắt đầu 03, 05, 07, 08, 09)!', form=request.form)

        # Ràng buộc email (nếu có nhập)
        if email:
            ok_email, email_or_err = validate_email(email, required=False)
            if not ok_email:
                return render_template('auth/register.html', error=email_or_err, form=request.form)
            email = email_or_err

        # Ràng buộc mật khẩu
        if not password or len(password) < 6:
            return render_template('auth/register.html', error='Mật khẩu phải có độ dài tối thiểu 6 ký tự!', form=request.form)
        if password != confirm_password:
            return render_template('auth/register.html', error='Mật khẩu xác nhận không khớp, vui lòng nhập lại!', form=request.form)

        success, msg = UserModel.register_patient(ho_ten, sdt, password, email if email else None)
        if not success:
            return render_template('auth/register.html', error=msg, form=request.form)

        return render_template('auth/login.html', success='Đăng ký tài khoản thành công! Vui lòng đăng nhập để hoàn thiện hồ sơ y tế cá nhân.')

    return render_template('auth/register.html')

@auth_bp.route('/logout')
def logout():
    """Đăng xuất và xóa phiên làm việc."""
    session.clear()
    return redirect(url_for('home.home'))


@auth_bp.route('/force-change-password', methods=['GET', 'POST'])
@login_required
def force_change_password():
    """Bắt buộc người dùng nhập và lưu mật khẩu mới sau khi được cấp lại mật khẩu 123."""
    if not session.get('logged_in') or not session.get('user'):
        return redirect(url_for('auth.login'))

    user = session.get('user', {})
    if not user.get('yeu_cau_doi_mat_khau'):
        if user.get('vai_tro') == 'BACSI' and not user.get('da_hoan_thien_ho_so'):
            return redirect(url_for('admin.doctor_complete_profile'))
        if user.get('vai_tro') == 'BENHNHAN' and not user.get('da_hoan_thien_ho_so'):
            return redirect(url_for('patient.complete_profile'))
        return redirect(url_for('home.home'))

    if request.method == 'POST':
        new_pw = request.form.get('new_password', '').strip()
        confirm_pw = request.form.get('confirm_password', '').strip()

        if not new_pw or len(new_pw) < 6:
            return render_template('auth/force_change_password.html', error='Mật khẩu mới phải có tối thiểu 6 ký tự!', user=user)

        if new_pw == '123':
            return render_template('auth/force_change_password.html', error='Vui lòng đặt mật khẩu mới khác với mật khẩu tạm thời (123) để đảm bảo an toàn!', user=user)

        if new_pw != confirm_pw:
            return render_template('auth/force_change_password.html', error='Mật khẩu xác nhận không trùng khớp!', user=user)

        from core.security import hash_password
        from core.database import get_db
        from core.audit import AuditLogger

        conn = get_db()
        cursor = conn.cursor()
        hashed = hash_password(new_pw)
        cursor.execute('UPDATE tai_khoan SET password = ?, yeu_cau_doi_mat_khau = 0 WHERE id = ?', (hashed, user['id']))
        conn.commit()
        conn.close()

        AuditLogger.log(
            table_name='tai_khoan',
            row_id=user['id'],
            action='FORCE_CHANGE_PASSWORD',
            performed_by=user['id'],
            performed_by_name=user.get('ho_ten') or user.get('username'),
            reason='Người dùng hoàn tất đổi mật khẩu lần đầu sau khi được cấp lại mật khẩu'
        )

        user['yeu_cau_doi_mat_khau'] = 0
        session['user'] = user
        session.pop('force_change_password', None)
        flash('Đổi mật khẩu thành công! Tài khoản của bạn đã được kích hoạt an toàn.', 'success')

        if user.get('vai_tro') == 'BACSI' and not user.get('da_hoan_thien_ho_so'):
            return redirect(url_for('admin.doctor_complete_profile'))
        if user.get('vai_tro') == 'BENHNHAN' and not user.get('da_hoan_thien_ho_so'):
            return redirect(url_for('patient.complete_profile'))
        return redirect(url_for('home.home'))

    return render_template('auth/force_change_password.html', user=user)
