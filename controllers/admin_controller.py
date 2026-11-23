from datetime import datetime, date, timedelta

from flask import Blueprint, render_template, request, abort, jsonify, redirect, url_for, session, flash

from core.security import (login_required, roles_required, require_patient_access, visible_patients,

                           filter_patient_records, filter_department_records, filter_lab_orders_for_user,

                           positive_id)

from models.patient_model import PatientModel

from models.appointment_model import AppointmentModel

from models.medical_record_model import MedicalRecordModel

from models.pharmacy_model import PharmacyModel

from models.billing_model import BillingModel

from models.clinic_model import ClinicModel

from models.user_model import UserModel

from core.database import get_db

admin_bp = Blueprint('admin', __name__, url_prefix='/admin')





@admin_bp.route('/billing/<int:invoice_id>/preview')

@roles_required('ADMIN', 'LETAN', 'BACSI', 'DUOCSI')

def invoice_preview(invoice_id):

    invoice = BillingModel.get_invoice(invoice_id)

    if not invoice:

        abort(404)

    require_patient_access(invoice['benh_nhan_id'])

    return render_template('invoice_preview.html', invoice=invoice)





@admin_bp.before_request

@roles_required('ADMIN', 'BACSI', 'LETAN', 'DUOCSI', 'KTV')



def admin_access_guard():

    """Bảo vệ phân hệ quản trị: Chỉ cho phép nhân viên y tế và admin truy cập, bắt buộc bác sĩ hoàn thiện hồ sơ."""

    user = session.get('user')

    if user and user.get('vai_tro') == 'BACSI':

        if user.get('da_hoan_thien_ho_so') == 0:

            if request.endpoint and request.endpoint not in ['admin.doctor_complete_profile', 'auth.logout', 'static']:

                return redirect(url_for('admin.doctor_complete_profile'))



@admin_bp.route('/')



@admin_bp.route('/dashboard')



def dashboard():

    """Bảng điều khiển quản trị tổng quan theo phạm vi vai trò."""

    from models.schedule_model import ScheduleModel

    curr_user = session.get('user', {})

    role = curr_user.get('vai_tro')

    dept_id = positive_id(curr_user.get('chuyen_khoa_id'))

    if role == 'BACSI':

        stats = ClinicModel.get_dashboard_stats(dept_id=dept_id) if dept_id else {

            'total_patients': 0, 'today_receptions': 0, 'waiting_appointments': 0,

            'completed_today': 0, 'total_revenue': 0, 'today_revenue': 0

        }

        patients = visible_patients()

        appointments = AppointmentModel.get_all(chuyen_khoa_id=dept_id) if dept_id else []

        rooms = [r for r in ClinicModel.get_all_rooms(active_only=True) if positive_id(r.get('chuyen_khoa_id')) == dept_id] if dept_id else []

    elif role in ('KTV', 'DUOCSI'):

        stats = ClinicModel.get_dashboard_stats()

        stats['total_revenue'] = 0

        stats['today_revenue'] = 0

        patients = visible_patients()

        appointments = []

        user_room_id = positive_id(curr_user.get('phong_kham_id'))

        rooms = [r for r in ClinicModel.get_all_rooms(active_only=True) if user_room_id and positive_id(r.get('id')) == user_room_id]

    else:

        stats = ClinicModel.get_dashboard_stats()

        patients = visible_patients()

        appointments = filter_patient_records(AppointmentModel.get_all())

        rooms = ClinicModel.get_all_rooms(active_only=True)

    week_bounds = ScheduleModel.get_week_bounds()

    w1_start, w1_end = week_bounds['next_week_1']

    next_week_label = f"{w1_start.strftime('%d/%m/%Y')} - {w1_end.strftime('%d/%m/%Y')}"

    has_next_week_shift = ScheduleModel.has_user_shift_in_range(curr_user, str(w1_start), str(w1_end))

    no_next_week_schedule = (not has_next_week_shift) if role != 'BENHNHAN' else False

    return render_template(

        'admin/dashboard.html',

        active_page='admin_dashboard',

        stats=stats,

        patients=patients,

        appointments=appointments,

        rooms=rooms,

        no_next_week_schedule=no_next_week_schedule,

        next_week_label=next_week_label

    )



@admin_bp.route('/patients')

@roles_required('ADMIN', 'BACSI', 'LETAN')

def patients():

    patients_list = visible_patients()

    return render_template('admin/patients.html', active_page='admin_patients', patients=patients_list)



@admin_bp.route('/patients/<int:patient_id>')

@admin_bp.route('/patient_details/<int:patient_id>')

@admin_bp.route('/patient-details/<int:patient_id>')

@admin_bp.route('/patient_detail/<int:patient_id>')

@roles_required('ADMIN', 'BACSI', 'LETAN')

def patient_detail(patient_id):

    """Xem hồ sơ bệnh án 360 độ của một bệnh nhân."""

    patient_id = require_patient_access(patient_id)

    patient = PatientModel.get_by_id(patient_id)

    if not patient:

        abort(404)

    return render_template('admin/patient_detail.html', active_page='admin_patients', patient=patient)



@admin_bp.route('/patient_details')

@admin_bp.route('/patient-details')

@roles_required('ADMIN', 'BACSI', 'LETAN')

def patient_details_default():

    patient_id = request.args.get('id')

    if patient_id is not None:

        patient_id = require_patient_access(patient_id)

    else:

        patients_list = visible_patients()

        if not patients_list:

            abort(404)

        patient_id = patients_list[0]['id']

    return patient_detail(patient_id)



@admin_bp.route('/appointments')

@roles_required('ADMIN', 'BACSI', 'LETAN')

def appointments():

    """Quản lý tiếp nhận và phân bổ lịch hẹn khám theo phân quyền."""

    curr_user = session.get('user', {})

    user_role = curr_user.get('vai_tro')

    dept_id = curr_user.get('chuyen_khoa_id') if user_role == 'BACSI' else None

    if user_role == 'BACSI' and dept_id:

        appointments_list = AppointmentModel.get_all(chuyen_khoa_id=dept_id)

        doctors = UserModel.get_all_doctors(chuyen_khoa_id=dept_id)

        departments = [d for d in ClinicModel.get_all_departments() if d.get('id') == dept_id]

        exam_services = [s for s in ClinicModel.get_exam_services(active_only=True) if s.get('chuyen_khoa_id') == dept_id]

    else:

        appointments_list = filter_patient_records(AppointmentModel.get_all())

        doctors = UserModel.get_all_doctors()

        departments = ClinicModel.get_all_departments()

        exam_services = ClinicModel.get_exam_services(active_only=True)

    patients_list = visible_patients()

    return render_template('admin/appointments.html', active_page='admin_appointments', appointments=appointments_list, patients=patients_list, doctors=doctors, departments=departments, exam_services=exam_services)



@admin_bp.route('/reception')

@roles_required('ADMIN', 'LETAN')

def reception():

    """Phân hệ tiếp đón lễ tân, check-in và đăng ký người bệnh mới."""

    patients_list = visible_patients()

    appointments_list = filter_patient_records(AppointmentModel.get_all())

    departments = ClinicModel.get_all_departments()

    today_str = date.today().isoformat()

    today_appointments = [a for a in appointments_list if str(a.get('ngay_hen') or '')[:10] == today_str]

    stats = {

        'tong_benh_nhan': len(patients_list),

        'tong_hom_nay': len(today_appointments),

        'dang_cho': len([a for a in today_appointments if a.get('trang_thai') in ['Chờ tiếp nhận', 'Đã tiếp nhận', 'Chờ xác nhận', 'Chờ xét duyệt', 'Chờ duyệt', 'Đã duyệt', 'Đã xác nhận']]),

        'dang_kham': len([a for a in today_appointments if a.get('trang_thai') == 'Đang khám']),

        'da_kham': len([a for a in today_appointments if a.get('trang_thai') in ['Đã khám', 'Hoàn thành', 'Đã hoàn thành']])

    }

    rooms = ClinicModel.get_all_rooms(active_only=True)

    exam_services = ClinicModel.get_exam_services(active_only=True)

    doctors = UserModel.get_all_doctors()

    return render_template('admin/reception.html', active_page='admin_reception', patients=patients_list, appointments=appointments_list, departments=departments, rooms=rooms, exam_services=exam_services, doctors=doctors, stats=stats)



