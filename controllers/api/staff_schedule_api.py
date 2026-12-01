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


@api_bp.route('/staff/create', methods=['POST'])

@roles_required('ADMIN')

def create_staff():

    """API thêm nhân viên y tế mới."""

    data = request.get_json() or {}

    ok, res = UserModel.create_staff(data)

    if ok:

        return jsonify({'success': True, 'staff_id': res, 'message': 'Thêm nhân sự thành công!'})

    return jsonify({'success': False, 'message': res}), 400


@api_bp.route('/staff/update', methods=['POST'])

@roles_required('ADMIN')

def update_staff():

    """API cập nhật thông tin nhân sự."""

    data = request.get_json() or {}

    staff_id = data.get('id')

    if not staff_id:

        return jsonify({'success': False, 'message': 'Thiếu ID nhân viên!'}), 400

    ok, msg = UserModel.update_staff(staff_id, data)

    if ok:

        return jsonify({'success': True, 'message': msg})

    return jsonify({'success': False, 'message': msg}), 400


@api_bp.route('/staff/toggle', methods=['POST'])

@roles_required('ADMIN')

def toggle_staff():

    """API bật/tắt trạng thái làm việc của nhân sự."""

    data = request.get_json() or {}

    staff_id = data.get('id')

    if not staff_id:

        return jsonify({'success': False, 'message': 'Thiếu ID nhân viên!'}), 400

    ok, res = UserModel.toggle_staff_status(staff_id)

    if ok:

        return jsonify({'success': True, 'new_status': res, 'message': 'Cập nhật trạng thái thành công!'})

    return jsonify({'success': False, 'message': res}), 400


@api_bp.route('/staff/delete', methods=['POST'])

@roles_required('ADMIN')

def delete_staff():

    """API xóa nhân viên y tế."""

    data = request.get_json() or {}

    staff_id = data.get('id')

    if not staff_id:

        return jsonify({'success': False, 'message': 'Thiếu ID nhân viên!'}), 400

    ok, msg = UserModel.delete_staff(staff_id)

    if ok:

        return jsonify({'success': True, 'message': msg})

    return jsonify({'success': False, 'message': msg}), 400


@api_bp.route('/schedule/create', methods=['POST'])

@roles_required('ADMIN')

def create_schedule():

    """API tạo ca trực / lịch làm việc mới (có kiểm tra xung đột)."""

    from models.schedule_model import ScheduleModel

    data = request.get_json() or {}

    bs_id = data.get('bac_si_id')

    nhan_vien_id = data.get('nhan_vien_id')

    pk_id = data.get('phong_kham_id')

    ngay = data.get('ngay_lam') or data.get('ngay_lam_viec') or data.get('ngay')

    ca = data.get('ca_lam', data.get('ca_lam_viec', data.get('ca', 1)))

    bd = data.get('gio_bat_dau')

    kt = data.get('gio_ket_thuc')

    sl = data.get('so_luong_kham_toi_da', 20)

    ok, res = ScheduleModel.create_schedule(bs_id, pk_id, ngay, ca, bd, kt, sl, nhan_vien_id=nhan_vien_id)

    if ok:

        return jsonify({'success': True, 'schedule_id': res, 'message': 'Thêm lịch làm việc thành công!'})

    return jsonify({'success': False, 'message': res}), 400


@api_bp.route('/schedule/register', methods=['POST'])

@roles_required('ADMIN', 'BACSI', 'LETAN', 'DUOCSI', 'KTV')

def register_schedule():

    """API nhân viên tự đăng ký ca làm trong 2 tuần tiếp theo."""

    from models.schedule_model import ScheduleModel

    data = request.get_json() or {}

    user = session.get('user')

    ngay = data.get('ngay_lam') or data.get('ngay_lam_viec') or data.get('ngay') or data.get('date')

    ca = data.get('ca_lam') if data.get('ca_lam') is not None else (data.get('ca_lam_viec') if data.get('ca_lam_viec') is not None else (data.get('ca') if data.get('ca') is not None else 1))

    pk_id = data.get('phong_kham_id') or data.get('room_id')

    ghi_chu = data.get('ghi_chu') or data.get('note')

    ok, msg = ScheduleModel.register_schedule(user, ngay, ca, pk_id, ghi_chu)

    if ok:

        return jsonify({'success': True, 'message': msg})

    return jsonify({'success': False, 'message': msg}), 400


