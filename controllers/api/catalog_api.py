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


@api_bp.route('/catalog/specialties/add-templates', methods=['POST'])

@roles_required('ADMIN')

def add_specialty_templates_api():

    from core.specialty_catalog import add_specialty_templates

    count = add_specialty_templates()

    return jsonify(success=True, message=f'Đã bổ sung {count} khoa. Hãy bố trí bác sĩ, phòng và bật hoạt động trước khi nhận đặt lịch.')


@api_bp.route('/catalogs/<name>', methods=['GET'])

def get_catalog(name):

    """API lấy danh mục chuẩn theo tên (nhom_mau, di_ung, tien_su_benh)."""

    from core.catalog import get_all_catalogs

    all_catalogs = get_all_catalogs()

    items = all_catalogs.get(name, [])

    return jsonify({'success': True, 'catalog': name, 'items': items})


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