@admin_bp.route('/kiosk')

def kiosk():

    """Màn hình sảnh TV Kiosk Display hiển thị số thứ tự và phân luồng phòng khám thời gian thực."""

    rooms = ClinicModel.get_all_rooms(active_only=True)

    return render_template('admin/kiosk.html', rooms=rooms)



@admin_bp.route('/emr')

@roles_required('ADMIN', 'BACSI')

def emr():
    """Phân hệ bác sĩ: Bệnh án điện tử EMR, chẩn đoán ICD và ra y lệnh."""
    curr_user = session.get('user', {})
    user_role = curr_user.get('vai_tro')
    doc_id = curr_user.get('bac_si_id')
    current_doctor_dept_id = curr_user.get('chuyen_khoa_id') if user_role == 'BACSI' else None
    if user_role == 'BACSI' and not current_doctor_dept_id and doc_id:
        from core.database import get_db
        conn_d = get_db()
        cur_d = conn_d.cursor()
        cur_d.execute('SELECT chuyen_khoa_id FROM bac_si WHERE id = ?', (doc_id,))
        row_d = cur_d.fetchone()
        if row_d and row_d['chuyen_khoa_id']:
            current_doctor_dept_id = row_d['chuyen_khoa_id']
        conn_d.close()

    all_patients = visible_patients(include_history=True)
    # Bác sĩ chỉ xem bệnh nhân thuộc phụ trách (có lịch hẹn hoặc từng khám)
    if user_role == 'BACSI' and doc_id:
        from core.database import get_db
        conn = get_db()
        cursor = conn.cursor()
        cursor.execute('''
            SELECT DISTINCT benh_nhan_id
            FROM lich_hen
            WHERE (bac_si_id = ? OR phong_kham_id IN (SELECT phong_kham_chinh_id FROM bac_si WHERE id = ?))
              AND CAST(ngay_hen AS DATE) = CAST(GETDATE() AS DATE)
              AND trang_thai IN (N'Đã tiếp nhận', N'Đã duyệt', N'Đã xác nhận', N'Đang khám', N'Chờ kết quả CLS')
        ''', (doc_id, doc_id))
        queue_ids = {r['benh_nhan_id'] for r in cursor.fetchall()}

        cursor.execute('''
            SELECT DISTINCT benh_nhan_id FROM lich_hen WHERE bac_si_id = ?
            UNION
            SELECT DISTINCT benh_nhan_id FROM phieu_kham WHERE bac_si_id = ?
        ''', (doc_id, doc_id))
        all_doc_patient_ids = {r['benh_nhan_id'] for r in cursor.fetchall()}
        conn.close()

        queue_patients = [p for p in all_patients if p['id'] in queue_ids]
        doc_other_patients = [p for p in all_patients if p['id'] in (all_doc_patient_ids - queue_ids)]
        patients_list = queue_patients + doc_other_patients
    else:
        patients_list = all_patients

    if user_role == 'BACSI' and current_doctor_dept_id:
        all_appts = AppointmentModel.get_all(chuyen_khoa_id=current_doctor_dept_id)
    else:
        all_appts = filter_patient_records(AppointmentModel.get_all())
    from datetime import datetime
    today_iso = datetime.now().strftime('%Y-%m-%d')
    patient_appts = {}
    for a in all_appts:
        pid = a.get('benh_nhan_id')
        if not pid:
            continue
        if pid not in patient_appts:
            patient_appts[pid] = a
        else:
            if str(a.get('ngay_hen'))[:10] == today_iso:
                patient_appts[pid] = a

    for p in patients_list:
        appt = patient_appts.get(p['id'])
        if appt:
            app_date_str = str(appt.get('ngay_hen') or '')[:10]
            p['is_today'] = (app_date_str == today_iso)
            p['appointment_date'] = app_date_str
            try:
                p['appointment_date_fmt'] = datetime.strptime(app_date_str, '%Y-%m-%d').strftime('%d/%m/%Y')
            except Exception:
                p['appointment_date_fmt'] = app_date_str
            p['appointment_time'] = str(appt.get('gio_hen') or '')[:5]
            p['appointment_id'] = appt.get('id')
            p['appointment_status'] = appt.get('trang_thai_hien_thi') or appt.get('trang_thai')
            p['is_unavailable'] = appt.get('is_unavailable', False)
            p['can_call_early'] = appt.get('can_call_early', False)
            p['chuyen_khoa_id'] = appt.get('chuyen_khoa_id') or current_doctor_dept_id
        else:
            p['is_today'] = False
            p['appointment_date'] = ''
            p['appointment_date_fmt'] = ''
            p['appointment_time'] = ''
            p['appointment_id'] = None
            p['appointment_status'] = ''
            p['is_unavailable'] = False
            p['can_call_early'] = False
            p['chuyen_khoa_id'] = current_doctor_dept_id

    medicines = PharmacyModel.get_all_medicines()
    all_services = ClinicModel.get_all_services(active_only=True)
    all_departments = ClinicModel.get_all_departments(active_only=True)

    # Trong phien kham EMR chi cho phep chi dinh ky thuat CLS va thu thuat phat sinh cua khoa hien tai + Khoa CLS (8),
    # khong hien cac goi kham ban dau ('Kham benh', 'Kham chuyen khoa') hay ky thuat cua khoa khac.
    exam_types = {'Khám bệnh', 'Khám chuyên khoa'}
    exam_services = [s for s in all_services if s.get('loai_dich_vu') in exam_types]
    if user_role == 'BACSI' and current_doctor_dept_id:
        allowed_depts = {int(current_doctor_dept_id), 8}
        services = [
            s for s in all_services
            if s.get('loai_dich_vu') not in exam_types
            and s.get('chuyen_khoa_id') in allowed_depts
        ]
    else:
        services = [s for s in all_services if s.get('loai_dich_vu') not in exam_types]

    svc_dept_ids = {s.get('chuyen_khoa_id') for s in services if s.get('chuyen_khoa_id')}
    departments = [d for d in all_departments if d.get('id') in svc_dept_ids]

    doctors = UserModel.get_all_doctors()
    from core.catalog import get_all_catalogs
    from core.database import get_db
    catalogs = get_all_catalogs()
    conn_ktv = get_db()
    cur_ktv = conn_ktv.cursor()
    ktv_sql = '''
        SELECT nv.id, nv.ho_ten, nv.chuyen_mon, nv.chuyen_khoa_id, nv.phong_kham_id, pk.ten_phong, pk.ma_phong
        FROM nhan_vien nv
        JOIN tai_khoan tk ON nv.tai_khoan_id = tk.id
        LEFT JOIN phong_kham pk ON nv.phong_kham_id = pk.id
        WHERE tk.vai_tro_id = 5 AND nv.trang_thai = 1
    '''
    ktv_params = ()
    if user_role == 'BACSI' and current_doctor_dept_id:
        ktv_sql += ' AND nv.chuyen_khoa_id IN (?, 8)'
        ktv_params = (int(current_doctor_dept_id),)
    ktv_sql += ' ORDER BY pk.ma_phong ASC, nv.ho_ten ASC'
    cur_ktv.execute(ktv_sql, ktv_params)
    ktv_list = [dict(r) for r in cur_ktv.fetchall()]
    conn_ktv.close()
    all_emr_rooms = ClinicModel.get_all_rooms(active_only=True)
    emr_rooms = [
        r for r in all_emr_rooms
        if positive_id(r.get('chuyen_khoa_id')) == positive_id(current_doctor_dept_id)
    ] if (user_role == 'BACSI' and current_doctor_dept_id) else all_emr_rooms
    return render_template(
        'admin/emr.html',
        active_page='admin_emr',
        patients=patients_list,
        medicines=medicines,
        services=services,
        departments=departments,
        all_departments=all_departments,
        exam_services=exam_services,
        doctors=doctors,
        catalogs=catalogs,
        ktv_list=ktv_list,
        emr_appointments=all_appts,
        emr_rooms=emr_rooms,
        current_doctor_dept_id=current_doctor_dept_id
    )



