from datetime import datetime, date, timedelta

from flask import Blueprint, request, jsonify, session

from core.security import (login_required, roles_required, require_own_patient,

                           require_patient_access, positive_id, deny, filter_patient_records,

                           filter_lab_orders_for_user, patient_scope_ids)

from models.user_model import UserModel

from models.patient_model import PatientModel

from models.appointment_model import AppointmentModel

from models.medical_record_model import MedicalRecordModel

from models.pharmacy_model import PharmacyModel

from models.billing_model import BillingModel

from core.security import current_patient_id



from core.database import get_db

from core.clinical_data import result_is_published, clinical_value

from core.emr_workflow import atomic_emr_request, validate_reexam_date



api_bp = Blueprint('api', __name__, url_prefix='/api')


def _require_doctor_department(department_id):
    """Bác sĩ chỉ được thao tác trên dữ liệu thuộc đúng chuyên khoa của mình."""
    user = session.get('user') or {}
    if user.get('vai_tro') == 'BACSI':
        own = positive_id(user.get('chuyen_khoa_id'))
        if not own or positive_id(department_id) != own:
            deny()


def _enforce_lab_item_scope(chi_tiet_id):
    """Kiểm tra quyền trên mục chỉ định CLS: bệnh nhân trong phạm vi và đúng khoa bác sĩ chỉ định."""
    item = MedicalRecordModel.get_lab_item_by_id(chi_tiet_id)
    if not item:
        deny(404, 'Lab item not found')
    require_patient_access(item.get('patient_id'))
    _require_doctor_department(item.get('bac_si_chuyen_khoa_id'))
    return item





@api_bp.route('/catalog/specialties/add-templates', methods=['POST'])

@roles_required('ADMIN')

def add_specialty_templates_api():

    from core.specialty_catalog import add_specialty_templates

    count = add_specialty_templates()

    return jsonify(success=True, message=f'Đã bổ sung {count} khoa. Hãy bố trí bác sĩ, phòng và bật hoạt động trước khi nhận đặt lịch.')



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

        cursor = get_db().cursor()

        cursor.execute('''

            SELECT lh.id, lh.ma_lich_hen, lh.stt_ngay, pk.ten_phong, bs_nv.ho_ten AS ten_bac_si

            FROM lich_hen lh

            LEFT JOIN phong_kham pk ON lh.phong_kham_id = pk.id

            LEFT JOIN bac_si bs ON lh.bac_si_id = bs.id

            LEFT JOIN nhan_vien bs_nv ON bs.nhan_vien_id = bs_nv.id

            WHERE lh.ma_lich_hen = ?

        ''', (result,))

        row = cursor.fetchone()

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

        deny(403, 'Chỉ bệnh nhân hoặc tiếp tân/quản trị viên mới có quyền hủy lịch hẹn!')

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





@api_bp.route('/catalogs/<name>', methods=['GET'])

def get_catalog(name):

    """API lấy danh mục chuẩn theo tên (nhom_mau, di_ung, tien_su_benh)."""

    from core.catalog import get_all_catalogs

    all_catalogs = get_all_catalogs()

    items = all_catalogs.get(name, [])

    return jsonify({'success': True, 'catalog': name, 'items': items})



@api_bp.route('/patient/update-profile', methods=['POST'])

@login_required

def update_patient_profile():

    """API bệnh nhân cập nhật thông tin cá nhân và hồ sơ sức khỏe."""

    data = request.get_json() or {}

    user = session.get('user', {})

    patient_id = require_own_patient(data.get('patient_id'))

    require_own_patient(data.get('benh_nhan_id'))



    success, msg = PatientModel.update_profile(patient_id, data)

    if success:

        if 'user' in session:

            session['user']['ho_ten'] = data.get('ho_ten', session['user'].get('ho_ten'))

            session['user']['sdt'] = data.get('sdt', session['user'].get('sdt'))

            session['user']['email'] = data.get('email', session['user'].get('email'))

            if data.get('username'):

                session['user']['username'] = data.get('username')

            session.modified = True

        return jsonify({'success': True, 'message': 'Cập nhật thông tin thành công!'})

    return jsonify({'success': False, 'message': msg}), 400



@api_bp.route('/patient/update', methods=['POST'])

@roles_required('ADMIN', 'LETAN', 'BACSI')

def update_patient_admin():

    """API nhân viên cập nhật thông tin hồ sơ bệnh nhân."""

    data = request.get_json() or {}

    patient_id = data.get('patient_id')

    if not patient_id:

        return jsonify({'success': False, 'message': 'Thiếu ID bệnh nhân!'}), 400



    patient_id = require_patient_access(patient_id)

    success, msg = PatientModel.update_profile(patient_id, data)

    if success:

        return jsonify({'success': True, 'message': 'Cập nhật thành công!'})

    return jsonify({'success': False, 'message': msg}), 400



@api_bp.route('/patient/create', methods=['POST'])

@roles_required('ADMIN', 'LETAN')

def create_patient():

    """API tiếp nhận và tạo hồ sơ bệnh nhân mới."""

    data = request.get_json() or {}

    if not data.get('ho_ten') or not data.get('sdt'):

        return jsonify({'success': False, 'message': 'Họ tên và số điện thoại là bắt buộc!'}), 400

    if not clinical_value(data.get('ngay_sinh')):

        return jsonify({'success': False, 'message': 'Ngày sinh là bắt buộc!'}), 400



    success, patient_id, ma_bn = PatientModel.create_patient(data)

    if success:

        return jsonify({'success': True, 'patient_id': patient_id, 'ma_benh_nhan': ma_bn, 'message': 'Tiếp nhận thành công!'})

    return jsonify({'success': False, 'message': ma_bn}), 400



@api_bp.route('/emr/save', methods=['POST'])

@roles_required('ADMIN', 'BACSI')

@atomic_emr_request

