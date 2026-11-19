"""Clinical values stay unknown until recorded; lab results require approval."""
from flask import has_request_context, session, g
from jinja2 import Undefined


def clinical_value(value):
    return None if value is None or isinstance(value, str) and not value.strip() else value


def result_is_published(result):
    status = str(result.get('trang_thai') or '').strip()
    return status in ('Đã duyệt', 'DA_DUYET', 'Đã hoàn thành', 'Hoàn thành')


def patient_request():
    return has_request_context() and (getattr(g, 'authenticated_user', None) or session.get('user', {})).get('vai_tro') == 'BENHNHAN'


def published_results(results):
    return [result for result in results if result_is_published(result)]


def display_clinical(value, placeholder='Chưa có dữ liệu'):
    return placeholder if isinstance(value, Undefined) or clinical_value(value) is None else value


def infer_service_room_code(service):
    """Map a paraclinical service to its standard KTV room code."""
    if not isinstance(service, dict):
        return None
    code = str(service.get('ma_dich_vu') or '').upper()
    name = str(service.get('ten_dich_vu') or '').lower()
    stype = str(service.get('loai_dich_vu') or '').strip()
    dept = service.get('dich_vu_chuyen_khoa_id') or service.get('chuyen_khoa_id')

    if dept == 8 or not dept:
        if 'NUOCTIEU' in code or 'VI_SINH' in code or 'nước tiểu' in name or 'vi sinh' in name:
            return 'CLS_VS01'
        if 'XQUANG' in code or 'x-quang' in name or 'x quang' in name:
            return 'CLS_XQ01'
        if 'SIEU_AM' in code or '_SA_' in code or 'siêu âm' in name:
            return 'CLS_SA01'
        if 'ECG' in code or 'DIEN_TIM' in code or stype == 'Thăm dò chức năng':
            return 'CLS_TD01'
        if stype == 'Xét nghiệm' or code.startswith('DV_XN_'):
            return 'CLS_XN01'
    return None
