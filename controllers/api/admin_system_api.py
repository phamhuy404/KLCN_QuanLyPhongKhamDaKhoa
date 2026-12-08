from datetime import datetime, date, timedelta
from flask import request, jsonify, session
from core.security import (
    login_required,
    roles_required,
    require_own_patient,
    require_patient_access,
    current_patient_id,
    positive_id,
    deny,
    filter_patient_records,
    filter_lab_orders_for_user,
    patient_scope_ids,
)
from core.clinical_data import result_is_published, clinical_value
from core.emr_workflow import atomic_emr_request, validate_reexam_date
from models.user_model import UserModel
from models.patient_model import PatientModel
from models.appointment_model import AppointmentModel
from models.medical_record_model import MedicalRecordModel
from models.pharmacy_model import PharmacyModel
from models.billing_model import BillingModel
from models.clinic_model import ClinicModel
from models.schedule_model import ScheduleModel
from models.notification_model import NotificationModel
from models.feedback_model import FeedbackModel
from models.backup_model import BackupModel
from models.system_setting_model import SystemSettingModel
from controllers.api.blueprint import api_bp, _require_doctor_department, _enforce_lab_item_scope


@api_bp.route('/admin/reset-password', methods=['POST'])

@roles_required('ADMIN', 'LETAN')

def reset_password():

    """API quản trị viên và tiếp tân cấp lại mật khẩu cố định 123 cho bệnh nhân hoặc tài khoản."""

    data = request.get_json() or {}

    account_id = data.get('account_id')

    patient_id = data.get('patient_id')

    user = session.get('user')

    # Sinh mật khẩu cố định 123 theo quy chuẩn nghiệp vụ

    fixed_pw = '123'

    if account_id:

        success, msg = UserModel.reset_account_password(account_id, fixed_pw, audit_user=user)

        return jsonify({'success': success, 'message': msg, 'default_password': '123'})

    elif patient_id:

        success, msg = UserModel.reset_patient_password(patient_id, fixed_pw, audit_user=user)

        return jsonify({'success': success, 'message': msg, 'default_password': '123'})

    return jsonify({'success': False, 'message': 'Thiếu ID tài khoản hoặc ID bệnh nhân!'}), 400


@api_bp.route('/backup/create', methods=['POST'])

@roles_required('ADMIN')

def create_backup():

    """API quản trị viên kích hoạt tạo bản sao lưu dữ liệu."""

    from models.backup_model import BackupModel

    user_name = session.get('user', {}).get('ho_ten', 'admin')

    ok, msg = BackupModel.create_backup(user_name=user_name)

    if ok:

        return jsonify({'success': True, 'message': msg})

    return jsonify({'success': False, 'message': msg}), 400


@api_bp.route('/backup/restore', methods=['POST'])

@roles_required('ADMIN')

def restore_backup():

    """API quản trị viên kích hoạt phục hồi dữ liệu từ bản sao lưu hợp lệ."""

    from models.backup_model import BackupModel

    data = request.get_json() or {}

    filename = data.get('filename')

    confirm = data.get('confirm', False)

    if not filename:

        return jsonify({'success': False, 'message': 'Vui lòng chọn tệp sao lưu cần phục hồi!'}), 400

    if not confirm:

        return jsonify({'success': False, 'message': 'Yêu cầu xác nhận rõ ràng trước khi ghi đè dữ liệu!'}), 400

    user_name = session.get('user', {}).get('ho_ten', 'admin')

    ok, msg = BackupModel.restore_backup(filename, user_name=user_name, confirm=confirm)

    if ok:

        return jsonify({'success': True, 'message': msg})

    return jsonify({'success': False, 'message': msg}), 400


@api_bp.route('/backup/download/<path:filename>', methods=['GET'])

@roles_required('ADMIN')