def save_emr_examination():

    """API bác sĩ lưu hồ sơ khám bệnh, ra chỉ định, tải ảnh lâm sàng và kê đơn thuốc vào CSDL."""

    import json

    from core.image_service import process_image_input

    payload = (request.get_json() or {}) if request.is_json else request.form

    image_patient_id = require_patient_access(payload.get('patient_id') or payload.get('benh_nhan_id'))

    raw_lab_services = payload.get('lab_services') or payload.get('dich_vu_chi_dinh')

    has_lab_services = bool(raw_lab_services) and str(raw_lab_services).strip() not in ('[]', '')

    if not has_lab_services and clinical_value(payload.get('diagnosis') or payload.get('chan_doan_xac_dinh') or payload.get('chan_doan_so_bo')) is None:

        return jsonify(success=False, message='Vui lòng ghi nhận chẩn đoán trước khi lưu hồ sơ!'), 400



    if request.is_json:

        data = request.get_json() or {}

        patient_id = data.get('patient_id') or data.get('benh_nhan_id')

        doctor_id = data.get('doctor_id') or data.get('bac_si_id') or session.get('user', {}).get('bac_si_id')

        room_id = data.get('room_id') or data.get('phong_kham_id')

        reason = data.get('reason') or data.get('ly_do_kham') or 'Khám theo yêu cầu'

        symptoms = data.get('symptoms') or data.get('trieu_chung')

        diagnosis = data.get('diagnosis') or data.get('chan_doan_xac_dinh') or data.get('chan_doan_so_bo')

        icd = data.get('icd') or data.get('chan_doan_xac_dinh')

        treatment = data.get('treatment')

        advice = data.get('advice') or data.get('loi_dan')

        reexam_date = data.get('reexam_date') or data.get('ngay_tai_kham')

        reexam_time = data.get('reexam_time') or data.get('gio_tai_kham') or '08:30'

        lab_service_ids = data.get('lab_services') or data.get('dich_vu_chi_dinh') or []

        medicines = data.get('medicines') or data.get('don_thuoc') or []

        raw_images = data.get('images', [])

        saved_images = []

        if isinstance(raw_images, list):

            for img in raw_images[:10]:

                if img:

                    p, err = process_image_input(img, 'kham_benh', patient_id=image_patient_id)

                    if err:

                        return jsonify({'success': False, 'message': err}), 400

                    if p:

                        saved_images.append(p)

    else:

        patient_id = request.form.get('patient_id', type=int)

        doctor_id = request.form.get('doctor_id', type=int) or session.get('user', {}).get('bac_si_id')

        room_id = request.form.get('room_id', type=int)

        reason = request.form.get('reason', 'Khám theo yêu cầu')

        symptoms = request.form.get('symptoms')

        diagnosis = request.form.get('diagnosis')

        icd = request.form.get('icd')

        treatment = request.form.get('treatment')

        advice = request.form.get('advice')

        reexam_date = request.form.get('reexam_date')

        reexam_time = request.form.get('reexam_time') or request.form.get('gio_tai_kham') or '08:30'

        

        lab_raw = request.form.get('lab_services')

        try:

            lab_service_ids = json.loads(lab_raw) if lab_raw else []

        except (ValueError,TypeError):

            return jsonify(success=False,message='Invalid lab services JSON'),400



        med_raw = request.form.get('medicines')

        try:

            medicines = json.loads(med_raw) if med_raw else []

        except (ValueError,TypeError):

            return jsonify(success=False,message='Invalid medicines JSON'),400



        saved_images = []

        uploaded_files = request.files.getlist('images') or request.files.getlist('image_files')

        for f in uploaded_files[:10]:

            if f and getattr(f, 'filename', None):

                p, err = process_image_input(f, 'kham_benh', patient_id=image_patient_id)

                if err:

                    return jsonify({'success': False, 'message': err}), 400

                if p:

                    saved_images.append(p)



    if not patient_id:

        return jsonify({'success': False, 'message': 'Thiếu ID bệnh nhân!'}), 400

    if has_lab_services and clinical_value(diagnosis) is None:

        diagnosis = clinical_value(symptoms) or 'Chẩn đoán sơ bộ: chờ kết quả cận lâm sàng'



    if reexam_date and str(reexam_date).strip():

        ok_rx, norm_or_err = validate_reexam_date(reexam_date)

        if not ok_rx:

            return jsonify(success=False, message=norm_or_err), 400

        reexam_date = norm_or_err

    else:

        reexam_date = None

        reexam_time = None

    vitals = payload.get('vitals') if isinstance(payload.get('vitals'), dict) else {
        k: payload.get(k) for k in ('huyet_ap', 'mach', 'nhiet_do', 'spo2') if payload.get(k) is not None
    }

    success, result = MedicalRecordModel.save_examination(

        patient_id=patient_id,

        doctor_id=doctor_id,

        room_id=room_id,

        reason=reason,

        symptoms=symptoms,

        diagnosis=diagnosis,

        icd=icd,

        treatment=treatment,

        advice=advice,

        reexam_date=reexam_date,

        reexam_time=reexam_time,

        lab_service_ids=lab_service_ids,

        medicines=medicines,

        images=saved_images,

        audit_user=session.get('user'),

        appointment_id=payload.get('lich_hen_id') or payload.get('appointment_id'),

        record_id=payload.get('record_id'),walk_in=payload.get('walk_in') is True or payload.get('walk_in') == 'true',

        encounter_key=payload.get('encounter_key'),

        ktv_duoc_chon_id=payload.get('ktv_id') or payload.get('ktv_duoc_chon_id'),

        phong_ktv_id=payload.get('phong_ktv_id'),

        vitals=vitals,

        confirm_allergy_override=payload.get('confirm_allergy_override') in (True, 'true', '1', 1)

    )

    if success:

        saved_record = MedicalRecordModel.get_examination_by_id(result)

        if not saved_record:

            return jsonify(success=False, message='Không đọc được phiếu khám vừa lưu!'), 400

        return jsonify(success=True, ma_phieu=result, record_id=saved_record['id'],

                       trang_thai=saved_record['trang_thai'], images=saved_images,

                       message='Đã lưu phiếu khám.')

    return jsonify({'success': False, 'message': result}), 400



@api_bp.route('/emr/save-step', methods=['POST'])

@roles_required('ADMIN', 'BACSI')

@atomic_emr_request

def save_emr_step():

    """API lưu tạm tiến trình từng bước khám EMR để đồng bộ thời gian thực sang phía Bệnh nhân."""

    data = request.get_json() or {}

    patient_id = require_patient_access(data.get('patient_id') or data.get('benh_nhan_id'))

    user = session['user']

    vitals = data.get('vitals') if isinstance(data.get('vitals'), dict) else {
        k: data.get(k) for k in ('huyet_ap', 'mach', 'nhiet_do', 'spo2') if data.get(k) is not None
    }

    ok, result = MedicalRecordModel.save_step(patient_id,

        doctor_id=data.get('doctor_id') or data.get('bac_si_id') or user.get('bac_si_id'),

        room_id=data.get('room_id') or data.get('phong_kham_id'),

        symptoms=data.get('symptoms'),icd=data.get('icd'),step=data.get('step',1),

        di_ung=data.get('di_ung'),tien_su_benh=data.get('tien_su_benh'),

        appointment_id=data.get('lich_hen_id') or data.get('appointment_id'),record_id=data.get('record_id'),

        walk_in=data.get('walk_in') is True,encounter_key=data.get('encounter_key'),audit_user=user,vitals=vitals)

    if ok:

        return jsonify(success=True,**result)

    return jsonify(success=False,message=result),400





@api_bp.route('/emr/finish', methods=['POST'])

@roles_required('ADMIN', 'BACSI')

@atomic_emr_request

def finish_emr_examination():

    """API bác sĩ kết luận chẩn đoán xác định, tải thêm ảnh và hoàn tất ca khám sau khi có kết quả CLS."""

    import json

    from core.image_service import process_image_input

    user = session.get('user', {})

    if user.get('vai_tro') == 'ADMIN' and not user.get('bac_si_id'):

        return jsonify(success=False, message='Chỉ Bác sĩ điều trị phụ trách ca khám mới có quyền ký duyệt hoàn tất phiếu khám EMR để đảm bảo tính pháp lý của hồ sơ y tế!'), 403

    payload = (request.get_json() or {}) if request.is_json else request.form

    record = MedicalRecordModel.get_examination_by_id(payload.get('record_id'))

    if not record:

        deny(404, 'Medical record not found')

    for aliases, column in ((('patient_id','benh_nhan_id'),'benh_nhan_id'),

                            (('doctor_id','bac_si_id'),'bac_si_id'),

                            (('appointment_id','lich_hen_id'),'lich_hen_id'),

                            (('room_id','phong_kham_id'),'phong_kham_id')):

        for key in aliases:

            if payload.get(key) is not None and str(payload.get(key)) != str(record.get(column)):

                return jsonify(success=False,message='Identity does not match the medical record'),400

    image_patient_id = require_patient_access(record.get('benh_nhan_id'))

    if clinical_value(payload.get('diagnosis') or payload.get('chan_doan_xac_dinh') or payload.get('chan_doan_so_bo')) is None:

        return jsonify(success=False, message='Vui lòng ghi nhận chẩn đoán trước khi hoàn tất hồ sơ!'), 400



    if request.is_json:

        data = request.get_json() or {}

        record_id = data.get('record_id')

        diagnosis = data.get('diagnosis') or data.get('chan_doan_xac_dinh') or data.get('chan_doan_so_bo')

        icd = data.get('icd')

        treatment = data.get('treatment')

        advice = data.get('advice') or data.get('loi_dan')

        reexam_date = data.get('reexam_date') or data.get('ngay_tai_kham')

        reexam_time = data.get('reexam_time') or data.get('gio_tai_kham') or '08:30'

        medicines = data.get('medicines') or data.get('don_thuoc') or []

        raw_images = data.get('images', [])

        saved_images = []

        if isinstance(raw_images, list):

            for img in raw_images[:10]:

                if img:

                    p, err = process_image_input(img, 'kham_benh', patient_id=image_patient_id)

                    if err:

                        return jsonify({'success': False, 'message': err}), 400

                    if p:

                        saved_images.append(p)

    else:

        record_id = request.form.get('record_id', type=int)

        diagnosis = request.form.get('diagnosis')

        icd = request.form.get('icd')

        treatment = request.form.get('treatment')

        advice = request.form.get('advice')

        reexam_date = request.form.get('reexam_date')

        reexam_time = request.form.get('reexam_time') or request.form.get('gio_tai_kham') or '08:30'



        med_raw = request.form.get('medicines')

        try:

            medicines = json.loads(med_raw) if med_raw else []

        except (ValueError,TypeError):

            return jsonify(success=False,message='Invalid medicines JSON'),400



        saved_images = []

        uploaded_files = request.files.getlist('images') or request.files.getlist('image_files')

        for f in uploaded_files[:10]:

            if f and getattr(f, 'filename', None):

                p, err = process_image_input(f, 'kham_benh', patient_id=image_patient_id)

                if err:

                    return jsonify({'success': False, 'message': err}), 400

                if p:

                    saved_images.append(p)



    if not record_id:

        return jsonify({'success': False, 'message': 'Thiếu ID phiếu khám bệnh cần hoàn tất!'}), 400



    if reexam_date and str(reexam_date).strip():

        ok_rx, norm_or_err = validate_reexam_date(reexam_date)

        if not ok_rx:

            return jsonify(success=False, message=norm_or_err), 400

        reexam_date = norm_or_err

    else:

        reexam_date = None

        reexam_time = None



    user = session.get('user')

    success, msg = MedicalRecordModel.finish_examination(

        record_id=record_id,

        diagnosis=diagnosis,

        icd=icd,

        treatment=treatment,

        advice=advice,

        reexam_date=reexam_date,

        reexam_time=reexam_time,

        medicines=medicines,

        images=saved_images if saved_images else None,

        audit_user=user,

        confirm_allergy_override=payload.get('confirm_allergy_override') in (True, 'true', '1', 1)

    )

    if success:

        return jsonify({'success': True, 'message': msg, 'images': saved_images})

    return jsonify({'success': False, 'message': msg}), 400



