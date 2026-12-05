"""Làm sạch nội dung HTML bài viết phía máy chủ để ngăn chặn Stored XSS."""
import re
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

_DROP_CONTENT_TAGS = frozenset({'script', 'style', 'iframe', 'object', 'svg', 'math'})

_STYLE_AND_CLASS_TAGS = frozenset({
    'p', 'div', 'span', 'h1', 'h2', 'h3', 'h4', 'h5', 'h6', 'li', 'blockquote', 'pre',
})

_QUILL_CLASS_RE = re.compile(r'^ql-(?:align-(?:center|right|justify)|indent-[1-8]|syntax)$')
_SAFE_COLOR_RE = re.compile(
    r'^(?:#[0-9a-fA-F]{3,6}|rgba?\(\s*(?:\d{1,3}\s*,\s*){2}\d{1,3}(?:\s*,\s*(?:0|1|0?\.\d+))?\s*\)|[a-zA-Z]{3,20})$'
)
_SAFE_TEXT_ALIGN_RE = re.compile(r'^(?:left|right|center|justify)$')
_SAFE_DATA_IMAGE_RE = re.compile(
    r'^data:image/(?:png|jpeg|jpg|gif|webp);base64,[A-Za-z0-9+/=\s]+$',
    re.IGNORECASE,
)

_ALLOWED_ATTRS = {
    'a': frozenset({'href', 'title', 'target', 'rel'}),
    'img': frozenset({'src', 'alt', 'title', 'width', 'height'}),
    'td': frozenset({'colspan', 'rowspan'}),
    'th': frozenset({'colspan', 'rowspan'}),
}


def _is_safe_url(value, allow_data_image=False):
    raw = (value or '').strip()
    if not raw:
        return False
    if allow_data_image and _SAFE_DATA_IMAGE_RE.match(raw):
        return True
    if re.search(r'[\x00-\x1f\x7f]', raw):
        return False
    if raw.startswith(('/', '#')):
        return not raw.startswith('//')
    parsed = urlparse(raw)
    return parsed.scheme.lower() in ('http', 'https', 'mailto')


def _sanitize_class(value):
    tokens = [t.strip() for t in (value or '').split() if _QUILL_CLASS_RE.match(t.strip())]
    return ' '.join(tokens)


def _sanitize_style(value):
    safe_pairs = []
    for item in (value or '').split(';'):
        if ':' not in item:
            continue
        prop, val = item.split(':', 1)
        prop_clean = prop.strip().lower()
        val_clean = val.strip()
        if prop_clean in ('color', 'background-color') and _SAFE_COLOR_RE.match(val_clean):
            safe_pairs.append(f'{prop_clean}: {val_clean}')
        elif prop_clean == 'text-align' and _SAFE_TEXT_ALIGN_RE.match(val_clean.lower()):
            safe_pairs.append(f'{prop_clean}: {val_clean.lower()}')
    return '; '.join(safe_pairs)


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
        if tag_lower in _STYLE_AND_CLASS_TAGS:
            allowed = allowed | {'class', 'style'}
        safe_attrs = []
        for attr_name, attr_val in attrs:
            name_lower = (attr_name or '').lower()
            if name_lower.startswith('on') or name_lower not in allowed:
                continue
            val = (attr_val or '').strip()
            if name_lower in ('href', 'src'):
                if not _is_safe_url(val, allow_data_image=(tag_lower == 'img' and name_lower == 'src')):
                    continue
            elif name_lower == 'class':
                val = _sanitize_class(val)
                if not val:
                    continue
            elif name_lower == 'style':
                val = _sanitize_style(val)
                if not val:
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
