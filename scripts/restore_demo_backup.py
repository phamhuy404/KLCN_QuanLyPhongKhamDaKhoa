"""Tự động dò SQL Server và phục hồi bản sao lưu demo mới nhất trong backups/."""
import os
import sys

ROOT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT_DIR not in sys.path:
    sys.path.insert(0, ROOT_DIR)

import sync_db
from core.database import get_db
from models.backup_model import BackupModel


def find_latest_demo_backup(backup_dir):
    """Tìm tệp backup_full_system_*.zip hoặc .bak mới nhất trong thư mục backups."""
    if not os.path.exists(backup_dir):
        return None
    zips = sorted(
        [f for f in os.listdir(backup_dir) if f.startswith('backup_full_system_') and f.endswith('.zip')],
        key=lambda x: os.path.getmtime(os.path.join(backup_dir, x)),
        reverse=True,
    )
    if zips:
        return zips[0]
    baks = sorted(
        [f for f in os.listdir(backup_dir) if f.endswith('.bak')],
        key=lambda x: os.path.getmtime(os.path.join(backup_dir, x)),
        reverse=True,
    )
    return baks[0] if baks else None


def main():
    conn_params = sync_db.detect_working_connection()
    if not conn_params:
        print('[Lỗi] Không tìm thấy instance Microsoft SQL Server khả dụng trên máy.')
        sys.exit(1)

    sync_db.ensure_database_exists(conn_params)

    backup_dir = BackupModel.get_backup_dir()
    latest_file = find_latest_demo_backup(backup_dir)
    if not latest_file:
        print(f'[Lỗi] Không tìm thấy tệp sao lưu (.zip hoặc .bak) trong {backup_dir}')
        sys.exit(1)

    print(f'[*] Đang phục hồi bản sao lưu demo: {latest_file} ...')
    ok, msg = BackupModel.restore_backup(latest_file, user_name='demo_setup', create_safety_copy=False)
    print(f'[{"OK" if ok else "Lỗi"}] {msg}')
    if not ok:
        sys.exit(1)

    conn = get_db()
    cur = conn.cursor()
    cur.execute("SELECT COUNT(*) AS c FROM INFORMATION_SCHEMA.TABLES WHERE TABLE_TYPE='BASE TABLE'")
    table_cnt = cur.fetchone()['c']
    counts = {}
    for tbl in ('tai_khoan', 'thuoc', 'lich_lam_viec', 'lich_hen', 'don_thuoc', 'hoa_don'):
        cur.execute(f'SELECT COUNT(*) AS c FROM {tbl}')
        counts[tbl] = cur.fetchone()['c']
    conn.close()

    print(
        f"[Xác nhận] Bảng: {table_cnt} | Tài khoản: {counts['tai_khoan']} | "
        f"Thuốc: {counts['thuoc']} | Lịch làm: {counts['lich_lam_viec']} | "
        f"Lịch hẹn: {counts['lich_hen']} | Đơn thuốc: {counts['don_thuoc']} | Hóa đơn: {counts['hoa_don']}"
    )


if __name__ == '__main__':
    main()
