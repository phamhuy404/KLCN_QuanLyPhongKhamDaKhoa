# -*- coding: utf-8 -*-
import unittest
from unittest.mock import patch

from app import create_app
from core.html_sanitizer import sanitize_article_html
from core.security import hash_password, is_password_hashed, verify_password
from models.user_model import UserModel


class TestSecurityAndSanitizer(unittest.TestCase):
    def test_password_hash_and_legacy_fallback(self):
        hashed = hash_password('Secret@123')
        self.assertTrue(is_password_hashed(hashed))
        self.assertTrue(verify_password(hashed, 'Secret@123'))
        self.assertFalse(verify_password(hashed, 'WrongPass'))

        # Legacy plaintext password only matches via constant-time fallback and is flagged for re-hash
        self.assertFalse(is_password_hashed('123456'))
        self.assertTrue(verify_password('123456', '123456'))
        self.assertFalse(verify_password('123456', '123457'))

    def test_sanitize_article_html_blocks_xss(self):
        dirty = (
            '<h2>Tiêu đề</h2>'
            '<p onclick="alert(1)">Nội dung <strong>an toàn</strong></p>'
            '<script>alert("xss")</script>'
            '<iframe src="https://evil.example"></iframe>'
            '<a href="javascript:alert(1)">Bad</a>'
            '<a href="https://h2t.vn" target="_blank">Good</a>'
        )
        cleaned = sanitize_article_html(dirty)
        self.assertIn('<h2>Tiêu đề</h2>', cleaned)
        self.assertIn('<strong>an toàn</strong>', cleaned)
        self.assertIn('<a href="https://h2t.vn" target="_blank" rel="noopener noreferrer">Good</a>', cleaned)
        self.assertNotIn('<script', cleaned)
        self.assertNotIn('alert("xss")', cleaned)
        self.assertNotIn('<iframe', cleaned)
        self.assertNotIn('onclick', cleaned)
        self.assertNotIn('javascript:', cleaned)

    def test_sanitize_article_html_void_embed_preserves_following_text(self):
        dirty = '<embed src="evil.swf"><p>Nội dung sau embed</p>'
        cleaned = sanitize_article_html(dirty)
        self.assertNotIn('<embed', cleaned)
        self.assertIn('<p>Nội dung sau embed</p>', cleaned)

    def test_sanitize_article_html_preserves_safe_quill_formatting_only(self):
        html_in = (
            '<p class="ql-align-center bad-cls" '
            'style="color: rgb(230, 0, 0); background-color: #fff; '
            'text-align: center; background-image: url(javascript:alert(1))">Text</p>'
        )
        cleaned = sanitize_article_html(html_in)
        self.assertIn('class="ql-align-center"', cleaned)
        self.assertNotIn('bad-cls', cleaned)
        self.assertIn('color: rgb(230, 0, 0)', cleaned)
        self.assertIn('background-color: #fff', cleaned)
        self.assertIn('text-align: center', cleaned)
        self.assertNotIn('background-image', cleaned)
        self.assertNotIn('javascript:', cleaned)

    def test_sanitize_article_html_allows_raster_data_image_only_on_img(self):
        raster_src = 'data:image/png;base64,iVBORw0KGgo='
        html_in = (
            f'<img src="{raster_src}" alt="Ảnh">'
            '<img src="data:image/svg+xml;base64,PHN2Zz4=" alt="SVG">'
            f'<a href="{raster_src}">Link</a>'
        )
        cleaned = sanitize_article_html(html_in)
        self.assertIn(f'<img src="{raster_src}" alt="Ảnh">', cleaned)
        self.assertNotIn('image/svg+xml', cleaned)
        self.assertIn('<a>Link</a>', cleaned)

    def test_jinja_sanitize_html_filter(self):
        app = create_app({'TESTING': True, 'SECRET_KEY': 'test-secret-key-at-least-32-bytes-long'})
        sanitize_filter = app.jinja_env.filters['sanitize_html']
        rendered = str(sanitize_filter('<p>An toàn</p><script>alert(1)</script>'))
        self.assertEqual(rendered, '<p>An toàn</p>')

    def test_complete_force_change_password_validation_and_persistence(self):
        ok_short, _ = UserModel.complete_force_change_password(5, '12345')
        self.assertFalse(ok_short)
        ok_temp, _ = UserModel.complete_force_change_password(5, '123')
        self.assertFalse(ok_temp)

        executed = []

        class FakeCursor:
            rowcount = 1

            def execute(self, sql, params=()):
                executed.append((sql, params))
                return self

        class FakeConn:
            def __init__(self):
                self.committed = False
                self.closed = False

            def cursor(self):
                return FakeCursor()

            def commit(self):
                self.committed = True

            def rollback(self):
                pass

            def close(self):
                self.closed = True

        fake_conn = FakeConn()
        with patch('models.user_model.get_db', return_value=fake_conn), \
                patch('models.user_model.AuditLogger.log') as mock_audit:
            ok, msg = UserModel.complete_force_change_password(7, 'NewSecret@2026', performed_by_name='Nguyễn A')

        self.assertTrue(ok)
        self.assertIn('thành công', msg)
        self.assertTrue(fake_conn.committed)
        self.assertTrue(fake_conn.closed)
        self.assertEqual(len(executed), 1)
        sql, params = executed[0]
        self.assertIn('UPDATE tai_khoan SET password = ?, yeu_cau_doi_mat_khau = 0 WHERE id = ?', sql)
        self.assertTrue(is_password_hashed(params[0]))
        self.assertTrue(verify_password(params[0], 'NewSecret@2026'))
        self.assertEqual(params[1], 7)
        mock_audit.assert_called_once()

    def test_unified_cursor_forwards_rowcount(self):
        from core.database import UnifiedCursor

        class RawCursor:
            def __init__(self, count):
                self.rowcount = count

        self.assertEqual(UnifiedCursor(RawCursor(1)).rowcount, 1)
        self.assertEqual(UnifiedCursor(RawCursor(0)).rowcount, 0)
        self.assertEqual(UnifiedCursor(object()).rowcount, -1)

    def test_mobile_login_upgrades_only_legacy_plaintext_password(self):
        from core.mobile_auth import MobileAuthError

        app = create_app({'TESTING': True, 'SECRET_KEY': 'test-secret-key-at-least-32-bytes-long'})
        client = app.test_client()
        token_payload = {'success': True, 'access_token': 'tok', 'token_type': 'Bearer'}

        with patch('controllers.mobile_auth_controller.check_limit', return_value=(True, 0)), \
                patch('controllers.mobile_auth_controller.clear_failures') as clear_mock, \
                patch('controllers.mobile_auth_controller.mutation', side_effect=lambda op: op()), \
                patch('controllers.mobile_auth_controller.issue_current', return_value=token_payload), \
                patch('controllers.mobile_auth_controller.UserModel.find_accounts_by_identifier',
                      return_value=[{'id': 11, 'password': '123'}]), \
                patch('controllers.mobile_auth_controller.UserModel.upgrade_password_hash') as upgrade_mock, \
                patch('controllers.mobile_auth_controller.UserModel.record_last_login') as last_login_mock:
            resp = client.post('/api/v1/mobile/auth/login', json={'identifier': 'bn11', 'password': '123'})
        self.assertEqual(resp.status_code, 200)
        upgrade_mock.assert_called_once_with(11, '123')
        last_login_mock.assert_called_once_with(11)
        clear_mock.assert_called_once()

        hashed_pw = hash_password('Secret@123')
        with patch('controllers.mobile_auth_controller.check_limit', return_value=(True, 0)), \
                patch('controllers.mobile_auth_controller.clear_failures') as clear_mock, \
                patch('controllers.mobile_auth_controller.mutation', side_effect=lambda op: op()), \
                patch('controllers.mobile_auth_controller.issue_current', return_value=token_payload), \
                patch('controllers.mobile_auth_controller.UserModel.find_accounts_by_identifier',
                      return_value=[{'id': 12, 'password': hashed_pw}]), \
                patch('controllers.mobile_auth_controller.UserModel.upgrade_password_hash') as upgrade_mock, \
                patch('controllers.mobile_auth_controller.UserModel.record_last_login') as last_login_mock:
            resp = client.post('/api/v1/mobile/auth/login', json={'identifier': 'bn12', 'password': 'Secret@123'})
        self.assertEqual(resp.status_code, 200)
        upgrade_mock.assert_not_called()
        last_login_mock.assert_called_once_with(12)
        clear_mock.assert_called_once()

        with patch('controllers.mobile_auth_controller.check_limit', return_value=(True, 0)), \
                patch('controllers.mobile_auth_controller.clear_failures') as clear_mock, \
                patch('controllers.mobile_auth_controller.mutation', side_effect=lambda op: op()), \
                patch('controllers.mobile_auth_controller.issue_current',
                      side_effect=MobileAuthError('ROLE_NOT_ALLOWED', 'Không được phép.', 403)), \
                patch('controllers.mobile_auth_controller.UserModel.find_accounts_by_identifier',
                      return_value=[{'id': 13, 'password': hashed_pw}]), \
                patch('controllers.mobile_auth_controller.UserModel.record_last_login') as last_login_mock:
            resp = client.post('/api/v1/mobile/auth/login', json={'identifier': 'staff13', 'password': 'Secret@123'})
        self.assertEqual(resp.status_code, 403)
        clear_mock.assert_not_called()
        last_login_mock.assert_not_called()


if __name__ == '__main__':
    unittest.main()