def download_backup(filename):

    """API tải tệp sao lưu dữ liệu (Ngăn chặn triệt để path traversal)."""

    import os

    from flask import send_from_directory, abort

    from werkzeug.utils import secure_filename

    from models.backup_model import BackupModel

    safe_filename = secure_filename(filename)

    backup_dir = BackupModel.get_backup_dir()

    file_path = os.path.join(backup_dir, safe_filename)

    if not os.path.exists(file_path) or not os.path.isfile(file_path):

        return jsonify({'success': False, 'message': 'Tệp sao lưu không tồn tại!'}), 404

    return send_from_directory(backup_dir, safe_filename, as_attachment=True)


@api_bp.route('/notifications', methods=['GET'])

@login_required

def get_notifications():

    """API lấy danh sách thông báo in-app của tài khoản đang đăng nhập."""

    from models.notification_model import NotificationModel

    user = session.get('user', {})

    tai_khoan_id = user.get('id')

    notifs = NotificationModel.get_user_notifications(tai_khoan_id, limit=20)

    unread_cnt = NotificationModel.get_unread_count(tai_khoan_id)

    return jsonify({'success': True, 'notifications': notifs, 'unread_count': unread_cnt})


@api_bp.route('/notifications/poll', methods=['GET'])

def poll_notifications():

    """API polling thông báo thời gian thực và lấy danh sách cập nhật gần nhất."""

    from models.notification_model import NotificationModel

    user = session.get('user', {})

    tai_khoan_id = user.get('id')

    if not tai_khoan_id:

        return jsonify({'success': True, 'unread_count': 0, 'new_notifications': [], 'recent_list': [], 'latest_id': 0, 'no_change': True})

    last_id = request.args.get('last_id', 0, type=int)

    last_unread = request.args.get('last_unread', -1, type=int)

    is_init = request.args.get('init', 0, type=int) == 1

    force = request.args.get('force', 0, type=int) == 1

    data = NotificationModel.get_poll_updates(tai_khoan_id, last_id=last_id, is_init=is_init, last_unread=last_unread, force=force)

    return jsonify({'success': True, **data})


@api_bp.route('/notifications/mark-read', methods=['POST'])

@login_required

def mark_notification_read():

    """API đánh dấu thông báo đã đọc."""

    from models.notification_model import NotificationModel

    data = request.get_json() or {}

    user = session.get('user', {})

    tai_khoan_id = user.get('id')

    if data.get('all'):

        ok, msg = NotificationModel.mark_all_as_read(tai_khoan_id)

        return jsonify({'success': ok, 'message': msg})

    notification_id = data.get('notification_id')

    if not notification_id:

        return jsonify({'success': False, 'message': 'Thiếu ID thông báo!'}), 400

    ok, msg = NotificationModel.mark_as_read(notification_id, tai_khoan_id)

    return jsonify({'success': ok, 'message': msg})


@api_bp.route('/notifications/run-reminders', methods=['POST'])

@roles_required('ADMIN', 'LETAN')

def trigger_reminders():

    """API quản trị viên kích hoạt quét và gửi nhắc lịch hẹn/tái khám."""

    from core.notification_service import NotificationService

    stats = NotificationService.run_all_reminders()

    return jsonify({'success': True, 'stats': stats, 'message': f"Đã quét {stats['appointments_scanned']} lịch hẹn và {stats['reexams_scanned']} lịch tái khám. Đã gửi {stats['appointments_reminded'] + stats['reexams_reminded']} nhắc nhở."})


@api_bp.route('/notifications/smtp-status', methods=['GET'])

@roles_required('ADMIN')

def get_smtp_status():

    """API kiểm tra cấu hình SMTP."""

    from core.notification_service import NotificationService

    return jsonify(NotificationService.get_smtp_status())


@api_bp.route('/admin/accounts/list', methods=['GET'])

@roles_required('ADMIN', 'LETAN')