@api_bp.route('/emr/save-normal', methods=['POST'])

@roles_required('ADMIN', 'BACSI')

@atomic_emr_request

def save_emr_normal():

    """API bác sĩ hoàn tất phiên khám sức khỏe bình thường (Sức khỏe tốt) và xuất hóa đơn ngay từ BackEnd."""

    data = request.get_json() or {}

    patient_id = require_patient_access(data.get('patient_id'))

    if not patient_id:

        return jsonify({'success': False, 'message': 'Thiếu ID bệnh nhân!'}), 400



    doctor_id = data.get('doctor_id') or session.get('user', {}).get('bac_si_id')

    room_id = data.get('room_id')



    # Toàn bộ biến số nghiệp vụ khám bình thường được xử lý và gán mặc định tại BackEnd

    reason = 'Khám sức khỏe tổng quát'

    symptoms = 'Không ghi nhận triệu chứng bất thường'

    diagnosis = 'Z00.0 - Khám sức khỏe tổng quát (Bình thường)'

    icd = 'Z00.0'

    treatment = 'Tư vấn chế độ dinh dưỡng và lối sống lành mạnh'

    advice = 'Duy trì chế độ sinh hoạt điều độ, tái khám định kỳ 6 tháng/lần'



    success, result = MedicalRecordModel.save_examination(

        patient_id=patient_id,

        doctor_id=doctor_id,

        room_id=room_id,

        reason=reason,

        symptoms=symptoms,

        diagnosis=diagnosis,

        icd=icd,

        treatment=treatment,

        advice=advice,

        reexam_date=None,

        lab_service_ids=[],

        medicines=[],

        audit_user=session.get('user'),

        appointment_id=data.get('lich_hen_id') or data.get('appointment_id'),record_id=data.get('record_id'),

        walk_in=data.get('walk_in') is True,encounter_key=data.get('encounter_key')

    )

    if success:

        return jsonify({

            'success': True,

            'ma_phieu': result,

            'message': 'Đã hoàn tất phiên khám sức khỏe tốt và xuất hóa đơn viện phí tự động từ BackEnd!'

        })

    return jsonify({'success': False, 'message': result}), 400



@api_bp.route('/pharmacy/dispense', methods=['POST'])

@roles_required('ADMIN', 'DUOCSI')

def dispense_prescription():

    """API dược sĩ xuất thuốc và trừ số lượng kho (chống xuất trùng, kiểm tra tồn kho an toàn)."""

    data = request.get_json() or {}

    ma_don = data.get('ma_don') or data.get('prescription_id')

    user = session.get('user')

    if not ma_don:

        return jsonify({'success': False, 'message': 'Thiếu mã đơn thuốc!'}), 400



    success, msg = PharmacyModel.dispense_prescription(ma_don, audit_user=user)

    if success:

        return jsonify({'success': True, 'message': msg})

    return jsonify({'success': False, 'message': msg}), 400



@api_bp.route('/pharmacy/add-medicine', methods=['POST'])

@roles_required('ADMIN', 'DUOCSI')

def add_medicine():

    """API thêm dược phẩm mới vào kho thuốc."""

    data = request.get_json() or {}

    ten = data.get('ten_thuoc')

    hoat_chat = data.get('hoat_chat', '')

    dvt = data.get('don_vi_tinh', 'Viên')

    from core.scheduling import integer

    try:

        so_luong = integer(data.get('so_luong_ton', 0))

        don_gia = float(data.get('don_gia', 0.0))

    except (ValueError, TypeError):

        return jsonify(success=False, message='Số lượng/đơn giá không hợp lệ.'), 400

    ham_luong = data.get('ham_luong', '')

    hang_sx = data.get('hang_san_xuat', 'Việt Nam')



    if not ten:

        return jsonify({'success': False, 'message': 'Tên thuốc là bắt buộc!'}), 400



    success, result = PharmacyModel.add_medicine(ten, hoat_chat, dvt, so_luong, don_gia, ham_luong, hang_sx, audit_user=session['user'])

    if success:

        return jsonify({'success': True, 'ma_thuoc': result, 'message': 'Thêm thuốc thành công!'})

    return jsonify({'success': False, 'message': result}), 400



@api_bp.route('/pharmacy/receive-stock', methods=['POST'])

@roles_required('ADMIN', 'DUOCSI')

def receive_pharmacy_stock():

    data = request.get_json() or {}

    ok, message = PharmacyModel.receive_stock(data.get('medicine_id'), data.get('quantity'),

        data.get('reason'), data.get('receipt_id'), audit_user=session['user'])

    return jsonify(success=ok, message=message), 200 if ok else 400





@api_bp.route('/pharmacy/stock-history/<int:medicine_id>')

@roles_required('ADMIN', 'DUOCSI')

def pharmacy_stock_history(medicine_id):

    return jsonify(success=True, items=PharmacyModel.stock_history(medicine_id))



@api_bp.route('/prescription/reject', methods=['POST'])

@roles_required('ADMIN', 'LETAN', 'DUOCSI')

def reject_prescription_api():

    """API Dược sĩ, Tiếp tân hoặc Admin từ chối duyệt đơn thuốc mua tại viện."""

    data = request.get_json() or {}

    ma_don = data.get('ma_don') or data.get('prescription_id')

    reason = data.get('reason') or data.get('ly_do')

    if not ma_don:

        return jsonify({'success': False, 'message': 'Thiếu mã đơn thuốc!'}), 400



    user = session.get('user', {})

    success, msg = PharmacyModel.reject_prescription(ma_don, reason=reason, reviewer_user=user)

    return jsonify({'success': success, 'message': msg}), (200 if success else 400)



@api_bp.route('/billing/pay', methods=['POST'])

@roles_required('ADMIN', 'LETAN')

def pay_invoice():

    """Manual collection only. No payment gateway or patient confirmation."""

    data = request.get_json() or {}

    if not isinstance(data, dict) or data.get('confirm_received') is not True:

        return jsonify(success=False, message='Cần xác nhận đã thực sự nhận tiền.'), 400

    identifier = data.get('ma_hd') or data.get('invoice_id')

    if not identifier:

        return jsonify(success=False, message='Thieu ma hoa don.'), 400

    if data.get('expected_amount') is None:

        return jsonify(success=False, message='Thiếu số tiền đã đối soát.'), 400

    success, message = BillingModel.pay_invoice(identifier,

        data.get('hinh_thuc_thanh_toan', 'Tiền mặt'), audit_user=session['user'],

        expected_amount=data['expected_amount'])

    return jsonify(success=success, message=message), 200 if success else 409





@api_bp.route('/billing/invoice/<identifier>', methods=['GET'])

@login_required

def billing_invoice_detail(identifier):

    bill = BillingModel.get_invoice(identifier)

    if not bill:

        return jsonify(success=False, message='Khong tim thay hoa don.'), 404

    require_patient_access(bill['benh_nhan_id'])

    return jsonify(success=True, invoice=bill)





@api_bp.route('/billing/request', methods=['POST'])

@roles_required('BENHNHAN', 'ADMIN', 'LETAN')

def request_payment_instructions():

    data = request.get_json() or {}

    if not isinstance(data, dict):

        return jsonify(success=False, message='Du lieu khong hop le.'), 400

    identifier = data.get('ma_hd') or data.get('invoice_id')

    if not identifier:

        return jsonify(success=False, message='Thieu ma hoa don.'), 400

    bill = BillingModel.get_invoice(identifier)

    if not bill:

        return jsonify(success=False, message='Khong tim thay hoa don.'), 404

    require_patient_access(bill['benh_nhan_id'])

    owner = current_patient_id() if session['user']['vai_tro'] == 'BENHNHAN' else None

    success, result = BillingModel.payment_instructions(identifier, patient_id=owner)

    if not success:

        return jsonify(success=False, message=result), 409

    return jsonify(success=True, payment_confirmed=False, payment=result,

        message='Quét mã VietQR và chờ hệ thống xác nhận tiền về tài khoản phòng khám.')