@api_bp.route('/schedule/register-multiple', methods=['POST'])

@roles_required('ADMIN', 'BACSI', 'LETAN', 'DUOCSI', 'KTV')

def register_multiple_schedules():

    """API nhân viên đăng ký nhiều ca làm việc cùng lúc trong 2 tuần tiếp theo."""

    from models.schedule_model import ScheduleModel

    data = request.get_json() or {}

    user = session.get('user')

    shifts = data.get('shifts', [])

    pk_id = data.get('phong_kham_id')

    chuyen_khoa_id = data.get('chuyen_khoa_id')

    ghi_chu = data.get('ghi_chu')

    ok, msg, success_count, errors = ScheduleModel.register_multiple_schedules(user, shifts, pk_id, ghi_chu, chuyen_khoa_id=chuyen_khoa_id)

    if ok:

        return jsonify({'success': True, 'message': msg, 'count': success_count, 'errors': errors})

    return jsonify({'success': False, 'message': msg, 'count': success_count, 'errors': errors}), 400


@api_bp.route('/schedule/cancel-request', methods=['POST'])

@roles_required('ADMIN', 'BACSI', 'LETAN', 'DUOCSI', 'KTV')

def cancel_request_schedule():

    """API gửi đơn xin hủy ca trực trong tuần hiện tại."""

    from models.schedule_model import ScheduleModel

    data = request.get_json() or {}

    user = session.get('user')

    sc_id = data.get('id') or data.get('schedule_id')

    reason = data.get('ly_do') or data.get('reason')

    if not sc_id or not reason:

        return jsonify({'success': False, 'message': 'Thiếu ID ca trực hoặc lý do xin hủy!'}), 400

    ok, msg = ScheduleModel.request_cancellation(sc_id, user, reason)

    if ok:

        return jsonify({'success': True, 'message': msg})

    return jsonify({'success': False, 'message': msg}), 400


@api_bp.route('/schedule/approve-cancellation', methods=['POST'])

@roles_required('ADMIN', 'LETAN')

def approve_cancellation_schedule():

    """API duyệt hoặc từ chối đơn xin hủy ca trực."""

    from models.schedule_model import ScheduleModel

    data = request.get_json() or {}

    user = session.get('user')

    sc_id = data.get('id') or data.get('schedule_id')

    approved = data.get('approved', True)

    if not isinstance(approved, bool):

        return jsonify({'success': False, 'message': 'approved must be boolean'}), 400

    if not sc_id:

        return jsonify({'success': False, 'message': 'Thiếu ID ca trực!'}), 400

    ok, msg = ScheduleModel.approve_cancellation(sc_id, user, approved)

    if ok:

        return jsonify({'success': True, 'message': msg})

    return jsonify({'success': False, 'message': msg}), 400


@api_bp.route('/schedule/approve-registration', methods=['POST'])

@roles_required('ADMIN', 'LETAN')

def approve_registration_schedule():

    """API duyệt hoặc từ chối yêu cầu đăng ký ca làm (tối đa 5 bác sĩ/khoa/ca và 5 nhân sự/vị trí/ca)."""

    from models.schedule_model import ScheduleModel

    data = request.get_json() or {}

    user = session.get('user')

    sc_id = data.get('id') or data.get('schedule_id')

    approved = data.get('approved', True)

    if not isinstance(approved, bool):

        return jsonify({'success': False, 'message': 'approved must be boolean'}), 400

    if not sc_id:

        return jsonify({'success': False, 'message': 'Thiếu ID ca trực!'}), 400

    ok, msg = ScheduleModel.approve_schedule(sc_id, user, approved)

    if ok:

        return jsonify({'success': True, 'message': msg})

    return jsonify({'success': False, 'message': msg}), 400


@api_bp.route('/schedule/bulk-approve-registration', methods=['POST'])

@roles_required('ADMIN', 'LETAN')

