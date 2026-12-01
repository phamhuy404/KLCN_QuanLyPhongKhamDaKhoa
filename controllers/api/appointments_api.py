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


@api_bp.route('/appointment/book', methods=['POST'])

@roles_required('BENHNHAN', 'ADMIN', 'LETAN', 'BACSI')

def book_appointment():

    """API đặt lịch hẹn khám bệnh."""

    data = request.get_json() or {}

    user = session.get('user')

    if user['vai_tro'] == 'BENHNHAN':

        patient_id = require_own_patient(data.get('patient_id'))

        require_own_patient(data.get('benh_nhan_id'))

    else:

        patient_id = require_patient_access(data.get('patient_id') or data.get('benh_nhan_id'))

    if user['vai_tro'] == 'BACSI':

        if data.get('bac_si_id') is not None and positive_id(data['bac_si_id']) != user['bac_si_id']:

            deny()

        if data.get('chuyen_khoa_id') is not None and positive_id(data['chuyen_khoa_id']) != user['chuyen_khoa_id']:

            deny()

        data['bac_si_id'] = user['bac_si_id']

        data['chuyen_khoa_id'] = user['chuyen_khoa_id']

    chuyen_khoa_id = data.get('chuyen_khoa_id', 1)

    bac_si_id = data.get('bac_si_id')

    ngay_hen = data.get('ngay_hen') or data.get('ngay_kham')

    gio_hen = data.get('gio_hen') or data.get('gio_kham')

    ly_do = data.get('ly_do') or data.get('ly_do_kham') or 'Khám theo yêu cầu'

    from core.exam_services import appointment_reason

    from core.scheduling import CalendarError

    try:

        ly_do = appointment_reason(data.get('exam_service_id'), chuyen_khoa_id, ly_do)

    except CalendarError as exc:

        return jsonify(success=False, message=str(exc)), 400

    if not ngay_hen or not gio_hen:

        return jsonify({'success': False, 'message': 'Vui lòng chọn ngày và giờ khám!'}), 400

    success, result = AppointmentModel.create(patient_id, chuyen_khoa_id, bac_si_id, ngay_hen, gio_hen, ly_do, audit_user=user, return_details=True)

    if success:

        if isinstance(result, dict):

            ma_lh = result.get('ma_lich_hen')

            ten_bs = result.get('ten_bac_si')

            bs_id = result.get('bac_si_id')

            assigned_rnd = result.get('assigned_random')

            if bs_id and assigned_rnd:

                msg = f'Đặt lịch thành công! Bác sĩ {ten_bs} được chỉ định ngẫu nhiên tiếp nhận bạn.'

            elif bs_id:

                msg = f'Đặt lịch thành công! Bác sĩ {ten_bs} sẽ tiếp nhận bạn.'

            else:

                msg = 'Đặt lịch thành công! Hệ thống đang sắp xếp bác sĩ phù hợp cho bạn.'

            return jsonify({

                'success': True,

                'ma_lich_hen': ma_lh,

                'ten_bac_si': ten_bs,

                'bac_si_id': bs_id,

                'assigned_random': assigned_rnd,

                'message': msg

            })

        row = AppointmentModel.get_booking_summary_by_code(result)

        stt = row['stt_ngay'] if row and row['stt_ngay'] else 1

        ten_phong = row['ten_phong'] if row and row['ten_phong'] else 'Phòng khám đa khoa'

        ten_bac_si = row['ten_bac_si'] if row and row['ten_bac_si'] else ''

        appt_id = row['id'] if row else None

        return jsonify({

            'success': True,

            'ma_lich_hen': result,

            'appointment_id': appt_id,

            'stt': stt,

            'phong_kham': ten_phong,

            'ten_bac_si': ten_bac_si,

            'message': f'Đã tạo và duyệt sẵn lịch hẹn #{result} thành công!'

        })

    return jsonify({'success': False, 'message': result}), 400


@api_bp.route('/appointment/assign-doctor', methods=['POST'])

@roles_required('ADMIN', 'LETAN')