@admin_bp.route('/lab')

@roles_required('ADMIN', 'KTV', 'BACSI')

def lab():

    """Phân hệ kỹ thuật viên: Thực hiện xét nghiệm và chẩn đoán hình ảnh."""

    curr_user = session.get('user', {})

    patients_list = visible_patients()

    services = ClinicModel.get_all_services(active_only=True)

    departments = ClinicModel.get_all_departments(active_only=True)

    raw_orders = MedicalRecordModel.get_all_lab_orders()

    lab_orders = filter_lab_orders_for_user(raw_orders, curr_user)

    stats = {

        'cho_thuc_hien': len([o for o in lab_orders if o.get('trang_thai') == 'Chờ thực hiện']),

        'dang_thuc_hien': len([o for o in lab_orders if o.get('trang_thai') in ('Đang thực hiện', 'Chờ duyệt')]),

        'da_hoan_thanh': len([o for o in lab_orders if o.get('trang_thai') in ('Đã duyệt', 'DA_DUYET', 'Đã hoàn thành')]),

        'tong_chi_dinh': len(lab_orders)

    }

    return render_template(

        'admin/lab.html',

        active_page='admin_lab',

        patients=patients_list,

        services=services,

        departments=departments,

        lab_orders=lab_orders,

        stats=stats,

        current_room_name=curr_user.get('ten_phong') or '',

        current_room_code=curr_user.get('ma_phong') or ''

    )



@admin_bp.route('/pharmacy')

@roles_required('ADMIN', 'DUOCSI')

def pharmacy():

    """Phân hệ dược sĩ: Quản lý kho dược và xuất cấp thuốc theo đơn."""

    medicines = PharmacyModel.get_all_medicines()

    prescriptions = filter_patient_records(MedicalRecordModel.get_all_prescriptions(), key='patient_id')

    pending_dispense_statuses = {
        'Chờ duyệt',
        'Đã duyệt đơn thuốc, vui lòng thanh toán hóa đơn và nhận thuốc tại quầy',
        'Đã duyệt thành công, xuống chỗ bán thuốc để lấy',
        'Chờ nhận thuốc',
        'Chưa nhận thuốc',
        'Chờ phát'
    }

    stats = {

        'tong_thuoc': len(medicines),

        'sap_het_hang': len([m for m in medicines if (m.get('so_luong_ton') or 0) < 25]),

        'can_han_dung': 0,

        'cho_phat': len([p for p in prescriptions if p.get('trang_thai') in pending_dispense_statuses])

    }

    stock_movements = PharmacyModel.get_stock_movements()

    return render_template('admin/pharmacy.html', active_page='admin_pharmacy', medicines=medicines, prescriptions=prescriptions, stats=stats, stock_movements=stock_movements)



@admin_bp.route('/billing')

@roles_required('ADMIN', 'LETAN')

def billing():

    """Phân hệ thu ngân: Viện phí, chi trả BHYT và xuất hóa đơn điện tử."""

    invoices = filter_patient_records(BillingModel.get_all())

    # Tính toán toàn bộ biến số thống kê tài chính trực tiếp tại BackEnd

    stats = {

        'tong_doanh_thu': sum(float(inv.get('tong_tien') or 0) for inv in invoices if inv.get('trang_thai') == 'Đã thanh toán'),

        'tong_bhyt': sum(float(inv.get('tien_bhyt_chi_tra') or inv.get('tien_bhyt') or 0) for inv in invoices if inv.get('trang_thai') == 'Đã thanh toán'),

        'thuc_thu': sum(float(inv.get('thanh_tien') or 0) for inv in invoices if inv.get('trang_thai') == 'Đã thanh toán'),

        'so_hoa_don_cho': len([inv for inv in invoices if inv.get('trang_thai') == 'Chưa thanh toán']),

        'tong_hoa_don': len(invoices)

    }

    patients_list = visible_patients()

    return render_template('admin/billing.html', active_page='admin_billing', invoices=invoices, stats=stats, patients=patients_list)



@admin_bp.route('/reports')

@roles_required('ADMIN')

def reports():

    """Báo cáo thống kê doanh thu, lưu lượng bệnh nhân và hiệu suất phòng khám."""

    timeframe = request.args.get('range', 'all')

    stats = ClinicModel.get_dashboard_stats()

    report_stats = ClinicModel.get_report_stats(timeframe=timeframe)

    return render_template('admin/reports.html', active_page='admin_reports', stats=stats, report_stats=report_stats, selected_range=timeframe)



@admin_bp.route('/catalogs')

@roles_required('ADMIN')

def catalogs():

    """Quản lý danh mục y tế: Chuyên khoa, Phòng khám vật lý, Dịch vụ kỹ thuật."""

    departments = ClinicModel.get_all_departments(active_only=False)

    rooms = ClinicModel.get_all_rooms(active_only=False)

    services = ClinicModel.get_all_services(active_only=False)

    return render_template('admin/catalogs.html', active_page='admin_catalogs', departments=departments, rooms=rooms, services=services)



@admin_bp.route('/staff')

@roles_required('ADMIN', 'BACSI', 'LETAN', 'DUOCSI', 'KTV')

