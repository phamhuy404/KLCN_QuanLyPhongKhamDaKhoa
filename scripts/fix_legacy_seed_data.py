"""Chuẩn hóa dữ liệu mẫu cũ (phiếu chỉ định và hóa đơn chưa thanh toán) cho khớp rule nghiệp vụ."""
from decimal import Decimal
import os
import sys

ROOT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT_DIR not in sys.path:
    sys.path.insert(0, ROOT_DIR)

from core.billing_policy import (
    CANCELED,
    UNPAID,
    consultation_price,
    invoice_totals,
    money,
    percent,
    service_bhyt_percent,
    validate_invoice,
)
from core.database import get_db
from core.exam_services import visit_exam


def _rowcount(cursor):
    raw_cur = getattr(cursor, '_cur', None)
    return getattr(raw_cur, 'rowcount', 0) if raw_cur is not None else getattr(cursor, 'rowcount', 0)


def fix_lab_orders(cursor):
    """Xóa dấu duyệt giả trên các chỉ định chưa duyệt và chuẩn hóa trạng thái bị lỗi font."""
    cursor.execute('''
        UPDATE chi_tiet_chi_dinh
        SET bac_si_duyet = NULL, thoi_gian_duyet = NULL
        WHERE trang_thai IN (N'Chờ thực hiện', N'Đang thực hiện', N'Chờ duyệt', N'Đã có kết quả')
          AND (bac_si_duyet IS NOT NULL OR thoi_gian_duyet IS NOT NULL)
    ''')
    cleared_details = _rowcount(cursor)

    cursor.execute('''
        UPDATE phieu_chi_dinh
        SET trang_thai = N'Đã hoàn thành'
        WHERE trang_thai LIKE N'%th?c hi?n%'
    ''')
    fixed_headers = _rowcount(cursor)
    return cleared_details, fixed_headers


def _build_valid_invoice_items(cursor, visit, patient_bhyt):
    """Tạo danh sách dòng hóa đơn hợp lệ từ phiếu khám và chỉ định CLS thật."""
    has_bhyt = bool(str(patient_bhyt or '').strip())
    pk_id = visit['id']
    doctor_id = visit.get('bac_si_id')

    exam_srv = visit_exam(cursor, pk_id, doctor_id)
    exam_price = consultation_price(cursor, doctor_id, pk_id)
    exam_pct = percent(exam_srv['bhyt_chi_tra_pt']) if (exam_srv and exam_srv.get('bhyt_chi_tra_pt') is not None) else service_bhyt_percent(cursor, visit.get('chuyen_khoa_id'))
    exam_name = (exam_srv.get('ten_dich_vu') if exam_srv else None) or 'Khám Chuyên Khoa'
    suffix = ' [Có BHYT]' if has_bhyt else ' [Không BHYT]'

    items = [{
        'loai_khoan_thu': 'Khám bệnh',
        'ten_khoan_thu': f'{exam_name}{suffix}',
        'tham_chieu_id': pk_id,
        'so_luong': 1,
        'don_gia': exam_price,
        'thanh_tien': exam_price,
        'bhyt_chi_tra_pt': exam_pct,
    }]

    cursor.execute('''
        SELECT dv.id AS dich_vu_id, dv.ten_dich_vu, dv.don_gia, dv.bhyt_chi_tra_pt, COUNT(ct.id) AS qty
        FROM chi_tiet_chi_dinh ct
        JOIN phieu_chi_dinh cd ON ct.phieu_chi_dinh_id = cd.id
        JOIN dich_vu dv ON ct.dich_vu_id = dv.id
        WHERE cd.phieu_kham_id = ?
        GROUP BY dv.id, dv.ten_dich_vu, dv.don_gia, dv.bhyt_chi_tra_pt
        ORDER BY dv.id ASC
    ''', (pk_id,))
    for row in cursor.fetchall():
        qty = int(row['qty'] or 1)
        unit_price = money(row['don_gia'])
        amount = unit_price * qty
        pct = percent(row['bhyt_chi_tra_pt']) if row.get('bhyt_chi_tra_pt') is not None else Decimal(0)
        items.append({
            'loai_khoan_thu': 'Cận lâm sàng',
            'ten_khoan_thu': row['ten_dich_vu'],
            'tham_chieu_id': int(row['dich_vu_id']),
            'so_luong': qty,
            'don_gia': unit_price,
            'thanh_tien': amount,
            'bhyt_chi_tra_pt': pct,
        })

    gross = sum((it['thanh_tien'] for it in items), Decimal(0))
    totals = invoice_totals(
        gross,
        has_bhyt,
        items=[{'amount': it['thanh_tien'], 'bhyt_chi_tra_pt': it['bhyt_chi_tra_pt']} for it in items],
    )
    return items, totals


