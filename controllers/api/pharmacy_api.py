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
