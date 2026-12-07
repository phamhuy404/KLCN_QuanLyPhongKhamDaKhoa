from flask import Blueprint, render_template, request, abort, jsonify
from datetime import date, datetime, time
from decimal import Decimal
from models.article_model import ArticleModel
from models.clinic_model import ClinicModel
from models.banner_model import BannerModel
from models.user_model import UserModel
from models.feedback_model import FeedbackModel
import random
home_bp = Blueprint('home', __name__)

@home_bp.route('/')

@home_bp.route('/home')

def home():
    """Trang chủ cổng thông tin bệnh viện / phòng khám."""
    # Lấy ngẫu nhiên bài viết tin tức y tế từ CSDL
    articles = ArticleModel.get_all(limit=6, random_order=True)
    # Lấy ngẫu nhiên cẩm nang và hướng dẫn y tế từ CSDL
    handbooks = ArticleModel.get_handbooks(limit=3, random_order=True)
    stats = ClinicModel.get_dashboard_stats()
    banners = BannerModel.get_active()
    banner_list = list(banners) if banners else []
    banner_count = len(banner_list) if len(banner_list) > 0 else 1
    departments = ClinicModel.get_all_departments(active_only=True)
    # Hiển thị ngẫu nhiên các bác sĩ chuyên khoa thực tế từ CSDL
    raw_doctors = UserModel.get_all_doctors()
    doctors = list(raw_doctors) if raw_doctors else []
    random.shuffle(doctors)
    selected_doctors = doctors[:6]
    # Lấy ngẫu nhiên các phản hồi tích cực từ bệnh nhân trong CSDL
    all_positive = [f for f in FeedbackModel.get_all() if f.get('diem_danh_gia', 0) >= 4]
    random.shuffle(all_positive)
    feedbacks = all_positive[:4]
    return render_template(
        'home.html',
        articles=articles,
        handbooks=handbooks,
        stats=stats,
        banners=banners,
        banner_list=banner_list,
        banner_count=banner_count,
        departments=departments,
        doctors=selected_doctors,
        feedbacks=feedbacks
    )

@home_bp.route('/articles')

@home_bp.route('/tin-tuc')

def articles():
    """Trang cẩm nang y tế và danh sách tin tức sức khỏe."""
    active_category = request.args.get('category', '').strip()
    search_query = request.args.get('search', '').strip()
    all_articles = ArticleModel.get_all(category=active_category if active_category else None, search=search_query if search_query else None)
    categories = ArticleModel.get_categories()
    related_articles = ArticleModel.get_all(limit=4)
    # Xử lý danh mục và phân loại bài viết nổi bật hoàn toàn tại BackEnd
    active_category_name = None
    if active_category:
        for cat in categories:
            if cat.get('slug') == active_category:
                active_category_name = cat.get('name')
                break
        if not active_category_name:
            active_category_name = active_category
    has_filter = bool(active_category or search_query)
    featured = None
    remaining_articles = all_articles
    if not has_filter and len(all_articles) > 0:
        featured = all_articles[0]
        remaining_articles = all_articles[1:]
    return render_template(
        'articles.html',
        articles=all_articles,
        categories=categories,
        related_articles=related_articles,
        active_category=active_category,
        active_category_name=active_category_name,
        featured=featured,
        remaining_articles=remaining_articles,
        total_articles=len(all_articles),
        total_pages=1,
        current_page=1,
    )

@home_bp.route('/articles/<slug>')

def article_detail(slug):
    """Trang xem chi tiết một bài viết theo slug."""
    article = ArticleModel.get_by_slug(slug)
    if article is None:
        abort(404)
    all_arts = ArticleModel.get_all(limit=6)
    related_articles = [a for a in all_arts if a['id'] != article['id']][:3]
    sidebar_latest = [a for a in all_arts if a['id'] != article['id']][:5]
    return render_template(
        'article_detail.html',
        article=article,
        related_articles=related_articles,
        prev_article=None,
        next_article=None,
        categories=ArticleModel.get_categories(),
        sidebar_latest=sidebar_latest,
    )