def list_accounts():

    """API xem danh sách tài khoản bệnh nhân và nhân viên, tìm kiếm và phân trang."""

    role = request.args.get('role', 'ALL')

    search = request.args.get('search', '')

    page = request.args.get('page', 1, type=int)

    per_page = request.args.get('per_page', 20, type=int)

    data = UserModel.get_accounts(role=role, search=search, page=page, per_page=per_page,

                                  allowed_patient_ids=patient_scope_ids())

    curr_user = session.get('user', {})

    if curr_user.get('vai_tro') not in ('ADMIN', 'LETAN'):

        for acc in data.get('accounts', []):

            if acc.get('id') != curr_user.get('id'):

                acc['username'] = ''

    for acc in data.get('accounts', []):
        acc.pop('password', None)
        acc.pop('mat_khau', None)
    return jsonify({'success': True, **data})


@api_bp.route('/admin/account/<int:account_id>', methods=['GET'])

@roles_required('ADMIN', 'LETAN')

def get_account_detail_api(account_id):

    """API xem chi tiết một tài khoản và hồ sơ liên kết."""

    acc = UserModel.get_account_detail(account_id)

    curr_user = session.get('user', {})

    if acc and curr_user.get('vai_tro') not in ('ADMIN', 'LETAN') and acc.get('id') != curr_user.get('id'):

        acc['username'] = ''

    if not acc:

        return jsonify({'success': False, 'message': 'Không tìm thấy tài khoản!'}), 404

    if acc.get('benh_nhan'):

        require_patient_access(acc['benh_nhan'].get('id'))

    return jsonify({'success': True, 'account': acc})


@api_bp.route('/admin/account/toggle', methods=['POST'])

@roles_required('ADMIN')

def toggle_account():

    """API bật/tắt trạng thái kích hoạt tài khoản."""

    data = request.get_json() or {}

    account_id = data.get('account_id') or data.get('id')

    if not account_id:

        return jsonify({'success': False, 'message': 'Thiếu ID tài khoản!'}), 400

    user = session.get('user')

    ok, res = UserModel.toggle_account_status(account_id, audit_user=user)

    if ok:

        status_text = 'kích hoạt' if res == 1 else 'vô hiệu hóa'

        return jsonify({'success': True, 'new_status': res, 'message': f'Đã {status_text} tài khoản thành công!'})

    return jsonify({'success': False, 'message': res}), 400


@api_bp.route('/admin/account/reset-password', methods=['POST'])

@roles_required('ADMIN', 'LETAN')

def reset_account_password_api():

    """API quản trị viên và tiếp tân cấp lại mật khẩu cố định 123 cho tài khoản."""

    data = request.get_json() or {}

    account_id = data.get('account_id') or data.get('id')

    new_password = data.get('new_password') or '123'

    user = session.get('user')

    if not account_id:

        return jsonify({'success': False, 'message': 'Vui lòng cung cấp ID tài khoản!'}), 400

    ok, msg = UserModel.reset_account_password(account_id, new_password, audit_user=user)

    if ok:

        return jsonify({'success': True, 'message': msg, 'default_password': '123'})

    return jsonify({'success': False, 'message': msg}), 400


@api_bp.route('/admin/account/set-role', methods=['POST'])

@roles_required('ADMIN')

def set_account_role_api():

    """API quản trị viên gán vai trò theo danh sách vai trò hiện có trong CSDL."""

    data = request.get_json() or {}

    account_id = data.get('account_id') or data.get('id')

    role_id = data.get('role_id') or data.get('vai_tro_id')

    user = session.get('user')

    if not account_id or not role_id:

        return jsonify({'success': False, 'message': 'Vui lòng cung cấp ID tài khoản và ID vai trò!'}), 400

    ok, msg = UserModel.set_account_role(account_id, role_id, audit_user=user)

    if ok:

        return jsonify({'success': True, 'message': msg})

    return jsonify({'success': False, 'message': msg}), 400


@api_bp.route('/admin/roles', methods=['GET'])

@roles_required('ADMIN')

def get_roles_list():

    """API lấy danh sách các vai trò hệ thống hiện có."""

    roles = UserModel.get_all_roles()

    return jsonify({'success': True, 'roles': roles})


@api_bp.route('/admin/audit-logs', methods=['GET'])

@roles_required('ADMIN')