# 1. API SAO LƯU VÀ PHỤC HỒI DỮ LIỆU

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



# 2. API TIẾP NHẬN VÀ PHẢN HỒI BỆNH NHÂN

@api_bp.route('/feedback/submit', methods=['POST'])

@login_required

def submit_feedback():

    """API bệnh nhân gửi phản hồi chất lượng dịch vụ."""

    from models.feedback_model import FeedbackModel

    data = request.get_json() or {}

    user = session.get('user', {})

    patient_id = user.get('patient_id')

    if not patient_id:

        return jsonify({'success': False, 'message': 'Chỉ tài khoản bệnh nhân mới có thể gửi phản hồi dịch vụ!'}), 403



    chu_de = data.get('chu_de', 'Dịch vụ khám bệnh')

    diem = data.get('diem_danh_gia', 5)

    noi_dung = data.get('noi_dung', '')

    phieu_kham_id = data.get('phieu_kham_id')



    ok, msg = FeedbackModel.create(patient_id, phieu_kham_id, chu_de, diem, noi_dung)

    if ok:

        return jsonify({'success': True, 'message': msg})

    return jsonify({'success': False, 'message': msg}), 400



@api_bp.route('/suggestion/submit', methods=['POST'])

def submit_public_suggestion():

    """API tiếp nhận hòm thư góp ý từ cả bệnh nhân đã đăng nhập và khách vãng lai ở chân trang."""

    from models.feedback_model import FeedbackModel

    data = request.get_json() or {}

    user = session.get('user') or {}

    chu_de = data.get('chu_de', 'Dịch vụ khám bệnh')

    noi_dung = data.get('noi_dung', '')



    patient_id = user.get('patient_id')

    if patient_id:

        diem = data.get('diem_danh_gia', 5)

        ok, msg = FeedbackModel.create(patient_id, None, chu_de, diem, noi_dung)

    else:

        ho_ten = (data.get('ho_ten') or user.get('ho_ten') or 'Khách vãng lai').strip()

        lien_he = (data.get('lien_he') or '').strip()

        email = data.get('email') or (lien_he if '@' in lien_he else user.get('email', ''))

        sdt = data.get('sdt') or ('' if '@' in lien_he else lien_he) or user.get('sdt', '')

        ok, msg = FeedbackModel.create_guest_suggestion(ho_ten, sdt=sdt, email=email, chu_de=chu_de, noi_dung=noi_dung)



    if ok:

        return jsonify({'success': True, 'message': msg})

    return jsonify({'success': False, 'message': msg}), 400



@api_bp.route('/feedback/reply', methods=['POST'])

@roles_required('ADMIN', 'LETAN', 'BACSI')

def reply_feedback():

    """API nhân viên y tế / CSKH trả lời và cập nhật trạng thái phản hồi."""

    from models.feedback_model import FeedbackModel

    data = request.get_json() or {}

    feedback_id = data.get('feedback_id')

    tra_loi = data.get('tra_loi', '')

    trang_thai = data.get('trang_thai', 'Đã giải quyết')

    staff_name = session.get('user', {}).get('ho_ten', 'Bộ phận CSKH')



    if not feedback_id or not tra_loi:

        return jsonify({'success': False, 'message': 'Thiếu ID phản hồi hoặc nội dung trả lời!'}), 400



    ok, msg = FeedbackModel.reply(feedback_id, tra_loi, trang_thai, nguoi_tra_loi=staff_name)

    if ok:

        return jsonify({'success': True, 'message': msg})

    return jsonify({'success': False, 'message': msg}), 400



# 3. API THÔNG BÁO VÀ NHẮC LỊCH KHÁM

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

    data = NotificationModel.get_poll_updates(tai_khoan_id, last_id=last_id, is_init=is_init, last_unread=last_unread)

    for acc in data.get('accounts', []):
        acc.pop('password', None)
        acc.pop('mat_khau', None)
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



# 4. API QUẢN LÝ DANH MỤC Y TẾ (CHUYÊN KHOA, PHÒNG KHÁM, DỊCH VỤ)

@api_bp.route('/catalog/department/create', methods=['POST'])

@roles_required('ADMIN')

def create_department():

    """API thêm chuyên khoa mới."""

    from models.clinic_model import ClinicModel

    data = request.get_json() or {}

    ma = data.get('ma_khoa')

    ten = data.get('ten_khoa')

    mo_ta = data.get('mo_ta', '')

    icon = data.get('icon', 'fa-stethoscope')

    gia = data.get('gia_kham_mac_dinh', 150000.0)



    ok, res = ClinicModel.create_department(ma, ten, mo_ta, icon, gia)

    if ok:

        return jsonify({'success': True, 'department_id': res, 'message': 'Thêm chuyên khoa thành công!'})

    return jsonify({'success': False, 'message': res}), 400



@api_bp.route('/catalog/department/update', methods=['POST'])

@roles_required('ADMIN')

def update_department():

    """API sửa thông tin chuyên khoa."""

    from models.clinic_model import ClinicModel

    data = request.get_json() or {}

    dep_id = data.get('id')

    ma = data.get('ma_khoa')

    ten = data.get('ten_khoa')

    mo_ta = data.get('mo_ta', '')

    icon = data.get('icon', 'fa-stethoscope')

    gia = data.get('gia_kham_mac_dinh', 150000.0)

    tt = data.get('trang_thai', 1)



    if not dep_id:

        return jsonify({'success': False, 'message': 'Thiếu ID chuyên khoa!'}), 400



    ok, msg = ClinicModel.update_department(dep_id, ma, ten, mo_ta, icon, gia, tt)

    if ok:

        return jsonify({'success': True, 'message': msg})

    return jsonify({'success': False, 'message': msg}), 400



@api_bp.route('/catalog/department/toggle', methods=['POST'])

@roles_required('ADMIN')

def toggle_department():

    """API bật/tắt trạng thái chuyên khoa."""

    from models.clinic_model import ClinicModel

    data = request.get_json() or {}

    dep_id = data.get('id')

    if not dep_id:

        return jsonify({'success': False, 'message': 'Thiếu ID chuyên khoa!'}), 400



    ok, res = ClinicModel.toggle_department_status(dep_id)

    if ok:

        return jsonify({'success': True, 'new_status': res, 'message': 'Cập nhật trạng thái thành công!'})

    return jsonify({'success': False, 'message': res}), 400



@api_bp.route('/catalog/department/delete', methods=['POST'])

@roles_required('ADMIN')

def delete_department():

    """API xóa chuyên khoa (có kiểm tra ràng buộc)."""

    from models.clinic_model import ClinicModel

    data = request.get_json() or {}

    dep_id = data.get('id')

    if not dep_id:

        return jsonify({'success': False, 'message': 'Thiếu ID chuyên khoa!'}), 400



    ok, msg = ClinicModel.delete_department(dep_id)

    if ok:

        return jsonify({'success': True, 'message': msg})

    return jsonify({'success': False, 'message': msg}), 400



@api_bp.route('/doctor/assign-room', methods=['POST'])

@roles_required('ADMIN', 'LETAN')

def assign_doctor_room():

    """Phân công phòng làm việc cho bác sĩ hoặc KTV theo đúng chuyên khoa."""

    data = request.get_json() or {}

    doctor_id = data.get('doctor_id') or data.get('bac_si_id')

    staff_id = data.get('staff_id') or data.get('nhan_vien_id')

    room_id = data.get('phong_kham_id') or data.get('room_id')

    if not doctor_id and not staff_id:

        return jsonify({'success': False, 'message': 'Thiếu ID bác sĩ hoặc nhân viên!'}), 400

    from models.schedule_model import ScheduleModel

    ok, result = ScheduleModel.assign_doctor_room(doctor_id, room_id, staff_id=staff_id)

    if not ok:

        return jsonify({'success': False, 'message': result}), 400

    return jsonify({'success': True, **result})



@api_bp.route('/catalog/rooms', methods=['GET'])

@roles_required('ADMIN', 'LETAN', 'BACSI', 'DUOCSI', 'KTV')

def get_catalog_rooms():

    """Lấy danh sách các phòng khám."""

    from models.clinic_model import ClinicModel

    active_only = request.args.get('active_only', '0') == '1'

    dept_id = request.args.get('department_id')

    rooms = ClinicModel.get_all_rooms(active_only=active_only)

    if dept_id:

        rooms = [r for r in rooms if str(r.get('chuyen_khoa_id')) == str(dept_id)]

    return jsonify({'success': True, 'rooms': rooms})



@api_bp.route('/catalog/room/create', methods=['POST'])

@roles_required('ADMIN')