def staff():

    """Quản lý nhân sự y tế, bác sĩ chuyên khoa và lịch làm việc / phân ca trực."""

    from models.schedule_model import ScheduleModel

    curr_user = session.get('user', {})

    if curr_user.get('id'):

        profile = UserModel.get_staff_profile(curr_user['id'])

        if profile:

            for k, v in profile.items():

                if v is not None:

                    curr_user[k] = v

            if profile.get('phong_kham_id') is not None:

                curr_user['phong_kham_chinh_id'] = profile.get('phong_kham_id')

            elif curr_user.get('phong_kham_id') is not None and not curr_user.get('phong_kham_chinh_id'):

                curr_user['phong_kham_chinh_id'] = curr_user.get('phong_kham_id')

            session['user'] = curr_user

    user_role = curr_user.get('vai_tro', 'ADMIN')

    staff_list = UserModel.get_all_staff(user_info=curr_user)

    doctors = UserModel.get_all_doctors()

    week_bounds = ScheduleModel.get_week_bounds()

    cur_start_str = str(week_bounds['current_week'][0])

    cur_end_str = str(week_bounds['current_week'][1])

    # Tối ưu Lazy Loading và Cache: Ban đầu chỉ nạp tuần hiện tại (246 ca), các tuần khác nạp tức thì qua AJAX và Cache

    schedules = ScheduleModel.get_all(from_date=cur_start_str, to_date=cur_end_str, current_user=curr_user)

    # Bảo mật: Nhân sự không phải ADMIN/LETAN không xem được username của người khác

    if user_role not in ['ADMIN', 'LETAN']:

        curr_uid = curr_user.get('id')

        for s in staff_list:

            if s.get('tai_khoan_id') != curr_uid:

                s['username'] = ''

        for sc in schedules:

            if sc.get('tai_khoan_id') != curr_uid:

                sc['username'] = ''

    roles = UserModel.get_all_roles()

    departments = ClinicModel.get_all_departments(active_only=True)

    all_rooms = ClinicModel.get_all_rooms(active_only=False)

    rooms = [r for r in all_rooms if r.get('trang_thai') == 1]

    week_bounds = ScheduleModel.get_week_bounds()

    current_week_days = ScheduleModel.get_week_days(week_bounds['current_week'][0])

    next_week_1_days = ScheduleModel.get_week_days(week_bounds['next_week_1'][0])

    next_week_2_days = ScheduleModel.get_week_days(week_bounds['next_week_2'][0])

    shifts_info = [

        {'id': 1, 'ca_id': 1, 'ten': 'Sáng', 'ten_ca': 'Sáng', 'gio': '07:00 - 11:30', 'gio_lam_viec': '07:00 - 11:30', 'icon': 'fa-solid fa-sun', 'icon_color': 'text-amber-500'},

        {'id': 2, 'ca_id': 2, 'ten': 'Chiều', 'ten_ca': 'Chiều', 'gio': '13:30 - 17:00', 'gio_lam_viec': '13:30 - 17:00', 'icon': 'fa-solid fa-cloud-sun', 'icon_color': 'text-amber-600'},

        {'id': 3, 'ca_id': 3, 'ten': 'Tối', 'ten_ca': 'Tối', 'gio': '17:30 - 20:30', 'gio_lam_viec': '17:30 - 20:30', 'icon': 'fa-solid fa-moon', 'icon_color': 'text-indigo-900'},

    ]

    pending_approvals = []

    if user_role in ['ADMIN', 'LETAN']:

        filter_role = request.args.get('pending_role')

        filter_ca = request.args.get('pending_ca')

        pending_approvals = ScheduleModel.get_pending_approvals(filter_role=filter_role, filter_ca=filter_ca)

    # Phân loại yêu cầu ca trực hoàn toàn tại BackEnd

    cancel_requests = [item for item in pending_approvals if item.get('trang_thai_duyet') == 'CHO_HUY']

    reg_requests = [item for item in pending_approvals if item.get('trang_thai_duyet') == 'CHO_DUYET']

    w1_start, w1_end = week_bounds['next_week_1']

    next_week_label = f"{w1_start.strftime('%d/%m/%Y')} - {w1_end.strftime('%d/%m/%Y')}"

    has_next_week_shift = ScheduleModel.has_user_shift_in_range(curr_user, str(w1_start), str(w1_end))

    no_next_week_schedule = (not has_next_week_shift) if user_role != 'BENHNHAN' else False

    # Kiểm tra bác sĩ có lịch hẹn khám cho bệnh nhân nhưng chưa đăng ký ca trực tương ứng

    unregistered_doctor_appointments = []

    doc_id = curr_user.get('bac_si_id')

    if not doc_id and curr_user.get('id'):

        conn = get_db()

        c = conn.cursor()

        c.execute('SELECT bs.id FROM bac_si bs JOIN nhan_vien nv ON bs.nhan_vien_id = nv.id WHERE nv.tai_khoan_id = ?', (curr_user['id'],))

        r = c.fetchone()

        conn.close()

        if r:

            doc_id = r['id']

            curr_user['bac_si_id'] = doc_id

    if doc_id:

        conn = get_db()

        c = conn.cursor()

        today_str = datetime.now().strftime('%Y-%m-%d')

        c.execute('''

            SELECT lh.id, lh.ma_lich_hen, lh.ngay_hen, lh.gio_hen, bn.ho_ten AS ten_benh_nhan,

                   ck.ten_khoa

            FROM lich_hen lh

            JOIN benh_nhan bn ON lh.benh_nhan_id = bn.id

            JOIN chuyen_khoa ck ON lh.chuyen_khoa_id = ck.id

            WHERE lh.bac_si_id = ? AND lh.ngay_hen >= ? AND lh.trang_thai NOT IN (N'Đã hủy', N'Đã khám', N'Hoàn thành')

            ORDER BY lh.ngay_hen ASC, lh.gio_hen ASC

        ''', (doc_id, today_str))

        appts = [dict(r) for r in c.fetchall()]

        c.execute('''

            SELECT ngay_lam, ca_lam FROM lich_lam_viec

            WHERE bac_si_id = ? AND ngay_lam >= ? AND trang_thai = 1

        ''', (doc_id, today_str))

        existing_shifts = {(str(s['ngay_lam'])[:10], int(s['ca_lam'])) for s in c.fetchall()}

        from models.appointment_model import AppointmentModel

        shift_names = {1: 'Sáng (07:00 - 11:30)', 2: 'Chiều (13:30 - 17:00)', 3: 'Tối (17:30 - 20:30)'}

        for a in appts:

            w_date = str(a['ngay_hen'])[:10]

            w_time = str(a['gio_hen'])[:5]

            shift_num = AppointmentModel.get_shift_from_time(w_time)

            if (w_date, int(shift_num)) not in existing_shifts:

                a['ca_lam'] = shift_num

                a['ten_ca'] = shift_names.get(shift_num, f"Ca {shift_num}")

                a['gio_hen_fmt'] = w_time

                try:

                    a['ngay_hen_fmt'] = datetime.strptime(w_date, '%Y-%m-%d').strftime('%d/%m/%Y')

                except Exception:

                    a['ngay_hen_fmt'] = w_date

                a['ngay_hen_raw'] = w_date

                unregistered_doctor_appointments.append(a)

        conn.close()

    active_tab = request.args.get('tab', 'schedules')

    return render_template(

        'admin/staff.html',

        no_next_week_schedule=no_next_week_schedule,

        unregistered_doctor_appointments=unregistered_doctor_appointments,

        next_week_label=next_week_label,

        active_page='admin_staff',

        curr_user=curr_user,

        user_role=user_role,

        staff_list=staff_list,

        doctors=doctors,

        schedules=schedules,

        lean_schedules=[{

            'id': s['id'],

            'ngay_lam': str(s['ngay_lam'])[:10],

            'ca_lam': s['ca_lam'],

            'ten_ca': s.get('ten_ca') or f"Ca {s['ca_lam']}",

            'staff_id': s.get('staff_id'),

            'nhan_vien_id': s.get('nhan_vien_id'),

            'bac_si_id': s.get('bac_si_id'),

            'chuyen_khoa_id': s.get('chuyen_khoa_id'),

            'ma_vai_tro': s.get('ma_vai_tro') or '',

            'chuc_vu': s.get('chuc_vu') or '',

            'ho_ten': s.get('ho_ten') or s.get('ten_nhan_vien') or s.get('ten_bac_si') or '',

            'username': s.get('username') or '',

            'sdt': s.get('sdt') or '',

            'ten_bac_si': s.get('ten_bac_si') or s.get('ten_nhan_vien') or '',

            'ten_nhan_vien': s.get('ten_nhan_vien') or s.get('ten_bac_si') or '',

            'ten_vai_tro': s.get('ten_vai_tro') or '',

            'ten_khoa': s.get('ten_khoa') or '',

            'ten_phong': s.get('ten_phong') or '',

            'vi_tri_tang': s.get('vi_tri_tang') or '',

            'phong_kham_id': s.get('phong_kham_id'),

            'trang_thai_duyet': s.get('trang_thai_duyet') or 'DA_DUYET',

            'is_my_shift': bool(s.get('is_my_shift')),

            'can_request_cancel': bool(s.get('can_request_cancel')),

            'is_next_2_weeks': bool(s.get('is_next_2_weeks')),

            'is_current_week': bool(s.get('is_current_week')),

            'is_past': bool(s.get('is_past')),

        } for s in schedules],

        roles=roles,

        departments=departments,

        rooms=rooms,

        all_rooms=all_rooms,

        week_bounds=week_bounds,

        current_week_days=current_week_days,

        next_week_1_days=next_week_1_days,

        next_week_2_days=next_week_2_days,

        shifts_info=shifts_info,

        pending_approvals=pending_approvals,

        cancel_requests=cancel_requests,

        reg_requests=reg_requests,

        active_tab=active_tab,

        work_stats=ScheduleModel.get_work_statistics_and_history(

            current_user=curr_user,

            selected_month=request.args.get('stats_month'),

            scope=request.args.get('stats_scope'),

            filter_staff_id=request.args.get('stats_staff_id'),

            filter_dept_id=request.args.get('stats_dept_id'),

            filter_role=request.args.get('stats_role'),

            search_keyword=request.args.get('stats_search')

        )

    )



