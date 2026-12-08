import pathlib
import re
import unittest
from unittest.mock import patch

from app import create_app, create_test_app
from core import rate_limit
from core.database import get_db
from models.appointment_model import AppointmentModel
from models.system_setting_model import SystemSettingModel
from models.user_model import UserModel


class AuditFixesTests(unittest.TestCase):
    def setUp(self):
        rate_limit.reset_all()
        self.app = create_test_app()
        self.client = self.app.test_client()

    def tearDown(self):
        rate_limit.reset_all()

    def _login_session(self, role='ADMIN', extra=None):
        identity = {'id': 10, 'username': f'{role.lower()}_u', 'vai_tro': role, 'ho_ten': f'User {role}'}
        if extra:
            identity.update(extra)
        with self.client.session_transaction() as sess:
            sess['logged_in'] = True
            sess['user'] = identity
        return identity

    def test_my_doctor_profile_uses_dict_id_not_tuple_index(self):
        class Cursor:
            def execute(self, sql, params=()):
                return self
            def fetchone(self):
                return {'id': 42}

        class Conn:
            def __init__(self):
                self.closed = False
            def cursor(self):
                return Cursor()
            def close(self):
                self.closed = True

        conn = Conn()
        with patch('models.user_model.get_db', return_value=conn):
            self.assertEqual(UserModel.get_doctor_id_by_account(10), 42)
        self.assertTrue(conn.closed)

        identity = self._login_session('BACSI', {'bac_si_id': None})
        with patch('models.user_model.UserModel.get_session_user', return_value=identity), \
                patch('models.user_model.UserModel.get_doctor_id_by_account', return_value=42):
            res = self.client.get('/admin/my-doctor-profile')
        self.assertEqual(res.status_code, 302)
        self.assertIn('/admin/doctors/42', res.location)

    def test_book_appointment_closes_connection_and_reschedule_403_message(self):
        class Cursor:
            def execute(self, sql, params=()):
                return self
            def fetchone(self):
                return {'id': 7, 'ma_lich_hen': 'LH007', 'stt_ngay': 3, 'ten_phong': 'Phòng 1', 'ten_bac_si': 'BS A'}

        class Conn:
            def __init__(self):
                self.closed = False
            def cursor(self):
                return Cursor()
            def close(self):
                self.closed = True

        conn = Conn()
        with patch('models.appointment_model.get_db', return_value=conn):
            summary = AppointmentModel.get_booking_summary_by_code('LH007')
        self.assertTrue(conn.closed)
        self.assertEqual(summary['id'], 7)

        ktv_identity = self._login_session('KTV')
        with patch('models.user_model.UserModel.get_session_user', return_value=ktv_identity):
            res_resched = self.client.post('/api/appointment/reschedule', json={'appointment_id': 1})
            res_cancel = self.client.post('/api/appointment/cancel', json={'appointment_id': 1})
        self.assertEqual(res_resched.status_code, 403)
        self.assertIn('đổi lịch hẹn', res_resched.json['message'])
        self.assertEqual(res_cancel.status_code, 403)
        self.assertIn('hủy lịch hẹn', res_cancel.json['message'])

    def test_page_maintenance_blocks_mobile_patient_api(self):
        settings = dict(
            SystemSettingModel.DEFAULT_SETTINGS,
            maintenance_pages=dict(
                SystemSettingModel.DEFAULT_MAINTENANCE_PAGES,
                patient_booking=True,
                patient_billing=True,
            ),
        )
        with patch.object(SystemSettingModel, 'get_settings', return_value=settings):
            res_booking = self.client.get('/api/v1/mobile/patient/booking-meta')
            res_billing = self.client.get('/api/v1/mobile/patient/billing')
        self.assertEqual(res_booking.status_code, 503)
        self.assertEqual(res_booking.json['page'], 'patient_booking')
        self.assertEqual(res_billing.status_code, 503)
        self.assertEqual(res_billing.json['page'], 'patient_billing')

    def test_letan_cannot_create_staff_or_doctor(self):
        letan = self._login_session('LETAN')
        with patch('models.user_model.UserModel.get_session_user', return_value=letan):
            res_staff = self.client.post('/admin/accounts/create-staff', data={'ho_ten': 'Test'})
            res_doc = self.client.post('/admin/doctors/create', data={'ho_ten': 'Test BS'})
        self.assertEqual(res_staff.status_code, 403)
        self.assertEqual(res_doc.status_code, 403)

    def test_public_kiosk_accessible_without_login(self):
        with patch('models.clinic_model.ClinicModel.get_all_rooms', return_value=[]):
            res = self.client.get('/kiosk')
        self.assertEqual(res.status_code, 200)
        self.assertIn('KIOSK TV LIVE', res.get_data(as_text=True))

    def test_maps_dir_url_uses_configured_address(self):
        custom_app = create_test_app({'CLINIC_ADDRESS': '99 Nguyen Hue, Quan 1'})
        with custom_app.test_request_context('/'):
            ctx = {}
            for fn in custom_app.template_context_processors[None]:
                ctx.update(fn())
        self.assertIn('99+Nguyen+Hue%2C+Quan+1', ctx['clinic_info']['maps_dir_url'])
        self.assertNotIn('140+L%C3%AA', ctx['clinic_info']['maps_dir_url'])

    def test_odbc_driver_18_falls_back_to_driver_17(self):
        import core.database as db_mod
        calls = []

        class FakeRawConn:
            def close(self):
                pass

        def fake_connect(conn_str, timeout=2):
            calls.append(conn_str)
            if 'ODBC Driver 18' in conn_str:
                raise RuntimeError('Driver 18 missing')
            return FakeRawConn()

        old_srv, old_drv = db_mod._preferred_sql_server, db_mod._preferred_sql_driver
        db_mod._preferred_sql_server = 'localhost'
        db_mod._preferred_sql_driver = None
        try:
            with patch.object(db_mod.pyodbc, 'connect', side_effect=fake_connect), \
                    patch.object(db_mod, '_write_cached_server'):
                conn = get_db()
                conn.close()
        finally:
            db_mod._preferred_sql_server = old_srv
            db_mod._preferred_sql_driver = old_drv

        self.assertTrue(any('ODBC Driver 18' in c for c in calls))
        self.assertTrue(any('ODBC Driver 17' in c for c in calls))

    def test_csrf_enforced_when_enabled_and_exempts_mobile_and_webhook(self):
        class DummyConn:
            def cursor(self): return self
            def execute(self, *a, **kw): return self
            def fetchone(self): return {'calendar_lock_result': 0}
            def fetchall(self): return []
            def commit(self): pass
            def rollback(self): pass
            def close(self): pass

        csrf_app = create_app({
            'TESTING': True,
            'SECRET_KEY': 'isolated-csrf-test-secret-32-bytes',
            'CSRF_ENABLED': True,
            'DATABASE_CONNECTION_FACTORY': DummyConn,
        })
        client = csrf_app.test_client()

        res_no_token = client.post('/login', data={'username': 'u', 'password': 'p'})
        self.assertEqual(res_no_token.status_code, 403)

        page = client.get('/login')
        html = page.get_data(as_text=True)
        m = re.search(r'name="csrf_token"\s+value="([^"]+)"', html)
        self.assertIsNotNone(m)
        token = m.group(1)

        with patch('models.user_model.UserModel.authenticate', return_value=None):
            res_with_token = client.post('/login', data={'username': 'u', 'password': 'p', 'csrf_token': token})
        self.assertEqual(res_with_token.status_code, 200)

        with patch('models.user_model.UserModel.find_accounts_by_identifier', return_value=[]):
            res_mobile = client.post('/api/v1/mobile/auth/login', json={'identifier': '0901234567', 'password': 'wrong'})
        self.assertEqual(res_mobile.status_code, 401)

        res_webhook = client.post('/api/payment/webhook', json={'id': 1})
        self.assertNotEqual(res_webhook.status_code, 403)

    def test_rate_limit_blocks_after_5_failed_logins(self):
        class DummyConn:
            def cursor(self): return self
            def execute(self, *a, **kw): return self
            def fetchone(self): return {'calendar_lock_result': 0}
            def fetchall(self): return []
            def commit(self): pass
            def rollback(self): pass
            def close(self): pass

        rl_app = create_test_app({'DATABASE_CONNECTION_FACTORY': DummyConn})
        rl_client = rl_app.test_client()
        with patch('models.user_model.UserModel.authenticate', return_value=None):
            for _ in range(5):
                r = rl_client.post('/login', data={'username': 'victim', 'password': 'bad'})
                self.assertEqual(r.status_code, 200)
            blocked = rl_client.post('/login', data={'username': 'victim', 'password': 'bad'})
            self.assertEqual(blocked.status_code, 429)

        rate_limit.reset_all()
        with patch('models.user_model.UserModel.find_accounts_by_identifier', return_value=[]):
            for _ in range(5):
                r = rl_client.post('/api/v1/mobile/auth/login', json={'identifier': '0901112223', 'password': 'bad'})
                self.assertEqual(r.status_code, 401)
            blocked_mob = rl_client.post('/api/v1/mobile/auth/login', json={'identifier': '0901112223', 'password': 'bad'})
            self.assertEqual(blocked_mob.status_code, 429)
            self.assertEqual(blocked_mob.json['error_code'], 'RATE_LIMITED')

    def test_security_headers_present(self):
        res = self.client.get('/login')
        self.assertEqual(res.headers.get('X-Content-Type-Options'), 'nosniff')
        self.assertEqual(res.headers.get('X-Frame-Options'), 'SAMEORIGIN')
        self.assertEqual(res.headers.get('Referrer-Policy'), 'strict-origin-when-cross-origin')

    def test_pharmacy_uses_ton_kho_toi_thieu_and_het_hang(self):
        duocsi = self._login_session('DUOCSI')
        sample_meds = [
            {'id': 1, 'ma_thuoc': 'T1', 'ten_thuoc': 'Thuoc A', 'so_luong_ton': 30, 'ton_kho_toi_thieu': 50, 'don_gia': 1000},
            {'id': 2, 'ma_thuoc': 'T2', 'ten_thuoc': 'Thuoc B', 'so_luong_ton': 10, 'ton_kho_toi_thieu': 5, 'don_gia': 1000},
            {'id': 3, 'ma_thuoc': 'T3', 'ten_thuoc': 'Thuoc C', 'so_luong_ton': 0, 'ton_kho_toi_thieu': 10, 'don_gia': 1000},
        ]
        captured = {}

        def fake_render(tpl, **ctx):
            captured.update(ctx)
            return 'OK'

        with patch('models.user_model.UserModel.get_session_user', return_value=duocsi), \
                patch('models.pharmacy_model.PharmacyModel.get_all_medicines', return_value=sample_meds), \
                patch('models.medical_record_model.MedicalRecordModel.get_all_prescriptions', return_value=[]), \
                patch('models.pharmacy_model.PharmacyModel.get_stock_movements', return_value=[]), \
                patch('controllers.admin_controller.render_template', side_effect=fake_render):
            res = self.client.get('/admin/pharmacy')
        self.assertEqual(res.status_code, 200)
        self.assertEqual(captured['stats']['sap_het_hang'], 2)
        self.assertEqual(captured['stats']['het_hang'], 1)

    def test_controllers_contain_no_raw_sql(self):
        targets = sorted(pathlib.Path('controllers').rglob('*.py'))
        self.assertGreater(len(targets), 0)

        for p in targets:
            txt = p.read_text(encoding='utf-8-sig')
            self.assertEqual(len(re.findall(r'\bget_db\b', txt)), 0, f'{p} still references get_db')
            self.assertEqual(len(re.findall(r'\.execute\b', txt)), 0, f'{p} still calls .execute()')

    def test_doctor_get_all_staff_excludes_admin_and_other_departments(self):
        sample_staff = [
            {'id': 1, 'ma_nhan_vien': 'NV001', 'ma_vai_tro': 'ADMIN', 'chuyen_khoa_id': None, 'avatar': None},
            {'id': 2, 'ma_nhan_vien': 'BS01', 'ma_vai_tro': 'BACSI', 'chuyen_khoa_id': 1, 'avatar': None},
            {'id': 3, 'ma_nhan_vien': 'BS02', 'ma_vai_tro': 'BACSI', 'chuyen_khoa_id': 2, 'avatar': None},
            {'id': 4, 'ma_nhan_vien': 'LT01', 'ma_vai_tro': 'LETAN', 'chuyen_khoa_id': None, 'avatar': None},
        ]

        class Cursor:
            def execute(self, sql, params=()):
                return self
            def fetchall(self):
                return sample_staff

        class Conn:
            def cursor(self):
                return Cursor()
            def close(self):
                pass

        with patch('models.user_model.get_db', return_value=Conn()):
            res = UserModel.get_all_staff({'vai_tro': 'BACSI', 'chuyen_khoa_id': 1})
        self.assertEqual([r['ma_nhan_vien'] for r in res], ['BS01'])

    def test_doctor_schedule_get_all_excludes_other_depts_and_support_roles(self):
        from models.schedule_model import ScheduleModel
        sample_rows = [
            {'id': 1, 'staff_id': 11, 'tai_khoan_id': 21, 'ma_vai_tro': 'BACSI', 'chuyen_khoa_id': 1, 'ngay_lam': '2026-12-01', 'ca_lam': 1, 'trang_thai_duyet': 'DA_DUYET'},
            {'id': 2, 'staff_id': 12, 'tai_khoan_id': 22, 'ma_vai_tro': 'BACSI', 'chuyen_khoa_id': 1, 'ngay_lam': '2026-12-01', 'ca_lam': 2, 'trang_thai_duyet': 'DA_DUYET'},
            {'id': 3, 'staff_id': 13, 'tai_khoan_id': 23, 'ma_vai_tro': 'BACSI', 'chuyen_khoa_id': 2, 'ngay_lam': '2026-12-01', 'ca_lam': 1, 'trang_thai_duyet': 'DA_DUYET'},
            {'id': 4, 'staff_id': 14, 'tai_khoan_id': 24, 'ma_vai_tro': 'LETAN', 'chuyen_khoa_id': None, 'ngay_lam': '2026-12-01', 'ca_lam': 1, 'trang_thai_duyet': 'DA_DUYET'},
            {'id': 5, 'staff_id': 15, 'tai_khoan_id': 25, 'ma_vai_tro': 'KTV', 'chuyen_khoa_id': 8, 'ngay_lam': '2026-12-01', 'ca_lam': 1, 'trang_thai_duyet': 'DA_DUYET'},
        ]

        class Cursor:
            def execute(self, sql, params=()):
                return self
            def fetchall(self):
                return sample_rows

        class Conn:
            def cursor(self):
                return Cursor()
            def close(self):
                pass

        with patch('models.schedule_model.get_db', return_value=Conn()):
            res = ScheduleModel.get_all(current_user={'id': 21, 'staff_id': 11, 'vai_tro': 'BACSI', 'chuyen_khoa_id': 1})
        self.assertEqual([r['id'] for r in res], [1, 2])

    def test_doctor_admin_staff_and_doctors_pages_scope_dropdowns(self):
        doc_user = {'id': 21, 'username': 'bs_noi_1', 'vai_tro': 'BACSI', 'chuyen_khoa_id': 1, 'bac_si_id': 5}
        self._login_session('BACSI', doc_user)
        depts = [{'id': 1, 'ten_khoa': 'Nội'}, {'id': 2, 'ten_khoa': 'Mắt'}]
        rooms = [
            {'id': 10, 'chuyen_khoa_id': 1, 'trang_thai': 1},
            {'id': 20, 'chuyen_khoa_id': 2, 'trang_thai': 1},
        ]
        roles = [{'id': 1, 'ma_vai_tro': 'ADMIN'}, {'id': 3, 'ma_vai_tro': 'BACSI'}, {'id': 4, 'ma_vai_tro': 'LETAN'}]
        captured_staff = {}
        captured_doctors = {}

        with patch('models.user_model.UserModel.get_session_user', return_value=doc_user), \
                patch('models.user_model.UserModel.get_staff_profile', return_value=None), \
                patch('models.user_model.UserModel.get_all_staff', return_value=[{'tai_khoan_id': 21, 'ma_vai_tro': 'BACSI', 'chuyen_khoa_id': 1}]), \
                patch('models.user_model.UserModel.get_all_doctors', return_value=[{'id': 5, 'chuyen_khoa_id': 1}]), \
                patch('models.schedule_model.ScheduleModel.get_all', return_value=[]), \
                patch('models.schedule_model.ScheduleModel.has_user_shift_in_range', return_value=True), \
                patch('models.schedule_model.ScheduleModel.get_work_statistics_and_history', return_value={'summary': {}, 'staff_stats': [], 'history': []}), \
                patch('models.appointment_model.AppointmentModel.get_doctor_unregistered_appointments', return_value=[]), \
                patch('models.user_model.UserModel.get_all_roles', return_value=roles), \
                patch('models.clinic_model.ClinicModel.get_all_departments', return_value=depts), \
                patch('models.clinic_model.ClinicModel.get_all_rooms', return_value=rooms):
            with patch('controllers.admin_controller.render_template', side_effect=lambda tpl, **ctx: captured_staff.update(ctx) or 'OK'):
                res_staff = self.client.get('/admin/staff')
            self.assertEqual(res_staff.status_code, 200)
            self.assertEqual([d['id'] for d in captured_staff['departments']], [1])
            self.assertEqual([r['ma_vai_tro'] for r in captured_staff['roles']], ['BACSI'])
            self.assertEqual([r['id'] for r in captured_staff['rooms']], [10])

            with patch('controllers.admin_controller.render_template', side_effect=lambda tpl, **ctx: captured_doctors.update(ctx) or 'OK'):
                res_doctors = self.client.get('/admin/doctors')
            self.assertEqual(res_doctors.status_code, 200)
            self.assertEqual([d['id'] for d in captured_doctors['departments']], [1])
            self.assertEqual([r['ma_vai_tro'] for r in captured_doctors['roles']], ['BACSI'])
            self.assertEqual([r['id'] for r in captured_doctors['rooms']], [10])

    def test_doctor_lab_and_feedbacks_scope_data(self):
        doc_user = {'id': 21, 'username': 'bs_noi_1', 'vai_tro': 'BACSI', 'chuyen_khoa_id': 1, 'bac_si_id': 5}
        self._login_session('BACSI', doc_user)
        depts = [{'id': 1, 'ten_khoa': 'Nội'}, {'id': 2, 'ten_khoa': 'Mắt'}, {'id': 8, 'ten_khoa': 'CLS'}]
        services = [
            {'id': 101, 'chuyen_khoa_id': 1},
            {'id': 102, 'chuyen_khoa_id': 2},
            {'id': 103, 'chuyen_khoa_id': 8},
        ]
        captured_lab = {}
        captured_fb = {}

        with patch('models.user_model.UserModel.get_session_user', return_value=doc_user), \
                patch('controllers.admin_controller.visible_patients', return_value=[{'id': 9}]), \
                patch('controllers.admin_controller.filter_patient_records', return_value=[{'id': 1, 'benh_nhan_id': 9}]), \
                patch('models.clinic_model.ClinicModel.get_all_services', return_value=services), \
                patch('models.clinic_model.ClinicModel.get_all_departments', return_value=depts), \
                patch('models.medical_record_model.MedicalRecordModel.get_all_lab_orders', return_value=[]):
            with patch('controllers.admin_controller.render_template', side_effect=lambda tpl, **ctx: captured_lab.update(ctx) or 'OK'):
                res_lab = self.client.get('/admin/lab')
            self.assertEqual(res_lab.status_code, 200)
            self.assertEqual([d['id'] for d in captured_lab['departments']], [1, 8])
            self.assertEqual([s['id'] for s in captured_lab['services']], [101, 103])

            with patch('models.feedback_model.FeedbackModel.get_all', return_value=[
                    {'id': 1, 'benh_nhan_id': 9, 'phieu_kham_id': 10, 'chuyen_khoa_id': 1, 'bac_si_id': 5},
                    {'id': 2, 'benh_nhan_id': 9, 'phieu_kham_id': 11, 'chuyen_khoa_id': 2, 'bac_si_id': 8},
                    {'id': 3, 'benh_nhan_id': 9, 'phieu_kham_id': None, 'chuyen_khoa_id': None, 'bac_si_id': None},
                ]), \
                    patch('models.feedback_model.FeedbackModel.get_all_suggestions', return_value=[{'id': 1, 'noi_dung': 'Clinic wide'}]), \
                    patch('controllers.admin_controller.render_template', side_effect=lambda tpl, **ctx: captured_fb.update(ctx) or 'OK'):
                res_fb = self.client.get('/admin/feedbacks')
            self.assertEqual(res_fb.status_code, 200)
            self.assertEqual([f['id'] for f in captured_fb['feedbacks']], [1])
            self.assertEqual(captured_fb['suggestions'], [])

    def test_emr_template_disables_scroll_on_initial_step_switch(self):
        emr_text = pathlib.Path('templates/admin/emr.html').read_text(encoding='utf-8')
        self.assertIn('function switchEmrStep(step, shouldScroll = false)', emr_text)
        self.assertIn('if (shouldScroll)', emr_text)

    def test_duocsi_and_ktv_get_all_staff_and_schedules_exclude_admin_and_other_roles(self):
        from models.schedule_model import ScheduleModel
        sample_staff = [
            {'id': 1, 'ma_nhan_vien': 'NV001', 'ma_vai_tro': 'ADMIN', 'chuyen_khoa_id': None, 'avatar': None},
            {'id': 2, 'ma_nhan_vien': 'DS01', 'ma_vai_tro': 'DUOCSI', 'chuyen_khoa_id': None, 'avatar': None},
            {'id': 3, 'ma_nhan_vien': 'KTV01', 'ma_vai_tro': 'KTV', 'chuyen_khoa_id': 8, 'avatar': None},
            {'id': 4, 'ma_nhan_vien': 'BS01', 'ma_vai_tro': 'BACSI', 'chuyen_khoa_id': 1, 'avatar': None},
        ]
        sample_rows = [
            {'id': 1, 'staff_id': 2, 'tai_khoan_id': 12, 'ma_vai_tro': 'DUOCSI', 'chuyen_khoa_id': None, 'ngay_lam': '2026-12-01', 'ca_lam': 1, 'trang_thai_duyet': 'DA_DUYET'},
            {'id': 2, 'staff_id': 3, 'tai_khoan_id': 13, 'ma_vai_tro': 'KTV', 'chuyen_khoa_id': 8, 'ngay_lam': '2026-12-01', 'ca_lam': 1, 'trang_thai_duyet': 'DA_DUYET'},
            {'id': 3, 'staff_id': 4, 'tai_khoan_id': 14, 'ma_vai_tro': 'BACSI', 'chuyen_khoa_id': 1, 'ngay_lam': '2026-12-01', 'ca_lam': 1, 'trang_thai_duyet': 'DA_DUYET'},
        ]

        class StaffConn:
            def cursor(self):
                class C:
                    def execute(self, sql, params=()): return self
                    def fetchall(self): return sample_staff
                return C()
            def close(self): pass

        class SchedConn:
            def cursor(self):
                class C:
                    def execute(self, sql, params=()): return self
                    def fetchall(self): return sample_rows
                return C()
            def close(self): pass

        with patch('models.user_model.get_db', return_value=StaffConn()), \
                patch('models.schedule_model.get_db', return_value=SchedConn()):
            self.assertEqual([r['ma_nhan_vien'] for r in UserModel.get_all_staff({'vai_tro': 'DUOCSI'})], ['DS01'])
            self.assertEqual([r['ma_nhan_vien'] for r in UserModel.get_all_staff({'vai_tro': 'KTV'})], ['KTV01'])
            self.assertEqual(
                [r['id'] for r in ScheduleModel.get_all(current_user={'id': 12, 'staff_id': 2, 'vai_tro': 'DUOCSI'})],
                [1],
            )
            self.assertEqual(
                [r['id'] for r in ScheduleModel.get_all(current_user={'id': 13, 'staff_id': 3, 'vai_tro': 'KTV'})],
                [2],
            )

    def test_duocsi_and_ktv_admin_staff_page_scopes_dropdowns(self):
        depts = [{'id': 1, 'ten_khoa': 'Nội'}, {'id': 8, 'ten_khoa': 'Cận Lâm Sàng'}]
        rooms = [{'id': 10, 'chuyen_khoa_id': 1, 'trang_thai': 1}, {'id': 80, 'chuyen_khoa_id': 8, 'trang_thai': 1}]
        roles = [
            {'id': 1, 'ma_vai_tro': 'ADMIN'},
            {'id': 4, 'ma_vai_tro': 'DUOCSI'},
            {'id': 5, 'ma_vai_tro': 'KTV'},
        ]
        for role_name, expected_depts, expected_rooms in [('DUOCSI', [], []), ('KTV', [8], [80])]:
            u = {'id': 30, 'username': f'{role_name.lower()}_1', 'vai_tro': role_name}
            self._login_session(role_name, u)
            captured = {}
            with patch('models.user_model.UserModel.get_session_user', return_value=u), \
                    patch('models.user_model.UserModel.get_staff_profile', return_value=None), \
                    patch('models.user_model.UserModel.get_doctor_id_by_account', return_value=None), \
                    patch('models.user_model.UserModel.get_all_staff', return_value=[]), \
                    patch('models.user_model.UserModel.get_all_doctors', return_value=[]), \
                    patch('models.schedule_model.ScheduleModel.get_all', return_value=[]), \
                    patch('models.schedule_model.ScheduleModel.has_user_shift_in_range', return_value=True), \
                    patch('models.schedule_model.ScheduleModel.get_work_statistics_and_history', return_value={'summary': {}, 'staff_stats': [], 'history': []}), \
                    patch('models.user_model.UserModel.get_all_roles', return_value=roles), \
                    patch('models.clinic_model.ClinicModel.get_all_departments', return_value=depts), \
                    patch('models.clinic_model.ClinicModel.get_all_rooms', return_value=rooms), \
                    patch('controllers.admin_controller.render_template', side_effect=lambda tpl, **ctx: captured.update(ctx) or 'OK'):
                res = self.client.get('/admin/staff')
            self.assertEqual(res.status_code, 200)
            self.assertEqual([r['ma_vai_tro'] for r in captured['roles']], [role_name])
            self.assertEqual([d['id'] for d in captured['departments']], expected_depts)
            self.assertEqual([r['id'] for r in captured['rooms']], expected_rooms)

    def test_lab_pharmacy_search_oninput_lab_lock_and_auto_call_guard(self):
        lab_html = pathlib.Path('templates/admin/lab.html').read_text(encoding='utf-8')
        pharm_html = pathlib.Path('templates/admin/pharmacy.html').read_text(encoding='utf-8')
        main_js = pathlib.Path('static/js/main.js').read_text(encoding='utf-8')
        self.assertIn("const isApproved = o.status === 'completed';", lab_html)
        self.assertIn('id="search-lab" oninput="filterLabOrders()"', lab_html)
        self.assertIn('id="search-medicine" oninput="filterMedicines()"', pharm_html)
        self.assertIn("['ADMIN', 'LETAN', 'BACSI'].includes(userRole)", main_js)

    def test_register_schedule_duocsi_without_department_succeeds(self):
        from datetime import date, timedelta
        from models.schedule_model import ScheduleModel

        work_date = date.today() + timedelta(days=2)
        executed = []

        class FakeCursor:
            def __init__(self):
                self._last_sql = ''

            def execute(self, sql, params=()):
                self._last_sql = sql
                executed.append((sql, params))
                return self

            def fetchone(self):
                s = self._last_sql.lower()
                if 'sp_getapplock' in s or 'calendar_lock_result' in s:
                    return {'calendar_lock_result': 0}
                if 'from nhan_vien' in s:
                    return {
                        'staff_id': 7,
                        'ho_ten': 'Dược sĩ Minh',
                        'vai_tro_id': 4,
                        'ma_vai_tro': 'DUOCSI',
                        'ten_vai_tro': 'Dược sĩ',
                        'bac_si_id': None,
                        'phong_kham_chinh_id': None,
                        'chuyen_khoa_id': None,
                        'ten_khoa': None,
                    }
                return None

            def fetchall(self):
                return []

        class FakeConn:
            def cursor(self):
                return FakeCursor()

            def commit(self):
                pass

            def rollback(self):
                pass

            def close(self):
                pass

        sched_app = create_test_app({'DATABASE_CONNECTION_FACTORY': FakeConn})
        bounds = {
            'next_week_1': (work_date, work_date + timedelta(days=6)),
            'next_week_2': (work_date + timedelta(days=7), work_date + timedelta(days=13)),
        }
        with sched_app.app_context(), \
                patch('models.schedule_model.ScheduleModel.get_week_bounds', return_value=bounds), \
                patch('models.schedule_model.ScheduleModel.check_role_shift_capacity', return_value=(0, 5, False)), \
                patch('models.schedule_model.validate_schedule'):
            ok, msg = ScheduleModel.register_schedule(
                {'id': 7}, work_date.strftime('%Y-%m-%d'), 1, phong_kham_id=None, chuyen_khoa_id=None
            )
        self.assertTrue(ok, msg)
        self.assertIn('thành công', msg)
        self.assertTrue(any('INSERT INTO lich_lam_viec' in sql for sql, _ in executed))

    def test_approve_cancellation_rejects_even_with_active_appointments(self):
        from core.scheduling import CalendarError
        from models.schedule_model import ScheduleModel

        updates = []
        schedule_row = {
            'id': 1789,
            'nhan_vien_id': 17,
            'bac_si_id': 1,
            'phong_kham_id': 1,
            'ngay_lam': '2026-12-09',
            'ca_lam': 1,
            'gio_bat_dau': '07:00:00',
            'gio_ket_thuc': '11:30:00',
            'so_luong_kham_toi_da': 20,
            'trang_thai_duyet': 'CHO_HUY',
        }

        class FakeCursor:
            def __init__(self):
                self._last_sql = ''

            def execute(self, sql, params=()):
                self._last_sql = sql
                if 'UPDATE lich_lam_viec' in sql:
                    updates.append((sql, params))
                return self

            def fetchone(self):
                s = self._last_sql.lower()
                if 'sp_getapplock' in s or 'calendar_lock_result' in s:
                    return {'calendar_lock_result': 0}
                if 'from lich_lam_viec' in s:
                    return dict(schedule_row)
                return None

            def fetchall(self):
                return []

        class FakeConn:
            def cursor(self):
                return FakeCursor()

            def commit(self):
                pass

            def rollback(self):
                pass

            def close(self):
                pass

        sched_app = create_test_app({'DATABASE_CONNECTION_FACTORY': FakeConn})
        reviewer = {'id': 1, 'vai_tro': 'ADMIN'}
        with sched_app.app_context(), \
                patch('models.schedule_model.appointments', return_value=[{'id': 999}]), \
                patch('models.schedule_model.in_schedule', return_value=True), \
                patch('models.schedule_model.validate_schedule'):
            ok_approve, msg_approve = ScheduleModel.approve_cancellation(1789, reviewer, approved=True)
            ok, msg = ScheduleModel.approve_cancellation(1789, reviewer, approved=False)

        self.assertFalse(ok_approve)
        self.assertIn('Ca còn lịch hẹn', msg_approve)
        self.assertTrue(ok)
        self.assertIn('từ chối', msg)
        self.assertEqual(len(updates), 1)
        sql, params = updates[0]
        self.assertIn('ly_do_huy=CASE WHEN ?=1 THEN ly_do_huy ELSE NULL END', sql)
        self.assertEqual(params[:3], ('DA_DUYET', 1, 0))

    def test_csrf_token_preserved_across_logout_and_anonymous_refresh(self):
        from core.security import refresh_session_user

        class DummyConn:
            def cursor(self): return self
            def execute(self, *a, **kw): return self
            def fetchone(self): return {'calendar_lock_result': 0}
            def fetchall(self): return []
            def commit(self): pass
            def rollback(self): pass
            def close(self): pass

        csrf_app = create_app({
            'TESTING': True,
            'SECRET_KEY': 'isolated-csrf-test-secret-32-bytes',
            'CSRF_ENABLED': True,
            'DATABASE_CONNECTION_FACTORY': DummyConn,
        })
        client = csrf_app.test_client()

        client.get('/logout')
        page = client.get('/login')
        html = page.get_data(as_text=True)
        m = re.search(r'name="csrf_token"\s+value="([^"]+)"', html)
        self.assertIsNotNone(m)
        token = m.group(1)

        with csrf_app.test_request_context('/home'):
            from flask import session
            session['_csrf_token'] = token
            session['logged_in'] = False
            session['user'] = {'id': 1}
            self.assertIsNone(refresh_session_user())
            self.assertEqual(session.get('_csrf_token'), token)

        with patch('models.user_model.UserModel.authenticate', return_value=None):
            res = client.post('/login', data={'username': 'u', 'password': 'p', 'csrf_token': token})
        self.assertEqual(res.status_code, 200)

    def test_feedback_form_no_footer_collision_and_unicode_sql(self):
        fb_html = pathlib.Path('templates/patient/feedbacks.html').read_text(encoding='utf-8')
        fb_model = pathlib.Path('models/feedback_model.py').read_text(encoding='utf-8')
        self.assertIn('onsubmit="submitPatientFeedback(event)"', fb_html)
        self.assertIn('async function submitPatientFeedback(e)', fb_html)
        self.assertNotIn('function submitFeedback(', fb_html)
        self.assertIn("N'Chờ tiếp nhận'", fb_model)
        self.assertIn("N'Phản hồi'", fb_model)

    def test_notification_filters_use_unicode_prefix_and_valid_links(self):
        from models.notification_model import NotificationModel

        executed_sql = []

        class Cursor:
            def execute(self, sql, params=()):
                executed_sql.append(sql)
                return self
            def fetchall(self):
                return []

        class Conn:
            def cursor(self):
                return Cursor()
            def close(self):
                pass

        with patch('models.notification_model.get_db', return_value=Conn()):
            for tab in ('appointment', 'shift', 'exam', 'pharmacy_billing'):
                NotificationModel.get_user_notifications(52, limit=20, loai=tab)

        self.assertEqual(len(executed_sql), 4)
        appt_sql, shift_sql, exam_sql, pb_sql = executed_sql
        self.assertIn("N'%tái khám%'", appt_sql)
        self.assertIn("NOT LIKE N'%trực%'", appt_sql)
        self.assertIn("N'%trực%'", shift_sql)
        self.assertIn("loai_thong_bao = N'Khám bệnh'", exam_sql)
        self.assertNotIn("'%khám%'", exam_sql)
        self.assertIn("N'%thanh toán%'", pb_sql)

        for model_path in (
            pathlib.Path('models/billing_model.py'),
            pathlib.Path('models/medical_record_model.py'),
            pathlib.Path('models/pharmacy_model.py'),
        ):
            self.assertNotIn('/patient/invoices', model_path.read_text(encoding='utf-8'), str(model_path))

    def test_emr_step_skip_and_finish_buttons(self):
        emr_text = pathlib.Path('templates/admin/emr.html').read_text(encoding='utf-8')
        self.assertIn("if (finishBtn) finishBtn.classList.toggle('hidden', !postCls);", emr_text)
        self.assertNotIn('Bạn chưa chọn kỹ thuật cận lâm sàng và chưa kê đơn thuốc nào', emr_text)
        self.assertNotIn('onclick="advanceEmrStep(2, 3)"', emr_text)
        self.assertIn('id="btn-transfer-cls-session"', emr_text)

    def test_notification_poll_force_hydrates_dropdown(self):
        from models.notification_model import NotificationModel

        class Cursor:
            def __init__(self):
                self.mode = None
            def execute(self, sql, params=()):
                self.mode = 'count' if 'MAX(id)' in sql else 'list'
                return self
            def fetchone(self):
                return {'unread_cnt': 12, 'max_id': 3813}
            def fetchall(self):
                return [{'id': 3813, 'tieu_de': 'Lịch hẹn mới', 'noi_dung': 'Chi tiết', 'loai_thong_bao': 'Lịch hẹn', 'lien_ket': '/patient/appointments', 'da_doc': 0, 'thoi_gian_tao': '2026-12-08 10:00:00'}]

        class Conn:
            def cursor(self):
                return Cursor()
            def close(self):
                pass

        with patch('models.notification_model.get_db', return_value=Conn()):
            res_skip = NotificationModel.get_poll_updates(52, last_id=3813, is_init=False, last_unread=-1, force=False)
            res_force = NotificationModel.get_poll_updates(52, last_id=3813, is_init=False, last_unread=-1, force=True)

        self.assertTrue(res_skip['no_change'])
        self.assertIsNone(res_skip['recent_list'])
        self.assertFalse(res_force['no_change'])
        self.assertEqual(len(res_force['recent_list']), 1)

        for hdr_path in ('templates/patient/components/header.html', 'templates/admin/components/header.html'):
            hdr = pathlib.Path(hdr_path).read_text(encoding='utf-8')
            self.assertIn('force=1', hdr, hdr_path)
            self.assertIn('DropdownHydrated', hdr, hdr_path)


if __name__ == '__main__':
    unittest.main()