@home_bp.route('/departments')
@home_bp.route('/chuyen-khoa')
def departments():
    """Trang danh sách toàn bộ các chuyên khoa y tế mũi nhọn."""
    depts, rooms, services = ClinicModel.get_public_departments_bundle()
    rooms_by_dept = {}
    for r in rooms:
        rooms_by_dept.setdefault(r['chuyen_khoa_id'], []).append(dict(r))

    services_by_dept = {}
    for s in services:
        services_by_dept.setdefault(s['chuyen_khoa_id'], []).append(dict(s))

    raw_doctors = UserModel.get_all_doctors()
    doctors_by_dept = {}
    for d in (raw_doctors or []):
        doctors_by_dept.setdefault(d.get('chuyen_khoa_id'), []).append(d)

    for dep in depts:
        dep_id = dep['id']
        dep['rooms'] = rooms_by_dept.get(dep_id, [])
        dep['doctors'] = doctors_by_dept.get(dep_id, [])
        dep['services'] = services_by_dept.get(dep_id, [])
        dep['room_count'] = len(dep['rooms'])
        dep['doctor_count'] = len(dep['doctors'])
        dep['service_count'] = len(dep['services'])
        dep['gia_kham_val'] = float(dep.get('gia_kham_mac_dinh') or 150000)

    return render_template(
        'departments.html',
        departments=depts,
        total_departments=len(depts), total_rooms=len(rooms)
    )

@home_bp.route('/doctors')
@home_bp.route('/doi-ngu-bac-si')
def doctors():
    """Trang danh sách đội ngũ y bác sĩ và nhân viên y tế."""
    raw_doctors = UserModel.get_all_doctors()
    doctors_list = list(raw_doctors) if raw_doctors else []
    other_staff = UserModel.get_public_support_staff()

    # Nhóm bác sĩ theo từng chuyên khoa
    departments_doctors = []
    dept_map = {}
    for d in doctors_list:
        ck_id = d.get('chuyen_khoa_id') or 0
        ck_name = d.get('ten_khoa') or 'Chuyên khoa khác'
        if ck_id not in dept_map:
            dept_obj = {
                'id': ck_id,
                'ten_khoa': ck_name,
                'doctors': []
            }
            dept_map[ck_id] = dept_obj
            departments_doctors.append(dept_obj)
        dept_map[ck_id]['doctors'].append(d)

    # Phân nhóm nhân viên y tế hỗ trợ
    support_staff = {
        'ktv': [s for s in other_staff if s['ma_vai_tro'] == 'KTV'],
        'duocsi': [s for s in other_staff if s['ma_vai_tro'] == 'DUOCSI'],
        'letan': [s for s in other_staff if s['ma_vai_tro'] == 'LETAN'],
    }

    return render_template(
        'doctors.html',
        departments_doctors=departments_doctors,
        support_staff=support_staff,
        total_doctors=len(doctors_list),
        total_staff=len(other_staff),
        total_personnel=len(doctors_list) + len(other_staff)
    )

@home_bp.route('/services')
@home_bp.route('/bang-gia')
@home_bp.route('/pricing')
def pricing():
    """Bảng giá dịch vụ khám chữa bệnh và viện phí niêm yết công khai."""
    services = ClinicModel.get_public_pricing_services()

    # Nhóm dịch vụ theo chuyên khoa và loại khám
    departments_pricing = []
    departments_map = {}
    for s in services:
        don_gia = float(s.get('don_gia') or 0)
        from core.billing_policy import invoice_totals
        bhyt_pt = int(s.get('bhyt_chi_tra_pt') if s.get('bhyt_chi_tra_pt') is not None else 0); s['bhyt_chi_tra_pt'] = bhyt_pt; totals = invoice_totals(don_gia, bhyt_pt > 0, bhyt_percent=bhyt_pt)
        tien_bhyt = float(totals['tien_bhyt'])
        gia_sau_bhyt = float(totals['thanh_tien'])
        s['don_gia_val'] = don_gia
        s['tien_bhyt_val'] = tien_bhyt
        s['gia_sau_bhyt_val'] = gia_sau_bhyt
        s['has_bhyt'] = bhyt_pt > 0

        ck_id = s.get('chuyen_khoa_id') or 0
        ck_name = s.get('ten_khoa') or 'Dịch Vụ Đa Khoa & Cận Lâm Sàng'
        ck_icon = s.get('icon') or 'fa-stethoscope'
        ck_ma = s.get('ma_khoa') or 'CHUNG'

        if ck_id not in departments_map:
            dept_obj = {
                'id': ck_id,
                'ten_khoa': ck_name,
                'ma_khoa': ck_ma,
                'icon': ck_icon,
                'groups': {},
                'services_count': 0
            }
            departments_map[ck_id] = dept_obj
            departments_pricing.append(dept_obj)

        dept_obj = departments_map[ck_id]
        dept_obj['services_count'] += 1
        loai = s.get('loai_dich_vu') or 'Khám bệnh'
        if loai not in dept_obj['groups']:
            dept_obj['groups'][loai] = []
        dept_obj['groups'][loai].append(s)

    total_services = len(services)
    bhyt_supported = sum(1 for s in services if s['has_bhyt'])

    return render_template(
        'pricing.html',
        departments_pricing=departments_pricing,
        total_services=total_services,
        bhyt_supported=bhyt_supported,
        dept_count=len(departments_pricing)
    )


