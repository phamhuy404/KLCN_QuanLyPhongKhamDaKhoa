from flask import Blueprint, session
from core.security import require_patient_access, positive_id, deny
from models.medical_record_model import MedicalRecordModel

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