def create_room():

    """API tạo phòng khám mới."""

    from models.clinic_model import ClinicModel

    data = request.get_json() or {}

    ck_id = data.get('chuyen_khoa_id')

    ma = data.get('ma_phong')

    ten = data.get('ten_phong')

    tang = data.get('vi_tri_tang', 'Tầng 1')



    ok, res = ClinicModel.create_room(ck_id, ma, ten, tang)

    if ok:

        return jsonify({'success': True, 'room_id': res, 'message': 'Tạo phòng khám thành công!'})

    return jsonify({'success': False, 'message': res}), 400



@api_bp.route('/catalog/room/update', methods=['POST'])

@roles_required('ADMIN')

def update_room():

    """API sửa thông tin phòng khám."""

    from models.clinic_model import ClinicModel

    data = request.get_json() or {}

    r_id = data.get('id')

    ck_id = data.get('chuyen_khoa_id')

    ma = data.get('ma_phong')

    ten = data.get('ten_phong')

    tang = data.get('vi_tri_tang', 'Tầng 1')

    tt = data.get('trang_thai', 1)



    if not r_id:

        return jsonify({'success': False, 'message': 'Thiếu ID phòng khám!'}), 400



    ok, msg = ClinicModel.update_room(r_id, ck_id, ma, ten, tang, tt)

    if ok:

        return jsonify({'success': True, 'message': msg})

    return jsonify({'success': False, 'message': msg}), 400



@api_bp.route('/catalog/room/toggle', methods=['POST'])

@roles_required('ADMIN')

def toggle_room():

    """API bật/tắt trạng thái phòng khám."""

    from models.clinic_model import ClinicModel

    data = request.get_json() or {}

    r_id = data.get('id')

    if not r_id:

        return jsonify({'success': False, 'message': 'Thiếu ID phòng khám!'}), 400



    ok, res = ClinicModel.toggle_room_status(r_id)

    if ok:

        return jsonify({'success': True, 'new_status': res, 'message': 'Cập nhật trạng thái thành công!'})

    return jsonify({'success': False, 'message': res}), 400



@api_bp.route('/catalog/room/delete', methods=['POST'])

@roles_required('ADMIN')

def delete_room():

    """API xóa phòng khám (có kiểm tra ràng buộc)."""

    from models.clinic_model import ClinicModel

    data = request.get_json() or {}

    r_id = data.get('id')

    if not r_id:

        return jsonify({'success': False, 'message': 'Thiếu ID phòng khám!'}), 400



    ok, msg = ClinicModel.delete_room(r_id)

    if ok:

        return jsonify({'success': True, 'message': msg})

    return jsonify({'success': False, 'message': msg}), 400



@api_bp.route('/catalog/service/create', methods=['POST'])

@roles_required('ADMIN')

def create_service():

    """API thêm dịch vụ kỹ thuật y tế."""

    from models.clinic_model import ClinicModel

    data = request.get_json() or {}

    ck_id = data.get('chuyen_khoa_id')

    ma = data.get('ma_dich_vu')

    ten = data.get('ten_dich_vu')

    loai = data.get('loai_dich_vu', 'Khám bệnh')

    don_gia = data.get('don_gia', 0.0)

    bhyt = data.get('bhyt_chi_tra_pt', 0)

    mo_ta = data.get('mo_ta', '')



    ok, res = ClinicModel.create_service(ck_id, ma, ten, loai, don_gia, bhyt, mo_ta)

    if ok:

        return jsonify({'success': True, 'service_id': res, 'message': 'Thêm dịch vụ thành công!'})

    return jsonify({'success': False, 'message': res}), 400



@api_bp.route('/catalog/service/update', methods=['POST'])

@roles_required('ADMIN')

def update_service():

    """API sửa thông tin dịch vụ kỹ thuật."""

    from models.clinic_model import ClinicModel

    data = request.get_json() or {}

    srv_id = data.get('id')

    ck_id = data.get('chuyen_khoa_id')

    ma = data.get('ma_dich_vu')

    ten = data.get('ten_dich_vu')

    loai = data.get('loai_dich_vu', 'Khám bệnh')

    don_gia = data.get('don_gia', 0.0)

    bhyt = data.get('bhyt_chi_tra_pt', 0)

    mo_ta = data.get('mo_ta', '')

    tt = data.get('trang_thai', 1)



    if not srv_id:

        return jsonify({'success': False, 'message': 'Thiếu ID dịch vụ!'}), 400



    ok, msg = ClinicModel.update_service(srv_id, ck_id, ma, ten, loai, don_gia, bhyt, mo_ta, tt)

    if ok:

        return jsonify({'success': True, 'message': msg})

    return jsonify({'success': False, 'message': msg}), 400



@api_bp.route('/catalog/service/toggle', methods=['POST'])

@roles_required('ADMIN')

def toggle_service():

    """API bật/tắt trạng thái dịch vụ."""

    from models.clinic_model import ClinicModel

    data = request.get_json() or {}

    srv_id = data.get('id')

    if not srv_id:

        return jsonify({'success': False, 'message': 'Thiếu ID dịch vụ!'}), 400



    ok, res = ClinicModel.toggle_service_status(srv_id)

    if ok:

        return jsonify({'success': True, 'new_status': res, 'message': 'Cập nhật trạng thái thành công!'})

    return jsonify({'success': False, 'message': res}), 400



@api_bp.route('/catalog/service/delete', methods=['POST'])

@roles_required('ADMIN')

def delete_service():

    """API xóa dịch vụ kỹ thuật (có kiểm tra ràng buộc)."""

    from models.clinic_model import ClinicModel

    data = request.get_json() or {}

    srv_id = data.get('id')

    if not srv_id:

        return jsonify({'success': False, 'message': 'Thiếu ID dịch vụ!'}), 400



    ok, msg = ClinicModel.delete_service(srv_id)

    if ok:

        return jsonify({'success': True, 'message': msg})

    return jsonify({'success': False, 'message': msg}), 400



# 5. API QUẢN LÝ NHÂN SỰ VÀ LỊCH LÀM VIỆC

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





# 6. QUẢN LÝ TÀI KHOẢN VÀ PHÂN QUYỀN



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





# 8. PHIẾU CHỈ ĐỊNH VÀ KẾT QUẢ XÉT NGHIỆM / CẬN LÂM SÀNG



@api_bp.route('/lab/orders', methods=['GET'])

@login_required

def get_lab_orders_api():

    """API lấy danh sách phiếu chỉ định cận lâm sàng (bệnh nhân chỉ xem kết quả đã duyệt)."""

    user = session.get('user', {})

    if user.get('vai_tro') == 'BENHNHAN':

        patient_id = user.get('patient_id')

        if not patient_id:

            return jsonify({'success': True, 'orders': []})

        orders = MedicalRecordModel.get_lab_orders_by_patient(patient_id, approved_only=True)

    else:

        orders = filter_lab_orders_for_user(MedicalRecordModel.get_all_lab_orders())

    return jsonify({'success': True, 'orders': orders})



@api_bp.route('/lab/result/save', methods=['POST'])

@roles_required('ADMIN', 'KTV', 'BACSI')

def save_lab_result():

    user = session.get('user', {})

    import json

    from core.image_service import process_image_input

    from core.medical_media import image_paths

    data = (request.get_json() or {}) if request.is_json else request.form

    item_id = data.get('chi_tiet_id') or data.get('order_id')

    result = clinical_value(data.get('ket_qua'))

    if not item_id:

        return jsonify(success=False, message='Thiếu mã mục chỉ định cận lâm sàng.'), 400

    item = MedicalRecordModel.get_lab_item_by_id(item_id)

    if not item:

        deny(404, 'Lab item not found')

    if item.get('trang_thai') == 'Đã duyệt':

        return jsonify(success=False, message="Kết quả cận lâm sàng này đã được Bác sĩ ký duyệt nội bộ, không thể chỉnh sửa nữa!"), 403

    if user.get('vai_tro') == 'KTV':

        if not filter_lab_orders_for_user([item], user):

            return jsonify(success=False, message='Chỉ định này thuộc phòng chuyên môn khác, KTV không có quyền thao tác.'), 403

        patient_id = positive_id(item.get('patient_id'))

    else:

        patient_id = require_patient_access(item.get('patient_id'))

        _require_doctor_department(item.get('bac_si_chuyen_khoa_id'))

    images = data.get('images') or data.get('file_ket_qua') or []

    if isinstance(images, str):

        images = image_paths(images)

    if not isinstance(images, list):

        return jsonify(success=False, message='Invalid image list'), 400

    if not request.is_json:

        images += request.files.getlist('images') or request.files.getlist('image_files') or request.files.getlist('image_file')

    if len(images) > 10:

        return jsonify(success=False, message='At most 10 images are allowed'), 400

    paths = []

    for image in images:

        path, error = process_image_input(image, 'can_lam_sang', patient_id=patient_id)

        if error or not path:

            return jsonify(success=False, message=error or 'Invalid image'), 400

        paths.append(path)

    if result is None:

        if paths:

            result = f"Đã thực hiện đo chụp và tải lên {len(paths)} tư liệu hình ảnh CLS"

        else:

            return jsonify(success=False, message='Vui lòng nhập chỉ số/kết quả hoặc tải lên tài liệu đo chụp!'), 400

    stored = json.dumps(paths) if len(paths) > 1 else paths[0] if paths else None

    ok, message = MedicalRecordModel.update_lab_result(item_id, result, file_ket_qua=stored, audit_user=user)

    return jsonify(success=ok, message=message, file_ket_qua=stored), 200 if ok else 400