def get_audit_logs():

    """API lấy nhật ký kiểm toán hệ thống."""

    from core.audit import AuditLogger

    table_name = request.args.get('table_name')

    row_id = request.args.get('row_id', type=int)

    limit = request.args.get('limit', 50, type=int)

    logs = AuditLogger.get_logs(table_name=table_name, row_id=row_id, limit=limit)

    return jsonify({'success': True, 'logs': logs})


@api_bp.route('/account/toggle', methods=['POST'])

@roles_required('ADMIN')

def account_toggle_alias():

    """Alias: /api/account/toggle → /api/admin/account/toggle."""

    data = request.get_json() or {}

    account_id = data.get('id') or data.get('account_id')

    if not account_id:

        return jsonify({'success': False, 'message': 'Thiếu ID tài khoản!'}), 400

    user = session.get('user')

    ok, res = UserModel.toggle_account_status(account_id, audit_user=user)

    if ok:

        status_text = 'kích hoạt' if res == 1 else 'vô hiệu hóa / khóa'

        return jsonify({'success': True, 'new_status': res, 'message': f'Đã {status_text} tài khoản thành công!'})

    return jsonify({'success': False, 'message': res}), 400


@api_bp.route('/account/reset-password', methods=['POST'])

@roles_required('ADMIN', 'LETAN')

def account_reset_password_alias():

    """Cấp lại mật khẩu theo giá trị nhập vào (hoặc mặc định 123 nếu bỏ trống)."""

    data = request.get_json() or {}

    account_id = data.get('id') or data.get('account_id')

    new_password = (data.get('new_password') or '').strip()

    user = session.get('user')

    if not account_id:

        return jsonify({'success': False, 'message': 'Vui lòng cung cấp ID tài khoản!'}), 400

    pw_to_set = new_password if new_password else '123'

    ok, msg = UserModel.reset_account_password(account_id, pw_to_set, audit_user=user)

    if ok:

        return jsonify({'success': True, 'message': msg})

    return jsonify({'success': False, 'message': msg}), 400


@api_bp.route('/account/change-password', methods=['POST'])
@login_required
def account_change_own_password():
    """API người dùng tự đổi mật khẩu khi đang đăng nhập."""
    data = request.get_json() or {}
    user = session.get('user') or {}
    current_password = data.get('current_password') or ''
    new_password = (data.get('new_password') or '').strip()
    confirm_password = (data.get('confirm_password') or '').strip()
    if confirm_password and new_password != confirm_password:
        return jsonify({'success': False, 'message': 'Mật khẩu xác nhận không khớp!'}), 400
    ok, msg = UserModel.change_own_password(user.get('id'), current_password, new_password)
    return jsonify({'success': ok, 'message': msg}), (200 if ok else 400)


@api_bp.route('/account/change-role', methods=['POST'])

@roles_required('ADMIN')

def account_change_role_alias():

    """Alias: /api/account/change-role → /api/admin/account/set-role."""

    data = request.get_json() or {}

    account_id = data.get('id') or data.get('account_id')

    role_id = data.get('role_id')

    user = session.get('user')

    if not account_id or not role_id:

        return jsonify({'success': False, 'message': 'Vui lòng cung cấp ID tài khoản và ID vai trò!'}), 400

    ok, msg = UserModel.set_account_role(account_id, role_id, audit_user=user)

    if ok:

        return jsonify({'success': True, 'message': msg})

    return jsonify({'success': False, 'message': msg}), 400


@api_bp.route('/maintenance/status', methods=['GET'])

def get_maintenance_status():

    """API kiểm tra trạng thái bảo trì thời gian thực."""

    from models.system_setting_model import SystemSettingModel

    settings = SystemSettingModel.get_settings()

    return jsonify({

        'maintenance_patient': settings.get('maintenance_patient', False),

        'maintenance_staff': settings.get('maintenance_staff', False),

        'maintenance_eta': settings.get('maintenance_eta', ''),

        'maintenance_hotline': settings.get('maintenance_hotline', '')

    })


@api_bp.route('/maintenance/toggle', methods=['POST'])

@roles_required('ADMIN')

