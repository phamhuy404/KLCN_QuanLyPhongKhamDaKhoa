"""Facade tương thích ngược cho api_bp sau khi tách sang package controllers/api/."""
from controllers.api import api_bp, _require_doctor_department, _enforce_lab_item_scope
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

__all__ = [
    'api_bp',
    '_require_doctor_department',
    '_enforce_lab_item_scope',
    'UserModel',
    'PatientModel',
    'AppointmentModel',
    'MedicalRecordModel',
    'PharmacyModel',
    'BillingModel',
    'ClinicModel',
    'ScheduleModel',
    'NotificationModel',
    'FeedbackModel',
    'BackupModel',
    'SystemSettingModel',
]
