import time
from datetime import datetime
from core.database import get_db

class ClinicModel:
    """Model quản lý danh mục chuyên khoa, phòng khám, dịch vụ và thống kê KPI."""

    _CACHE = {}
    _CACHE_TTL = 60.0

    @classmethod
    def _get_cache(cls, key):
        item = cls._CACHE.get(key)
        if item and (time.monotonic() - item['time'] < cls._CACHE_TTL):
            return item['data']
        return None

    @classmethod
    def _set_cache(cls, key, data):
        cls._CACHE[key] = {'time': time.monotonic(), 'data': data}

    @classmethod
    def clear_cache(cls, prefix=None):
        if prefix:
            keys_to_del = [k for k in cls._CACHE if k.startswith(prefix)]
            for k in keys_to_del:
                cls._CACHE.pop(k, None)
        else:
            cls._CACHE.clear()

    # 1. QUẢN LÝ CHUYÊN KHOA
    @classmethod
    def get_all_departments(cls, active_only=False):
        """Lấy toàn bộ danh sách chuyên khoa y tế kèm bộ nhớ đệm tăng tốc độ tải trang."""
        cache_key = f'departments_{active_only}'
        cached = cls._get_cache(cache_key)
        if cached is not None:
            return [dict(d) for d in cached]

        conn = get_db()
        cursor = conn.cursor()
        if active_only:
            cursor.execute('SELECT * FROM chuyen_khoa WHERE trang_thai = 1 ORDER BY id ASC')
        else:
            cursor.execute('SELECT * FROM chuyen_khoa ORDER BY id ASC')
        departments = [dict(r) for r in cursor.fetchall()]
        conn.close()
        cls._set_cache(cache_key, departments)
        return departments

    @staticmethod
    def get_department_by_id(dep_id):
        """Lấy thông tin một chuyên khoa theo ID."""
        conn = get_db()
        cursor = conn.cursor()
        cursor.execute('SELECT * FROM chuyen_khoa WHERE id = ?', (dep_id,))
        row = cursor.fetchone()
        conn.close()
        return dict(row) if row else None

    @staticmethod
    def create_department(ma_khoa, ten_khoa, mo_ta='', icon='fa-stethoscope', gia_kham=150000.0):
        """Thêm chuyên khoa mới vào hệ thống."""
        ma_khoa = (ma_khoa or '').strip().upper()
        ten_khoa = (ten_khoa or '').strip()
        if not ma_khoa or not ten_khoa:
            return False, "Mã khoa và tên chuyên khoa là bắt buộc!"

        try:
            gia_kham = float(gia_kham)
            if gia_kham < 0:
                gia_kham = 0.0
        except (ValueError, TypeError):
            gia_kham = 150000.0

        conn = get_db()
        cursor = conn.cursor()
        try:
            cursor.execute('SELECT id FROM chuyen_khoa WHERE ma_khoa = ?', (ma_khoa,))
            if cursor.fetchone():
                conn.close()
                return False, f"Mã chuyên khoa '{ma_khoa}' đã tồn tại!"

            cursor.execute('''
                INSERT INTO chuyen_khoa (ma_khoa, ten_khoa, mo_ta, icon, gia_kham_mac_dinh, trang_thai)
                VALUES (?, ?, ?, ?, ?, 1)
            ''', (ma_khoa, ten_khoa, mo_ta.strip(), icon or 'fa-stethoscope', gia_kham))
            conn.commit()
            dep_id = cursor.lastrowid
            conn.close()
            ClinicModel.clear_cache('departments_')
            return True, dep_id
        except Exception as e:
            conn.rollback()
            conn.close()
            return False, f"Lỗi tạo chuyên khoa: {str(e)}"

    @staticmethod
    def update_department(dep_id, ma_khoa, ten_khoa, mo_ta='', icon='fa-stethoscope', gia_kham=150000.0, trang_thai=1):
        """Cập nhật thông tin chuyên khoa."""
        ma_khoa = (ma_khoa or '').strip().upper()
        ten_khoa = (ten_khoa or '').strip()
        if not ma_khoa or not ten_khoa:
            return False, "Mã khoa và tên chuyên khoa là bắt buộc!"

        try:
            gia_kham = float(gia_kham)
            trang_thai = int(trang_thai)
        except (ValueError, TypeError):
            pass

        conn = get_db()
        cursor = conn.cursor()
        try:
            cursor.execute('SELECT id FROM chuyen_khoa WHERE ma_khoa = ? AND id != ?', (ma_khoa, dep_id))
            if cursor.fetchone():
                conn.close()
                return False, f"Mã chuyên khoa '{ma_khoa}' đã thuộc về chuyên khoa khác!"

            cursor.execute('''
                UPDATE chuyen_khoa
                SET ma_khoa = ?, ten_khoa = ?, mo_ta = ?, icon = ?, gia_kham_mac_dinh = ?, trang_thai = ?
                WHERE id = ?
            ''', (ma_khoa, ten_khoa, mo_ta.strip(), icon, gia_kham, trang_thai, dep_id))
            conn.commit()
            conn.close()
            ClinicModel._clear_cache('departments_')
            return True, "Cập nhật chuyên khoa thành công!"
        except Exception as e:
            conn.rollback()
            conn.close()
            return False, f"Lỗi cập nhật: {str(e)}"

    @staticmethod
    def toggle_department_status(dep_id):
        """Bật/tắt trạng thái hoạt động của chuyên khoa."""
        conn = get_db()
        cursor = conn.cursor()
        try:
            cursor.execute('SELECT trang_thai FROM chuyen_khoa WHERE id = ?', (dep_id,))
            row = cursor.fetchone()
            if not row:
                conn.close()
                return False, "Không tìm thấy chuyên khoa!"
            new_status = 0 if row['trang_thai'] else 1
            cursor.execute('UPDATE chuyen_khoa SET trang_thai = ? WHERE id = ?', (new_status, dep_id))
            conn.commit()
            conn.close()
            ClinicModel._clear_cache('departments_')
            return True, new_status
        except Exception as e:
            conn.rollback()
            conn.close()
            return False, str(e)

    @staticmethod
    def delete_department(dep_id):
        """Xóa chuyên khoa (chỉ cho phép khi chưa có dữ liệu tham chiếu lịch sử)."""
        conn = get_db()
        cursor = conn.cursor()
        try:
            # Kiểm tra ràng buộc
            cursor.execute('SELECT COUNT(*) as cnt FROM phong_kham WHERE chuyen_khoa_id = ?', (dep_id,))
            if cursor.fetchone()['cnt'] > 0:
                conn.close()
                return False, "Không thể xóa cứng vì chuyên khoa đang liên kết với các phòng khám vật lý! Hãy chuyển sang Vô hiệu hóa."

            cursor.execute('SELECT COUNT(*) as cnt FROM bac_si WHERE chuyen_khoa_id = ?', (dep_id,))
            if cursor.fetchone()['cnt'] > 0:
                conn.close()
                return False, "Không thể xóa cứng vì đang có bác sĩ thuộc chuyên khoa này! Hãy chuyển sang Vô hiệu hóa."

            cursor.execute('SELECT COUNT(*) as cnt FROM lich_hen WHERE chuyen_khoa_id = ?', (dep_id,))
            if cursor.fetchone()['cnt'] > 0:
                conn.close()
                return False, "Không thể xóa cứng vì đã có lịch hẹn khám đăng ký chuyên khoa này! Hãy chuyển sang Vô hiệu hóa."

            cursor.execute('DELETE FROM chuyen_khoa WHERE id = ?', (dep_id,))
            conn.commit()
            conn.close()
            ClinicModel._clear_cache('departments_')
            return True, "Đã xóa chuyên khoa thành công!"
        except Exception as e:
            conn.rollback()
            conn.close()
            return False, f"Lỗi xóa chuyên khoa: {str(e)}"

    # 2. QUẢN LÝ PHÒNG KHÁM
    @staticmethod
    def get_all_rooms(active_only=False):
        """Lấy danh sách các phòng khám vật lý."""
        conn = get_db()
        cursor = conn.cursor()
        sql = '''
            SELECT pk.*, ck.ten_khoa 
            FROM phong_kham pk
            JOIN chuyen_khoa ck ON pk.chuyen_khoa_id = ck.id
        '''
        if active_only:
            sql += ' WHERE pk.trang_thai = 1'
        sql += ' ORDER BY pk.id ASC'
        cursor.execute(sql)
        rooms = [dict(r) for r in cursor.fetchall()]
        conn.close()
        return rooms

    @staticmethod
    def get_room_by_id(room_id):
        """Lấy thông tin phòng khám theo ID."""
        conn = get_db()
        cursor = conn.cursor()
        cursor.execute('''
            SELECT pk.*, ck.ten_khoa 
            FROM phong_kham pk
            JOIN chuyen_khoa ck ON pk.chuyen_khoa_id = ck.id
            WHERE pk.id = ?
        ''', (room_id,))
        row = cursor.fetchone()
        conn.close()
        return dict(row) if row else None

    @staticmethod
    def create_room(chuyen_khoa_id, ma_phong, ten_phong, vi_tri_tang='Tầng 1'):
        """Tạo phòng khám mới."""
        ma_phong = (ma_phong or '').strip().upper()
        ten_phong = (ten_phong or '').strip()
        if not chuyen_khoa_id or not ma_phong or not ten_phong:
            return False, "Vui lòng nhập đầy đủ chuyên khoa, mã phòng và tên phòng!"

        conn = get_db()
        cursor = conn.cursor()
        try:
            cursor.execute('SELECT id FROM chuyen_khoa WHERE id = ?', (chuyen_khoa_id,))
            if not cursor.fetchone():
                conn.close()
                return False, "Chuyên khoa được chọn không tồn tại!"

            cursor.execute('SELECT id FROM phong_kham WHERE ma_phong = ?', (ma_phong,))
            if cursor.fetchone():
                conn.close()
                return False, f"Mã phòng '{ma_phong}' đã tồn tại!"

            cursor.execute('''
                INSERT INTO phong_kham (chuyen_khoa_id, ma_phong, ten_phong, vi_tri_tang, trang_thai)
                VALUES (?, ?, ?, ?, 1)
            ''', (chuyen_khoa_id, ma_phong, ten_phong, vi_tri_tang or 'Tầng 1'))
            conn.commit()
            r_id = cursor.lastrowid
            conn.close()
            return True, r_id
        except Exception as e:
            conn.rollback()
            conn.close()
            return False, f"Lỗi tạo phòng khám: {str(e)}"

    @staticmethod
    def update_room(room_id, chuyen_khoa_id=None, ma_phong=None, ten_phong=None, vi_tri_tang=None, trang_thai=None):
        """Cập nhật thông tin phòng khám."""
        conn = get_db()
        cursor = conn.cursor()
        try:
            cursor.execute('SELECT chuyen_khoa_id, ma_phong, ten_phong, vi_tri_tang, trang_thai FROM phong_kham WHERE id = ?', (room_id,))
            cur_room = cursor.fetchone()
            if not cur_room:
                conn.close()
                return False, "Không tìm thấy phòng khám!"

            chuyen_khoa_id = chuyen_khoa_id or cur_room['chuyen_khoa_id']
            ma_phong = (ma_phong or cur_room['ma_phong'] or '').strip().upper()
            ten_phong = (ten_phong or cur_room['ten_phong'] or '').strip()
            vi_tri_tang = vi_tri_tang or cur_room.get('vi_tri_tang') or 'Tầng 1'
            trang_thai = int(trang_thai) if trang_thai is not None else cur_room.get('trang_thai', 1)

            if not chuyen_khoa_id or not ma_phong or not ten_phong:
                conn.close()
                return False, "Thông tin phòng khám không được để trống!"

            cursor.execute('SELECT id FROM phong_kham WHERE ma_phong = ? AND id != ?', (ma_phong, room_id))
            if cursor.fetchone():
                conn.close()
                return False, f"Mã phòng '{ma_phong}' đã được sử dụng bởi phòng khác!"

            cursor.execute('''
                UPDATE phong_kham
                SET chuyen_khoa_id = ?, ma_phong = ?, ten_phong = ?, vi_tri_tang = ?, trang_thai = ?
                WHERE id = ?
            ''', (chuyen_khoa_id, ma_phong, ten_phong, vi_tri_tang, int(trang_thai), room_id))
            conn.commit()
            conn.close()
            return True, "Cập nhật phòng khám thành công!"
        except Exception as e:
            conn.rollback()
            conn.close()
            return False, f"Lỗi cập nhật: {str(e)}"

    @staticmethod
    def toggle_room_status(room_id):
        """Bật/tắt trạng thái hoạt động của phòng khám."""
        conn = get_db()
        cursor = conn.cursor()
        try:
            cursor.execute('SELECT trang_thai FROM phong_kham WHERE id = ?', (room_id,))
            row = cursor.fetchone()
            if not row:
                conn.close()
                return False, "Không tìm thấy phòng khám!"
            new_status = 0 if row['trang_thai'] else 1
            cursor.execute('UPDATE phong_kham SET trang_thai = ? WHERE id = ?', (new_status, room_id))
            conn.commit()
            conn.close()
            ClinicModel._clear_cache('departments_')
            return True, new_status
        except Exception as e:
            conn.rollback()
            conn.close()
            return False, str(e)

    @staticmethod
    def delete_room(room_id):
        """Xóa phòng khám (chỉ cho phép khi chưa có dữ liệu tham chiếu)."""
        conn = get_db()
        cursor = conn.cursor()
        try:
            cursor.execute('SELECT COUNT(*) as cnt FROM bac_si WHERE phong_kham_chinh_id = ?', (room_id,))
            if cursor.fetchone()['cnt'] > 0:
                conn.close()
                return False, "Phòng khám đang được bác sĩ chọn làm phòng khám chính! Hãy chuyển sang Vô hiệu hóa."

            cursor.execute('SELECT COUNT(*) as cnt FROM lich_lam_viec WHERE phong_kham_id = ?', (room_id,))
            if cursor.fetchone()['cnt'] > 0:
                conn.close()
                return False, "Phòng khám đã có lịch trực được phân bổ! Hãy chuyển sang Vô hiệu hóa."

            cursor.execute('SELECT COUNT(*) as cnt FROM phieu_kham WHERE phong_kham_id = ?', (room_id,))
            if cursor.fetchone()['cnt'] > 0:
                conn.close()
                return False, "Phòng khám đã có bệnh nhân khám và phát sinh phiếu khám! Hãy chuyển sang Vô hiệu hóa."

            cursor.execute('DELETE FROM phong_kham WHERE id = ?', (room_id,))
            conn.commit()
            conn.close()
            return True, "Đã xóa phòng khám thành công!"
        except Exception as e:
            conn.rollback()
            conn.close()
            return False, f"Lỗi xóa phòng khám: {str(e)}"

    # 3. QUẢN LÝ DỊCH VỤ Y TẾ
    @staticmethod
    def get_all_services(active_only=False, category=None):
        """Lấy danh mục các dịch vụ kỹ thuật y tế và cận lâm sàng."""
        conn = get_db()
        cursor = conn.cursor()
        sql = '''
            SELECT dv.*, ck.ten_khoa 
            FROM dich_vu dv
            LEFT JOIN chuyen_khoa ck ON dv.chuyen_khoa_id = ck.id
            WHERE 1=1
        '''
        params = []
        if active_only:
            sql += ' AND dv.trang_thai = 1 AND (dv.chuyen_khoa_id IS NULL OR ck.trang_thai = 1)'
        if category and category != 'ALL':
            sql += ' AND dv.loai_dich_vu = ?'
            params.append(category)

        sql += ' ORDER BY COALESCE(dv.chuyen_khoa_id, 999) ASC, dv.loai_dich_vu ASC, dv.id ASC'
        cursor.execute(sql, tuple(params))
        services = [dict(r) for r in cursor.fetchall()]
        conn.close()
        return services

    @staticmethod
    def get_exam_services(active_only=True):
        """Lấy danh sách các loại hình khám chuyên ngành và thủ thuật có thể đăng ký cho bệnh nhân."""
        conn = get_db()
        cursor = conn.cursor()
        sql = '''
            SELECT dv.*, ck.ten_khoa, ck.ma_khoa
            FROM dich_vu dv
            LEFT JOIN chuyen_khoa ck ON dv.chuyen_khoa_id = ck.id
        '''
        if active_only:
            sql += ' WHERE dv.trang_thai = 1 AND ck.trang_thai = 1'
        else:
            sql += ' WHERE 1=1'
        sql += " AND dv.loai_dich_vu IN (N'Khám bệnh', N'Khám chuyên khoa')"
        sql += " ORDER BY COALESCE(dv.chuyen_khoa_id, 999) ASC, CASE WHEN dv.loai_dich_vu = N'Khám bệnh' THEN 0 WHEN dv.loai_dich_vu = N'Khám chuyên khoa' THEN 1 WHEN dv.loai_dich_vu = N'Thủ thuật' THEN 2 ELSE 3 END ASC, dv.id ASC"
        cursor.execute(sql)
        rows = [dict(r) for r in cursor.fetchall()]
        conn.close()
        return rows

    @staticmethod
    def ensure_specialized_services():
        """Khởi tạo bổ sung danh mục khám chuyên ngành và kỹ thuật phân theo từng chuyên khoa (idempotent)."""
        seed_items = [
            ('KHOA_NOI', 'DV_KHAM_NOI_TIMMACH', 'Khám chuyên sâu Tim mạch và Tăng huyết áp', 'Khám chuyên khoa', 200000.0, 80, 'Khám, đánh giá nguy cơ tim mạch, huyết áp và tư vấn phác đồ kiểm soát.'),
            ('KHOA_NOI', 'DV_KHAM_NOI_TIEUHOA', 'Khám chuyên sâu Tiêu hóa - Gan mật', 'Khám chuyên khoa', 200000.0, 80, 'Khám bệnh lý dạ dày, đại tràng, trào ngược và viêm gan mạn tính.'),
            ('KHOA_NOI', 'DV_KHAM_NOI_NOITIET', 'Khám chuyên sâu Nội tiết - Đái tháo đường - Tuyến giáp', 'Khám chuyên khoa', 200000.0, 80, 'Tầm soát và điều chỉnh phác đồ rối loạn chuyển hóa, đái tháo đường, tuyến giáp.'),
            ('KHOA_NOI', 'DV_KHAM_NOI_HOHAP', 'Khám chuyên sâu Hô hấp - Hen và COPD', 'Khám chuyên khoa', 210000.0, 80, 'Khám chuyên khoa phổi, hen phế quản và bệnh phổi tắc nghẽn mạn tính.'),
            ('KHOA_NOI', 'DV_TDCN_HOHAP_KY', 'Đo chức năng hô hấp ký (Spirometry)', 'Thăm dò chức năng', 180000.0, 80, 'Đánh giá dung tích sống và mức độ tắc nghẽn đường thở.'),
            ('KHOA_NGOAI', 'DV_KHAM_NGOAI_CXK', 'Khám chuyên sâu Ngoại Cơ xương khớp và Cột sống', 'Khám chuyên khoa', 200000.0, 80, 'Khám chấn thương, thoái hóa khớp, thoát vị đĩa đệm và bệnh lý cột sống.'),
            ('KHOA_NGOAI', 'DV_KHAM_NGOAI_TIETNIEU', 'Khám chuyên sâu Ngoại Tiết niệu - Sỏi thận', 'Khám chuyên khoa', 200000.0, 80, 'Khám sỏi đường tiết niệu, phì đại tuyến tiền liệt và rối loạn tiểu tiện.'),
            ('KHOA_NGOAI', 'DV_KHAM_NGOAI_HAUPHAU', 'Khám tái đánh giá Hậu phẫu và Chăm sóc vết mổ', 'Khám chuyên khoa', 160000.0, 80, 'Kiểm tra tiến triển liền thương sau phẫu thuật/tiểu phẫu.'),
            ('KHOA_NGOAI', 'DV_TT_THAY_BANG', 'Thay băng vô khuẩn và Cắt chỉ vết mổ', 'Thủ thuật', 120000.0, 80, 'Chăm sóc, sát khuẩn thay băng và cắt chỉ ngoại khoa.'),
            ('KHOA_NHI', 'DV_KHAM_NHI_DINHDUONG', 'Khám và Tư vấn Dinh dưỡng - Tăng trưởng Nhi khoa', 'Khám chuyên khoa', 180000.0, 80, 'Đánh giá biểu đồ tăng trưởng, vi chất và chế độ dinh dưỡng trẻ em.'),
            ('KHOA_NHI', 'DV_KHAM_NHI_HOHAP', 'Khám chuyên sâu Hô hấp - Dị ứng Nhi khoa', 'Khám chuyên khoa', 180000.0, 80, 'Khám viêm phế quản, hen suyễn và viêm mũi họng tái phát ở trẻ nhỏ.'),
            ('KHOA_NHI', 'DV_KHAM_NHI_TIEMCHUNG', 'Khám sàng lọc chuyên khoa trước tiêm chủng Trẻ em', 'Khám chuyên khoa', 120000.0, 0, 'Khám lâm sàng sàng lọc an toàn trước tiêm vắc-xin cho trẻ.'),
            ('KHOA_NHI', 'DV_TT_KHI_DUNG_NHI', 'Khí dung thuốc giãn phế quản Nhi khoa', 'Thủ thuật', 100000.0, 80, 'Phun khí dung hỗ trợ thông thoáng đường thở cho bệnh nhi.'),
            ('KHOA_RHM', 'DV_KHAM_RHM_CHINHNHA', 'Khám chuyên sâu Chỉnh nha và Khớp cắn', 'Khám chuyên khoa', 180000.0, 0, 'Khám phân tích khớp cắn, tư vấn chỉnh nha và phục hình thẩm mỹ.'),
            ('KHOA_RHM', 'DV_KHAM_RHM_NOINHA', 'Khám chuyên sâu Nội nha và Nha chu', 'Khám chuyên khoa', 180000.0, 80, 'Khám viêm tủy răng, viêm nha chu và bảo tồn răng thật.'),
            ('KHOA_RHM', 'DV_XQUANG_PANORAMA', 'Chụp X-Quang răng toàn cảnh Panorama kỹ thuật số', 'Chẩn đoán hình ảnh', 250000.0, 80, 'Khảo sát toàn bộ cung hàm, mầm răng khôn và xương hàm.'),
            ('KHOA_SAN', 'DV_KHAM_SAN_THAIKY', 'Khám thai định kỳ và Quản lý thai kỳ', 'Khám chuyên khoa', 220000.0, 80, 'Theo dõi sức khỏe mẹ và thai nhi theo từng quý thai kỳ.'),
            ('KHOA_SAN', 'DV_KHAM_SAN_PHUKHOA', 'Khám chuyên sâu Phụ khoa và Tầm soát cổ tử cung', 'Khám chuyên khoa', 220000.0, 80, 'Khám phụ khoa chuyên sâu và tư vấn tầm soát ung thư cổ tử cung.'),
            ('KHOA_SAN', 'DV_XN_PAPSMEAR', 'Xét nghiệm tế bào học cổ tử cung (Pap Smear)', 'Xét nghiệm', 280000.0, 50, 'Tầm soát sớm biến đổi tế bào cổ tử cung.'),
            ('KHOA_SAN', 'DV_TDCN_MONITOR_SAN', 'Đo tim thai và cơn gò tử cung (Monitoring sản khoa)', 'Thăm dò chức năng', 180000.0, 80, 'Theo dõi biểu đồ nhịp tim thai và hoạt động cơ tử cung.'),
            ('KHOA_TMH', 'DV_KHAM_TMH_NOISOI', 'Khám chuyên sâu Nội soi Tai - Mũi - Họng ống mềm', 'Khám chuyên khoa', 240000.0, 80, 'Nội soi chẩn đoán viêm xoang, polyp mũi, hạ họng và dây thanh quản.'),
            ('KHOA_TMH', 'DV_KHAM_TMH_THINHHOC', 'Khám chuyên sâu Thính học và Rối loạn tiền đình', 'Khám chuyên khoa', 220000.0, 80, 'Khám ù tai, nghe kém, chóng mặt ngoại biên và rối loạn tiền đình.'),
            ('KHOA_TMH', 'DV_TDCN_THINH_LUC', 'Đo thính lực đơn âm và Nhĩ lượng đồ', 'Thăm dò chức năng', 200000.0, 80, 'Đánh giá ngưỡng nghe và chức năng tai giữa.'),
            ('KHOA_MAT', 'DV_KHAM_MAT_DAYMAT', 'Khám chuyên sâu Đáy mắt và Tầm soát Glôcôm', 'Khám chuyên khoa', 220000.0, 80, 'Soi đáy mắt, đánh giá võng mạc đái tháo đường/tăng huyết áp và nhãn áp.'),
            ('KHOA_MAT', 'DV_KHAM_MAT_KHUCXA', 'Khám chuyên sâu Khúc xạ và Thị giác học đường', 'Khám chuyên khoa', 180000.0, 50, 'Đo khúc xạ chuyên sâu cận - viễn - loạn thị và điều tiết mắt.'),
            ('KHOA_MAT', 'DV_TDCN_NHAN_AP', 'Đo nhãn áp không tiếp xúc và Soi góc tiền phòng', 'Thăm dò chức năng', 150000.0, 80, 'Tầm soát tăng nhãn áp và bệnh lý bán phần trước nhãn cầu.'),
            ('KHOA_CLS', 'DV_XN_HBA1C', 'Định lượng HbA1c máu (Kiểm soát đường huyết 3 tháng)', 'Xét nghiệm', 140000.0, 80, 'Đánh giá chỉ số đường huyết trung bình trong 8-12 tuần.'),
            ('KHOA_CLS', 'DV_XN_LIPID_MAU', 'Bộ xét nghiệm Mỡ máu 4 chỉ số (Cholesterol, Triglyceride, HDL, LDL)', 'Xét nghiệm', 180000.0, 80, 'Đánh giá rối loạn lipid máu và nguy cơ xơ vữa mạch.'),
            ('KHOA_CLS', 'DV_SIEU_AM_TIM', 'Siêu âm Doppler màu Tim và Van tim', 'Chẩn đoán hình ảnh', 320000.0, 80, 'Đánh giá chức năng co bóp cơ tim, buồng tim và hệ thống van tim.'),
            ('KHOA_CLS', 'DV_SIEU_AM_GIAP', 'Siêu âm Doppler tuyến giáp độ phân giải cao', 'Chẩn đoán hình ảnh', 200000.0, 80, 'Tầm soát nhân giáp, nang giáp và phân loại TIRADS.'),
        ]
        conn = get_db()
        cursor = conn.cursor()
        inserted = 0
        try:
            cursor.execute('SELECT id, ma_khoa FROM chuyen_khoa')
            dept_map = {str(r['ma_khoa']).strip().upper(): r['id'] for r in cursor.fetchall() if r.get('ma_khoa')}
            for ma_khoa, ma_dv, ten_dv, loai_dv, don_gia, bhyt_pt, mo_ta in seed_items:
                ck_id = dept_map.get(ma_khoa)
                if not ck_id:
                    continue
                cursor.execute('SELECT id FROM dich_vu WHERE ma_dich_vu = ?', (ma_dv,))
                if cursor.fetchone():
                    continue
                cursor.execute('''
                    INSERT INTO dich_vu (chuyen_khoa_id, ma_dich_vu, ten_dich_vu, loai_dich_vu, don_gia, bhyt_chi_tra_pt, mo_ta, trang_thai)
                    VALUES (?, ?, ?, ?, ?, ?, ?, 1)
                ''', (ck_id, ma_dv, ten_dv, loai_dv, don_gia, bhyt_pt, mo_ta))
                inserted += 1
            conn.commit()
            conn.close()
            return True, inserted
        except Exception as e:
            conn.rollback()
            conn.close()
            return False, str(e)

    @staticmethod
    def get_service_by_id(service_id):
        """Lấy thông tin dịch vụ theo ID."""
        conn = get_db()
        cursor = conn.cursor()
        cursor.execute('''
            SELECT dv.*, ck.ten_khoa 
            FROM dich_vu dv
            LEFT JOIN chuyen_khoa ck ON dv.chuyen_khoa_id = ck.id
            WHERE dv.id = ?
        ''', (service_id,))
        row = cursor.fetchone()
        conn.close()
        return dict(row) if row else None

    @staticmethod
    def create_service(chuyen_khoa_id, ma_dich_vu, ten_dich_vu, loai_dich_vu='Khám bệnh', don_gia=0.0, bhyt_chi_tra_pt=0, mo_ta=''):
        """Thêm dịch vụ kỹ thuật y tế mới với kiểm tra ràng buộc chặt chẽ."""
        ma_dich_vu = (ma_dich_vu or '').strip().upper()
        ten_dich_vu = (ten_dich_vu or '').strip()
        if not ma_dich_vu or not ten_dich_vu:
            return False, "Mã dịch vụ và tên dịch vụ là bắt buộc!"

        from core.validators import validate_service_data
        ok_srv, err_srv = validate_service_data({
            'ten_dich_vu': ten_dich_vu,
            'don_gia': don_gia,
            'bhyt_chi_tra_pt': bhyt_chi_tra_pt
        })
        if not ok_srv:
            return False, list(err_srv.values())[0]

        try:
            don_gia = float(don_gia)
            bhyt_chi_tra_pt = int(bhyt_chi_tra_pt)
        except (ValueError, TypeError):
            don_gia = 0.0
            bhyt_chi_tra_pt = 0

        conn = get_db()
        cursor = conn.cursor()
        try:
            cursor.execute('SELECT id FROM dich_vu WHERE ma_dich_vu = ?', (ma_dich_vu,))
            if cursor.fetchone():
                conn.close()
                return False, f"Mã dịch vụ '{ma_dich_vu}' đã tồn tại!"

            cursor.execute('''
                INSERT INTO dich_vu (chuyen_khoa_id, ma_dich_vu, ten_dich_vu, loai_dich_vu, don_gia, bhyt_chi_tra_pt, mo_ta, trang_thai)
                VALUES (?, ?, ?, ?, ?, ?, ?, 1)
            ''', (chuyen_khoa_id if chuyen_khoa_id else None, ma_dich_vu, ten_dich_vu, loai_dich_vu or 'Khám bệnh', don_gia, bhyt_chi_tra_pt, mo_ta.strip()))
            conn.commit()
            srv_id = cursor.lastrowid
            conn.close()
            return True, srv_id
        except Exception as e:
            conn.rollback()
            conn.close()
            return False, f"Lỗi tạo dịch vụ: {str(e)}"

    @staticmethod
    def update_service(service_id, chuyen_khoa_id, ma_dich_vu, ten_dich_vu, loai_dich_vu='Khám bệnh', don_gia=0.0, bhyt_chi_tra_pt=0, mo_ta='', trang_thai=1):
        """Cập nhật thông tin dịch vụ kỹ thuật."""
        ma_dich_vu = (ma_dich_vu or '').strip().upper()
        ten_dich_vu = (ten_dich_vu or '').strip()
        if not ma_dich_vu or not ten_dich_vu:
            return False, "Mã dịch vụ và tên dịch vụ là bắt buộc!"

        try:
            don_gia = float(don_gia)
            bhyt_chi_tra_pt = int(bhyt_chi_tra_pt)
            trang_thai = int(trang_thai)
        except (ValueError, TypeError):
            pass

        conn = get_db()
        cursor = conn.cursor()
        try:
            cursor.execute('SELECT id FROM dich_vu WHERE ma_dich_vu = ? AND id != ?', (ma_dich_vu, service_id))
            if cursor.fetchone():
                conn.close()
                return False, f"Mã dịch vụ '{ma_dich_vu}' đã được sử dụng cho dịch vụ khác!"

            cursor.execute('''
                UPDATE dich_vu
                SET chuyen_khoa_id = ?, ma_dich_vu = ?, ten_dich_vu = ?, loai_dich_vu = ?, don_gia = ?, bhyt_chi_tra_pt = ?, mo_ta = ?, trang_thai = ?
                WHERE id = ?
            ''', (chuyen_khoa_id if chuyen_khoa_id else None, ma_dich_vu, ten_dich_vu, loai_dich_vu, don_gia, bhyt_chi_tra_pt, mo_ta.strip(), trang_thai, service_id))
            conn.commit()
            conn.close()
            return True, "Cập nhật dịch vụ thành công!"
        except Exception as e:
            conn.rollback()
            conn.close()
            return False, f"Lỗi cập nhật dịch vụ: {str(e)}"

    @staticmethod
    def toggle_service_status(service_id):
        """Bật/tắt trạng thái hoạt động của dịch vụ kỹ thuật."""
        conn = get_db()
        cursor = conn.cursor()
        try:
            cursor.execute('SELECT trang_thai FROM dich_vu WHERE id = ?', (service_id,))
            row = cursor.fetchone()
            if not row:
                conn.close()
                return False, "Không tìm thấy dịch vụ!"
            new_status = 0 if row['trang_thai'] else 1
            cursor.execute('UPDATE dich_vu SET trang_thai = ? WHERE id = ?', (new_status, service_id))
            conn.commit()
            conn.close()
            ClinicModel._clear_cache('departments_')
            return True, new_status
        except Exception as e:
            conn.rollback()
            conn.close()
            return False, str(e)

    @staticmethod
    def delete_service(service_id):
        """Xóa dịch vụ (chỉ cho phép khi chưa từng được chỉ định trong hồ sơ y tế)."""
        conn = get_db()
        cursor = conn.cursor()
        try:
            cursor.execute('SELECT COUNT(*) as cnt FROM chi_tiet_chi_dinh WHERE dich_vu_id = ?', (service_id,))
            if cursor.fetchone()['cnt'] > 0:
                conn.close()
                return False, "Dịch vụ đã từng được bác sĩ chỉ định trong phiếu khám! Hãy chuyển sang Vô hiệu hóa để bảo toàn lịch sử y bạ."

            cursor.execute('DELETE FROM dich_vu WHERE id = ?', (service_id,))
            conn.commit()
            conn.close()
            return True, "Đã xóa dịch vụ thành công!"
        except Exception as e:
            conn.rollback()
            conn.close()
            return False, f"Lỗi xóa dịch vụ: {str(e)}"

    # 4. THỐNG KÊ DASHBOARD
    @staticmethod
    def get_dashboard_stats(dept_id=None):
        """Lấy số liệu thống kê thời gian thực cho trang Dashboard (hỗ trợ lọc theo chuyên khoa)."""
        conn = get_db()
        cursor = conn.cursor()

        waiting_clause = "trang_thai IN (N'Chờ tiếp nhận', N'Chờ xét duyệt', N'Chờ xác nhận', N'Chờ khám', N'Chờ duyệt', 'Chờ tiếp nhận', 'Chờ xét duyệt', 'Chờ xác nhận', 'Chờ khám', 'Chờ duyệt', 'waiting', 'pending')"
        completed_clause = "trang_thai IN (N'Hoàn thành', N'Đã hoàn thành', N'Đã khám', 'Hoàn thành', 'Đã khám')"

        if dept_id is not None:
            dept_int = int(dept_id)
            cursor.execute('''
                SELECT COUNT(DISTINCT bn_id) AS total_patients
                FROM (
                    SELECT benh_nhan_id AS bn_id FROM lich_hen WHERE chuyen_khoa_id = ?
                    UNION
                    SELECT pk.benh_nhan_id AS bn_id
                    FROM phieu_kham pk
                    JOIN bac_si bs ON pk.bac_si_id = bs.id
                    WHERE bs.chuyen_khoa_id = ?
                ) scoped_patients
            ''', (dept_int, dept_int))
            total_patients = cursor.fetchone()['total_patients']

            cursor.execute('''
                SELECT COUNT(*) AS today_receptions
                FROM lich_hen
                WHERE chuyen_khoa_id = ? AND CAST(ngay_hen AS DATE) = CAST(GETDATE() AS DATE)
            ''', (dept_int,))
            today_receptions = cursor.fetchone()['today_receptions']

            cursor.execute(f"SELECT COUNT(*) AS waiting_appointments FROM lich_hen WHERE chuyen_khoa_id = ? AND {waiting_clause}", (dept_int,))
            waiting_appointments = cursor.fetchone()['waiting_appointments']

            cursor.execute(f'''
                SELECT COUNT(*) AS completed_today
                FROM phieu_kham pk
                JOIN bac_si bs ON pk.bac_si_id = bs.id
                WHERE bs.chuyen_khoa_id = ?
                  AND pk.{completed_clause}
                  AND CAST(pk.thoi_gian_kham AS DATE) = CAST(GETDATE() AS DATE)
            ''', (dept_int,))
            completed_today = cursor.fetchone()['completed_today']

            total_revenue = 0
            today_revenue = 0
        else:
            cursor.execute('SELECT COUNT(*) as total_patients FROM benh_nhan')
            total_patients = cursor.fetchone()['total_patients']

            cursor.execute("SELECT COUNT(*) as today_receptions FROM lich_hen WHERE CAST(ngay_hen AS DATE) = CAST(GETDATE() AS DATE)")
            today_receptions = cursor.fetchone()['today_receptions']

            cursor.execute(f"SELECT COUNT(*) as waiting_appointments FROM lich_hen WHERE {waiting_clause}")
            waiting_appointments = cursor.fetchone()['waiting_appointments']

            cursor.execute(f"SELECT COUNT(*) as completed_today FROM phieu_kham WHERE {completed_clause} AND CAST(thoi_gian_kham AS DATE) = CAST(GETDATE() AS DATE)")
            completed_today = cursor.fetchone()['completed_today']

            cursor.execute("SELECT COALESCE(SUM(thanh_tien), 0) as total_revenue FROM hoa_don WHERE trang_thai IN (N'Đã thanh toán', 'Đã thanh toán')")
            total_revenue = cursor.fetchone()['total_revenue']

            cursor.execute("SELECT COALESCE(SUM(thanh_tien), 0) as today_revenue FROM hoa_don WHERE trang_thai IN (N'Đã thanh toán', 'Đã thanh toán') AND CAST(COALESCE(thoi_gian_thanh_toan, GETDATE()) AS DATE) = CAST(GETDATE() AS DATE)")
            today_revenue = cursor.fetchone()['today_revenue']

        conn.close()
        return {
            'total_patients': total_patients,
            'today_receptions': today_receptions,
            'waiting_appointments': waiting_appointments,
            'completed_today': completed_today,
            'total_revenue': total_revenue,
            'today_revenue': today_revenue
        }

    @staticmethod
    def get_report_stats(timeframe='all'):
        """Lấy số liệu thống kê chi tiết cho trang báo cáo theo khoảng thời gian chọn."""
        conn = get_db()
        cursor = conn.cursor()

        tf = (timeframe or 'all').strip().lower()
        if tf == 'today':
            pk_tf = "CAST(pk.thoi_gian_kham AS DATE) = CAST(GETDATE() AS DATE)"
            hd_tf = "CAST(COALESCE(thoi_gian_thanh_toan, GETDATE()) AS DATE) = CAST(GETDATE() AS DATE)"
        elif tf == 'week':
            pk_tf = "CAST(pk.thoi_gian_kham AS DATE) >= DATEADD(day, -6, CAST(GETDATE() AS DATE))"
            hd_tf = "CAST(COALESCE(thoi_gian_thanh_toan, GETDATE()) AS DATE) >= DATEADD(day, -6, CAST(GETDATE() AS DATE))"
        elif tf == 'month':
            pk_tf = "YEAR(pk.thoi_gian_kham) = YEAR(GETDATE()) AND MONTH(pk.thoi_gian_kham) = MONTH(GETDATE())"
            hd_tf = "YEAR(COALESCE(thoi_gian_thanh_toan, GETDATE())) = YEAR(GETDATE()) AND MONTH(COALESCE(thoi_gian_thanh_toan, GETDATE())) = MONTH(GETDATE())"
        elif tf == 'year':
            pk_tf = "YEAR(pk.thoi_gian_kham) = YEAR(GETDATE())"
            hd_tf = "YEAR(COALESCE(thoi_gian_thanh_toan, GETDATE())) = YEAR(GETDATE())"
        else:
            pk_tf = "1=1"
            hd_tf = "1=1"

        cursor.execute(f'SELECT COUNT(*) as total_visits FROM phieu_kham pk WHERE {pk_tf}')
        total_visits = cursor.fetchone()['total_visits']

        cursor.execute(f"SELECT COALESCE(SUM(thanh_tien), 0) as total_revenue FROM hoa_don WHERE (trang_thai = N'Đã thanh toán' OR trang_thai = 'Đã thanh toán') AND {hd_tf}")
        total_revenue = cursor.fetchone()['total_revenue']

        cursor.execute('SELECT COUNT(*) as total_patients FROM benh_nhan')
        total_patients = cursor.fetchone()['total_patients']

        cursor.execute("SELECT COUNT(*) as bhyt_patients FROM benh_nhan WHERE bhyt IS NOT NULL AND bhyt != ''")
        bhyt_patients = cursor.fetchone()['bhyt_patients']
        bhyt_ratio = round((bhyt_patients / total_patients * 100), 1) if total_patients > 0 else 0

        cursor.execute(f'''
            SELECT hinh_thuc_thanh_toan, COUNT(*) as so_luong, COALESCE(SUM(thanh_tien), 0) as doanh_thu
            FROM hoa_don
            WHERE (trang_thai = N'Đã thanh toán' OR trang_thai = 'Đã thanh toán') AND {hd_tf}
            GROUP BY hinh_thuc_thanh_toan
            ORDER BY doanh_thu DESC
        ''')
        payment_stats = [dict(r) for r in cursor.fetchall()]
        total_pay_rev = sum(p['doanh_thu'] for p in payment_stats) or total_revenue or 1
        for p in payment_stats:
            p['ty_le'] = round((p['doanh_thu'] / total_pay_rev * 100), 1) if total_pay_rev > 0 else 0
            method = p.get('hinh_thuc_thanh_toan') or 'Khác'
            if 'Tiền mặt' in method:
                p['icon'] = 'fa-solid fa-money-bill-wave'
                p['color'] = 'emerald'
            elif 'Chuyển khoản' in method:
                p['icon'] = 'fa-solid fa-building-columns'
                p['color'] = 'blue'
            elif 'VNPAY' in method:
                p['icon'] = 'fa-solid fa-qrcode'
                p['color'] = 'teal'
            elif 'Thẻ' in method or 'POS' in method:
                p['icon'] = 'fa-solid fa-credit-card'
                p['color'] = 'purple'
            elif 'BHYT' in method:
                p['icon'] = 'fa-solid fa-id-card'
                p['color'] = 'amber'
            else:
                p['icon'] = 'fa-solid fa-wallet'
                p['color'] = 'slate'

        cursor.execute(f'''
            SELECT ck.ten_khoa, COUNT(pk.id) as so_luot_kham
            FROM chuyen_khoa ck
            LEFT JOIN bac_si bs ON bs.chuyen_khoa_id = ck.id
            LEFT JOIN phieu_kham pk ON pk.bac_si_id = bs.id AND {pk_tf}
            GROUP BY ck.id, ck.ten_khoa
            ORDER BY so_luot_kham DESC
        ''')
        department_visits = [dict(r) for r in cursor.fetchall()]

        cursor.execute(f'''
            SELECT 
                pk.id, pk.ma_phieu, pk.thoi_gian_kham, pk.chan_doan_so_bo, pk.chan_doan_icd, pk.trang_thai,
                bn.ho_ten AS ten_benh_nhan, bn.sdt AS sdt_benh_nhan, bn.ma_benh_nhan, bn.bhyt,
                nv.ho_ten AS ten_bac_si, bs.hoc_vi, ck.ten_khoa,
                hd_agg.ma_hoa_don,
                COALESCE(hd_agg.tong_thuc_thu, 0) AS thanh_tien,
                hd_agg.hinh_thuc_thanh_toan,
                hd_agg.trang_thai_hd
            FROM phieu_kham pk
            JOIN benh_nhan bn ON pk.benh_nhan_id = bn.id
            LEFT JOIN bac_si bs ON pk.bac_si_id = bs.id
            LEFT JOIN nhan_vien nv ON bs.nhan_vien_id = nv.id
            LEFT JOIN chuyen_khoa ck ON bs.chuyen_khoa_id = ck.id
            OUTER APPLY (
                SELECT 
                    MIN(hd.ma_hoa_don) AS ma_hoa_don,
                    SUM(CASE WHEN hd.trang_thai != N'Đã hủy' THEN COALESCE(hd.thanh_tien, 0) ELSE 0 END) AS tong_thuc_thu,
                    MAX(hd.hinh_thuc_thanh_toan) AS hinh_thuc_thanh_toan,
                    MAX(hd.trang_thai) AS trang_thai_hd
                FROM hoa_don hd
                WHERE hd.phieu_kham_id = pk.id
            ) hd_agg
            WHERE pk.trang_thai IN (N'Đã hoàn thành', N'Hoàn thành', N'Đã khám') AND {pk_tf}
            ORDER BY pk.thoi_gian_kham DESC
        ''')
        completed_examinations = [dict(r) for r in cursor.fetchall()]

        # Xu hướng lượt khám theo ngày trong tuần (0=T2 .. 6=CN, độc lập với DATEFIRST)
        cursor.execute(f'''
            SELECT 
                ((DATEDIFF(day, '1900-01-01', CAST(pk.thoi_gian_kham AS DATE)) % 7) + 7) % 7 AS dow_idx,
                COUNT(*) AS cnt
            FROM phieu_kham pk
            WHERE pk.thoi_gian_kham IS NOT NULL AND {pk_tf}
            GROUP BY ((DATEDIFF(day, '1900-01-01', CAST(pk.thoi_gian_kham AS DATE)) % 7) + 7) % 7
        ''')
        dow_counts = {int(r['dow_idx']): int(r['cnt']) for r in cursor.fetchall()}
        max_dow = max(dow_counts.values()) if dow_counts and max(dow_counts.values()) > 0 else 1
        today_dow = datetime.now().weekday()
        day_labels = ['T2', 'T3', 'T4', 'T5', 'T6', 'T7', 'CN']
        weekly_visits = []
        for idx, lbl in enumerate(day_labels):
            cnt = dow_counts.get(idx, 0)
            pct = max(12, round(cnt / max_dow * 95)) if cnt > 0 else 8
            weekly_visits.append({
                'label': f"{lbl} (Hôm nay)" if idx == today_dow else lbl,
                'count': cnt,
                'height_pct': pct,
                'is_today': (idx == today_dow)
            })

        # Top 5 Mô hình bệnh tật ICD-10 thực tế theo bộ lọc thời gian
        cursor.execute(f'''
            SELECT TOP 5 pk.chan_doan_icd, COUNT(*) AS cnt
            FROM phieu_kham pk
            WHERE pk.chan_doan_icd IS NOT NULL AND LTRIM(RTRIM(pk.chan_doan_icd)) != '' AND {pk_tf}
            GROUP BY pk.chan_doan_icd
            ORDER BY cnt DESC
        ''')
        icd_rows = cursor.fetchall()
        cursor.execute(f"SELECT COUNT(*) AS total_icd FROM phieu_kham pk WHERE pk.chan_doan_icd IS NOT NULL AND LTRIM(RTRIM(pk.chan_doan_icd)) != '' AND {pk_tf}")
        total_icd = int(cursor.fetchone()['total_icd'] or 1)
        icd_colors = ['medical', 'blue', 'teal', 'amber', 'purple']
        top_icd_models = []
        for idx, r in enumerate(icd_rows):
            raw_icd = str(r['chan_doan_icd']).strip()
            parts = raw_icd.split(' - ', 1)
            code = parts[0].strip()
            name = parts[1].strip() if len(parts) > 1 else raw_icd
            cnt = int(r['cnt'])
            top_icd_models.append({
                'code': code,
                'name': name,
                'count': cnt,
                'percent': round(cnt / total_icd * 100, 1),
                'color': icd_colors[idx % len(icd_colors)]
            })

        # Hiệu suất bác sĩ theo khoảng thời gian lọc
        cursor.execute(f'''
            SELECT 
                nv.ho_ten, bs.hoc_vi, ck.ten_khoa, pk_room.ten_phong,
                COUNT(DISTINCT pk.id) AS so_luot_kham,
                COALESCE(SUM(DISTINCT_HD.tong_doanh_so), 0) AS doanh_so,
                ROUND(AVG(CAST(ph.diem_danh_gia AS FLOAT)), 1) AS avg_rating,
                COUNT(DISTINCT ph.id) AS rating_count
            FROM bac_si bs
            JOIN nhan_vien nv ON bs.nhan_vien_id = nv.id
            LEFT JOIN chuyen_khoa ck ON bs.chuyen_khoa_id = ck.id
            LEFT JOIN phong_kham pk_room ON bs.phong_kham_chinh_id = pk_room.id
            LEFT JOIN phieu_kham pk ON pk.bac_si_id = bs.id AND {pk_tf}
            LEFT JOIN phan_hoi ph ON ph.phieu_kham_id = pk.id AND ph.diem_danh_gia IS NOT NULL
            OUTER APPLY (
                SELECT COALESCE(SUM(hd.thanh_tien), 0) AS tong_doanh_so
                FROM hoa_don hd
                WHERE hd.phieu_kham_id = pk.id AND (hd.trang_thai = N'Đã thanh toán' OR hd.trang_thai = 'Đã thanh toán') AND {hd_tf}
            ) DISTINCT_HD
            GROUP BY bs.id, nv.ho_ten, bs.hoc_vi, ck.ten_khoa, pk_room.ten_phong
            ORDER BY so_luot_kham DESC
        ''')
        doctor_performances = [dict(r) for r in cursor.fetchall()]

        conn.close()
        return {
            'total_visits': total_visits,
            'total_revenue': total_revenue,
            'total_patients': total_patients,
            'bhyt_patients': bhyt_patients,
            'bhyt_ratio': bhyt_ratio,
            'payment_stats': payment_stats,
            'department_visits': department_visits,
            'completed_examinations': completed_examinations,
            'doctor_performances': doctor_performances,
            'weekly_visits': weekly_visits,
            'top_icd_models': top_icd_models
        }

    @staticmethod
    def get_public_departments_bundle():
        """Lấy dữ liệu chuyên khoa, phòng khám và dịch vụ cho trang danh sách chuyên khoa."""
        conn = get_db()
        try:
            cursor = conn.cursor()
            cursor.execute("""
                SELECT id, ma_khoa, ten_khoa, mo_ta, icon, gia_kham_mac_dinh, trang_thai
                FROM chuyen_khoa
                WHERE trang_thai = 1
                ORDER BY id ASC
            """)
            depts = [dict(r) for r in cursor.fetchall()]

            cursor.execute("""
                SELECT id, chuyen_khoa_id, ma_phong, ten_phong, vi_tri_tang
                FROM phong_kham
                WHERE trang_thai = 1
                ORDER BY id ASC
            """)
            rooms = [dict(r) for r in cursor.fetchall()]

            cursor.execute("""
                SELECT id, chuyen_khoa_id, ma_dich_vu, ten_dich_vu, loai_dich_vu, don_gia, bhyt_chi_tra_pt, mo_ta
                FROM dich_vu
                WHERE trang_thai = 1
                ORDER BY id ASC
            """)
            services = [dict(r) for r in cursor.fetchall()]
            return depts, rooms, services
        finally:
            conn.close()

    @staticmethod
    def get_public_pricing_services():
        """Lấy danh sách dịch vụ hoạt động kèm chuyên khoa cho bảng giá công khai."""
        conn = get_db()
        try:
            cursor = conn.cursor()
            cursor.execute("""
                SELECT dv.id, dv.chuyen_khoa_id, dv.ma_dich_vu, dv.ten_dich_vu, dv.loai_dich_vu,
                       dv.don_gia, dv.bhyt_chi_tra_pt, dv.mo_ta, dv.trang_thai,
                       ck.ten_khoa, ck.icon, ck.ma_khoa
                FROM dich_vu dv
                LEFT JOIN chuyen_khoa ck ON dv.chuyen_khoa_id = ck.id
                WHERE dv.trang_thai = 1 AND (dv.chuyen_khoa_id IS NULL OR ck.trang_thai = 1)
                ORDER BY COALESCE(ck.id, 999), dv.loai_dich_vu, dv.id
            """)
            return [dict(r) for r in cursor.fetchall()]
        finally:
            conn.close()

