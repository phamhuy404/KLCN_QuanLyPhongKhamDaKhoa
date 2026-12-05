# -*- coding: utf-8 -*-
import unittest

from core.html_sanitizer import sanitize_article_html
from core.security import hash_password, is_password_hashed, verify_password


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


if __name__ == '__main__':
    unittest.main()