@api_bp.route('/lab/result/approve', methods=['POST'])

@roles_required('ADMIN', 'BACSI')

def approve_lab_result_api():

    """API bác sĩ duyệt kết quả cận lâm sàng (xác nhận duyệt nội bộ)."""

    data = request.get_json() or {}

    chi_tiet_id = data.get('chi_tiet_id') or data.get('order_id')

    approval_note = data.get('approval_note') or data.get('ghi_chu')

    user = session.get('user')



    if not chi_tiet_id:

        return jsonify({'success': False, 'message': 'Thiếu ID chỉ định cận lâm sàng cần duyệt!'}), 400

    _enforce_lab_item_scope(chi_tiet_id)



    doc_name = user.get('ho_ten', 'Bác sĩ chuyên khoa')

    ok, msg = MedicalRecordModel.approve_lab_result(chi_tiet_id, doctor_name=doc_name, approval_note=approval_note, audit_user=user)

    if ok:

        return jsonify({'success': True, 'message': msg})

    return jsonify({'success': False, 'message': msg}), 400



@api_bp.route('/lab/result/request-redo', methods=['POST'])

@roles_required('ADMIN', 'BACSI')

def request_redo_lab_result_api():

    """API bác sĩ yêu cầu kỹ thuật viên làm lại xét nghiệm / chụp chiếu."""

    data = request.get_json() or {}

    chi_tiet_id = data.get('chi_tiet_id') or data.get('order_id')

    reason = data.get('reason') or data.get('ly_do')

    user = session.get('user')

    if not chi_tiet_id:

        return jsonify({'success': False, 'message': 'Thiếu ID chỉ định cận lâm sàng cần yêu cầu làm lại!'}), 400

    _enforce_lab_item_scope(chi_tiet_id)

    ok, msg = MedicalRecordModel.request_redo_lab_result(chi_tiet_id, reason=reason, audit_user=user)

    if ok:

        return jsonify({'success': True, 'message': msg})

    return jsonify({'success': False, 'message': msg}), 400





@api_bp.route('/lab/result/view/<int:chi_tiet_id>', methods=['GET'])

@login_required

def view_lab_result(chi_tiet_id):

    """API xem chi tiết kết quả xét nghiệm (bệnh nhân chỉ xem khi đã duyệt)."""

    user = session.get('user', {})

    item = MedicalRecordModel.get_lab_item_by_id(chi_tiet_id)

    if not item:

        return jsonify({'success': False, 'message': 'Không tìm thấy kết quả xét nghiệm!'}), 404



    # Bệnh nhân chỉ xem được kết quả của mình và đã duyệt

    require_patient_access(item.get('patient_id'))

    if user.get('vai_tro') == 'BENHNHAN':

        if item.get('patient_id') != user.get('patient_id'):

            return jsonify({'success': False, 'message': 'Bạn không có quyền xem kết quả này!'}), 403

        if not result_is_published(item):

            return jsonify({'success': False, 'message': 'Kết quả xét nghiệm đang được xử lý và chưa được bác sĩ phê duyệt!'}), 403



    return jsonify({'success': True, 'item': item})





# 9. CHỈNH SỬA VÀ QUẢN LÝ BỆNH ÁN ĐIỆN TỬ



@api_bp.route('/emr/detail/<int:record_id>', methods=['GET'])

@api_bp.route('/emr/detail', methods=['GET'])

@login_required

def get_emr_detail(record_id=None):

    """API xem chi tiết một phiếu khám bệnh án EMR."""

    target_id = record_id or request.args.get('record_id') or request.args.get('id') or request.args.get('ma_phieu')

    if not target_id:

        return jsonify({'success': False, 'message': 'Thiếu ID hoặc mã phiếu khám!'}), 400

    user = session.get('user', {})

    rec = MedicalRecordModel.get_examination_by_id(target_id)

    if not rec:

        return jsonify({'success': False, 'message': 'Không tìm thấy hồ sơ bệnh án!'}), 404





    require_patient_access(rec.get('benh_nhan_id'))

    return jsonify({'success': True, 'record': rec})



@api_bp.route('/emr/update', methods=['POST'])

@roles_required('BACSI')

def update_emr_record():

    """API bác sĩ chỉnh sửa hồ sơ bệnh án EMR (lưu vết kiểm toán trước/sau và lý do sửa)."""

    data = request.get_json() or {}

    record_id = data.get('record_id')

    diagnosis = data.get('diagnosis') or data.get('chan_doan_so_bo')

    icd = data.get('icd') or data.get('chan_doan_icd')

    treatment = data.get('treatment') or data.get('huong_dieu_tri')

    advice = data.get('advice') or data.get('loi_dan')

    reexam_date = data.get('reexam_date') or data.get('ngay_tai_kham')

    reexam_time = data.get('reexam_time') or data.get('gio_tai_kham') or '08:30'

    reason = data.get('reason') or data.get('ly_do_sua')



    if not record_id or not diagnosis or not treatment:

        return jsonify({'success': False, 'message': 'Vui lòng cung cấp ID phiếu khám, chẩn đoán và hướng điều trị!'}), 400

    if reexam_date and str(reexam_date).strip():
        from core.emr_workflow import validate_reexam_date
        ok_rx, err_rx = validate_reexam_date(reexam_date)
        if not ok_rx:
            return jsonify({"success": False, "message": err_rx}), 400




    user = session.get('user')

    doctor_id = user.get('bac_si_id')



    ok, msg = MedicalRecordModel.update_examination(

        record_id=record_id,

        doctor_id=doctor_id,

        diagnosis=diagnosis,

        icd=icd,

        treatment=treatment,

        advice=advice,

        reexam_date=reexam_date,

        reexam_time=reexam_time,

        reason=reason,

        audit_user=user

    )

    if ok:

        return jsonify({'success': True, 'message': msg})

    return jsonify({'success': False, 'message': msg}), 400



@api_bp.route('/emr/history/<int:record_id>', methods=['GET'])

@api_bp.route('/emr/history', methods=['GET'])

@roles_required('ADMIN', 'BACSI')

def get_emr_history(record_id=None):

    """API xem lịch sử chỉnh sửa hồ sơ bệnh án hoặc lịch sử khám của bệnh nhân."""

    target_rec = record_id or request.args.get('record_id') or request.args.get('id')

    patient_id = request.args.get('patient_id') or request.args.get('benh_nhan_id')

    

    if patient_id:

        patient_id = require_patient_access(patient_id)

        from models.patient_model import PatientModel

        history_records = PatientModel.get_patient_history(patient_id)

        return jsonify({'success': True, 'history': history_records, 'records': history_records})



    if not target_rec:

        return jsonify({'success': False, 'message': 'Thiếu ID phiếu khám hoặc ID bệnh nhân!'}), 400



    record = MedicalRecordModel.get_examination_by_id(target_rec)

    if not record:

        deny(404, 'Medical record not found')

    require_patient_access(record.get('benh_nhan_id'))

    from core.audit import AuditLogger

    logs = AuditLogger.get_logs(table_name='phieu_kham', row_id=target_rec)

    return jsonify({'success': True, 'history': logs})





# 10. QUẢN LÝ ĐƠN THUỐC VÀ QUÁ TRÌNH ĐIỀU TRỊ



@api_bp.route('/prescription/detail/<prescription_id>', methods=['GET'])

@login_required

def get_prescription_detail_api(prescription_id):

    """API xem chi tiết đơn thuốc."""

    user = session.get('user', {})

    dt = PharmacyModel.get_prescription_detail(prescription_id)

    if not dt:

        return jsonify({'success': False, 'message': 'Không tìm thấy đơn thuốc!'}), 404





    require_patient_access(dt.get('benh_nhan_id'))

    return jsonify({'success': True, 'prescription': dt})