def assign_doctor():

    """API phân công bác sĩ phụ trách lịch hẹn hoặc bác sĩ tự nhận ca khám."""

    data = request.get_json() or {}

    appointment_id = data.get('appointment_id') or data.get('id')

    user = session.get('user', {})

    user_role = user.get('vai_tro')

    if user_role == 'BACSI':

        doctor_id = user.get('bac_si_id')

    else:

        doctor_id = data.get('bac_si_id')

    if not appointment_id or not doctor_id:

        return jsonify({'success': False, 'message': 'Thiếu ID lịch hẹn hoặc ID bác sĩ!'}), 400

    approve_now = bool(data.get('approve_now', True))

    success, msg = AppointmentModel.assign_doctor(appointment_id, int(doctor_id), user_info=user, approve_now=approve_now)

    if success:

        return jsonify({'success': True, 'message': msg})

    return jsonify({'success': False, 'message': msg}), 400


@api_bp.route('/doctors/schedule-availability', methods=['GET'])

@roles_required('ADMIN', 'BACSI', 'LETAN')

def doctor_schedule_availability():

    """API tra cứu bác sĩ theo chuyên khoa kèm lịch trực và số lượt còn trống trong ngày."""

    dept_id = request.args.get('department_id', type=int) or request.args.get('chuyen_khoa_id', type=int)

    date_str = request.args.get('date') or request.args.get('ngay_hen') or datetime.now().strftime('%Y-%m-%d')

    if not dept_id:

        return jsonify({'success': False, 'message': 'Thiếu mã chuyên khoa!'}), 400

    docs = AppointmentModel.get_doctors_with_availability(dept_id, date_str)

    return jsonify({'success': True, 'doctors': docs})


@api_bp.route('/doctors/available-by-shift', methods=['GET'])

def doctors_available_by_shift():

    """API lấy danh sách bác sĩ có ca trực tương ứng theo ngày và khung giờ khám đã chọn."""

    from datetime import datetime

    ngay_kham = request.args.get('date') or datetime.now().strftime('%Y-%m-%d')

    gio_kham = request.args.get('time') or '08:00'

    dept_id = request.args.get('department_id', type=int)

    doctors, shift = AppointmentModel.get_doctors_by_shift(ngay_kham, gio_kham, dept_id)

    shift_names = {1: 'Ca Sáng (07:00 - 11:30)', 2: 'Ca Chiều (13:30 - 17:00)', 3: 'Ca Tối (17:30 - 20:30)'}

    return jsonify({

        'success': True,

        'shift': shift,

        'shift_name': shift_names.get(shift, 'Ca khám'),

        'doctors': doctors,

        'total': len(doctors)

    })


@api_bp.route('/appointment/booking-matrix', methods=['GET'])

def appointment_booking_matrix():

    """Lấy danh sách đầy đủ bác sĩ theo chuyên khoa và ma trận khung giờ khả dụng hai chiều."""

    date_val = request.args.get('date') or datetime.now().strftime('%Y-%m-%d')

    dept_id = request.args.get('department_id', type=int) or request.args.get('chuyen_khoa_id', type=int) or 1

    matrix = AppointmentModel.get_booking_matrix(date_val, dept_id)

    return jsonify(matrix)


@api_bp.route('/appointment/time-slots', methods=['GET'])

def appointment_time_slots():

    """API tra cứu trạng thái khung giờ khám 30 phút theo ca (còn trống: xanh, đã có người hẹn: vàng, ngoài giờ: đỏ)."""

    date_val = request.args.get('date') or datetime.now().strftime('%Y-%m-%d')

    dept_id = request.args.get('department_id', type=int) or request.args.get('chuyen_khoa_id', type=int)

    doc_id = request.args.get('doctor_id', type=int) or request.args.get('bac_si_id', type=int)

    data = AppointmentModel.get_time_slots_status(date_val, dept_id, doc_id)

    return jsonify(data)


@api_bp.route('/appointment/update-status', methods=['POST'])

@roles_required('ADMIN', 'LETAN')

def update_appointment_status():

    """API cập nhật trạng thái lịch hẹn khám."""

    data = request.get_json() or {}

    appointment_id = data.get('appointment_id')

    new_status = data.get('status')

    user = session.get('user')

    if not appointment_id or not new_status:

        return jsonify({'success': False, 'message': 'Thiếu tham số!'}), 400

    success, msg = AppointmentModel.update_status(appointment_id, new_status, user_info=user)

    return jsonify({'success': success, 'message': msg})


@api_bp.route('/appointment/reschedule', methods=['POST'])