@admin_bp.route('/feedbacks')

@roles_required('ADMIN', 'LETAN', 'BACSI')



def feedbacks():

    """Tiếp nhận, xử lý và phản hồi ý kiến đóng góp của người bệnh."""

    from models.feedback_model import FeedbackModel

    status_filter = request.args.get('status', 'ALL')

    topic_filter = request.args.get('topic', 'ALL')

    feedback_list = FeedbackModel.get_all(filter_status=status_filter, filter_topic=topic_filter)

    suggestion_list = FeedbackModel.get_all_suggestions()

    return render_template(

        'admin/feedbacks.html',

        active_page='admin_feedbacks',

        feedbacks=feedback_list,

        suggestions=suggestion_list,

        current_status=status_filter,

        current_topic=topic_filter

    )



@admin_bp.route('/backups')

@roles_required('ADMIN')



def backups():

    """Quản lý sao lưu và phục hồi cơ sở dữ liệu an toàn (Dành riêng cho Quản trị viên)."""

    from models.backup_model import BackupModel

    from models.system_setting_model import SystemSettingModel

    backup_data = BackupModel.list_backups()

    system_settings = SystemSettingModel.get_settings()

    return render_template('admin/backups.html', active_page='admin_backups', backup_data=backup_data, system_settings=system_settings, insurance_reduction=system_settings.get('insurance_fixed_reduction', 50000))



@admin_bp.route('/accounts')

@roles_required('ADMIN', 'BACSI', 'LETAN', 'DUOCSI', 'KTV')



def accounts():

    """Điều hướng hợp nhất sang phân hệ Quản lý Nhân sự và Lịch trực."""

    return redirect(url_for('admin.staff', tab='staff'))



@admin_bp.route('/accounts/reset-password', methods=['POST'])

@roles_required('ADMIN', 'LETAN')



def reset_account_password():

    """Chỉ Admin và Tiếp tân mới có quyền cấp lại mật khẩu cố định 123 cho tài khoản."""

    req_json = request.get_json(silent=True) or {}

    account_id = req_json.get('account_id') or request.form.get('account_id', type=int)

    curr_user = session.get('user', {})

    user_role = curr_user.get('vai_tro')

    if not account_id:

        return jsonify({'success': False, 'message': 'Thiếu mã tài khoản!'}), 400

    # Cấp lại mật khẩu mặc định 123 và yêu cầu đổi ở lần đăng nhập đầu

    success, msg = UserModel.reset_account_password(int(account_id), '123', audit_user=curr_user)

    if success:

        return jsonify({'success': True, 'message': msg, 'default_password': '123'})

    return jsonify({'success': False, 'message': msg}), 400



@admin_bp.route('/accounts/toggle-status/<int:account_id>', methods=['POST'])



@admin_bp.route('/accounts/toggle-status', methods=['POST'])

@roles_required('ADMIN')



def toggle_account_status(account_id=None):

    """Bật/tắt trạng thái hoạt động của tài khoản (Chặn vô hiệu hóa tài khoản Admin)."""

    if not account_id:

        req_json = request.get_json(silent=True) or {}

        account_id = req_json.get('account_id') or request.form.get('account_id', type=int)

    curr_user = session.get('user')

    success, res = UserModel.toggle_account_status(account_id, audit_user=curr_user)

    if not success:

        return jsonify({'success': False, 'message': res}), 400

    return jsonify({'success': True, 'new_status': res, 'status': res, 'message': 'Đã thay đổi trạng thái thành công'})



@admin_bp.route('/accounts/create-staff', methods=['POST'])

@roles_required('ADMIN', 'LETAN')

def create_staff_account():

    """Tạo mới tài khoản nhân viên, tiếp tân hoặc bác sĩ (chặn Tiếp tân tạo ADMIN)."""

    data = request.form.to_dict()

    curr_user = session.get('user') or {}

    try:

        target_role_id = int(data.get('vai_tro_id') or 2)

    except (TypeError, ValueError):

        flash('Vai trò tài khoản không hợp lệ!', 'error')

        return redirect(request.referrer or url_for('admin.staff'))

    if curr_user.get('vai_tro') != 'ADMIN' and target_role_id == 1:

        abort(403)

    success, res = UserModel.create_staff(data, audit_user=curr_user)

    if success:

        flash(f"Đã tạo thành công tài khoản cho {data.get('ho_ten')}!", 'success')

    else:

        flash(f"Lỗi tạo tài khoản: {res}", 'error')

    return redirect(url_for('admin.staff', tab='staff'))



CSV_ALLOWED_MODULES = {
    'ADMIN': frozenset({'accounts', 'patients', 'appointments', 'doctors', 'services', 'rooms', 'medicines', 'articles'}),
    'LETAN': frozenset({'patients', 'appointments'}),
    'DUOCSI': frozenset({'medicines'}),
}


def _require_csv_module_permission(module):
    """Kiểm tra quyền thao tác CSV theo đúng vai trò và phân hệ."""
    curr_user = session.get('user') or {}
    role = curr_user.get('vai_tro')
    allowed = CSV_ALLOWED_MODULES.get(role, frozenset())
    if module not in allowed:
        abort(403)
    return curr_user


@admin_bp.route('/sample-csv/<string:module>')

@admin_bp.route('/download-sample-csv/<string:module>')

@roles_required('ADMIN', 'LETAN', 'DUOCSI')

def download_sample_csv(module):

    """Tải tệp CSV mẫu chuẩn UTF-8-SIG."""

    _require_csv_module_permission(module)

    from core.csv_service import CSVService

    from flask import Response

    content, filename = CSVService.get_sample_csv(module)

    if not content:

        flash(filename, 'error')

        return redirect(request.referrer or url_for('admin.dashboard'))

    return Response(

        content,

        mimetype='text/csv; charset=utf-8',

        headers={'Content-Disposition': f'attachment; filename={filename}'}

    )



@admin_bp.route('/export-csv/<string:module>')

@roles_required('ADMIN', 'LETAN', 'DUOCSI')

def export_csv(module):

    """Xuất dữ liệu ra tệp CSV có BOM tiếng Việt theo đúng phân quyền."""

    _require_csv_module_permission(module)

    from core.csv_service import CSVService

    from flask import Response

    content, filename = CSVService.export_csv(module)

    if not content:

        flash(filename, 'error')

        return redirect(request.referrer or url_for('admin.dashboard'))

    return Response(

        content,

        mimetype='text/csv; charset=utf-8',

        headers={'Content-Disposition': f'attachment; filename={filename}'}

    )



