"""Bảo vệ CSRF theo session cho các form HTML và API dựa trên cookie."""
import secrets
from flask import session, request, jsonify, render_template

_MUTATION_METHODS = frozenset({'POST', 'PUT', 'PATCH', 'DELETE'})
_EXEMPT_PREFIXES = (
    '/api/v1/mobile/',
    '/api/payment/webhook',
    '/forgot-password',
)


def generate_csrf_token():
    """Tạo hoặc trả về CSRF token gắn với phiên làm việc hiện tại."""
    token = session.get('_csrf_token')
    if not token or not isinstance(token, str):
        token = secrets.token_urlsafe(32)
        session['_csrf_token'] = token
    return token


def _extract_submitted_token():
    """Lấy CSRF token từ header, form hoặc JSON body."""
    header_token = request.headers.get('X-CSRF-Token') or request.headers.get('X-CSRFToken')
    if header_token:
        return header_token.strip()
    form_token = request.form.get('csrf_token')
    if form_token:
        return form_token.strip()
    if request.is_json:
        payload = request.get_json(silent=True)
        if isinstance(payload, dict):
            raw = payload.get('_csrf_token') or payload.get('csrf_token')
            if isinstance(raw, str):
                return raw.strip()
    return ''


def init_csrf(app):
    """Đăng ký Jinja global csrf_token và bộ kiểm tra CSRF trước mỗi request."""
    app.jinja_env.globals['csrf_token'] = generate_csrf_token

    @app.before_request
    def _csrf_protect():
        if request.method not in _MUTATION_METHODS:
            return None
        if app.config.get('WTF_CSRF_ENABLED') is False:
            return None
        if not app.config.get('CSRF_ENABLED', not app.testing):
            return None
        if request.path.startswith(_EXEMPT_PREFIXES):
            return None

        expected = session.get('_csrf_token')
        submitted = _extract_submitted_token()
        if not expected or not submitted or not secrets.compare_digest(str(expected), str(submitted)):
            if request.path.startswith('/api/') or request.is_json:
                return jsonify({
                    'success': False,
                    'error_code': 'CSRF_INVALID',
                    'message': 'Phiên biểu mẫu không hợp lệ hoặc đã hết hạn (CSRF). Vui lòng tải lại trang.'
                }), 403
            return render_template(
                'errors/error.html',
                error_code=403,
                title='Phiên biểu mẫu không hợp lệ',
                message='Yêu cầu không vượt qua kiểm tra bảo mật CSRF. Vui lòng tải lại trang và thử lại.'
            ), 403
        return None
