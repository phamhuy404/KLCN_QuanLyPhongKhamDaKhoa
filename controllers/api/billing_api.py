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
