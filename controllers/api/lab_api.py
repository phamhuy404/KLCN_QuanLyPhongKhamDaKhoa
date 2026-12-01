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


@api_bp.route('/lab/result/save-alias', methods=['POST'])

@roles_required('ADMIN', 'BACSI', 'KTV')

def lab_result_save_alias():

    """Alias đơn giản cho lưu kết quả xét nghiệm (dùng bởi lab.html JS)."""

    return save_lab_result()