@admin_bp.route('/import-csv/<string:module>', methods=['POST'])

@roles_required('ADMIN', 'LETAN', 'DUOCSI')

def import_csv(module):

    """Nhập dữ liệu hàng loạt từ tệp CSV theo đúng phân quyền vai trò."""

    curr_user = _require_csv_module_permission(module)

    from core.csv_service import CSVService

    file = request.files.get('csv_file')

    if not file or not file.filename:

        flash('Vui lòng chọn một tệp CSV để nhập dữ liệu!', 'warning')

        return redirect(request.referrer or url_for('admin.dashboard'))

    if not file.filename.lower().endswith('.csv'):

        flash('Chỉ chấp nhận tệp định dạng .csv!', 'error')

        return redirect(request.referrer or url_for('admin.dashboard'))

    if module == 'accounts' and curr_user.get('vai_tro') != 'ADMIN':

        abort(403)

    success, msg, inserted, updated = CSVService.import_csv(module, file.stream, current_user=curr_user)

    if success:

        flash(msg, 'success')

    else:

        flash(msg, 'error')

    return redirect(request.referrer or url_for('admin.dashboard'))



@admin_bp.route('/doctors/create', methods=['POST'])

@roles_required('ADMIN', 'LETAN')



def create_doctor():

    """Tạo tài khoản bác sĩ mới từ trang danh sách bác sĩ với mật khẩu mặc định là 123."""

    data = request.form if request.form else (request.get_json() or {})

    ho_ten = data.get('ho_ten')

    sdt = data.get('sdt')

    email = data.get('email')

    username = data.get('username')

    chuyen_khoa_id = data.get('chuyen_khoa_id')

    success, msg = UserModel.create_doctor_account(

        ho_ten=ho_ten,

        sdt=sdt,

        email=email,

        chuyen_khoa_id=chuyen_khoa_id,

        audit_user=session.get('user'),

        username=username

    )

    if request.is_json:

        return jsonify({'success': success, 'message': msg})

    if success:

        flash(msg, 'success')

    else:

        flash(msg, 'error')

    return redirect(url_for('admin.doctors'))



@admin_bp.route('/doctor/complete-profile', methods=['GET', 'POST'])



def doctor_complete_profile():

    """Trang điền thông tin cá nhân, chọn chuyên khoa và đổi mật khẩu mới cho bác sĩ đăng nhập lần đầu."""

    user = session.get('user')

    if not user or user.get('vai_tro') != 'BACSI':

        return redirect(url_for('auth.login'))

    # Nếu bác sĩ đã hoàn thiện hồ sơ rồi thì về dashboard

    if user.get('da_hoan_thien_ho_so'):

        return redirect(url_for('admin.dashboard'))

    departments = ClinicModel.get_all_departments(active_only=True)

    if request.method == 'POST':

        data = request.form

        success, msg = UserModel.complete_doctor_profile(user['id'], data)

        if success:

            session['user']['da_hoan_thien_ho_so'] = 1

            session['user']['ho_ten'] = data.get('ho_ten', user.get('ho_ten'))

            session.modified = True

            flash('Kích hoạt tài khoản bác sĩ thành công! Chào mừng bạn đến với H2T Healthcare.', 'success')

            return redirect(url_for('admin.dashboard'))

        doctor_info = UserModel.get_doctor_by_user_id(user['id']) or {}

        return render_template('admin/doctor_complete_profile.html', error=msg, departments=departments, form_data=data, doctor=doctor_info)

    doctor_info = UserModel.get_doctor_by_user_id(user['id']) or {}

    return render_template('admin/doctor_complete_profile.html', departments=departments, doctor=doctor_info)



@admin_bp.route('/doctors')

@roles_required('ADMIN', 'BACSI', 'LETAN')



def doctors():

    """Danh sách và quản lý đội ngũ nhân viên & bác sĩ chuyên khoa."""

    curr_user = session.get('user', {})

    staff_list = UserModel.get_all_staff(user_info=curr_user)

    if curr_user.get('vai_tro') == 'BACSI':

        doc_dept_id = positive_id(curr_user.get('chuyen_khoa_id'))

        doctors_list = UserModel.get_all_doctors(chuyen_khoa_id=doc_dept_id) if doc_dept_id else []

    else:

        doctors_list = UserModel.get_all_doctors()

    if curr_user.get('vai_tro') not in ['ADMIN', 'LETAN']:

        curr_uid = curr_user.get('id')

        for s in staff_list:

            if s.get('tai_khoan_id') != curr_uid:

                s['username'] = ''

    departments = ClinicModel.get_all_departments(active_only=True)

    rooms = ClinicModel.get_all_rooms(active_only=True)

    roles = UserModel.get_all_roles()

    return render_template(

        'admin/doctors.html',

        active_page='admin_doctors',

        staff_list=staff_list,

        doctors=doctors_list,

        departments=departments,

        rooms=rooms,

        roles=roles,

        curr_user=curr_user

    )



@admin_bp.route('/doctors/<int:doctor_id>')

@roles_required('ADMIN', 'BACSI', 'LETAN')

def doctor_detail(doctor_id):

    """Hồ sơ chi tiết y khoa 360 độ của bác sĩ kèm kiểm soát quyền truy cập."""

    curr_user = session.get('user', {})

    user_role = curr_user.get('vai_tro')

    user_doctor_id = curr_user.get('bac_si_id')

    # Bác sĩ chỉ có quyền xem hồ sơ và bệnh nhân của chính mình

    if user_role == 'BACSI':

        if not user_doctor_id or int(user_doctor_id) != int(doctor_id):

            flash('Bạn chỉ có quyền xem hồ sơ và danh sách bệnh nhân của chính mình.', 'warning')

            if user_doctor_id:

                return redirect(url_for('admin.doctor_detail', doctor_id=user_doctor_id))

            abort(403)

    doctor = UserModel.get_doctor_by_id(doctor_id)

    if not doctor:

        abort(404)

    # Lấy lịch làm việc/ca trực của bác sĩ

    from models.schedule_model import ScheduleModel

    schedules = ScheduleModel.get_all(filter_doctor_id=doctor_id)

    # Lấy danh sách bệnh nhân đặt lịch hẹn

    appointments = UserModel.get_doctor_appointments(doctor_id)

    # Lấy danh sách bệnh nhân đã thăm khám EMR

    visits = UserModel.get_doctor_visits(doctor_id)

    return render_template(

        'admin/doctor_detail.html',

        active_page='admin_doctors',

        doctor=doctor,

        schedules=schedules,

        appointments=appointments,

        visits=visits

    )



@admin_bp.route('/profile', methods=['GET', 'POST'])



@admin_bp.route('/my-profile', methods=['GET', 'POST'])



def profile():

    """Hồ sơ cá nhân và đổi mật khẩu dành cho nhân sự y tế và quản trị viên."""

    user = session.get('user', {})

    if not user:

        return redirect(url_for('login'))

    account_id = user['id']

    if request.method == 'POST':

        curr_pw = request.form.get('current_password')

        new_pw = request.form.get('new_password')

        confirm_pw = request.form.get('confirm_password')

        if new_pw and new_pw != confirm_pw:

            flash('Xác nhận mật khẩu mới không trùng khớp!', 'error')

            staff_prof = UserModel.get_staff_profile(account_id)

            return render_template('admin/profile.html', active_page='admin_profile', staff=staff_prof)

        success, msg = UserModel.update_staff_profile(account_id, request.form, current_password=curr_pw, new_password=new_pw, audit_user=user)

        if success:

            flash(msg, 'success')

            user['ho_ten'] = request.form.get('ho_ten', user.get('ho_ten'))

            session['user'] = user

        else:

            flash(msg, 'error')

    staff_prof = UserModel.get_staff_profile(account_id)

    return render_template('admin/profile.html', active_page='admin_profile', staff=staff_prof)