@api_bp.route('/appointment/update', methods=['POST'])

@login_required

def reschedule_appointment():

    """API đổi lịch hẹn khám (Bệnh nhân tự đổi trước giờ khám; nhân viên được đổi sau giờ khám)."""

    data = request.get_json() or {}

    appointment_id = data.get('appointment_id') or data.get('id') or data.get('ma_lich_hen')

    new_date = data.get('ngay_hen') or data.get('ngay_hen_moi') or data.get('ngay')

    new_time = data.get('gio_hen') or data.get('gio_hen_moi') or data.get('gio')

    ly_do = data.get('ly_do') or data.get('reason')

    new_doc_id = data.get('bac_si_id') or data.get('doctor_id')

    user = session.get('user')

    if user['vai_tro'] not in ('BENHNHAN', 'ADMIN', 'LETAN'):

        deny(403, 'Chỉ bệnh nhân hoặc tiếp tân/quản trị viên mới có quyền đổi lịch hẹn!')

    appointment = AppointmentModel.get_by_id(appointment_id) if appointment_id else None

    if appointment_id and not appointment:

        deny(404, 'Appointment not found')

    if appointment:

        require_patient_access(appointment.get('benh_nhan_id'))

    if not appointment_id or not new_date or not new_time:

        return jsonify({'success': False, 'message': 'Vui lòng cung cấp ID lịch hẹn, ngày hẹn mới và giờ hẹn mới!'}), 400

    ok, msg = AppointmentModel.reschedule(appointment_id, new_date, new_time, ly_do=ly_do, new_doctor_id=new_doc_id, user_info=user)

    if ok:

        return jsonify({'success': True, 'message': msg})

    return jsonify({'success': False, 'message': msg}), 400


@api_bp.route('/appointment/cancel', methods=['POST'])

@login_required

def cancel_appointment():

    """API hủy lịch hẹn khám (Bệnh nhân hủy trước giờ khám; nhân viên được hủy sau giờ khám)."""

    data = request.get_json() or {}

    appointment_id = data.get('appointment_id') or data.get('id') or data.get('ma_lich_hen')

    reason = data.get('reason') or data.get('ly_do') or data.get('ly_do_huy')

    user = session.get('user')

    if user['vai_tro'] not in ('BENHNHAN', 'ADMIN', 'LETAN'):

        deny(403, 'Chỉ bệnh nhân hoặc tiếp tân/quản trị viên mới có quyền hủy lịch hẹn!')

    appointment = AppointmentModel.get_by_id(appointment_id) if appointment_id else None

    if appointment_id and not appointment:

        deny(404, 'Appointment not found')

    if appointment:

        require_patient_access(appointment.get('benh_nhan_id'))

    if not appointment_id:

        return jsonify({'success': False, 'message': 'Thiếu ID lịch hẹn cần hủy!'}), 400

    ok, msg = AppointmentModel.cancel(appointment_id, reason=reason, user_info=user)

    if ok:

        return jsonify({'success': True, 'message': msg})

    return jsonify({'success': False, 'message': msg}), 400


@api_bp.route('/appointment/<int:appointment_id>', methods=['GET'])

@login_required

def get_appointment_detail(appointment_id):

    """API xem chi tiết một lịch hẹn khám."""

    user = session.get('user', {})

    appt = AppointmentModel.get_by_id(appointment_id)

    if not appt:

        return jsonify({'success': False, 'message': 'Không tìm thấy lịch hẹn!'}), 404

    # Bệnh nhân chỉ xem được lịch của chính mình

    require_patient_access(appt.get('benh_nhan_id'))

    return jsonify({'success': True, 'appointment': appt})


@api_bp.route('/appointment/status', methods=['POST'])

@roles_required('ADMIN', 'LETAN')

def appointment_status_alias():

    """Alias: /api/appointment/status → cập nhật trạng thái lịch hẹn từ admin UI."""

    data = request.get_json() or {}

    appointment_id = data.get('id') or data.get('appointment_id')

    new_status = data.get('status')

    user = session.get('user')

    if not appointment_id or not new_status:

        return jsonify({'success': False, 'message': 'Thiếu ID lịch hẹn hoặc trạng thái mới!'}), 400

    success, msg = AppointmentModel.update_status(appointment_id, new_status, user_info=user)

    return jsonify({'success': success, 'message': msg})


