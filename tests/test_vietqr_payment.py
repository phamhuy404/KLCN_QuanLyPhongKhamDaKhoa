"""VietQR contract checks without touching the production SQL Server."""
from datetime import datetime
from decimal import Decimal
import hashlib
import hmac
import json
import time
import unittest
from unittest.mock import patch

from app import create_app
from core.mobile_auth import serializer, stamp
from core.payment import (
    bank_bin,
    bank_ready,
    build_vietqr_payload,
    crc16_ccitt,
    parse_transactions,
    payment_details,
    webhook_authorized,
)
from models.billing_model import BillingModel


class VietQRTests(unittest.TestCase):
    def setUp(self):
        self.app = create_app({'TESTING': True, 'SECRET_KEY': 'isolated-test-secret-key-32bytes',
            'BANK_ID': 'MB', 'BANK_ACCOUNT_NO': '1234567890',
            'BANK_ACCOUNT_NAME': 'H2T Care', 'PAYMENT_WEBHOOK_SECRET': 'test-webhook-key'})
        self.client = self.app.test_client()

    def test_qr_contains_exact_amount_and_unique_invoice_reference(self):
        with self.app.app_context():
            payment = payment_details({'id': 105, 'ma_hoa_don': 'HD2609105', 'thanh_tien': 125000})
        self.assertEqual(payment['reference'], 'H2T105')
        self.assertEqual(payment['amount'], 125000)
        self.assertIn('amount=125000&addInfo=H2T105&accountName=H2T+Care', payment['qr_url'])

    def test_only_complete_reference_matches(self):
        payload = {'id': 7, 'accountNumber': '1234567890', 'content': 'H2T105ABC',
            'transferAmount': 125000, 'transferType': 'in'}
        self.assertIsNone(parse_transactions(payload)[0]['invoice_id'])
        payload['content'] = 'Thanh toan H2T105'
        self.assertEqual(parse_transactions(payload)[0]['invoice_id'], 105)

    def test_sepay_rejects_forged_and_wrong_account(self):
        payload = {'id': 7, 'accountNumber': '1234567890', 'content': 'H2T105',
            'transferAmount': 125000, 'transferType': 'in'}
        with patch('controllers.payment_controller.BillingModel.pay_invoice', return_value=(True, 'OK')) as pay:
            self.assertEqual(self.client.post('/api/payment/webhook', json=payload).status_code, 401)
            payload['accountNumber'] = '9999999999'
            response = self.client.post('/api/payment/webhook', json=payload,
                headers={'Authorization': 'Apikey test-webhook-key'})
            self.assertEqual(response.status_code, 409)
            pay.assert_not_called()
            payload['accountNumber'] = '1234567890'
            response = self.client.post('/api/payment/webhook', json=payload,
                headers={'Authorization': 'Apikey test-webhook-key'})
            self.assertEqual(response.status_code, 200)
            self.assertEqual(response.json['paid'], [105])
            self.assertEqual(pay.call_args.kwargs['expected_amount'], 125000)

    def test_casso_v2_signature_and_outgoing_payment(self):
        payload = {'error': 0, 'data': {'id': 8, 'accountNumber': '1234567890',
            'description': 'H2T105', 'amount': 125000}}
        timestamp = '1734924830020'
        signed = f"{timestamp}.{json.dumps(payload, sort_keys=True, separators=(',', ':'))}"
        digest = hmac.new(b'test-webhook-key', signed.encode(), hashlib.sha512).hexdigest()
        with patch('controllers.payment_controller.BillingModel.pay_invoice', return_value=(True, 'OK')) as pay:
            response = self.client.post('/api/payment/webhook', json=payload,
                headers={'X-Casso-Signature': f't={timestamp},v1={digest}'})
            self.assertEqual(response.status_code, 200)
            self.assertEqual(pay.call_args.kwargs['payment_event']['provider'], 'CASSO')
            response = self.client.post('/api/payment/webhook', json=payload,
                headers={'X-Casso-Signature': f't={timestamp},v1=' + '0'*128})
            self.assertEqual(response.status_code, 401)
            pay.reset_mock()
            outgoing = {'id': 9, 'accountNumber': '1234567890', 'content': 'H2T105',
                'transferAmount': 125000, 'transferType': 'out'}
            response = self.client.post('/api/payment/webhook', json=outgoing,
                headers={'Authorization': 'Apikey test-webhook-key'})
            self.assertEqual(response.status_code, 200)
            self.assertEqual(response.json['ignored'], ['9'])
            pay.assert_not_called()
            outgoing['transferAmount'] = -125000
            response = self.client.post('/api/payment/webhook', json=outgoing,
                headers={'Authorization': 'Apikey test-webhook-key'})
            self.assertEqual(response.status_code, 400)
            pay.assert_not_called()

    def test_mobile_status_is_scoped_to_own_invoice(self):
        class Connection:
            def cursor(self):
                return object()
            def close(self):
                pass
        identity = {'patient_id': 101, 'da_hoan_thien_ho_so': True}
        invoice = {'id': 105, 'benh_nhan_id': 202, 'trang_thai': 'Đã thanh toán'}
        with patch('controllers.payment_controller.get_db', return_value=Connection()), \
                patch('controllers.payment_controller.verify', return_value=(identity, None, None)), \
                patch('controllers.payment_controller.BillingModel.get_invoice', return_value=invoice):
            response = self.client.get('/api/payment/status/105',
                headers={'Authorization': 'Bearer valid-token'})
            self.assertEqual(response.status_code, 404)
            invoice['benh_nhan_id'] = 101
            response = self.client.get('/api/payment/status/105',
                headers={'Authorization': 'Bearer valid-token'})
            self.assertEqual(response.status_code, 200)
            self.assertEqual(response.json['status'], 'PAID')
            self.assertEqual(response.headers['Cache-Control'], 'private, no-store')

    def test_manual_transfer_cannot_bypass_bank_webhook(self):
        with self.app.test_request_context('/api/billing/pay'), \
                patch('models.billing_model.refresh_session_user', return_value={
                    'id': 1, 'vai_tro': 'LETAN', 'ho_ten': 'Thu ngân'}):
            success, _ = BillingModel.pay_invoice.__wrapped__(105,
                payment_method='Chuyển khoản VietQR', expected_amount=125000)
        self.assertFalse(success)

    def test_simulation_requires_debug_and_cashier(self):
        invoice = {'id': 105, 'thanh_tien': 125000}
        with patch('controllers.payment_controller.refresh_session_user',
                return_value={'id': 1, 'vai_tro': 'BENHNHAN'}), \
                patch('controllers.payment_controller.BillingModel.get_invoice', return_value=invoice), \
                patch('controllers.payment_controller.BillingModel.pay_invoice', return_value=(True, 'OK')) as pay:
            self.assertEqual(self.client.post('/api/payment/simulate-confirm/105').status_code, 403)
            pay.assert_not_called()
        self.app.config['DEBUG'] = False
        self.assertEqual(self.client.post('/api/payment/simulate-confirm/105').status_code, 404)

    def test_default_personal_vietqr_works_without_webhook_secret_while_webhook_stays_protected(self):
        unconfigured_app = create_app({'TESTING': True, 'SECRET_KEY': 'isolated-test-secret-key-32bytes'})
        with unconfigured_app.app_context():
            self.assertFalse(bank_ready())

        configured_app = create_app({
            'TESTING': True,
            'SECRET_KEY': 'isolated-test-secret-key-32bytes',
            'BANK_ID': 'MB',
            'BANK_ACCOUNT_NO': '0123456789',
            'BANK_ACCOUNT_NAME': 'PHONG KHAM H2T'
        })
        with configured_app.app_context():
            self.assertEqual(configured_app.config['BANK_ID'], 'MB')
            self.assertEqual(configured_app.config['BANK_ACCOUNT_NO'], '0123456789')
            self.assertEqual(configured_app.config['BANK_ACCOUNT_NAME'], 'PHONG KHAM H2T')
            self.assertEqual(configured_app.config['PAYMENT_WEBHOOK_SECRET'], '')
            self.assertTrue(bank_ready())
            payment = payment_details({'id': 205, 'ma_hoa_don': 'HD2609205', 'thanh_tien': 150000})
        self.assertEqual(payment['bank_id'], 'MB')
        self.assertEqual(payment['bank_account_no'], '0123456789')
        self.assertEqual(payment['bank_account_name'], 'PHONG KHAM H2T')
        self.assertIn('https://img.vietqr.io/image/MB-0123456789-compact2.png', payment['qr_url'])
        self.assertIn('accountName=PHONG+KHAM+H2T', payment['qr_url'])

        with configured_app.test_request_context('/api/payment/webhook', method='POST'):
            self.assertFalse(webhook_authorized())
        client = configured_app.test_client()
        resp = client.post('/api/payment/webhook', json={
            'id': 1, 'accountNumber': '0123456789', 'content': 'H2T205',
            'transferAmount': 150000, 'transferType': 'in'
        })
        self.assertEqual(resp.status_code, 401)

    def test_qr_payload_matches_emvco_vietqr_and_mobile_crc16(self):
        self.assertEqual(bank_bin('MB'), '970422')
        self.assertEqual(bank_bin('vcb'), '970436')
        self.assertEqual(bank_bin('HDB'), '970437')
        self.assertEqual(bank_bin('HDBANK'), '')
        self.assertEqual(bank_bin('970418'), '970418')
        self.assertEqual(bank_bin('UNKNOWN'), '')

        payload = build_vietqr_payload('MB', '0774603405', 150000, 'H2T205')
        expected_unsigned = (
            '000201010212'
            '38540010A00000072701240006970422011007746034050208QRIBFTTA'
            '530370454061500005802VN62100806H2T2056304'
        )
        self.assertEqual(payload, expected_unsigned + crc16_ccitt(expected_unsigned))
        self.assertEqual(payload, expected_unsigned + '2F2C')

        default_app = create_app({
            'TESTING': True,
            'SECRET_KEY': 'isolated-test-secret-key-32bytes',
            'BANK_ID': 'MB',
            'BANK_ACCOUNT_NO': '0774603405',
            'BANK_ACCOUNT_NAME': 'H2T Care',
        })
        with default_app.app_context():
            payment = payment_details({'id': 205, 'ma_hoa_don': 'HD2609205', 'thanh_tien': 150000})
        self.assertEqual(payment['bank_bin'], '970422')
        self.assertEqual(payment['qr_payload'], payload)
        self.assertEqual(payment['expires_in_seconds'], 600)
        self.assertTrue(payment['qr_fallback_url'].startswith('data:image/png;base64,'))

    def test_payment_status_handles_pending_paid_canceled_and_serializes_types(self):
        class Connection:
            def cursor(self):
                return object()
            def close(self):
                pass

        identity = {'patient_id': 101, 'da_hoan_thien_ho_so': True}
        invoice = {
            'id': 105,
            'ma_hoa_don': 'HD2609105',
            'benh_nhan_id': 101,
            'trang_thai': 'Chưa thanh toán',
            'thanh_tien': Decimal('125000.00'),
            'thoi_gian_thanh_toan': datetime(2026, 11, 19, 10, 30, 0),
        }
        with patch('controllers.payment_controller.get_db', return_value=Connection()), \
                patch('controllers.payment_controller.verify', return_value=(identity, None, None)), \
                patch('controllers.payment_controller.BillingModel.get_invoice', return_value=invoice):
            pending_resp = self.client.get('/api/payment/status/105',
                headers={'Authorization': 'Bearer valid-token'})
            self.assertEqual(pending_resp.status_code, 200)
            self.assertEqual(pending_resp.json['status'], 'PENDING')
            self.assertEqual(pending_resp.json['invoice']['thanh_tien'], 125000.0)
            self.assertEqual(pending_resp.json['invoice']['thoi_gian_thanh_toan'], '2026-11-19 10:30:00')

            invoice['trang_thai'] = 'Đã thanh toán'
            paid_resp = self.client.get('/api/payment/status/105',
                headers={'Authorization': 'Bearer valid-token'})
            self.assertEqual(paid_resp.status_code, 200)
            self.assertEqual(paid_resp.json['status'], 'PAID')

            invoice['trang_thai'] = 'Đã hủy'
            canceled_resp = self.client.get('/api/payment/status/105',
                headers={'Authorization': 'Bearer valid-token'})
            self.assertEqual(canceled_resp.status_code, 200)
            self.assertEqual(canceled_resp.json['status'], 'CANCELED')

    def test_billing_request_and_mobile_instructions_return_synced_vietqr_fields(self):
        class Cursor:
            def execute(self, sql, params=()):
                return self
            def fetchone(self):
                return None

        class Connection:
            def cursor(self):
                return Cursor()
            def close(self):
                pass

        test_app = create_app({
            'TESTING': True,
            'SECRET_KEY': 'isolated-test-secret-key-32bytes',
            'DATABASE_CONNECTION_FACTORY': Connection,
            'BANK_ID': 'MB',
            'BANK_ACCOUNT_NO': '0123456789',
            'BANK_ACCOUNT_NAME': 'PHONG KHAM H2T',
        })
        client = test_app.test_client()
        now = int(time.time())
        with test_app.app_context():
            token = serializer().dumps(dict(
                sub=1, pid=101, jti='1' * 32, stamp=stamp('pw-hash'), iat=now, exp=now + 3600
            ))
            synced_payment = payment_details({'id': 305, 'ma_hoa_don': 'HD2609305', 'thanh_tien': 200000})

        user_payload = dict(
            id=1, patient_id=101, vai_tro='BENHNHAN', ho_ten='Nguyen Van A',
            sdt='0912345678', email='', ma_benh_nhan='BN101', da_hoan_thien_ho_so=True,
        )
        with patch('core.mobile_auth.live_identity', return_value=(dict(user_payload), 'pw-hash')), \
                patch('controllers.mobile_patient_controller.BillingModel.get_invoice',
                    return_value={'id': 305, 'benh_nhan_id': 101, 'trang_thai': 'Chưa thanh toán'}), \
                patch('controllers.mobile_patient_controller.BillingModel.payment_instructions',
                    return_value=(True, synced_payment)):
            mobile_res = client.post('/api/v1/mobile/patient/billing/305/instructions',
                headers={'Authorization': f'Bearer {token}'})
            self.assertEqual(mobile_res.status_code, 200)
            self.assertFalse(mobile_res.json['payment_confirmed'])
            self.assertEqual(mobile_res.json['payment']['bank_bin'], '970422')
            self.assertEqual(mobile_res.json['payment']['reference'], 'H2T305')
            self.assertTrue(mobile_res.json['payment']['qr_payload'].startswith('000201'))

        with client.session_transaction() as sess:
            sess['logged_in'] = True
            sess['user'] = dict(user_payload)
        with patch('models.user_model.UserModel.get_session_user', return_value=dict(user_payload)), \
                patch('controllers.api_controller.BillingModel.get_invoice',
                    return_value={'id': 305, 'benh_nhan_id': 101, 'trang_thai': 'Chưa thanh toán'}), \
                patch('controllers.api_controller.BillingModel.payment_instructions',
                    return_value=(True, synced_payment)), \
                patch.object(Cursor, 'fetchone', return_value={'id': 101}):
            web_res = client.post('/api/billing/request', json={'invoice_id': 305})
            self.assertEqual(web_res.status_code, 200)
            self.assertEqual(web_res.json['payment']['qr_payload'], synced_payment['qr_payload'])

    def test_simulation_allows_debug_localhost_cashier_and_rejects_remote(self):
        self.app.config['DEBUG'] = True
        invoice = {'id': 105, 'thanh_tien': 125000}
        with patch('controllers.payment_controller.refresh_session_user',
                return_value={'id': 2, 'vai_tro': 'LETAN', 'ho_ten': 'Le Tan'}), \
                patch('controllers.payment_controller.BillingModel.get_invoice', return_value=invoice), \
                patch('controllers.payment_controller.BillingModel.pay_invoice', return_value=(True, 'OK')) as pay:
            ok_resp = self.client.post('/api/payment/simulate-confirm/105',
                environ_base={'REMOTE_ADDR': '127.0.0.1'})
            self.assertEqual(ok_resp.status_code, 200)
            self.assertTrue(ok_resp.json['success'])
            pay.assert_called_once()

            pay.reset_mock()
            remote_resp = self.client.post('/api/payment/simulate-confirm/105',
                environ_base={'REMOTE_ADDR': '192.168.1.50'})
            self.assertEqual(remote_resp.status_code, 404)
            pay.assert_not_called()

    def test_patient_and_admin_billing_pages_render_synced_vietqr_ui(self):
        patient_user = dict(
            id=1, patient_id=101, vai_tro='BENHNHAN', ho_ten='Nguyen Van A',
            da_hoan_thien_ho_so=True,
        )
        admin_user = dict(id=9, vai_tro='LETAN', ho_ten='Thu ngan')
        sample_invoice = {
            'id': 105, 'ma_hoa_don': 'HD2609105', 'ma_hd': 'HD2609105',
            'benh_nhan_id': 101, 'patient_id': 101, 'benh_nhan': 'Nguyen Van A',
            'ma_bn': 'BN101', 'sdt': '0912345678', 'bhyt': 0.0, 'ma_the_bhyt': '',
            'has_bhyt': False, 'tong_tien': 150000.0, 'tong': 150000.0,
            'tien_bhyt': 0.0, 'tien_bhyt_chi_tra': 0.0, 'giam_gia': 0.0,
            'thanh_tien': 150000.0, 'thuc_thu': 150000.0,
            'trang_thai': 'Chưa thanh toán', 'status': 'pending',
            'phuong_thuc': 'Chưa thanh toán', 'hinh_thuc_thanh_toan': None,
            'thoi_gian_tao': '2026-11-19 08:00:00', 'khoan_muc': 'Kham noi',
            'chi_tiet': [],
        }

        with self.client.session_transaction() as sess:
            sess['logged_in'] = True
            sess['user'] = patient_user
        with patch('models.user_model.UserModel.get_session_user', return_value=patient_user), \
                patch('controllers.patient_controller.PatientModel.get_by_id',
                    return_value={'id': 101, 'ho_ten': 'Nguyen Van A', 'bhyt': ''}), \
                patch('controllers.patient_controller.BillingModel.get_by_patient',
                    return_value=[dict(sample_invoice)]):
            patient_html = self.client.get('/patient/billing').get_data(as_text=True)
            self.assertIn('/api/payment/status/', patient_html)
            self.assertIn('qr_fallback_url', patient_html)
            self.assertIn('copyPatientVietQrField', patient_html)
            self.assertIn('CANCELED', patient_html)
            self.assertIn("removeAttribute('src')", patient_html)
            self.assertIn('naturalWidth', patient_html)
            self.assertIn('openGeneration', patient_html)

        with self.client.session_transaction() as sess:
            sess['logged_in'] = True
            sess['user'] = admin_user
        with patch('models.user_model.UserModel.get_session_user', return_value=admin_user), \
                patch('controllers.admin_controller.BillingModel.get_all',
                    return_value=[dict(sample_invoice)]), \
                patch('controllers.admin_controller.visible_patients', return_value=[]):
            admin_html = self.client.get('/admin/billing').get_data(as_text=True)
            self.assertIn('/api/payment/status/', admin_html)
            self.assertIn('qr_fallback_url', admin_html)
            self.assertIn('copyAdminVietQrField', admin_html)
            self.assertIn('CANCELED', admin_html)
            self.assertIn("removeAttribute('src')", admin_html)
            self.assertIn('naturalWidth', admin_html)


if __name__ == '__main__':
    unittest.main()