@admin_bp.route('/my-doctor-profile')



def my_doctor_profile():

    """Điều hướng an toàn đến hồ sơ của bác sĩ hoặc hồ sơ cá nhân."""

    curr_user = session.get('user', {})

    doctor_id = curr_user.get('bac_si_id')

    if not doctor_id and curr_user.get('id'):

        from core.database import get_db

        conn = get_db()

        cursor = conn.cursor()

        cursor.execute('SELECT bs.id FROM bac_si bs JOIN nhan_vien nv ON bs.nhan_vien_id = nv.id WHERE nv.tai_khoan_id = ?', (curr_user['id'],))

        r = cursor.fetchone()

        conn.close()

        if r:

            doctor_id = r[0]

            curr_user['bac_si_id'] = doctor_id

            session['user'] = curr_user

            session.modified = True

    if not doctor_id:

        return redirect(url_for('admin.profile'))

    return redirect(url_for('admin.doctor_detail', doctor_id=doctor_id))



@admin_bp.route('/doctors/<int:doctor_id>/update', methods=['POST'])



def doctor_update_profile(doctor_id):

    """Cập nhật hồ sơ chuyên môn, liên hệ và giá khám niêm yết của bác sĩ."""

    curr_user = session.get('user', {})

    user_role = curr_user.get('vai_tro')

    user_doctor_id = curr_user.get('bac_si_id')

    if user_role != 'ADMIN' and (user_role != 'BACSI' or not user_doctor_id or int(user_doctor_id) != int(doctor_id)):

        abort(403)

    success, msg = UserModel.update_doctor_detail(doctor_id, request.form, audit_user=curr_user)

    if success:

        flash(msg, 'success')

        if user_role == 'BACSI':

            curr_user['ho_ten'] = request.form.get('ho_ten', curr_user.get('ho_ten'))

            if request.form.get('username'):

                curr_user['username'] = request.form.get('username')

            session['user'] = curr_user

            session.modified = True

    else:

        flash(msg, 'error')

    return redirect(url_for('admin.doctor_detail', doctor_id=doctor_id))



@admin_bp.route('/doctors/<int:doctor_id>/avatar', methods=['POST'])



def doctor_update_avatar(doctor_id):

    """Cập nhật ảnh đại diện bác sĩ hỗ trợ upload nén WebP hoặc dán URL."""

    curr_user = session.get('user', {})

    user_role = curr_user.get('vai_tro')

    user_doctor_id = curr_user.get('bac_si_id')

    if user_role != 'ADMIN' and (user_role != 'BACSI' or not user_doctor_id or int(user_doctor_id) != int(doctor_id)):

        abort(403)

    image_file = request.files.get('avatar_file')

    avatar_url = (request.form.get('avatar_url') or '').strip()

    source = image_file if (image_file and getattr(image_file, 'filename', None)) else avatar_url

    if not source:

        flash('Vui lòng chọn ảnh hoặc nhập URL hợp lệ.', 'warning')

        return redirect(url_for('admin.doctor_detail', doctor_id=doctor_id))

    from core.image_service import process_image_input

    final_path, err = process_image_input(source, category='bac_si', quality=85)

    if err:

        flash(err, 'error')

        return redirect(url_for('admin.doctor_detail', doctor_id=doctor_id))

    if not final_path:

        final_path = avatar_url

    UserModel.update_doctor_avatar(doctor_id, final_path)

    flash('Đã cập nhật ảnh đại diện bác sĩ thành công!', 'success')

    return redirect(url_for('admin.doctor_detail', doctor_id=doctor_id))



@admin_bp.route('/articles')



def articles():

    """Quản lý danh sách bài viết và cẩm nang y tế."""

    from models.article_model import ArticleModel

    category = request.args.get('category', 'ALL')

    group = request.args.get('group', 'ALL')

    status = request.args.get('status', 'ALL')

    search = request.args.get('search', '')

    user_role = session.get('user', {}).get('vai_tro')

    can_manage_articles = user_role in ['ADMIN', 'LETAN']

    articles_list = ArticleModel.get_all_admin(category=category, search=search, status=status, group=group)

    categories = ArticleModel.get_categories()

    return render_template(

        'admin/articles.html',

        active_page='admin_articles',

        articles=articles_list,

        categories=categories,

        current_cat=category,

        current_group=group,

        current_status=status,

        can_manage_articles=can_manage_articles

    )



@admin_bp.route('/articles/create', methods=['GET', 'POST'])



def article_create():

    """Soạn thảo và đăng tải bài viết hoặc cẩm nang mới (Chỉ dành cho Quản trị viên và Lễ tân)."""

    user_role = session.get('user', {}).get('vai_tro')

    if user_role not in ['ADMIN', 'LETAN']:

        flash('Chỉ Lễ tân và Quản trị viên mới có quyền soạn thảo hoặc đăng bài viết!', 'danger')

        return redirect(url_for('admin.articles'))

    from models.article_model import ArticleModel

    default_cat = request.args.get('category', '').strip()

    if request.method == 'POST':

        curr_user = session.get('user', {})

        data = request.form.to_dict()

        data['tac_gia_id'] = curr_user.get('staff_id') or curr_user.get('id') or 1

        # Xử lý tệp ảnh bìa nếu upload từ máy tính hoặc dán link URL

        image_file = request.files.get('image_file')

        raw_image_url = (data.get('hinh_anh') or '').strip()

        source = image_file if (image_file and getattr(image_file, 'filename', None)) else raw_image_url

        if source:

            from core.image_service import process_image_input

            web_path, err = process_image_input(source, category='bai_viet', quality=82)

            if not err and web_path:

                data['hinh_anh'] = web_path

        success, res = ArticleModel.create(data)

        if success:

            flash('Đã đăng bài viết / cẩm nang y tế thành công!', 'success')

            return redirect(url_for('admin.articles'))

        return render_template(

            'admin/article_editor.html',

            active_page='admin_articles',

            error=res,

            categories=ArticleModel.get_categories(),

            article=data,

            default_cat=default_cat

        )

    categories = ArticleModel.get_categories()

    return render_template('admin/article_editor.html', active_page='admin_articles', categories=categories, article=None, default_cat=default_cat)



@admin_bp.route('/articles/edit/<int:article_id>', methods=['GET', 'POST'])



def article_edit(article_id):

    """Chỉnh sửa bài viết đã có (Chỉ dành cho Quản trị viên và Lễ tân)."""

    user_role = session.get('user', {}).get('vai_tro')

    if user_role not in ['ADMIN', 'LETAN']:

        flash('Chỉ Lễ tân và Quản trị viên mới có quyền chỉnh sửa bài viết!', 'danger')

        return redirect(url_for('admin.articles'))

    from models.article_model import ArticleModel

    article = ArticleModel.get_by_id(article_id)

    if not article:

        abort(404)

    if request.method == 'POST':

        data = request.form.to_dict()

        image_file = request.files.get('image_file')

        raw_image_url = (data.get('hinh_anh') or '').strip()

        source = image_file if (image_file and getattr(image_file, 'filename', None)) else raw_image_url

        if source and source != article.get('hinh_anh'):

            from core.image_service import process_image_input

            web_path, err = process_image_input(source, category='bai_viet', quality=82)

            if not err and web_path:

                data['hinh_anh'] = web_path

        success, res = ArticleModel.update(article_id, data)

        if success:

            flash('Đã cập nhật bài viết thành công!', 'success')

            return redirect(url_for('admin.articles'))

        return render_template(

            'admin/article_editor.html',

            active_page='admin_articles',

            error=res,

            categories=ArticleModel.get_categories(),

            article=article

        )

    categories = ArticleModel.get_categories()

    return render_template('admin/article_editor.html', active_page='admin_articles', categories=categories, article=article)