@home_bp.route('/maintenance/patient')
def maintenance_patient():
    """Giao diện thông báo bảo trì nâng cấp dành cho Bệnh nhân."""
    from models.system_setting_model import SystemSettingModel
    from flask import session
    settings = SystemSettingModel.get_settings()
    is_preview = request.args.get('preview') == '1'
    is_admin = session.get('user', {}).get('vai_tro') == 'ADMIN'
    return render_template('maintenance/patient.html', settings=settings, is_preview=is_preview, is_admin=is_admin)

@home_bp.route('/maintenance/staff')
def maintenance_staff():
    """Giao diện thông báo bảo trì máy chủ dành cho Nhân viên y tế."""
    from models.system_setting_model import SystemSettingModel
    from flask import session
    settings = SystemSettingModel.get_settings()
    is_preview = request.args.get('preview') == '1'
    is_admin = session.get('user', {}).get('vai_tro') == 'ADMIN'
    return render_template('maintenance/staff.html', settings=settings, is_preview=is_preview, is_admin=is_admin)


@home_bp.route('/chinh-sach-bao-mat')
@home_bp.route('/privacy-policy')
def privacy_policy():
    """Trang thông tin chính sách bảo mật và quyền riêng tư y tế."""
    return render_template('privacy_policy.html')


@home_bp.route('/kiosk')
def public_kiosk():
    """Màn hình sảnh TV Kiosk công khai, không bắt buộc đăng nhập nhân viên."""
    rooms = ClinicModel.get_all_rooms(active_only=True)
    return render_template('admin/kiosk.html', rooms=rooms, is_public_kiosk=True)