def bulk_approve_registration_schedule():

    """API duyệt hoặc từ chối hàng loạt ca làm việc và gom nhóm gửi 1 thông báo cho mỗi nhân sự."""

    from models.schedule_model import ScheduleModel

    data = request.get_json() or {}

    user = session.get('user')

    schedule_ids = data.get('schedule_ids', [])

    approved = data.get('approved', True)

    if not isinstance(approved, bool):

        return jsonify({'success': False, 'message': 'approved must be boolean'}), 400

    if not schedule_ids:

        return jsonify({'success': False, 'message': 'Vui lòng chọn ít nhất một ca làm việc để duyệt!'}), 400

    ok, msg, cnt = ScheduleModel.bulk_approve_schedules(schedule_ids, user, approved)

    if ok:

        return jsonify({'success': True, 'message': msg, 'count': cnt})

    return jsonify({'success': False, 'message': msg}), 400


@api_bp.route('/schedule/update', methods=['POST'])

@roles_required('ADMIN')

def update_schedule():

    """API sửa thông tin ca làm việc."""

    from models.schedule_model import ScheduleModel

    data = request.get_json() or {}

    sc_id = data.get('id')

    bs_id = data.get('bac_si_id')

    pk_id = data.get('phong_kham_id')

    ngay = data.get('ngay_lam')

    ca = data.get('ca_lam', 1)

    bd = data.get('gio_bat_dau')

    kt = data.get('gio_ket_thuc')

    sl = data.get('so_luong_kham_toi_da', 20)

    tt = data.get('trang_thai', 1)

    if not sc_id:

        return jsonify({'success': False, 'message': 'Thiếu ID lịch làm việc!'}), 400

    ok, msg = ScheduleModel.update_schedule(sc_id, bs_id, pk_id, ngay, ca, bd, kt, sl, tt)

    if ok:

        return jsonify({'success': True, 'message': msg})

    return jsonify({'success': False, 'message': msg}), 400


@api_bp.route('/schedule/toggle', methods=['POST'])

@roles_required('ADMIN')

def toggle_schedule():

    """API bật/tắt trạng thái ca làm việc."""

    from models.schedule_model import ScheduleModel

    data = request.get_json() or {}

    sc_id = data.get('id')

    if not sc_id:

        return jsonify({'success': False, 'message': 'Thiếu ID lịch làm việc!'}), 400

    ok, res = ScheduleModel.toggle_status(sc_id)

    if ok:

        return jsonify({'success': True, 'new_status': res, 'message': 'Cập nhật trạng thái thành công!'})

    return jsonify({'success': False, 'message': res}), 400


@api_bp.route('/schedule/delete', methods=['POST'])

@roles_required('ADMIN', 'BACSI', 'LETAN', 'DUOCSI', 'KTV')

def delete_schedule():

    """API xóa ca làm việc."""

    from models.schedule_model import ScheduleModel

    data = request.get_json() or {}

    sc_id = data.get('id')

    if not sc_id:

        return jsonify({'success': False, 'message': 'Thiếu ID lịch làm việc!'}), 400

    user = session.get('user')

    ok, msg = ScheduleModel.delete_schedule(sc_id, current_user=user)

    if ok:

        return jsonify({'success': True, 'message': msg})

    return jsonify({'success': False, 'message': msg}), 400


@api_bp.route('/schedule/available-doctors', methods=['GET'])

def get_available_doctors():

    """API lấy danh sách bác sĩ có ca trực phù hợp theo chuyên khoa và ngày khám."""

    from models.schedule_model import ScheduleModel

    ck_id = request.args.get('chuyen_khoa_id', type=int) or request.args.get('department_id', type=int)

    ngay = request.args.get('ngay_hen') or request.args.get('date') or request.args.get('ngay')

    if not ck_id or not ngay:

        return jsonify({'success': False, 'message': 'Vui lòng cung cấp chuyên khoa và ngày khám!'}), 400

    docs = ScheduleModel.get_available_doctors(ck_id, ngay)

    return jsonify({'success': True, 'doctors': docs})


@api_bp.route('/schedule/work-stats', methods=['GET'])

@roles_required('ADMIN', 'BACSI', 'LETAN', 'DUOCSI', 'KTV')

