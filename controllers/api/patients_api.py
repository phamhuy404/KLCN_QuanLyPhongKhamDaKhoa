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
