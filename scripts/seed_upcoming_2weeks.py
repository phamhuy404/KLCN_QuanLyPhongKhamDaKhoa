import os
import sys
from datetime import date, timedelta

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

from core.database import get_db
from models.appointment_model import AppointmentModel

SHIFT_TIMES = {
    1: ('07:00', '11:30', ['08:00:00', '09:00:00', '10:00:00']),
    2: ('13:30', '17:00', ['14:00:00', '15:00:00', '16:00:00']),
    3: ('17:30', '20:30', ['18:00:00', '19:00:00']),
}

SAMPLE_REASONS = [
    'Khám sức khỏe định kỳ tổng quát',
    'Đau đầu và chóng mặt kéo dài',
    'Kiểm tra huyết áp và tim mạch',
    'Ho khan, đau rát họng nhiều ngày',
    'Khám theo lịch hẹn tái khám chuyên khoa',
    'Kiểm tra đường huyết và tư vấn dinh dưỡng',
    'Đau mỏi vai gáy và khớp gối',
]


def seed_upcoming_2weeks():
    """Bổ sung lịch làm việc và lịch khám thực tế trong 15 ngày tới."""
    conn = get_db()
    cursor = conn.cursor()

    # 1. Chuẩn hóa avatar mặc định cho toàn bộ bác sĩ
    cursor.execute("""
        UPDATE bac_si
        SET avatar = '/static/images/default-avatar.png'
        WHERE avatar = 'default_doctor.png' OR avatar IS NULL OR LTRIM(RTRIM(avatar)) = ''
    """)
    updated_avatars = getattr(getattr(cursor, '_cur', cursor), 'rowcount', 0)

    today = date.today()
    target_days = [(today + timedelta(days=offset)).strftime('%Y-%m-%d') for offset in range(15)]

    # Lấy danh sách bác sĩ hoạt động và phòng khám
    cursor.execute("""
        SELECT bs.id AS bac_si_id, bs.nhan_vien_id, bs.chuyen_khoa_id,
               COALESCE(bs.phong_kham_chinh_id, def_pk.id, 1) AS phong_kham_id
        FROM bac_si bs
        JOIN nhan_vien nv ON bs.nhan_vien_id = nv.id
        OUTER APPLY (
            SELECT TOP 1 id FROM phong_kham WHERE chuyen_khoa_id = bs.chuyen_khoa_id AND trang_thai = 1 ORDER BY id
        ) def_pk
        WHERE nv.trang_thai = 1
        ORDER BY bs.id ASC
    """)
    doctors = [dict(r) for r in cursor.fetchall()]

    # Lấy danh sách nhân sự hỗ trợ (LETAN, KTV, DUOCSI)
    cursor.execute("""
        SELECT nv.id, nv.ho_ten, nv.phong_kham_id, v.ma_vai_tro, v.ten_vai_tro
        FROM nhan_vien nv
        JOIN tai_khoan tk ON nv.tai_khoan_id = tk.id
        JOIN vai_tro v ON tk.vai_tro_id = v.id
        WHERE v.ma_vai_tro IN ('LETAN', 'KTV', 'DUOCSI')
          AND nv.trang_thai = 1
        ORDER BY v.id, nv.id
    """)
    support_staff = [dict(r) for r in cursor.fetchall()]

    cursor.execute("SELECT TOP 1 id FROM phong_kham WHERE trang_thai = 1 ORDER BY id")
    default_room_row = cursor.fetchone()
    fallback_room_id = default_room_row['id'] if default_room_row else 1

    # 2. Đảm bảo ca trực bác sĩ cho tất cả 15 ngày (chủ yếu DA_DUYET, kèm một ít CHO_DUYET)
    doc_shifts_added = 0
    for day_idx, day_str in enumerate(target_days):
        for idx, doc in enumerate(doctors):
            ca_id = ((day_idx + idx) % 3) + 1
            cursor.execute("""
                SELECT id FROM lich_lam_viec
                WHERE (bac_si_id = ? OR nhan_vien_id = ?) AND ngay_lam = ?
            """, (doc['bac_si_id'], doc['nhan_vien_id'], day_str))
            if cursor.fetchone():
                continue
            start_t, end_t, _ = SHIFT_TIMES[ca_id]
            approval = 'CHO_DUYET' if (day_idx > 0 and idx % 17 == 0) else 'DA_DUYET'
            cursor.execute("""
                INSERT INTO lich_lam_viec (
                    nhan_vien_id, bac_si_id, phong_kham_id, ngay_lam, ca_lam,
                    gio_bat_dau, gio_ket_thuc, so_luong_kham_toi_da, so_luong_da_dang_ky,
                    trang_thai, trang_thai_duyet, ghi_chu
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 1, ?, ?)
            """, (
                doc['nhan_vien_id'], doc['bac_si_id'], doc['phong_kham_id'],
                day_str, ca_id, start_t, end_t, 20, 0, approval,
                'Lịch trực chuyên khoa 2 tuần tới'
            ))
            doc_shifts_added += 1

    # 3. Đảm bảo ca trực nhân viên hỗ trợ (LETAN, KTV, DUOCSI) cho cả 3 ca x 15 ngày
    staff_shifts_added = 0
    if support_staff:
        for day_idx, day_str in enumerate(target_days):
            for ca_id in (1, 2, 3):
                start_t, end_t, _ = SHIFT_TIMES[ca_id]
                for pick in range(2):
                    st = support_staff[(day_idx * 3 + ca_id + pick) % len(support_staff)]
                    cursor.execute("""
                        SELECT id FROM lich_lam_viec
                        WHERE nhan_vien_id = ? AND ngay_lam = ? AND ca_lam = ?
                    """, (st['id'], day_str, ca_id))
                    if cursor.fetchone():
                        continue
                    approval = 'CHO_DUYET' if (day_idx > 1 and (day_idx + ca_id + pick) % 10 == 0) else 'DA_DUYET'
                    cursor.execute("""
                        INSERT INTO lich_lam_viec (
                            nhan_vien_id, bac_si_id, phong_kham_id, ngay_lam, ca_lam,
                            gio_bat_dau, gio_ket_thuc, so_luong_kham_toi_da, so_luong_da_dang_ky,
                            trang_thai, trang_thai_duyet, ghi_chu
                        ) VALUES (?, NULL, ?, ?, ?, ?, ?, ?, ?, 1, ?, ?)
                    """, (
                        st['id'], st.get('phong_kham_id') or fallback_room_id,
                        day_str, ca_id, start_t, end_t, 30, 0, approval,
                        f"Trực {st['ten_vai_tro']}"
                    ))
                    staff_shifts_added += 1

    conn.commit()

    # 4. Tạo lịch khám thực tế trong 15 ngày tới
    cursor.execute("""
        SELECT id, ho_ten FROM benh_nhan
        WHERE ho_ten NOT LIKE '%Test%' AND ho_ten NOT LIKE N'%Kiểm Thử%'
        ORDER BY id ASC
    """)
    patients = [dict(r) for r in cursor.fetchall()]
    if not patients:
        cursor.execute("SELECT id, ho_ten FROM benh_nhan ORDER BY id ASC")
        patients = [dict(r) for r in cursor.fetchall()]

    cursor.execute("SELECT COALESCE(MAX(id), 0) AS max_id FROM lich_hen")
    next_seq = int((cursor.fetchone() or {}).get('max_id') or 0) + 1

    appointments_added = 0
    if patients:
        for day_idx, day_str in enumerate(target_days):
            cursor.execute("""
                SELECT llv.id AS schedule_id, llv.bac_si_id, llv.ca_lam, llv.phong_kham_id,
                       bs.chuyen_khoa_id
                FROM lich_lam_viec llv
                JOIN bac_si bs ON llv.bac_si_id = bs.id
                WHERE llv.ngay_lam = ?
                  AND llv.bac_si_id IS NOT NULL
                  AND llv.trang_thai = 1
                  AND llv.trang_thai_duyet = 'DA_DUYET'
                ORDER BY bs.chuyen_khoa_id ASC, llv.ca_lam ASC, llv.bac_si_id ASC
            """, (day_str,))
            day_shifts = [dict(r) for r in cursor.fetchall()]
            if not day_shifts:
                continue

            # Mỗi ngày tạo tối đa 4 lịch hẹn rải đều các khoa và khung giờ
            created_today = 0
            for offset in range(len(day_shifts)):
                if created_today >= 4:
                    break
                sh = day_shifts[(day_idx * 4 + offset * 3) % len(day_shifts)]
                ca_id = int(sh['ca_lam'])
                slot_list = SHIFT_TIMES.get(ca_id, SHIFT_TIMES[1])[2]
                gio_hen = slot_list[(day_idx + offset) % len(slot_list)]
                patient = patients[(day_idx * 5 + offset) % len(patients)]

                cursor.execute("""
                    SELECT id FROM lich_hen
                    WHERE ngay_hen = ? AND gio_hen = ?
                      AND (bac_si_id = ? OR benh_nhan_id = ?)
                      AND trang_thai NOT IN (N'Đã hủy', N'Hủy')
                """, (day_str, gio_hen, sh['bac_si_id'], patient['id']))
                if cursor.fetchone():
                    continue

                if day_idx == 0:
                    status = ['Đã tiếp nhận', 'Đã duyệt', 'Chờ xét duyệt', 'Đã tiếp nhận'][created_today % 4]
                    da_goi = 1 if (status == 'Đã tiếp nhận' and created_today == 0) else 0
                else:
                    status = 'Đã duyệt' if created_today % 2 == 0 else 'Chờ xét duyệt'
                    da_goi = 0

                ma_lh = f"LH{today.strftime('%y%m')}{next_seq:04d}"
                next_seq += 1
                reason = SAMPLE_REASONS[(day_idx + created_today) % len(SAMPLE_REASONS)]

                cursor.execute("""
                    INSERT INTO lich_hen (
                        ma_lich_hen, benh_nhan_id, bac_si_id, chuyen_khoa_id, phong_kham_id,
                        ngay_hen, gio_hen, ly_do_kham, loai_lich_hen, trang_thai, ngay_dat, da_goi_kham
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, 1, ?, GETDATE(), ?)
                """, (
                    ma_lh, patient['id'], sh['bac_si_id'], sh['chuyen_khoa_id'],
                    sh['phong_kham_id'], day_str, gio_hen, reason, status, da_goi
                ))
                AppointmentModel.recalculate_daily_stt(
                    cursor, day_str, doctor_id=sh['bac_si_id'], chuyen_khoa_id=sh['chuyen_khoa_id']
                )
                created_today += 1
                appointments_added += 1

    # 5. Đồng bộ lại so_luong_da_dang_ky cho lich_lam_viec trong 15 ngày tới
    cursor.execute("""
        UPDATE llv
        SET so_luong_da_dang_ky = (
            SELECT COUNT(*)
            FROM lich_hen lh
            WHERE lh.bac_si_id = llv.bac_si_id
              AND lh.ngay_hen = llv.ngay_lam
              AND lh.trang_thai NOT IN (N'Đã hủy', N'Hủy')
              AND (
                    (llv.ca_lam = 1 AND lh.gio_hen < '12:00:00')
                 OR (llv.ca_lam = 2 AND lh.gio_hen >= '12:00:00' AND lh.gio_hen < '17:15:00')
                 OR (llv.ca_lam = 3 AND lh.gio_hen >= '17:15:00')
              )
        )
        FROM lich_lam_viec llv
        WHERE llv.bac_si_id IS NOT NULL
          AND llv.ngay_lam BETWEEN ? AND ?
    """, (target_days[0], target_days[-1]))

    conn.commit()
    conn.close()
    print(
        f"[Seed 2 Weeks] Avatar chuẩn hóa: {updated_avatars}, "
        f"Ca bác sĩ thêm mới: {doc_shifts_added}, "
        f"Ca nhân viên thêm mới: {staff_shifts_added}, "
        f"Lịch hẹn thêm mới: {appointments_added}."
    )


if __name__ == '__main__':
    seed_upcoming_2weeks()