@api_bp.route('/prescription/update', methods=['POST'])

@roles_required('BACSI')

def update_prescription_api():

    """API bác sĩ cập nhật đơn thuốc chưa cấp phát (chặn sửa đơn đã cấp thuốc)."""

    data = request.get_json() or {}

    prescription_id = data.get('prescription_id')

    medicines = data.get('medicines', [])

    advice = data.get('advice') or data.get('loi_dan')

    reason = data.get('reason') or data.get('ly_do_sua')



    if not prescription_id or not medicines:

        return jsonify({'success': False, 'message': 'Thiếu ID đơn thuốc hoặc danh mục thuốc cần kê!'}), 400



    user = session.get('user')

    ok, msg = PharmacyModel.update_prescription(prescription_id, medicines, advice=advice, reason=reason, audit_user=user)

    if ok:

        return jsonify({'success': True, 'message': msg})

    return jsonify({'success': False, 'message': msg}), 400



@api_bp.route('/prescription/cancel', methods=['POST'])

@roles_required('ADMIN', 'BACSI', 'DUOCSI')

def cancel_prescription_api():

    """API hủy/điều chỉnh đơn thuốc đã lưu (xử lý tồn kho an toàn và lưu vết kiểm toán)."""

    data = request.get_json() or {}

    prescription_id = data.get('prescription_id')

    reason = data.get('reason') or data.get('ly_do')

    restore_stock = data.get('restore_stock', True)



    if not prescription_id or not reason:

        return jsonify({'success': False, 'message': 'Vui lòng cung cấp ID đơn thuốc và lý do hủy/điều chỉnh!'}), 400



    user = session.get('user')

    ok, msg = PharmacyModel.cancel_or_adjust_prescription(prescription_id, reason=reason, restore_stock=restore_stock, audit_user=user)

    if ok:

        return jsonify({'success': True, 'message': msg})

    return jsonify({'success': False, 'message': msg}), 400



@api_bp.route('/prescription/history/<int:prescription_id>', methods=['GET'])

@roles_required('ADMIN', 'BACSI', 'DUOCSI')

def get_prescription_history(prescription_id):

    """API xem lịch sử chỉnh sửa / xuất dược đơn thuốc."""

    prescription = PharmacyModel.get_prescription_detail(prescription_id)

    if not prescription:

        deny(404, 'Prescription not found')

    require_patient_access(prescription.get('benh_nhan_id'))

    from core.audit import AuditLogger

    logs = AuditLogger.get_logs(table_name='don_thuoc', row_id=prescription_id)

    return jsonify({'success': True, 'history': logs})



@api_bp.route('/patient/prescriptions', methods=['GET'])

@login_required

def get_patient_prescriptions():

    """API bệnh nhân xem các đơn thuốc của chính mình (chỉ xem, không sửa)."""

    user = session.get('user', {})

    patient_id = require_own_patient(request.args.get('patient_id'))



    prescriptions = PharmacyModel.get_prescriptions_by_patient(patient_id)

    return jsonify({'success': True, 'prescriptions': prescriptions})





# ALIAS ROUTES — Frontend convenience paths (map to admin routes)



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

    for acc in data.get('accounts', []):
        acc.pop('password', None)
        acc.pop('mat_khau', None)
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





@api_bp.route('/lab/result/save-alias', methods=['POST'])

@roles_required('ADMIN', 'BACSI', 'KTV')

def lab_result_save_alias():

    """Alias đơn giản cho lưu kết quả xét nghiệm (dùng bởi lab.html JS)."""

    return save_lab_result()





@api_bp.route('/prescription/choose-buying-option', methods=['POST'])

@roles_required('BENHNHAN')

def choose_prescription_buying_option():

    """API xử lý lựa chọn nơi mua thuốc của bệnh nhân (Tự mua ngoài hoặc Mua tại bệnh viện)."""

    data = request.get_json() or {}

    dt_id = data.get('prescription_id') or data.get('don_thuoc_id')

    option = data.get('option', 'Mua tại bệnh viện')

    user = session.get('user', {})



    if not dt_id:

        return jsonify({'success': False, 'message': 'Thiếu mã đơn thuốc!'}), 400



    require_own_patient()

    prescription = PharmacyModel.get_prescription_detail(dt_id)

    if not prescription:

        deny(404, 'Prescription not found')

    require_own_patient(prescription.get('benh_nhan_id'))



    success, msg = PharmacyModel.choose_medicine_purchase_option(dt_id, option, audit_user=user)

    if success:

        return jsonify({'success': True, 'message': msg})

    return jsonify({'success': False, 'message': msg}), 400



@api_bp.route('/prescription/approve', methods=['POST'])

@api_bp.route('/prescriptions/<prescription_id>/approve', methods=['POST'])

@roles_required('ADMIN', 'LETAN', 'DUOCSI')

def approve_prescription_api(prescription_id=None):

    """API Tiếp tân hoặc Admin duyệt đơn thuốc mua tại bệnh viện, trừ kho và gửi thông báo đi lấy thuốc."""

    data = request.get_json() or {}

    dt_id = prescription_id or data.get('prescription_id') or data.get('don_thuoc_id') or data.get('ma_don')

    if not dt_id:

        return jsonify({'success': False, 'message': 'Thiếu mã đơn thuốc cần duyệt!'}), 400



    user = session.get('user', {})

    success, msg = PharmacyModel.approve_prescription(dt_id, reviewer_user=user)

    if success:

        return jsonify({'success': True, 'message': msg})

    return jsonify({'success': False, 'message': msg}), 400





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





# API QUẢN LÝ BẢO TRÌ HỆ THỐNG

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
    from models.appointment_model import AppointmentModel
    conn_ce = get_db()
    try:
        cur_ce = conn_ce.cursor()
        cur_ce.execute('SELECT benh_nhan_id, chuyen_khoa_id FROM lich_hen WHERE id = ?', (appt_id,))
        appt_row = cur_ce.fetchone()
    finally:
        conn_ce.close()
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

    from core.database import get_db

    user = session.get('user') or {}
    is_staff = bool(session.get('logged_in') and user.get('vai_tro') in ('ADMIN', 'LETAN', 'BACSI', 'DUOCSI', 'KTV'))

    conn = get_db()

    cursor = conn.cursor()

    cursor.execute('''

        SELECT pk.id, pk.ten_phong, pk.loai_phong, pk.vi_tri_tang,

               COALESCE(doc.ho_ten, N'Bác sĩ phụ trách') AS ten_bac_si,

               ck.ten_khoa

        FROM phong_kham pk

        LEFT JOIN chuyen_khoa ck ON pk.chuyen_khoa_id = ck.id

        OUTER APPLY (

            SELECT TOP 1 t.ho_ten

            FROM (

                SELECT bs.id AS sort_id, 0 AS prio, nv.ho_ten

                FROM lich_lam_viec llv

                JOIN bac_si bs ON llv.bac_si_id = bs.id

                JOIN nhan_vien nv ON bs.nhan_vien_id = nv.id

                WHERE llv.phong_kham_id = pk.id

                  AND CAST(llv.ngay_lam AS DATE) = CAST(GETDATE() AS DATE)

                  AND llv.trang_thai = 1

                  AND (llv.trang_thai_duyet IS NULL OR llv.trang_thai_duyet IN (N'DA_DUYET', N'Đã duyệt'))

                UNION ALL

                SELECT bs.id AS sort_id, 1 AS prio, nv.ho_ten

                FROM bac_si bs

                JOIN nhan_vien nv ON bs.nhan_vien_id = nv.id

                WHERE bs.phong_kham_chinh_id = pk.id AND nv.trang_thai = 1

            ) t

            ORDER BY t.prio ASC, t.sort_id ASC

        ) doc

        WHERE pk.trang_thai = 1

        ORDER BY pk.ten_phong ASC

    ''')

    rooms = [dict(r) for r in cursor.fetchall()]



    cursor.execute('''

        SELECT lh.id, lh.stt_ngay, lh.trang_thai, lh.phong_kham_id, lh.gio_hen, lh.da_goi_kham,

               lh.thoi_gian_goi, bn.ho_ten AS ten_benh_nhan, bn.ma_benh_nhan

        FROM lich_hen lh

        JOIN benh_nhan bn ON lh.benh_nhan_id = bn.id

        WHERE CAST(lh.ngay_hen AS DATE) = CAST(GETDATE() AS DATE)

          AND lh.trang_thai NOT IN (N'Đã hủy', N'Hủy')

        ORDER BY lh.stt_ngay ASC, lh.gio_hen ASC

    ''')

    appts = [dict(r) for r in cursor.fetchall()]

    conn.close()

    if not is_staff:
        for a in appts:
            stt_label = a.get('stt_ngay') or a.get('id')
            a['ten_benh_nhan'] = f"Bệnh nhân #{stt_label}"
            a['ma_benh_nhan'] = ''



    room_map = {}

    for rm in rooms:

        rid = rm['id']

        room_appts = [a for a in appts if a.get('phong_kham_id') == rid]

        current_appt = next((a for a in room_appts if a['trang_thai'] == 'Đang khám' or a.get('da_goi_kham') == 1), None)

        waiting = [a for a in room_appts if a['trang_thai'] in ['Đã tiếp nhận', 'Đã duyệt', 'Đã xác nhận', 'Chờ khám', 'Chờ tiếp nhận'] and a != current_appt]

        room_map[rid] = {

            'room': rm,

            'current': current_appt,

            'waiting': waiting[:3],

            'total_waiting': len(waiting)

        }



    return jsonify({'success': True, 'data': room_map})


