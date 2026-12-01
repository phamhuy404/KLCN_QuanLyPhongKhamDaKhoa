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

    shifts, dept_doctors, booked = ScheduleModel.get_emr_next_slot_context(dept_id, ngay_hen, patient_id=patient_id)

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
