from controllers.api.blueprint import api_bp, _require_doctor_department, _enforce_lab_item_scope

from controllers.api import appointments_api  # noqa: F401
from controllers.api import patients_api  # noqa: F401
from controllers.api import emr_api  # noqa: F401
from controllers.api import lab_api  # noqa: F401
from controllers.api import pharmacy_api  # noqa: F401
from controllers.api import billing_api  # noqa: F401
from controllers.api import catalog_api  # noqa: F401
from controllers.api import staff_schedule_api  # noqa: F401
from controllers.api import admin_system_api  # noqa: F401

__all__ = ['api_bp', '_require_doctor_department', '_enforce_lab_item_scope']