def toggle_maintenance_api():

    """API Quản trị viên bật/tắt nhanh chế độ bảo trì."""

    from models.system_setting_model import SystemSettingModel

    data = request.get_json() or {}

    target = data.get('target', 'patient')

    enabled = data.get('enabled')

    if target not in ('patient', 'staff') or (enabled is not None and not isinstance(enabled, bool)):

        return jsonify(success=False, message='Đối tượng hoặc trạng thái bảo trì không hợp lệ.'), 400

    user_name = session.get('user', {}).get('ho_ten', 'admin')

    ok, msg = SystemSettingModel.toggle_maintenance(target=target, enabled=enabled, user_name=user_name)

    current = SystemSettingModel.get_settings()

    return jsonify({

        'success': ok,

        'message': msg,

        'settings': current

    })


@api_bp.route('/maintenance/toggle-page', methods=['POST'])

@roles_required('ADMIN')

def toggle_page_maintenance_api():

    """API Quản trị viên bật hoặc tắt nhanh chế độ bảo trì cho từng trang nhỏ."""

    from models.system_setting_model import SystemSettingModel

    data = request.get_json() or {}

    page_key = data.get('page_key')

    enabled = data.get('enabled')

    if not page_key or page_key not in SystemSettingModel.DEFAULT_MAINTENANCE_PAGES:

        return jsonify(success=False, message='Mã định danh trang không hợp lệ.'), 400

    if enabled is not None and not isinstance(enabled, bool):

        return jsonify(success=False, message='Trạng thái bảo trì phải là boolean.'), 400

    user_name = session.get('user', {}).get('ho_ten', 'admin')

    ok, msg = SystemSettingModel.toggle_page_maintenance(page_key=page_key, enabled=enabled, user_name=user_name)

    current = SystemSettingModel.get_settings()

    return jsonify({

        'success': ok,

        'message': msg,

        'page_key': page_key,

        'settings': current

    })


@api_bp.route('/maintenance/update', methods=['POST'])

@roles_required('ADMIN')

def update_maintenance_api():

    """API Quản trị viên cập nhật chi tiết cấu hình bảo trì."""

    from models.system_setting_model import SystemSettingModel

    data = request.get_json() or {}

    user_name = session.get('user', {}).get('ho_ten', 'admin')

    update_payload = {}

    for key in ('maintenance_patient', 'maintenance_staff'):

        if key in data and not isinstance(data[key], bool):

            return jsonify(success=False, message='Trạng thái bảo trì phải là boolean.'), 400

    if 'insurance_fixed_reduction' in data:

        from core.billing_policy import money

        from core.scheduling import CalendarError

        try:

            amount = money(data['insurance_fixed_reduction'])

            if isinstance(data['insurance_fixed_reduction'], bool) or amount != amount.to_integral_value():

                raise CalendarError('Mức giảm phải là số nguyên VNĐ không âm.')

            update_payload['insurance_fixed_reduction'] = int(amount)

        except CalendarError as exc:

            return jsonify(success=False, message=str(exc)), 400

    if 'maintenance_patient' in data:

        update_payload['maintenance_patient'] = bool(data['maintenance_patient'])

    if 'maintenance_staff' in data:

        update_payload['maintenance_staff'] = bool(data['maintenance_staff'])

    if 'maintenance_message_patient' in data:

        update_payload['maintenance_message_patient'] = str(data['maintenance_message_patient']).strip()

    if 'maintenance_message_staff' in data:

        update_payload['maintenance_message_staff'] = str(data['maintenance_message_staff']).strip()

    if 'maintenance_eta' in data:

        update_payload['maintenance_eta'] = str(data['maintenance_eta']).strip()

    if 'maintenance_hotline' in data:

        update_payload['maintenance_hotline'] = str(data['maintenance_hotline']).strip()

    ok, msg = SystemSettingModel.update_settings(update_payload, user_name=user_name)

    current = SystemSettingModel.get_settings()

    return jsonify({

        'success': ok,

        'message': msg,

        'settings': current

    })
