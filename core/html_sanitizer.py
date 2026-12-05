"""Làm sạch nội dung HTML bài viết phía máy chủ để ngăn chặn Stored XSS."""
from html import escape
from html.parser import HTMLParser
from urllib.parse import urlparse

_ALLOWED_TAGS = frozenset({
    'p', 'br', 'strong', 'b', 'em', 'i', 'u', 's',
    'ul', 'ol', 'li', 'h1', 'h2', 'h3', 'h4', 'h5', 'h6',
    'blockquote', 'pre', 'code', 'hr', 'a', 'img', 'span', 'div',
    'table', 'thead', 'tbody', 'tr', 'th', 'td',
})

_VOID_TAGS = frozenset({'br', 'hr', 'img'})

_DROP_CONTENT_TAGS = frozenset({'script', 'style', 'iframe', 'object', 'embed', 'svg', 'math'})

_ALLOWED_ATTRS = {
    'a': frozenset({'href', 'title', 'target', 'rel'}),
    'img': frozenset({'src', 'alt', 'title', 'width', 'height'}),
    'td': frozenset({'colspan', 'rowspan'}),
    'th': frozenset({'colspan', 'rowspan'}),
}


def _is_safe_url(value):
    raw = (value or '').strip()
    if not raw:
        return False
    if raw.startswith(('/', '#')):
        return not raw.startswith('//')
    parsed = urlparse(raw)
    return parsed.scheme.lower() in ('http', 'https', 'mailto')


class _SafeHTMLParser(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=False)
        self._parts = []
        self._drop_depth = 0

    def handle_starttag(self, tag, attrs):
        tag_lower = tag.lower()
        if tag_lower in _DROP_CONTENT_TAGS:
            self._drop_depth += 1
            return
        if self._drop_depth > 0 or tag_lower not in _ALLOWED_TAGS:
            return

        allowed = _ALLOWED_ATTRS.get(tag_lower, frozenset())
        safe_attrs = []
        for attr_name, attr_val in attrs:
            name_lower = (attr_name or '').lower()
            if name_lower.startswith('on') or name_lower not in allowed:
                continue
            val = (attr_val or '').strip()
            if name_lower in ('href', 'src') and not _is_safe_url(val):
                continue
            if tag_lower == 'a' and name_lower == 'target' and val not in ('_blank', '_self'):
                continue
            safe_attrs.append(f'{name_lower}="{escape(val, quote=True)}"')

        if tag_lower == 'a' and any(a.startswith('target="_blank"') for a in safe_attrs):
            if not any(a.startswith('rel=') for a in safe_attrs):
                safe_attrs.append('rel="noopener noreferrer"')

        attr_str = f" {' '.join(safe_attrs)}" if safe_attrs else ''
        self._parts.append(f'<{tag_lower}{attr_str}>')

    def handle_endtag(self, tag):
        tag_lower = tag.lower()
        if tag_lower in _DROP_CONTENT_TAGS:
            if self._drop_depth > 0:
                self._drop_depth -= 1
            return
        if self._drop_depth > 0 or tag_lower not in _ALLOWED_TAGS or tag_lower in _VOID_TAGS:
            return
        self._parts.append(f'</{tag_lower}>')

    def handle_data(self, data):
        if self._drop_depth == 0:
            self._parts.append(escape(data))

    def handle_entityref(self, name):
        if self._drop_depth == 0:
            self._parts.append(f'&{name};')

    def handle_charref(self, name):
        if self._drop_depth == 0:
            self._parts.append(f'&#{name};')

    def get_html(self):
        return ''.join(self._parts)


def sanitize_article_html(raw_html):
    """Loại bỏ thẻ/thuộc tính nguy hiểm khỏi HTML bài viết trước khi lưu vào CSDL."""
    if not raw_html:
        return ''
    parser = _SafeHTMLParser()
    parser.feed(str(raw_html))
    parser.close()
    return parser.get_html()