@api_bp.route('/emr/suggest-next-slot', methods=['GET'])
@roles_required('ADMIN', 'BACSI', 'LETAN')
def emr_suggest_next_slot():
    """Gợi ý khung giờ trống kế tiếp (+30 phút sau ca khám hiện tại) để tạo lịch hẹn chuyển khoa."""
    from datetime import datetime, timedelta
    dept_id = request.args.get('chuyen_khoa_id', type=int)
    ngay_hen = (request.args.get('ngay_hen') or datetime.now().strftime('%Y-%m-%d')).strip()
    current_time_str = (request.args.get('current_time') or '').strip()
    doctor_id = request.args.get('doctor_id', type=int)
    patient_id = request.args.get('patient_id', type=int)

    if not dept_id:
        return jsonify({'success': False, 'message': 'Thiếu mã chuyên khoa đích!'}), 400

    now = datetime.now()
    today_iso = now.strftime('%Y-%m-%d')

    # Mốc thời gian hiện tại của ca khám để tính +30 phút
    base_dt = now
    if current_time_str:
        try:
            hh, mm = map(int, current_time_str[:5].split(':'))
            base_dt = now.replace(hour=hh, minute=mm, second=0, microsecond=0)
        except Exception:
            base_dt = now
    if ngay_hen == today_iso and base_dt < now:
        base_dt = now

    target_30m = (base_dt + timedelta(minutes=30)).strftime('%H:%M')

    # Danh sách các khung giờ chuẩn của 3 ca làm việc (mỗi slot cách nhau 30 phút)
    standard_slots = [
        ('07:00', 1), ('07:30', 1), ('08:00', 1), ('08:30', 1),
        ('09:00', 1), ('09:30', 1), ('10:00', 1), ('10:30', 1), ('11:00', 1),
        ('13:30', 2), ('14:00', 2), ('14:30', 2), ('15:00', 2),
        ('15:30', 2), ('16:00', 2), ('16:30', 2),
        ('17:30', 3), ('18:00', 3), ('18:30', 3), ('19:00', 3), ('19:30', 3), ('20:00', 3)
    ]

    conn = get_db()
    cursor = conn.cursor()

    # Lấy ca trực đã duyệt trong ngày của chuyên khoa đích
    cursor.execute('''
        SELECT llv.bac_si_id, llv.ca_lam, llv.so_luong_kham_toi_da, llv.so_luong_da_dang_ky,
               nv.ho_ten AS ten_bac_si, bs.hoc_vi, pk.ten_phong
        FROM lich_lam_viec llv
        JOIN bac_si bs ON llv.bac_si_id = bs.id
        JOIN nhan_vien nv ON bs.nhan_vien_id = nv.id
        LEFT JOIN phong_kham pk ON llv.phong_kham_id = pk.id
        WHERE bs.chuyen_khoa_id = ?
          AND llv.ngay_lam = ?
          AND llv.trang_thai_duyet = 'DA_DUYET'
          AND (llv.trang_thai = 1 OR llv.trang_thai IS NULL)
    ''', (dept_id, ngay_hen))
    shifts = [dict(r) for r in cursor.fetchall()]

    # Lấy danh sách bác sĩ thuộc chuyên khoa đó (dùng cho dropdown)
    cursor.execute('''
        SELECT bs.id, nv.ho_ten, bs.hoc_vi, pk.ten_phong
        FROM bac_si bs
        JOIN nhan_vien nv ON bs.nhan_vien_id = nv.id
        LEFT JOIN phong_kham pk ON bs.phong_kham_chinh_id = pk.id
        WHERE bs.chuyen_khoa_id = ? AND nv.trang_thai = 1
        ORDER BY bs.id ASC
    ''', (dept_id,))
    dept_doctors = [dict(r) for r in cursor.fetchall()]

    # Lấy các lịch hẹn đã đặt trong ngày của khoa này hoặc của chính bệnh nhân này
    cursor.execute('''
        SELECT gio_hen, bac_si_id, benh_nhan_id
        FROM lich_hen
        WHERE ngay_hen = ?
          AND trang_thai NOT IN (N'Đã hủy', N'Hủy', 'cancelled')
          AND (chuyen_khoa_id = ? OR (? IS NOT NULL AND benh_nhan_id = ?))
    ''', (ngay_hen, dept_id, patient_id, patient_id))
    booked = [dict(r) for r in cursor.fetchall()]
    conn.close()

    def _to_min(hhmm):
        try:
            parts = str(hhmm or '').strip()[:5].split(':')
            return int(parts[0]) * 60 + int(parts[1])
        except Exception:
            return None

    booked_doc_mins = {}
    patient_booked_mins = []
    for b in booked:
        b_min = _to_min(b.get('gio_hen'))
        if b_min is None:
            continue
        if b.get('bac_si_id'):
            booked_doc_mins.setdefault(b['bac_si_id'], []).append(b_min)
        if patient_id and b.get('benh_nhan_id') == patient_id:
            patient_booked_mins.append(b_min)

    shift_docs_by_ca = {1: [], 2: [], 3: []}
    for s in shifts:
        if doctor_id and s['bac_si_id'] != doctor_id:
            continue
        shift_docs_by_ca.setdefault(s['ca_lam'], []).append(s['bac_si_id'])

    available_slots = []
    min_time_allowed = target_30m if (ngay_hen == today_iso or current_time_str) else '07:00'

    for slot_time, ca in standard_slots:
        if ngay_hen == today_iso and slot_time <= now.strftime('%H:%M'):
            continue
        s_min = _to_min(slot_time)
        if s_min is not None and any(abs(bm - s_min) < 30 for bm in patient_booked_mins):
            continue
        # Kiểm tra có bác sĩ trực rảnh khung 30 phút (1 bác sĩ / 1 bệnh nhân / khung 30 phút)
        docs_in_ca = shift_docs_by_ca.get(ca, [])
        free_docs = [
            did for did in docs_in_ca
            if not any(abs(bm - s_min) < 30 for bm in booked_doc_mins.get(did, []))
        ]
        if not free_docs:
            continue
        available_slots.append({
            'time': slot_time,
            'ca_lam': ca,
            'free_doctor_ids': free_docs,
            'is_after_30m': slot_time >= min_time_allowed
        })

    # Chọn khung giờ gợi ý đầu tiên >= +30 phút (hoặc slot trống sớm nhất nếu sau đó đã hết)
    suggested_slot = next((sl for sl in available_slots if sl['time'] >= min_time_allowed), None)
    is_next_30m = False
    if suggested_slot:
        # Coi là ca +30p nếu cách base_dt từ 25 đến 60 phút
        try:
            sh, sm = map(int, suggested_slot['time'].split(':'))
            s_dt = base_dt.replace(hour=sh, minute=sm, second=0, microsecond=0)
            diff_min = (s_dt - base_dt).total_seconds() / 60.0
            is_next_30m = (20 <= diff_min <= 60)
        except Exception:
            is_next_30m = False
    elif available_slots:
        suggested_slot = available_slots[0]

    suggested_time = suggested_slot['time'] if suggested_slot else ''
    reason = ''
    if suggested_time:
        if is_next_30m:
            reason = f"Ca kế tiếp lúc {suggested_time} (sau 30 phút) đang trống và sẵn sàng tiếp nhận."
        else:
            reason = f"Khung giờ trống gần nhất khả dụng là {suggested_time}."
    else:
        reason = f"Ngày {ngay_hen} đã hết khung giờ trống cho chuyên khoa này. Vui lòng chọn ngày tiếp theo."

    return jsonify({
        'success': True,
        'ngay_hen': ngay_hen,
        'suggested_time': suggested_time,
        'is_next_30m': is_next_30m,
        'reason': reason,
        'available_slots': available_slots,
        'doctors': dept_doctors
    })