@api_bp.route('/appointment/create', methods=['POST'])

@roles_required('ADMIN', 'LETAN', 'BACSI')

def appointment_create_alias():

    """API nhân viên y tế (Bác sĩ, Tiếp tân, Admin) tạo lịch hẹn mới duyệt sẵn cho bệnh nhân."""

    data = request.get_json() or {}

    patient_id = data.get('patient_id')

    ngay_kham = data.get('ngay_kham') or data.get('ngay_hen')

    gio_kham = data.get('gio_kham') or data.get('gio_hen')

    ly_do = data.get('ly_do_kham') or data.get('ly_do', 'Khám theo yêu cầu')

    bac_si_id = data.get('doctor_id') or data.get('bac_si_id')

    chuyen_khoa_id = data.get('chuyen_khoa_id', 1)

    user = session.get('user')

    from core.exam_services import appointment_reason

    from core.scheduling import CalendarError

    try:

        ly_do = appointment_reason(data.get('exam_service_id'), chuyen_khoa_id, ly_do)

    except CalendarError as exc:

        return jsonify(success=False, message=str(exc)), 400

    if not patient_id or not ngay_kham or not gio_kham:

        return jsonify({'success': False, 'message': 'Vui lòng cung cấp bệnh nhân, ngày và giờ khám!'}), 400

    require_patient_access(patient_id)

    allow_cur_shift = bool(data.get('walk_in') or data.get('allow_current_shift'))

    init_status = data.get('initial_status') or 'Đã duyệt'

    is_doc_sched = bool(data.get('is_doctor_scheduled') or (user and user.get('vai_tro') == 'BACSI' and not allow_cur_shift))

    success, result = AppointmentModel.create_by_staff(

        benh_nhan_id=patient_id,

        chuyen_khoa_id=chuyen_khoa_id,

        bac_si_id=bac_si_id,

        ngay_hen=ngay_kham,

        gio_hen=gio_kham,

        ly_do_kham=ly_do,

        audit_user=user,

        allow_current_shift=allow_cur_shift,

        skip_spacing=bool(data.get('walk_in')),

        initial_status=init_status,

        is_doctor_scheduled=is_doc_sched

    )

    if success:

        return jsonify({'success': True, 'ma_lich_hen': result, 'message': f'Đã tạo và duyệt sẵn lịch hẹn #{result} thành công!'})

    return jsonify({'success': False, 'message': result}), 400


@api_bp.route('/queue/auto-call', methods=['GET', 'POST'])
@roles_required('ADMIN', 'LETAN', 'BACSI')
def auto_call_queue_api():
    """API tự động quét hàng đợi hôm nay và kích hoạt gọi số khám theo giờ hẹn."""
    from models.appointment_model import AppointmentModel
    called_count = AppointmentModel.trigger_auto_call_queue()
    return jsonify({'success': True, 'called_count': called_count})


@api_bp.route('/appointments/<int:appt_id>/call-early', methods=['POST'])
@roles_required('ADMIN', 'LETAN', 'BACSI')
def call_appointment_early_api(appt_id):
    """API gọi ca khám vào trước lượt (chỉ áp dụng ca trong ngày)."""
    appt_row = AppointmentModel.get_appointment_department_id(appt_id)
    if not appt_row:
        return jsonify({'success': False, 'message': 'Không tìm thấy thông tin lịch hẹn!'}), 404
    require_patient_access(appt_row['benh_nhan_id'])
    _require_doctor_department(appt_row.get('chuyen_khoa_id'))
    success, msg = AppointmentModel.call_appointment_early(appt_id)
    if success:
        return jsonify({'success': True, 'message': msg})
    return jsonify({'success': False, 'message': msg}), 400


@api_bp.route('/kiosk/live-queue', methods=['GET'])
def kiosk_live_queue_api():
    """Lấy dữ liệu STT đang khám và hàng đợi theo từng phòng khám cho màn hình Kiosk TV."""
    user = session.get('user') or {}
    is_staff = bool(session.get('logged_in') and user.get('vai_tro') in ('ADMIN', 'LETAN', 'BACSI', 'DUOCSI', 'KTV'))
    room_map = AppointmentModel.get_kiosk_live_queue_data(is_staff=is_staff)
    return jsonify({'success': True, 'data': room_map})