def get_work_statistics_api():

    """API thống kê tổng giờ công, số ca khám hoàn thành và lịch sử ca làm việc có phân quyền."""

    from models.schedule_model import ScheduleModel

    user = session.get('user', {})

    selected_month = request.args.get('month')

    scope = request.args.get('scope')

    filter_staff_id = request.args.get('staff_id')

    months_back = request.args.get('months_back', 6, type=int)

    data = ScheduleModel.get_work_statistics_and_history(

        current_user=user,

        selected_month=selected_month,

        scope=scope,

        filter_staff_id=filter_staff_id,

        months_back=months_back

    )

    return jsonify({'success': True, **data})


@api_bp.route('/schedule/week', methods=['GET'])

@roles_required('ADMIN', 'BACSI', 'LETAN', 'DUOCSI', 'KTV')

def get_week_schedules_api():

    """API tải dữ liệu ca trực theo tuần hoặc khoảng ngày phục vụ Lazy Loading & Client-side Caching."""

    from models.schedule_model import ScheduleModel

    from_date = request.args.get('from', '').strip()

    to_date = request.args.get('to', '').strip()

    doctor_id = request.args.get('doctor_id', type=int)

    room_id = request.args.get('room_id', type=int)

    if not from_date or not to_date:

        bounds = ScheduleModel.get_week_bounds()

        w_start, w_end = bounds['current_week']

        from_date = from_date or str(w_start)

        to_date = to_date or str(w_end)

    curr_user = session.get('user', {})

    raw_schedules = ScheduleModel.get_all(

        from_date=from_date,

        to_date=to_date,

        filter_doctor_id=doctor_id,

        filter_room_id=room_id,

        current_user=curr_user

    )

    lean_list = [{

        'id': s['id'],

        'ngay_lam': str(s['ngay_lam'])[:10],

        'ca_lam': s['ca_lam'],

        'ten_ca': s.get('ten_ca') or f"Ca {s['ca_lam']}",

        'staff_id': s.get('staff_id'),

        'nhan_vien_id': s.get('nhan_vien_id'),

        'bac_si_id': s.get('bac_si_id'),

        'ten_bac_si': s.get('ten_bac_si') or s.get('ten_nhan_vien') or '',

        'ten_nhan_vien': s.get('ten_nhan_vien') or s.get('ten_bac_si') or '',

        'ten_vai_tro': s.get('ten_vai_tro') or '',

        'ten_khoa': s.get('ten_khoa') or '',

        'ten_phong': s.get('ten_phong') or '',

        'vi_tri_tang': s.get('vi_tri_tang') or '',

        'phong_kham_id': s.get('phong_kham_id'),

        'trang_thai_duyet': s.get('trang_thai_duyet') or 'DA_DUYET',

        'is_my_shift': bool(s.get('is_my_shift')),

        'can_request_cancel': bool(s.get('can_request_cancel')),

        'is_next_2_weeks': bool(s.get('is_next_2_weeks')),

        'is_current_week': bool(s.get('is_current_week')),

        'is_past': bool(s.get('is_past')),

    } for s in raw_schedules]

    return jsonify({

        'success': True,

        'from_date': from_date,

        'to_date': to_date,

        'count': len(lean_list),

        'schedules': lean_list

    })


@api_bp.route('/doctor/toggle-work-status', methods=['POST'])

@roles_required('ADMIN', 'BACSI', 'LETAN')

def toggle_doctor_work_status_api():

    """API chuyển đổi trạng thái làm việc: Đang làm việc <-> Ngoài giờ làm việc."""

    from models.user_model import UserModel

    data = request.get_json() or {}

    doctor_id = data.get('doctor_id') or data.get('bac_si_id')

    user = session.get('user', {})

    # Bác sĩ chỉ được đổi trạng thái của chính mình trừ khi là ADMIN/LETAN

    if user.get('vai_tro') == 'BACSI':

        if not doctor_id or int(doctor_id) != int(user.get('bac_si_id', 0)):

            doctor_id = user.get('bac_si_id')

    if not doctor_id:

        return jsonify({'success': False, 'message': 'Thiếu ID bác sĩ!'}), 400

    ok, res = UserModel.toggle_doctor_work_status(doctor_id)

    if ok:

        return jsonify({'success': True, 'new_status': res, 'message': f'Đã chuyển trạng thái sang: {res}'})

    return jsonify({'success': False, 'message': res}), 400
