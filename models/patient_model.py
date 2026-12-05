from datetime import datetime, date

from core.database import get_db

from core.clinical_data import clinical_value, patient_request, published_results

from core.medical_media import protected_image_value

def calculate_patient_age(birth_date):

    if not birth_date:

        return None

    for fmt in ('%Y-%m-%d', '%d/%m/%Y', '%d-%m-%Y', '%Y/%m/%d'):

        try:

            born = datetime.strptime(str(birth_date).strip()[:10], fmt).date()

            today = date.today()

            return today.year - born.year - ((today.month, today.day) < (born.month, born.day)) if born <= today else None

        except ValueError:

            continue

    return None

class PatientModel:

    """Model quản lý hồ sơ bệnh nhân, sinh hiệu và lịch sử điều trị."""

    @staticmethod

    def get_all(include_history=False, page=None, limit=None, search=None, patient_ids=None):

        """Lấy danh sách bệnh nhân kèm sinh hiệu và phân trang chuẩn T-SQL OFFSET FETCH."""

        clean_ids = None
        if patient_ids is not None:
            clean_ids = sorted({int(pid) for pid in patient_ids if pid})
            if not clean_ids:
                return []

        conn = get_db()

        cursor = conn.cursor()

        where_clauses = [

            "(b.ma_benh_nhan IS NULL OR b.ma_benh_nhan != 'BN_ADMIN')",

            "(t.vai_tro_id IS NULL OR t.vai_tro_id != 1)"

        ]

        params = []

        if clean_ids is not None:
            placeholders = ', '.join('?' for _ in clean_ids)
            where_clauses.append(f"b.id IN ({placeholders})")
            params.extend(clean_ids)

        if search and str(search).strip():

            q = f"%{str(search).strip()}%"

            where_clauses.append("(b.ho_ten LIKE ? OR b.sdt LIKE ? OR b.ma_benh_nhan LIKE ? OR b.cccd LIKE ? OR b.bhyt LIKE ?)")

            params.extend([q, q, q, q, q])

        where_sql = f"WHERE {' AND '.join(where_clauses)}" if where_clauses else ""

        pagination_sql = ""

        if page is not None and limit is not None:

            p = max(1, int(page))

            lim = max(1, int(limit))

            offset = (p - 1) * lim

            pagination_sql = f"ORDER BY b.id DESC OFFSET {offset} ROWS FETCH NEXT {lim} ROWS ONLY"

        else:

            pagination_sql = "ORDER BY b.id ASC"

        query = f'''

            SELECT 

                b.*,

                t.username,

                s.mach, s.nhiet_do, s.huyet_ap, s.spo2, s.nhip_tho, s.chieu_cao, s.can_nang, s.bmi,

                s.huyet_ap_tam_thu, s.huyet_ap_tam_truong, s.mach_num, s.nhiet_do_num, s.spo2_num

            FROM benh_nhan b

            LEFT JOIN tai_khoan t ON b.tai_khoan_id = t.id

            OUTER APPLY (

                SELECT TOP 1 cs.mach, cs.nhiet_do, cs.huyet_ap, cs.spo2, cs.nhip_tho, cs.chieu_cao, cs.can_nang, cs.bmi,

                             cs.huyet_ap_tam_thu, cs.huyet_ap_tam_truong, cs.mach_num, cs.nhiet_do_num, cs.spo2_num

                FROM chi_so_sinh_ton cs

                WHERE cs.benh_nhan_id = b.id

                ORDER BY cs.id DESC

            ) s

            {where_sql}

            {pagination_sql}

        '''

        cursor.execute(query, params)

        rows = cursor.fetchall()

        patients_list = []

        for r in rows:

            p = dict(r)

            p['tuoi'] = calculate_patient_age(p.get('ngay_sinh'))

            p['vitals'] = {

                'mach': clinical_value(p.get('mach')),

                'nhiet_do': clinical_value(p.get('nhiet_do')),

                'huyet_ap': clinical_value(p.get('huyet_ap')),

                'spo2': clinical_value(p.get('spo2')),

                'nhip_tho': clinical_value(p.get('nhip_tho')),

                'chieu_cao': clinical_value(p.get('chieu_cao')),

                'can_nang': clinical_value(p.get('can_nang')),

                'bmi': clinical_value(p.get('bmi'))

            }

            p['lich_su_kham'] = []

            patients_list.append(p)

        if include_history and patients_list:

            history_map = PatientModel.get_patients_history_bulk([p['id'] for p in patients_list], cursor=cursor)

            for p in patients_list:

                p['lich_su_kham'] = history_map.get(p['id'], [])

        conn.close()

        return patients_list

    @staticmethod

    def get_by_department(chuyen_khoa_id, include_history=False):

        """Lấy danh sách bệnh nhân đã từng khám hoặc có lịch hẹn tại một chuyên khoa."""

        conn = get_db()

        cursor = conn.cursor()

        cursor.execute('''

            SELECT DISTINCT

                b.*,

                t.username,

                s.mach, s.nhiet_do, s.huyet_ap, s.spo2, s.nhip_tho, s.chieu_cao, s.can_nang, s.bmi

            FROM benh_nhan b

            LEFT JOIN tai_khoan t ON b.tai_khoan_id = t.id

            OUTER APPLY (

                SELECT TOP 1 cs.mach, cs.nhiet_do, cs.huyet_ap, cs.spo2, cs.nhip_tho, cs.chieu_cao, cs.can_nang, cs.bmi

                FROM chi_so_sinh_ton cs

                WHERE cs.benh_nhan_id = b.id

                ORDER BY cs.id DESC

            ) s

            WHERE b.id IN (

                SELECT benh_nhan_id FROM lich_hen WHERE chuyen_khoa_id = ?

                UNION

                SELECT pk.benh_nhan_id FROM phieu_kham pk 

                JOIN phong_kham ph ON pk.phong_kham_id = ph.id 

                WHERE ph.chuyen_khoa_id = ?

                UNION

                SELECT pk.benh_nhan_id FROM phieu_kham pk

                JOIN bac_si bs ON pk.bac_si_id = bs.id

                WHERE bs.chuyen_khoa_id = ?

            )

            AND (b.ma_benh_nhan IS NULL OR b.ma_benh_nhan != 'BN_ADMIN')

            AND (t.vai_tro_id IS NULL OR t.vai_tro_id != 1)

            ORDER BY b.id ASC

        ''', (chuyen_khoa_id, chuyen_khoa_id, chuyen_khoa_id))

        rows = cursor.fetchall()

        patients_list = []

        for r in rows:

            p = dict(r)

            p['tuoi'] = calculate_patient_age(p.get('ngay_sinh'))

            p['vitals'] = {

                'mach': clinical_value(p.get('mach')),

                'nhiet_do': clinical_value(p.get('nhiet_do')),

                'huyet_ap': clinical_value(p.get('huyet_ap')),

                'spo2': clinical_value(p.get('spo2')),

                'nhip_tho': clinical_value(p.get('nhip_tho')),

                'chieu_cao': clinical_value(p.get('chieu_cao')),

                'can_nang': clinical_value(p.get('can_nang')),

                'bmi': clinical_value(p.get('bmi'))

            }

            p['lich_su_kham'] = []

            patients_list.append(p)

        if include_history and patients_list:

            history_map = PatientModel.get_patients_history_bulk([p['id'] for p in patients_list], cursor=cursor)

            for p in patients_list:

                p['lich_su_kham'] = history_map.get(p['id'], [])

        conn.close()

        return patients_list

    @staticmethod
    def get_by_id(patient_id):
        """Lấy chi tiết hồ sơ 360 độ của một bệnh nhân theo ID kèm sinh hiệu và quan hệ chuẩn hóa."""
        conn = get_db()
        cursor = conn.cursor()

        cursor.execute('''
            SELECT 
                b.*,
                t.username,
                s.mach, s.nhiet_do, s.huyet_ap, s.spo2, s.nhip_tho, s.chieu_cao, s.can_nang, s.bmi,
                s.mach_num, s.nhiet_do_num, s.huyet_ap_tam_thu, s.huyet_ap_tam_truong, s.spo2_num,
                s.nhip_tho_num, s.chieu_cao_num, s.can_nang_num, s.bmi_num
            FROM benh_nhan b
            LEFT JOIN tai_khoan t ON b.tai_khoan_id = t.id
            OUTER APPLY (
                SELECT TOP 1 cs.mach, cs.nhiet_do, cs.huyet_ap, cs.spo2, cs.nhip_tho, cs.chieu_cao, cs.can_nang, cs.bmi,
                             cs.mach_num, cs.nhiet_do_num, cs.huyet_ap_tam_thu, cs.huyet_ap_tam_truong, cs.spo2_num,
                             cs.nhip_tho_num, cs.chieu_cao_num, cs.can_nang_num, cs.bmi_num
                FROM chi_so_sinh_ton cs
                WHERE cs.benh_nhan_id = b.id
                ORDER BY cs.id DESC
            ) s
            WHERE b.id = ?
        ''', (patient_id,))
        row = cursor.fetchone()

        if not row:
            conn.close()
            return None

        p = dict(row)
        p['tuoi'] = calculate_patient_age(p.get('ngay_sinh'))
        p['vitals'] = {
            'mach': clinical_value(p.get('mach')),
            'nhiet_do': clinical_value(p.get('nhiet_do')),
            'huyet_ap': clinical_value(p.get('huyet_ap')),
            'spo2': clinical_value(p.get('spo2')),
            'nhip_tho': clinical_value(p.get('nhip_tho')),
            'chieu_cao': clinical_value(p.get('chieu_cao')),
            'can_nang': clinical_value(p.get('can_nang')),
            'bmi': clinical_value(p.get('bmi')),
            'mach_num': p.get('mach_num'),
            'nhiet_do_num': float(p['nhiet_do_num']) if p.get('nhiet_do_num') is not None else None,
            'huyet_ap_tam_thu': p.get('huyet_ap_tam_thu'),
            'huyet_ap_tam_truong': p.get('huyet_ap_tam_truong'),
            'spo2_num': p.get('spo2_num'),
            'nhip_tho_num': p.get('nhip_tho_num'),
            'chieu_cao_num': float(p['chieu_cao_num']) if p.get('chieu_cao_num') is not None else None,
            'can_nang_num': float(p['can_nang_num']) if p.get('can_nang_num') is not None else None,
            'bmi_num': float(p['bmi_num']) if p.get('bmi_num') is not None else None
        }

        # Nạp danh sách dị ứng chuẩn hóa
        try:
            cursor.execute('''
                SELECT dm.id, dm.ma, dm.ten_di_ung, dm.loai_di_ung, dm.muc_do_mac_dinh,
                       bndu.muc_do, bndu.bieu_hien
                FROM benh_nhan_di_ung bndu
                JOIN danh_muc_di_ung dm ON bndu.di_ung_id = dm.id
                WHERE bndu.benh_nhan_id = ?
            ''', (patient_id,))
            p['danh_sach_di_ung'] = [dict(r) for r in cursor.fetchall()]
        except Exception:
            p['danh_sach_di_ung'] = []

        # Nạp danh sách tiền sử bệnh chuẩn hóa
        try:
            cursor.execute('''
                SELECT dm.id, dm.ma, dm.ten_benh, dm.nhom_benh,
                       bnts.ghi_chu, bnts.nam_phat_hien
                FROM benh_nhan_tien_su bnts
                JOIN danh_muc_tien_su dm ON bnts.tien_su_id = dm.id
                WHERE bnts.benh_nhan_id = ?
            ''', (patient_id,))
            p['danh_sach_tien_su'] = [dict(r) for r in cursor.fetchall()]
        except Exception:
            p['danh_sach_tien_su'] = []

        conn.close()
        p['lich_su_kham'] = PatientModel.get_patient_history(p['id'])
        return p

    @staticmethod
    def get_vitals_history(patient_id):
        """Lấy lịch sử biến thiên sinh hiệu dạng số để vẽ biểu đồ và phân tích y khoa."""
        conn = get_db()
        cursor = conn.cursor()
        cursor.execute('''
            SELECT id, thoi_gian_do, mach, nhiet_do, huyet_ap, spo2, nhip_tho, chieu_cao, can_nang, bmi,
                   huyet_ap_tam_thu, huyet_ap_tam_truong, mach_num, nhiet_do_num, spo2_num, nhip_tho_num,
                   chieu_cao_num, can_nang_num, bmi_num
            FROM chi_so_sinh_ton
            WHERE benh_nhan_id = ?
            ORDER BY thoi_gian_do ASC, id ASC
        ''', (patient_id,))
        rows = [dict(r) for r in cursor.fetchall()]
        conn.close()
        return rows

    @staticmethod
    def find_patients_by_vitals(min_systolic=None, min_temp=None, max_spo2=None):
        """Truy vấn bệnh nhân có chỉ số sinh hiệu vượt ngưỡng nguy cơ bằng SQL chuẩn hóa."""
        conn = get_db()
        cursor = conn.cursor()
        conditions = []
        params = []
        if min_systolic is not None:
            conditions.append("cs.huyet_ap_tam_thu >= ?")
            params.append(int(min_systolic))
        if min_temp is not None:
            conditions.append("cs.nhiet_do_num >= ?")
            params.append(float(min_temp))
        if max_spo2 is not None:
            conditions.append("cs.spo2_num <= ?")
            params.append(int(max_spo2))
        where_sql = f"WHERE {' AND '.join(conditions)}" if conditions else ""
        query = f'''
            SELECT b.id, b.ma_benh_nhan, b.ho_ten, b.sdt,
                   cs.thoi_gian_do, cs.huyet_ap_tam_thu, cs.huyet_ap_tam_truong, cs.nhiet_do_num, cs.mach_num, cs.spo2_num
            FROM benh_nhan b
            JOIN chi_so_sinh_ton cs ON cs.benh_nhan_id = b.id
            {where_sql}
            ORDER BY cs.thoi_gian_do DESC
        '''
        cursor.execute(query, params)
        rows = [dict(r) for r in cursor.fetchall()]
        conn.close()
        return rows

    @staticmethod
    def get_patients_history_bulk(patient_ids, cursor=None, approved_only=None):
        """Nạp lịch sử khám, đơn thuốc và cận lâm sàng hàng loạt cho nhiều bệnh nhân (tránh N+1 query)."""
        if not patient_ids:
            return {}
        unique_ids = list({int(pid) for pid in patient_ids if pid is not None})
        if not unique_ids:
            return {}

        approved_only = patient_request() if approved_only is None else approved_only
        own_conn = None
        if cursor is None:
            own_conn = get_db()
            cursor = own_conn.cursor()

        try:
            encounters = []
            # Chunk 500 IDs để an toàn với giới hạn tham số T-SQL
            for i in range(0, len(unique_ids), 500):
                chunk = unique_ids[i:i + 500]
                ph = ','.join('?' * len(chunk))
                try:
                    cursor.execute(f'''
                        SELECT 
                            pk.id, pk.benh_nhan_id, pk.lich_hen_id, pk.bac_si_id, pk.phong_kham_id, pk.ma_phieu, pk.thoi_gian_kham, pk.ly_do_kham, pk.trieu_chung,
                            pk.chan_doan_so_bo, pk.chan_doan_icd, pk.huong_dieu_tri, pk.loi_dan, pk.ngay_tai_kham,
                            pk.hinh_anh_kham, pk.trang_thai, bs.chuyen_khoa_id AS bac_si_chuyen_khoa_id,
                            COALESCE(nv.ho_ten, N'Bác sĩ trực') AS bac_si,
                            COALESCE(ck.ten_khoa, N'Khoa Nội Tổng Quát') AS khoa,
                            COALESCE(p.ten_phong, N'Phòng Khám Nội 1') AS phong
                        FROM phieu_kham pk
                        LEFT JOIN bac_si bs ON pk.bac_si_id = bs.id
                        LEFT JOIN nhan_vien nv ON bs.nhan_vien_id = nv.id
                        LEFT JOIN phong_kham p ON pk.phong_kham_id = p.id
                        LEFT JOIN chuyen_khoa ck ON p.chuyen_khoa_id = ck.id
                        WHERE pk.benh_nhan_id IN ({ph})
                        ORDER BY pk.thoi_gian_kham DESC
                    ''', chunk)
                    encounters.extend([dict(r) for r in cursor.fetchall()])
                except Exception:
                    cursor.execute(f'''
                        SELECT 
                            pk.id, pk.benh_nhan_id, pk.lich_hen_id, pk.bac_si_id, pk.phong_kham_id, pk.ma_phieu, pk.thoi_gian_kham, pk.ly_do_kham, pk.trieu_chung,
                            pk.chan_doan_so_bo, pk.chan_doan_icd, pk.huong_dieu_tri, pk.loi_dan, pk.ngay_tai_kham,
                            NULL AS hinh_anh_kham, pk.trang_thai, bs.chuyen_khoa_id AS bac_si_chuyen_khoa_id,
                            COALESCE(nv.ho_ten, N'Bác sĩ trực') AS bac_si,
                            COALESCE(ck.ten_khoa, N'Khoa Nội Tổng Quát') AS khoa,
                            COALESCE(p.ten_phong, N'Phòng Khám Nội 1') AS phong
                        FROM phieu_kham pk
                        LEFT JOIN bac_si bs ON pk.bac_si_id = bs.id
                        LEFT JOIN nhan_vien nv ON bs.nhan_vien_id = nv.id
                        LEFT JOIN phong_kham p ON pk.phong_kham_id = p.id
                        LEFT JOIN chuyen_khoa ck ON p.chuyen_khoa_id = ck.id
                        WHERE pk.benh_nhan_id IN ({ph})
                        ORDER BY pk.thoi_gian_kham DESC
                    ''', chunk)
                    encounters.extend([dict(r) for r in cursor.fetchall()])

            encounters = PatientModel._scope_encounters_for_doctor(encounters)
            result_map = {pid: [] for pid in unique_ids}
            if not encounters:
                return result_map

            pk_ids = [e['id'] for e in encounters]
            cls_map = {}
            dt_map = {}
            items_map = {}

            for i in range(0, len(pk_ids), 500):
                chunk = pk_ids[i:i + 500]
                ph = ','.join('?' * len(chunk))

                cursor.execute(f'''
                    SELECT cd.phieu_kham_id, ct.id AS chi_tiet_id, dv.ten_dich_vu AS ten,
                           dv.loai_dich_vu AS loai, dv.don_vi_do, dv.chi_so_binh_thuong,
                           ct.ket_qua, ct.gia_tri_do, ct.is_panic, ct.file_ket_qua,
                           COALESCE(ct.ktv_thuc_hien, ct.nguoi_nhap) AS bac_si_thuc_hien,
                           ct.nguoi_nhap, ct.trang_thai, pk_ktv.ten_phong AS ten_phong_ktv
                    FROM phieu_chi_dinh cd
                    JOIN chi_tiet_chi_dinh ct ON cd.id = ct.phieu_chi_dinh_id
                    JOIN dich_vu dv ON ct.dich_vu_id = dv.id
                    LEFT JOIN phong_kham pk_ktv ON ct.phong_ktv_id = pk_ktv.id
                    WHERE cd.phieu_kham_id IN ({ph})
                ''', chunk)
                for r in cursor.fetchall():
                    item = dict(r)
                    item['ket_qua'] = clinical_value(item.get('ket_qua'))
                    item['file_ket_qua'] = protected_image_value(item.get('file_ket_qua'))
                    cls_map.setdefault(item['phieu_kham_id'], []).append(item)

                cursor.execute(f'''
                    SELECT id AS don_thuoc_id, phieu_kham_id, ma_don_thuoc,
                           trang_thai AS trang_thai_don_thuoc, hinh_thuc_mua
                    FROM don_thuoc
                    WHERE phieu_kham_id IN ({ph})
                ''', chunk)
                for r in cursor.fetchall():
                    dt_map[r['phieu_kham_id']] = dict(r)

                cursor.execute(f'''
                    SELECT dt.phieu_kham_id, ct.thuoc_id, t.ten_thuoc AS ten, t.hoat_chat,
                           ct.so_luong, t.don_vi_tinh, t.don_gia, ct.cach_dung
                    FROM don_thuoc dt
                    JOIN chi_tiet_don_thuoc ct ON dt.id = ct.don_thuoc_id
                    JOIN thuoc t ON ct.thuoc_id = t.id
                    WHERE dt.phieu_kham_id IN ({ph})
                ''', chunk)
                for r in cursor.fetchall():
                    row = dict(r)
                    row['so_luong'] = f"{row['so_luong']} {row['don_vi_tinh']}"
                    items_map.setdefault(row['phieu_kham_id'], []).append(row)

            for enc in encounters:
                eid = enc['id']
                raw_cls = cls_map.get(eid, [])
                enc['can_lam_sang'] = published_results(raw_cls) if approved_only else raw_cls
                enc['hinh_anh_kham'] = protected_image_value(enc.get('hinh_anh_kham'))
                dt_info = dt_map.get(eid)
                if dt_info:
                    enc['don_thuoc_id'] = dt_info['don_thuoc_id']
                    enc['ma_don_thuoc'] = dt_info['ma_don_thuoc']
                    enc['trang_thai_don_thuoc'] = dt_info['trang_thai_don_thuoc']
                    enc['hinh_thuc_mua'] = dt_info.get('hinh_thuc_mua') or 'Chưa chọn'
                else:
                    enc['don_thuoc_id'] = None
                    enc['ma_don_thuoc'] = None
                    enc['trang_thai_don_thuoc'] = None
                    enc['hinh_thuc_mua'] = None
                enc['don_thuoc'] = items_map.get(eid, [])
                if enc.get('ngay_tai_kham'):
                    try:
                        kham_d = datetime.strptime(str(enc.get('thoi_gian_kham'))[:10], '%Y-%m-%d').date()
                        tai_d = datetime.strptime(str(enc.get('ngay_tai_kham'))[:10], '%Y-%m-%d').date()
                        delta = (tai_d - kham_d).days
                        if delta > 0:
                            enc['lich_tai_kham'] = f"{enc['ngay_tai_kham']} (Sau {delta} ngày)"
                        elif delta == 0:
                            enc['lich_tai_kham'] = f"{enc['ngay_tai_kham']} (Trong ngày)"
                        else:
                            enc['lich_tai_kham'] = str(enc['ngay_tai_kham'])
                    except Exception:
                        enc['lich_tai_kham'] = str(enc['ngay_tai_kham'])
                else:
                    enc['lich_tai_kham'] = ''
                result_map.setdefault(enc['benh_nhan_id'], []).append(enc)

            return result_map
        finally:
            if own_conn is not None:
                own_conn.close()

    @staticmethod
    def _scope_encounters_for_doctor(encounters):
        """Bác sĩ chỉ thấy các phiếu khám thuộc chuyên khoa của mình."""
        try:
            from flask import has_request_context, session, g
            if not has_request_context():
                return encounters
            user = getattr(g, 'authenticated_user', None) or session.get('user') or {}
            if user.get('vai_tro') != 'BACSI':
                return encounters
            dept = user.get('chuyen_khoa_id')
            if not dept:
                return encounters
            return [e for e in encounters if e.get('bac_si_chuyen_khoa_id') in (None, dept) or str(e.get('bac_si_chuyen_khoa_id')) == str(dept)]
        except Exception:
            return encounters

    @staticmethod
    def get_patient_history(patient_id, approved_only=None):

        """Lấy danh sách các phiếu khám, đơn thuốc và cận lâm sàng của bệnh nhân."""

        approved_only = patient_request() if approved_only is None else approved_only

        conn = get_db()

        cursor = conn.cursor()

        try:

            cursor.execute('''

                SELECT 

                    pk.id, pk.lich_hen_id, pk.bac_si_id, pk.phong_kham_id, pk.ma_phieu, pk.thoi_gian_kham, pk.ly_do_kham, pk.trieu_chung,

                    pk.chan_doan_so_bo, pk.chan_doan_icd, pk.huong_dieu_tri, pk.loi_dan, pk.ngay_tai_kham,

                    pk.hinh_anh_kham, pk.trang_thai, bs.chuyen_khoa_id AS bac_si_chuyen_khoa_id,

                    COALESCE(nv.ho_ten, N'Bác sĩ trực') AS bac_si,

                    COALESCE(ck.ten_khoa, N'Khoa Nội Tổng Quát') AS khoa,

                    COALESCE(p.ten_phong, N'Phòng Khám Nội 1') AS phong

                FROM phieu_kham pk

                LEFT JOIN bac_si bs ON pk.bac_si_id = bs.id

                LEFT JOIN nhan_vien nv ON bs.nhan_vien_id = nv.id

                LEFT JOIN phong_kham p ON pk.phong_kham_id = p.id

                LEFT JOIN chuyen_khoa ck ON p.chuyen_khoa_id = ck.id

                WHERE pk.benh_nhan_id = ?

                ORDER BY pk.thoi_gian_kham DESC

            ''', (patient_id,))

            encounters = [dict(r) for r in cursor.fetchall()]

        except Exception:

            cursor.execute('''

                SELECT 

                    pk.id, pk.lich_hen_id, pk.bac_si_id, pk.phong_kham_id, pk.ma_phieu, pk.thoi_gian_kham, pk.ly_do_kham, pk.trieu_chung,

                    pk.chan_doan_so_bo, pk.chan_doan_icd, pk.huong_dieu_tri, pk.loi_dan, pk.ngay_tai_kham,

                    NULL AS hinh_anh_kham, pk.trang_thai, bs.chuyen_khoa_id AS bac_si_chuyen_khoa_id,

                    COALESCE(nv.ho_ten, N'Bác sĩ trực') AS bac_si,

                    COALESCE(ck.ten_khoa, N'Khoa Nội Tổng Quát') AS khoa,

                    COALESCE(p.ten_phong, N'Phòng Khám Nội 1') AS phong

                FROM phieu_kham pk

                LEFT JOIN bac_si bs ON pk.bac_si_id = bs.id

                LEFT JOIN nhan_vien nv ON bs.nhan_vien_id = nv.id

                LEFT JOIN phong_kham p ON pk.phong_kham_id = p.id

                LEFT JOIN chuyen_khoa ck ON p.chuyen_khoa_id = ck.id

                WHERE pk.benh_nhan_id = ?

                ORDER BY pk.thoi_gian_kham DESC

            ''', (patient_id,))

            encounters = [dict(r) for r in cursor.fetchall()]

        encounters = PatientModel._scope_encounters_for_doctor(encounters)

        if not encounters:

            conn.close()

            return []

        pk_ids = [e['id'] for e in encounters]

        placeholders = ','.join('?' * len(pk_ids))

        # 1. Bulk CLS

        cursor.execute(f'''

            SELECT 

                cd.phieu_kham_id,

                ct.id AS chi_tiet_id,

                dv.ten_dich_vu AS ten,

                dv.loai_dich_vu AS loai,

                dv.don_vi_do,

                dv.chi_so_binh_thuong,

                ct.ket_qua,

                ct.gia_tri_do,

                ct.is_panic,

                ct.file_ket_qua,

                COALESCE(ct.ktv_thuc_hien, ct.nguoi_nhap) AS bac_si_thuc_hien,

                ct.nguoi_nhap,

                ct.trang_thai,

                pk_ktv.ten_phong AS ten_phong_ktv

            FROM phieu_chi_dinh cd

            JOIN chi_tiet_chi_dinh ct ON cd.id = ct.phieu_chi_dinh_id

            JOIN dich_vu dv ON ct.dich_vu_id = dv.id

            LEFT JOIN phong_kham pk_ktv ON ct.phong_ktv_id = pk_ktv.id

            WHERE cd.phieu_kham_id IN ({placeholders})

        ''', pk_ids)

        cls_map = {}

        for r in cursor.fetchall():

            item = dict(r)

            item['ket_qua'] = clinical_value(item.get('ket_qua'))

            item['file_ket_qua'] = protected_image_value(item.get('file_ket_qua'))

            cls_map.setdefault(item['phieu_kham_id'], []).append(item)

        # 2. Bulk Prescriptions

        cursor.execute(f'''

            SELECT id AS don_thuoc_id, phieu_kham_id, ma_don_thuoc, trang_thai AS trang_thai_don_thuoc, hinh_thuc_mua

            FROM don_thuoc

            WHERE phieu_kham_id IN ({placeholders})

        ''', pk_ids)

        dt_map = {r['phieu_kham_id']: dict(r) for r in cursor.fetchall()}

        # 3. Bulk Prescription Items

        cursor.execute(f'''

            SELECT 

                dt.phieu_kham_id,

                t.ten_thuoc AS ten,

                t.hoat_chat,

                ct.so_luong,

                t.don_vi_tinh,

                ct.cach_dung

            FROM don_thuoc dt

            JOIN chi_tiet_don_thuoc ct ON dt.id = ct.don_thuoc_id

            JOIN thuoc t ON ct.thuoc_id = t.id

            WHERE dt.phieu_kham_id IN ({placeholders})

        ''', pk_ids)

        items_map = {}

        for r in cursor.fetchall():

            row = dict(r)

            row['so_luong'] = f"{row['so_luong']} {row['don_vi_tinh']}"

            items_map.setdefault(row['phieu_kham_id'], []).append(row)

        for enc in encounters:

            eid = enc['id']

            raw_cls = cls_map.get(eid, [])

            enc['can_lam_sang'] = published_results(raw_cls) if approved_only else raw_cls

            enc['hinh_anh_kham'] = protected_image_value(enc.get('hinh_anh_kham'))

            dt_info = dt_map.get(eid)

            if dt_info:

                enc['don_thuoc_id'] = dt_info['don_thuoc_id']

                enc['ma_don_thuoc'] = dt_info['ma_don_thuoc']

                enc['trang_thai_don_thuoc'] = dt_info['trang_thai_don_thuoc']

                enc['hinh_thuc_mua'] = dt_info.get('hinh_thuc_mua') or 'Chưa chọn'

            else:

                enc['don_thuoc_id'] = None

                enc['ma_don_thuoc'] = None

                enc['trang_thai_don_thuoc'] = None

                enc['hinh_thuc_mua'] = None

            enc['don_thuoc'] = items_map.get(eid, [])

            if enc.get('ngay_tai_kham'):

                try:

                    kham_d = datetime.strptime(str(enc.get('thoi_gian_kham'))[:10], '%Y-%m-%d').date()

                    tai_d = datetime.strptime(str(enc.get('ngay_tai_kham'))[:10], '%Y-%m-%d').date()

                    delta = (tai_d - kham_d).days

                    if delta > 0:

                        enc['lich_tai_kham'] = f"{enc['ngay_tai_kham']} (Sau {delta} ngày)"

                    elif delta == 0:

                        enc['lich_tai_kham'] = f"{enc['ngay_tai_kham']} (Trong ngày)"

                    else:

                        enc['lich_tai_kham'] = f"{enc['ngay_tai_kham']}"

                except Exception:

                    enc['lich_tai_kham'] = f"{enc['ngay_tai_kham']}"

            else:

                enc['lich_tai_kham'] = None

        conn.close()

        return encounters

    @staticmethod

    def get_all_lab_results(patient_id):

        """Lấy toàn bộ kết quả Cận lâm sàng của bệnh nhân và tổng hợp số liệu tại BackEnd."""

        history = PatientModel.get_patient_history(patient_id, approved_only=True)

        all_cls = []

        for enc in history:

            for cls in enc.get('can_lam_sang', []):

                all_cls.append({

                    'cls': cls,

                    'enc': enc,

                    'ten': cls.get('ten'),

                    'loai': cls.get('loai') or 'Xét nghiệm',

                    'ket_qua': clinical_value(cls.get('ket_qua')),

                    'bac_si_thuc_hien': cls.get('bac_si_thuc_hien') or enc.get('bac_si') or 'KTV Xét nghiệm',

                    'file_ket_qua': cls.get('file_ket_qua'),

                    'trang_thai': cls.get('trang_thai'),

                    'ma_phieu': enc.get('ma_phieu'),

                    'thoi_gian_kham': enc.get('thoi_gian_kham')

                })

        cls_stats = {

            'tong_cls': len(all_cls),

            'da_co_ket_qua': len([x for x in all_cls if x.get('trang_thai') == 'Đã duyệt' and clinical_value(x.get('ket_qua')) is not None]),

            'dot_kham_lien_quan': len(history)

        }

        return all_cls, cls_stats

    @staticmethod

    def create_patient(data):

        """Thêm mới bệnh nhân từ quầy tiếp nhận lễ tân."""

        conn = get_db()

        cursor = conn.cursor()

        try:

            from core.validators import validate_name, validate_phone, validate_cccd, validate_bhyt, validate_birth_date

            ok_name, res_name = validate_name(data.get('ho_ten', ''), 'Họ và tên bệnh nhân')

            if not ok_name:

                conn.close()

                return False, None, res_name

            data['ho_ten'] = res_name

            ok_phone, res_phone = validate_phone(data.get('sdt', ''), 'Số điện thoại')

            if not ok_phone:

                conn.close()

                return False, None, res_phone

            data['sdt'] = res_phone

            if data.get('cccd'):

                ok_cccd, res_cccd = validate_cccd(data.get('cccd'), required=False)

                if not ok_cccd:

                    conn.close()

                    return False, None, res_cccd

                data['cccd'] = res_cccd

            if data.get('bhyt'):

                ok_bhyt, res_bhyt = validate_bhyt(data.get('bhyt'), required=False)

                if not ok_bhyt:

                    conn.close()

                    return False, None, res_bhyt

                data['bhyt'] = res_bhyt

            if not clinical_value(data.get('ngay_sinh')):

                conn.close()

                return False, None, 'Ngày sinh là bắt buộc!'

            if data.get('ngay_sinh'):

                ok_ns, res_ns = validate_birth_date(str(data.get('ngay_sinh')), is_staff=False, required=False)

                if not ok_ns:

                    conn.close()

                    return False, None, res_ns

            cursor.execute('SELECT COALESCE(MAX(id), 0) + 1 AS next_id FROM benh_nhan')

            next_id = cursor.fetchone()['next_id']

            ma_benh_nhan = f"BN2609{str(next_id).zfill(3)}"

            tai_khoan_id = None

            co_tai_khoan = 0

            if data.get('create_account'):

                sdt = data.get('sdt')

                from core.security import hash_password

                cursor.execute('SELECT id FROM tai_khoan WHERE username = ? OR sdt = ?', (sdt, sdt))

                existing_acc = cursor.fetchone()

                if not existing_acc:

                    pwd = data.get('password') or '123'

                    cursor.execute('''

                        INSERT INTO tai_khoan (vai_tro_id, username, password, email, sdt, trang_thai)

                        VALUES (6, ?, ?, ?, ?, 1)

                    ''', (sdt, hash_password(pwd), data.get('email', ''), sdt))

                    tai_khoan_id = cursor.lastrowid

                    co_tai_khoan = 1

                else:

                    tai_khoan_id = existing_acc['id']

                    co_tai_khoan = 1

            cursor.execute('''

                INSERT INTO benh_nhan (tai_khoan_id, ma_benh_nhan, ho_ten, ngay_sinh, gioi_tinh, sdt, email, cccd, bhyt, dia_chi, nhom_mau, ghi_chu_nhom_mau, di_ung, tien_su_benh, co_tai_khoan)

                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)

            ''', (

                tai_khoan_id,

                ma_benh_nhan,

                data.get('ho_ten'),

                clinical_value(data.get('ngay_sinh')),

                data.get('gioi_tinh', 'Nam'),

                data.get('sdt'),

                data.get('email', ''),

                data.get('cccd', ''),

                data.get('bhyt') or data.get('so_bhyt', ''),

                data.get('dia_chi', ''),

                data.get('nhom_mau', 'Chưa rõ'),

                data.get('ghi_chu_nhom_mau') or data.get('nhom_mau_bien_the', ''),

                clinical_value(data.get('di_ung') or data.get('tien_su_di_ung')),

                clinical_value(data.get('tien_su_benh') or data.get('benh_ly_nen')),

                co_tai_khoan

            ))

            patient_id = cursor.lastrowid

            cursor.execute('''

                INSERT INTO chi_so_sinh_ton (benh_nhan_id, mach, nhiet_do, huyet_ap, spo2, nhip_tho, chieu_cao, can_nang, bmi)

                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)

            ''', (

                patient_id,

                clinical_value(data.get('mach')),

                clinical_value(data.get('nhiet_do')),

                clinical_value(data.get('huyet_ap')),

                clinical_value(data.get('spo2')),

                clinical_value(data.get('nhip_tho')),

                clinical_value(data.get('chieu_cao')),

                clinical_value(data.get('can_nang')),

                clinical_value(data.get('bmi'))

            ))

            conn.commit()

            conn.close()

            return True, patient_id, ma_benh_nhan

        except Exception as e:

            conn.rollback()

            conn.close()

            return False, None, str(e)

    @staticmethod

    def update_profile(patient_id, data):

        """Cập nhật thông tin cá nhân và hồ sơ y tế của bệnh nhân với kiểm tra ràng buộc chặt chẽ."""

        conn = get_db()

        cursor = conn.cursor()

        try:

            from core.validators import validate_name, validate_phone, validate_cccd, validate_bhyt, validate_birth_date, validate_email

            if data.get('username'):

                new_username = str(data.get('username')).strip()

                if ' ' in new_username:

                    conn.close()

                    return False, "Tên đăng nhập không được chứa khoảng cách!"

                if len(new_username) < 3 or len(new_username) > 50:

                    conn.close()

                    return False, "Tên đăng nhập phải từ 3 đến 50 ký tự!"

                cursor.execute('SELECT tai_khoan_id FROM benh_nhan WHERE id = ?', (patient_id,))

                bn_row = cursor.fetchone()

                if bn_row and bn_row.get('tai_khoan_id'):

                    acc_id = bn_row['tai_khoan_id']

                    cursor.execute('SELECT id FROM tai_khoan WHERE username = ? AND id != ?', (new_username, acc_id))

                    if cursor.fetchone():

                        conn.close()

                        return False, "Tên đăng nhập này đã được sử dụng bởi tài khoản khác!"

                    cursor.execute('UPDATE tai_khoan SET username = ? WHERE id = ?', (new_username, acc_id))

            if data.get('ho_ten'):

                ok_name, res_name = validate_name(data.get('ho_ten'), 'Họ và tên bệnh nhân')

                if not ok_name:

                    conn.close()

                    return False, res_name

                data['ho_ten'] = res_name

            if data.get('sdt'):

                ok_phone, res_phone = validate_phone(data.get('sdt'), 'Số điện thoại', required=False)

                if not ok_phone:

                    conn.close()

                    return False, res_phone

                data['sdt'] = res_phone

            if data.get('cccd'):

                ok_cccd, res_cccd = validate_cccd(data.get('cccd'), required=False)

                if not ok_cccd:

                    conn.close()

                    return False, res_cccd

                data['cccd'] = res_cccd

            if data.get('bhyt'):

                ok_bhyt, res_bhyt = validate_bhyt(data.get('bhyt'), required=False)

                if not ok_bhyt:

                    conn.close()

                    return False, res_bhyt

                data['bhyt'] = res_bhyt

            if data.get('email'):

                ok_email, res_email = validate_email(data.get('email'), required=False)

                if not ok_email:

                    conn.close()

                    return False, res_email

                data['email'] = res_email

            if data.get('ngay_sinh'):

                ok_ns, res_ns = validate_birth_date(str(data.get('ngay_sinh')), is_staff=False, required=False)

                if not ok_ns:

                    conn.close()

                    return False, res_ns

            if data.get('nguoi_than_ho_ten'):

                ok_nth, res_nth = validate_name(data.get('nguoi_than_ho_ten'), 'Họ tên người thân')

                if not ok_nth:

                    conn.close()

                    return False, res_nth

                data['nguoi_than_ho_ten'] = res_nth

            if data.get('nguoi_than_sdt'):

                ok_nts, res_nts = validate_phone(data.get('nguoi_than_sdt'), 'Số điện thoại người thân', required=False)

                if not ok_nts:

                    conn.close()

                    return False, res_nts

                data['nguoi_than_sdt'] = res_nts

            cursor.execute('''

                UPDATE benh_nhan

                SET ho_ten = COALESCE(NULLIF(?, ''), ho_ten),

                    ngay_sinh = COALESCE(?, ngay_sinh),

                    gioi_tinh = COALESCE(NULLIF(?, ''), gioi_tinh),

                    sdt = COALESCE(NULLIF(?, ''), sdt),

                    email = COALESCE(?, email),

                    cccd = COALESCE(NULLIF(?, ''), cccd),

                    bhyt = COALESCE(?, bhyt),

                    dia_chi = COALESCE(?, dia_chi),

                    nhom_mau = COALESCE(NULLIF(?, ''), nhom_mau),

                    ghi_chu_nhom_mau = COALESCE(?, ghi_chu_nhom_mau),

                    di_ung = COALESCE(?, di_ung),

                    tien_su_benh = COALESCE(?, tien_su_benh),

                    nguoi_than_ho_ten = COALESCE(?, nguoi_than_ho_ten),

                    nguoi_than_sdt = COALESCE(?, nguoi_than_sdt),

                    nguoi_than_quan_he = COALESCE(?, nguoi_than_quan_he)

                WHERE id = ?

            ''', (

                data.get('ho_ten'),

                data.get('ngay_sinh'),

                data.get('gioi_tinh'),

                data.get('sdt'),

                data.get('email'),

                data.get('cccd'),

                data.get('bhyt') or data.get('so_bhyt'),

                data.get('dia_chi'),

                data.get('nhom_mau'),

                data.get('ghi_chu_nhom_mau') or data.get('nhom_mau_bien_the'),

                data.get('di_ung') or data.get('tien_su_di_ung'),

                data.get('tien_su_benh') or data.get('benh_ly_nen'),

                data.get('nguoi_than_ho_ten'),

                data.get('nguoi_than_sdt'),

                data.get('nguoi_than_quan_he'),

                patient_id

            ))

            cursor.execute('SELECT tai_khoan_id FROM benh_nhan WHERE id = ?', (patient_id,))

            p_row = cursor.fetchone()

            if p_row and p_row.get('tai_khoan_id'):

                cursor.execute('''

                    UPDATE tai_khoan

                    SET email = COALESCE(NULLIF(?, ''), email),

                        sdt = COALESCE(NULLIF(?, ''), sdt)

                    WHERE id = ?

                ''', (data.get('email', ''), data.get('sdt', ''), p_row['tai_khoan_id']))

            conn.commit()

            conn.close()

            return True, "Cập nhật hồ sơ thành công"

        except Exception as e:

            conn.rollback()

            conn.close()

            return False, str(e)

    @staticmethod

    def update_patient_avatar(patient_id, avatar_path):

        """Cập nhật đường dẫn ảnh đại diện cho hồ sơ bệnh nhân."""

        conn = get_db()

        cursor = conn.cursor()

        try:

            cursor.execute('UPDATE benh_nhan SET avatar = ? WHERE id = ?', (avatar_path, patient_id))

            conn.commit()

            conn.close()

            return True, "Cập nhật ảnh đại diện thành công."

        except Exception as e:

            conn.rollback()

            conn.close()

            return False, str(e)