def _json_safe(value):
    if isinstance(value, dict):
        return {k: _json_safe(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [_json_safe(v) for v in value]
    if isinstance(value, (date, datetime, time)):
        return str(value)
    if isinstance(value, Decimal):
        return float(value)
    return value


def _query_public_pricing():
    services = ClinicModel.get_public_pricing_services()

    from core.billing_policy import invoice_totals, insurance_reduction
    departments_pricing = []
    departments_map = {}
    for s in services:
        don_gia = float(s.get('don_gia') or 0)
        bhyt_pt = int(s.get('bhyt_chi_tra_pt') if s.get('bhyt_chi_tra_pt') is not None else 0)
        totals = invoice_totals(don_gia, bhyt_pt > 0, bhyt_percent=bhyt_pt)
        s['don_gia_val'] = don_gia
        s['bhyt_chi_tra_pt'] = bhyt_pt
        s['tien_bhyt_val'] = float(totals['tien_bhyt'])
        s['gia_sau_bhyt_val'] = float(totals['thanh_tien'])
        s['has_bhyt'] = bhyt_pt > 0

        ck_id = s.get('chuyen_khoa_id') or 0
        ck_name = s.get('ten_khoa') or 'Dịch Vụ Đa Khoa và Cận Lâm Sàng'
        ck_icon = s.get('icon') or 'fa-stethoscope'
        ck_ma = s.get('ma_khoa') or 'CHUNG'
        s['ten_khoa_hien_thi'] = ck_name

        if ck_id not in departments_map:
            dept_obj = {
                'id': ck_id,
                'ten_khoa': ck_name,
                'ma_khoa': ck_ma,
                'icon': ck_icon,
                'groups': {},
                'services': [],
                'services_count': 0
            }
            departments_map[ck_id] = dept_obj
            departments_pricing.append(dept_obj)

        dept_obj = departments_map[ck_id]
        dept_obj['services_count'] += 1
        dept_obj['services'].append(s)
        loai = s.get('loai_dich_vu') or 'Khám bệnh'
        dept_obj['groups'].setdefault(loai, []).append(s)

    return {
        'services': services,
        'departments_pricing': departments_pricing,
        'total_services': len(services),
        'dept_count': len(departments_pricing),
        'insurance_reduction': float(insurance_reduction()),
    }


@home_bp.route('/api/v1/mobile/public/home', methods=['GET'])
def mobile_public_home():
    """API công khai cung cấp dữ liệu Trang chủ tinh gọn, Bảng giá và Tin tức y khoa cho ứng dụng di động."""
    articles = ArticleModel.get_all(limit=6)
    handbooks = ArticleModel.get_handbooks(limit=4, random_order=False)
    categories = ArticleModel.get_categories()
    banners = list(BannerModel.get_active() or [])
    departments = list(ClinicModel.get_all_departments(active_only=True) or [])
    all_doctors = list(UserModel.get_all_doctors() or [])
    doctor_counts = {}
    for doc in all_doctors:
        dep_id = doc.get('chuyen_khoa_id')
        if dep_id is not None:
            doctor_counts[dep_id] = doctor_counts.get(dep_id, 0) + 1
    for dep in departments:
        dep['so_bac_si'] = doctor_counts.get(dep.get('id'), 0)
    doctors = all_doctors[:8]
    pricing_data = _query_public_pricing()
    raw_feedbacks = FeedbackModel.get_all() or []
    public_feedbacks = []
    for item in raw_feedbacks:
        try:
            score = int(item.get('diem_danh_gia') or 0)
        except (TypeError, ValueError):
            score = 0
        if 4 <= score <= 5:
            public_feedbacks.append({
                'ten_benh_nhan': item.get('ten_benh_nhan') or 'Bệnh nhân',
                'diem_danh_gia': score,
                'chu_de': item.get('chu_de') or '',
                'noi_dung': item.get('noi_dung') or '',
                'ngay_tao': item.get('ngay_tao') or item.get('thoi_gian'),
            })
            if len(public_feedbacks) >= 5:
                break
    return jsonify(_json_safe({
        'success': True,
        'banners': banners,
        'departments': departments,
        'doctors': doctors,
        'articles': articles,
        'handbooks': handbooks,
        'categories': categories,
        'feedbacks': public_feedbacks,
        'pricing_preview': pricing_data['services'][:8],
        'departments_pricing': pricing_data['departments_pricing'],
        'total_services': pricing_data['total_services'],
        'insurance_reduction': pricing_data['insurance_reduction'],
    }))


@home_bp.route('/api/v1/mobile/public/pricing', methods=['GET'])
def mobile_public_pricing():
    """API công khai tra cứu bảng giá dịch vụ và viện phí có tính mức giảm BHYT."""
    pricing_data = _query_public_pricing()
    return jsonify(_json_safe({
        'success': True,
        **pricing_data,
    }))


@home_bp.route('/api/v1/mobile/public/articles', methods=['GET'])
def mobile_public_articles():
    """API công khai lấy danh sách tin tức và cẩm nang y khoa có lọc chuyên mục và tìm kiếm."""
    category = (request.args.get('category') or '').strip() or None
    search = (request.args.get('search') or '').strip() or None
    items = ArticleModel.get_all(category=category, search=search)
    categories = ArticleModel.get_categories()
    return jsonify(_json_safe({
        'success': True,
        'articles': items,
        'categories': categories,
        'total': len(items),
    }))


@home_bp.route('/api/v1/mobile/public/articles/<slug>', methods=['GET'])
def mobile_public_article_detail(slug):
    """API công khai đọc chi tiết một bài viết y khoa theo slug và tăng lượt xem."""
    article = ArticleModel.get_by_slug(slug)
    if not article:
        return jsonify({'success': False, 'message': 'Không tìm thấy bài viết.'}), 404
    all_arts = ArticleModel.get_all(limit=6)
    related = [a for a in all_arts if a.get('id') != article.get('id')][:4]
    return jsonify(_json_safe({
        'success': True,
        'article': article,
        'related_articles': related,
    }))