@admin_bp.route('/articles/delete/<int:article_id>', methods=['POST'])



def article_delete(article_id):

    """Xóa bài viết (Chỉ dành cho Quản trị viên và Lễ tân)."""

    user_role = session.get('user', {}).get('vai_tro')

    if user_role not in ['ADMIN', 'LETAN']:

        return jsonify({'success': False, 'message': 'Chỉ Lễ tân và Quản trị viên mới có quyền xóa bài viết!'}), 403

    from models.article_model import ArticleModel

    success, msg = ArticleModel.delete(article_id)

    return jsonify({'success': success, 'message': msg})



@admin_bp.route('/banners')

@roles_required('ADMIN')



def banners():

    """Trang quản trị các banner slider trang chủ."""

    from models.banner_model import BannerModel

    all_banners = BannerModel.get_all()

    active_count = len([b for b in all_banners if b.get('trang_thai') == 1])

    return render_template(

        'admin/banners.html',

        active_page='admin_banners',

        banners=all_banners,

        active_count=active_count

    )



@admin_bp.route('/banners/create', methods=['POST'])

@roles_required('ADMIN')



def banner_create():

    """Tạo banner mới."""

    from models.banner_model import BannerModel

    data = request.form.to_dict()

    image_file = request.files.get('image_file')

    success, msg = BannerModel.create(data, image_file=image_file)

    if success:

        flash(msg, 'success')

    else:

        flash(msg, 'error')

    return redirect(url_for('admin.banners'))



@admin_bp.route('/banners/edit/<int:banner_id>', methods=['POST'])

@roles_required('ADMIN')



def banner_edit(banner_id):

    """Cập nhật banner."""

    from models.banner_model import BannerModel

    data = request.form.to_dict()

    image_file = request.files.get('image_file')

    success, msg = BannerModel.update(banner_id, data, image_file=image_file)

    if success:

        flash(msg, 'success')

    else:

        flash(msg, 'error')

    return redirect(url_for('admin.banners'))



@admin_bp.route('/banners/delete/<int:banner_id>', methods=['POST'])

@roles_required('ADMIN')



def banner_delete(banner_id):

    """Xóa banner."""

    from models.banner_model import BannerModel

    success, msg = BannerModel.delete(banner_id)

    return jsonify({'success': success, 'message': msg})



@admin_bp.route('/banners/toggle/<int:banner_id>', methods=['POST'])

@roles_required('ADMIN')



def banner_toggle(banner_id):

    """Bật hoặc tắt trạng thái hiển thị của banner."""

    from models.banner_model import BannerModel

    success, res = BannerModel.toggle_status(banner_id)

    return jsonify({'success': success, 'status': res})



@admin_bp.route('/notifications')

@login_required



def notifications():

    """Xem toàn bộ lịch sử thông báo của tài khoản nhân sự/quản trị viên."""

    from models.notification_model import NotificationModel

    user = session.get('user', {})

    tai_khoan_id = user.get('id')

    loai = request.args.get('tab', 'all')

    unread_only = request.args.get('unread', '0') == '1'

    req_limit = request.args.get('limit', 50, type=int)

    safe_limit = min(max(req_limit or 50, 10), 200)

    notifs = NotificationModel.get_user_notifications(tai_khoan_id, limit=safe_limit, loai=loai, unread_only=unread_only)

    unread_count = NotificationModel.get_unread_count(tai_khoan_id)

    return render_template('admin/notifications.html',

                           active_page='notifications',

                           notifications=notifs,

                           unread_count=unread_count,

                           active_tab=loai,

                           unread_only=unread_only)





def _doctor_department_id(bac_si_id):
    """Lấy chuyen_khoa_id của bác sĩ theo bac_si.id."""
    doc_id = positive_id(bac_si_id)
    if not doc_id:
        return None
    conn = get_db()
    try:
        cursor = conn.cursor()
        cursor.execute('SELECT chuyen_khoa_id FROM bac_si WHERE id = ?', (doc_id,))
        row = cursor.fetchone()
        return positive_id(row.get('chuyen_khoa_id')) if row else None
    finally:
        conn.close()


@admin_bp.route('/prescription/<string:prescription_id>/pdf')

@roles_required('ADMIN', 'BACSI', 'DUOCSI', 'LETAN')

def export_prescription_pdf(prescription_id):

    """Xuất đơn thuốc điện tử chuẩn Bộ Y tế ra file PDF."""

    from core.pdf_service import generate_prescription_pdf

    from flask import Response

    curr_user = session.get('user') or {}

    dt = PharmacyModel.get_prescription_detail(prescription_id)

    if not dt:

        flash("Không tìm thấy dữ liệu đơn thuốc để xuất PDF!", "error")

        return redirect(request.referrer or url_for('admin_pharmacy'))

    require_patient_access(dt.get('benh_nhan_id'))

    if curr_user.get('vai_tro') == 'BACSI':

        user_dept = positive_id(curr_user.get('chuyen_khoa_id'))

        doc_dept = _doctor_department_id(dt.get('bac_si_id'))

        if not user_dept or doc_dept != user_dept:

            abort(403)

    pdf_bytes = generate_prescription_pdf(prescription_id)

    if not pdf_bytes:

        flash("Không tìm thấy dữ liệu đơn thuốc để xuất PDF!", "error")

        return redirect(request.referrer or url_for('admin_pharmacy'))

    return Response(

        pdf_bytes,

        mimetype='application/pdf',

        headers={'Content-Disposition': f'inline; filename=DonThuoc_{prescription_id}.pdf'}

    )



@admin_bp.route('/lab-order/<string:order_id>/pdf')

@roles_required('ADMIN', 'BACSI', 'KTV', 'LETAN')

def export_lab_order_pdf(order_id):

    """Xuất phiếu chỉ định Cận lâm sàng chuẩn Bộ Y tế ra file PDF."""

    from core.pdf_service import generate_lab_order_pdf

    from flask import Response

    curr_user = session.get('user') or {}

    order = MedicalRecordModel.get_lab_order_detail(order_id)

    if not order:

        flash("Không tìm thấy dữ liệu phiếu chỉ định để xuất PDF!", "error")

        return redirect(request.referrer or url_for('admin_lab'))

    require_patient_access(order.get('benh_nhan_id'))

    if curr_user.get('vai_tro') == 'BACSI':

        user_dept = positive_id(curr_user.get('chuyen_khoa_id'))

        doc_dept = _doctor_department_id(order.get('bac_si_id'))

        if not user_dept or doc_dept != user_dept:

            abort(403)

    elif curr_user.get('vai_tro') == 'KTV':

        order_items = [
            o for o in MedicalRecordModel.get_all_lab_orders()
            if positive_id(o.get('id')) == positive_id(order.get('id'))
        ]

        if not filter_lab_orders_for_user(order_items, curr_user):

            abort(403)

    pdf_bytes = generate_lab_order_pdf(order_id)

    if not pdf_bytes:

        flash("Không tìm thấy dữ liệu phiếu chỉ định để xuất PDF!", "error")

        return redirect(request.referrer or url_for('admin_lab'))

    return Response(

        pdf_bytes,

        mimetype='application/pdf',

        headers={'Content-Disposition': f'inline; filename=PhieuChiDinh_{order_id}.pdf'}

    )