def fix_unpaid_invoices(cursor):
    """Hủy hóa đơn mồ côi cũ và tái tạo chi tiết hợp lệ cho hóa đơn gắn phiếu khám."""
    cursor.execute('SELECT * FROM hoa_don WHERE trang_thai = ? ORDER BY id ASC', (UNPAID,))
    unpaid_bills = [dict(r) for r in cursor.fetchall()]

    already_valid = 0
    canceled_orphans = 0
    rebuilt = 0

    for bill in unpaid_bills:
        try:
            validate_invoice(cursor, bill, check_sources=True)
            already_valid += 1
            continue
        except Exception:
            pass

        pk_id = bill.get('phieu_kham_id')
        visit = None
        if pk_id:
            cursor.execute('''
                SELECT pk.id, pk.benh_nhan_id, pk.bac_si_id, bs.chuyen_khoa_id, bn.bhyt
                FROM phieu_kham pk
                LEFT JOIN bac_si bs ON pk.bac_si_id = bs.id
                LEFT JOIN benh_nhan bn ON pk.benh_nhan_id = bn.id
                WHERE pk.id = ?
            ''', (pk_id,))
            row = cursor.fetchone()
            if row and row['benh_nhan_id'] == bill.get('benh_nhan_id'):
                visit = dict(row)

        if not visit:
            cursor.execute('UPDATE hoa_don SET trang_thai = ? WHERE id = ?', (CANCELED, bill['id']))
            canceled_orphans += 1
            continue

        items, totals = _build_valid_invoice_items(cursor, visit, visit.get('bhyt'))
        cursor.execute('DELETE FROM chi_tiet_hoa_don WHERE hoa_don_id = ?', (bill['id'],))
        for it in items:
            cursor.execute('''
                INSERT INTO chi_tiet_hoa_don (hoa_don_id, loai_khoan_thu, ten_khoan_thu, tham_chieu_id, so_luong, don_gia, thanh_tien)
                VALUES (?, ?, ?, ?, ?, ?, ?)
            ''', (
                bill['id'],
                it['loai_khoan_thu'],
                it['ten_khoan_thu'],
                it['tham_chieu_id'],
                it['so_luong'],
                float(it['don_gia']),
                float(it['thanh_tien']),
            ))

        cursor.execute('''
            UPDATE hoa_don
            SET tong_tien = ?, tien_bhyt = ?, giam_gia = 0, thanh_tien = ?
            WHERE id = ?
        ''', (float(totals['tong_tien']), float(totals['tien_bhyt']), float(totals['thanh_tien']), bill['id']))

        cursor.execute('SELECT * FROM hoa_don WHERE id = ?', (bill['id'],))
        refreshed = dict(cursor.fetchone())
        validate_invoice(cursor, refreshed, check_sources=True)
        rebuilt += 1

    return already_valid, canceled_orphans, rebuilt


def main():
    conn = get_db()
    cursor = conn.cursor()
    try:
        cleared_details, fixed_headers = fix_lab_orders(cursor)
        already_valid, canceled_orphans, rebuilt = fix_unpaid_invoices(cursor)
        conn.commit()

        cursor.execute('SELECT * FROM hoa_don WHERE trang_thai = ?', (UNPAID,))
        remaining_unpaid = [dict(r) for r in cursor.fetchall()]
        valid_after = 0
        for bill in remaining_unpaid:
            validate_invoice(cursor, bill, check_sources=True)
            valid_after += 1

        print(f'Lab cleanup: cleared_details={cleared_details}, fixed_headers={fixed_headers}')
        print(f'Invoices cleanup: already_valid={already_valid}, canceled_orphans={canceled_orphans}, rebuilt={rebuilt}')
        print(f'Post-check unpaid bills: {valid_after}/{len(remaining_unpaid)} valid')
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


if __name__ == '__main__':
    main()
