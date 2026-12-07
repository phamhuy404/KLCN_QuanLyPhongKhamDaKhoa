"""Chuẩn hóa dữ liệu cũ và làm giàu dữ liệu demo tháng 12/2026 một cách idempotent."""
from datetime import date, timedelta
from decimal import Decimal
import json
import os
import sys

ROOT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT_DIR not in sys.path:
    sys.path.insert(0, ROOT_DIR)

from core.billing_policy import (
    PAID,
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
from models.appointment_model import AppointmentModel

NEW_MEDICINES = [
    ('TH_LOSARTAN', 'Losartan 50mg (Cozaar)', 'Losartan potassium', '50mg', 'Viên', 6500, 420, 30, 'MSD', 'Việt Nam', 'Uống 1 viên/ngày vào buổi sáng'),
    ('TH_BISOPROLOL', 'Bisoprolol 5mg (Concor)', 'Bisoprolol fumarate', '5mg', 'Viên', 7500, 360, 30, 'Merck', 'Đức', 'Uống 1 viên buổi sáng trước hoặc sau ăn'),
    ('TH_CLOPIDOGREL', 'Clopidogrel 75mg (Plavix)', 'Clopidogrel', '75mg', 'Viên', 19000, 240, 25, 'Sanofi', 'Pháp', 'Uống 1 viên/ngày sau ăn trưa'),
    ('TH_GLICLAZIDE', 'Gliclazide MR 30mg (Diamicron)', 'Gliclazide', '30mg', 'Viên', 8500, 520, 40, 'Servier', 'Pháp', 'Uống 1 viên trước bữa ăn sáng'),
    ('TH_EMPAGLIFLOZIN', 'Empagliflozin 10mg (Jardiance)', 'Empagliflozin', '10mg', 'Viên', 29000, 9, 25, 'Boehringer', 'Đức', 'Uống 1 viên buổi sáng cùng hoặc không cùng thức ăn'),
    ('TH_MONTELUKAST', 'Montelukast 10mg (Singulair)', 'Montelukast', '10mg', 'Viên', 14000, 280, 25, 'Organon', 'Anh', 'Uống 1 viên vào buổi tối trước khi ngủ'),
    ('TH_ACETYLCYST', 'Acetylcysteine 200mg (Acemuc)', 'Acetylcysteine', '200mg', 'Gói', 4500, 650, 50, 'Sanofi', 'Việt Nam', 'Pha 1 gói với nước ấm, uống 2-3 lần/ngày'),
    ('TH_OTRIVIN', 'Xịt mũi Otrivin 0.1% 10ml', 'Xylometazolin HCl', '0.1%', 'Chai', 52000, 180, 20, 'Haleon', 'Thụy Sĩ', 'Xịt mỗi bên mũi 1 nhát, ngày 2 lần tối đa 5 ngày'),
    ('TH_CETIRIZINE', 'Cetirizine 10mg (Zyrtec)', 'Cetirizine HCl', '10mg', 'Viên', 3500, 820, 40, 'UCB', 'Bỉ', 'Uống 1 viên vào buổi tối'),
    ('TH_DOMPERIDONE', 'Domperidone 10mg (Motilium-M)', 'Domperidone', '10mg', 'Viên', 4000, 540, 40, 'Janssen', 'Thái Lan', 'Uống 1 viên trước bữa ăn 15-30 phút'),
    ('TH_SMECTA', 'Smecta 3g hương cam', 'Diosmectite', '3g', 'Gói', 6000, 900, 60, 'Ipsen', 'Pháp', 'Pha 1 gói với 50ml nước, ngày 2-3 gói'),
    ('TH_PANTOPRAZOLE', 'Pantoprazole 40mg (Controloc)', 'Pantoprazole', '40mg', 'Viên', 12000, 460, 30, 'Takeda', 'Đức', 'Uống 1 viên trước bữa sáng 30 phút'),
    ('TH_CELECOXIB', 'Celecoxib 200mg (Celebrex)', 'Celecoxib', '200mg', 'Viên', 15000, 320, 30, 'Pfizer', 'Mỹ', 'Uống 1 viên sau ăn, ngày 1-2 lần'),
    ('TH_MELOXICAM', 'Meloxicam 7.5mg (Mobic)', 'Meloxicam', '7.5mg', 'Viên', 5500, 480, 30, 'Boehringer', 'Tây Ban Nha', 'Uống 1 viên sau bữa ăn chính'),
    ('TH_GLUCOSAMINE', 'Glucosamine Sulfate 1500mg', 'Glucosamine sulfate', '1500mg', 'Gói', 17500, 390, 30, 'Rottapharm', 'Ý', 'Pha 1 gói/ngày uống trong bữa ăn'),
    ('TH_MYONAL', 'Myonal 50mg (Eperisone)', 'Eperisone HCl', '50mg', 'Viên', 7000, 11, 25, 'Eisai', 'Nhật Bản', 'Uống 1 viên sau ăn, ngày 3 lần'),
    ('TH_FUCIDIN', 'Kem bôi Fucidin 2% 15g', 'Acid fusidic', '2%', 'Tuýp', 98000, 140, 15, 'LEO Pharma', 'Đan Mạch', 'Bôi lớp mỏng lên vùng da tổn thương ngày 2-3 lần'),
    ('TH_KETOCONAZOLE', 'Kem bôi Ketoconazole 2% 15g', 'Ketoconazole', '2%', 'Tuýp', 32000, 210, 20, 'DHG Pharma', 'Việt Nam', 'Bôi vùng da nhiễm nấm ngày 1-2 lần'),
    ('TH_SYSTANE', 'Nước mắt nhân tạo Systane Ultra 10ml', 'Polyethylene glycol 400', '10ml', 'Chai', 112000, 165, 20, 'Alcon', 'Mỹ', 'Nhỏ 1-2 giọt mỗi mắt khi khô mỏi mắt'),
    ('TH_TOBRADEX', 'Thuốc nhỏ mắt Tobradex 5ml', 'Tobramycin, Dexamethasone', '5ml', 'Chai', 96000, 7, 20, 'Alcon', 'Bỉ', 'Nhỏ 1 giọt mỗi 4-6 giờ theo chỉ định bác sĩ'),
    ('TH_HAPACOL250', 'Hapacol 250mg gói (Nhi khoa)', 'Paracetamol', '250mg', 'Gói', 2500, 740, 50, 'DHG Pharma', 'Việt Nam', 'Pha với nước ấm, uống cách nhau tối thiểu 4-6 giờ'),
    ('TH_CEFUROXIME', 'Cefuroxime 500mg (Zinnat)', 'Cefuroxime axetil', '500mg', 'Viên', 21000, 340, 30, 'GSK', 'Anh', 'Uống 1 viên sau ăn sáng và tối'),
    ('TH_VITAMINC', 'Vitamin C 500mg tăng đề kháng', 'Acid ascorbic', '500mg', 'Viên', 1800, 1100, 60, 'Imexpharm', 'Việt Nam', 'Uống 1-2 viên sau bữa ăn sáng'),
    ('TH_CANXICOR', 'Canxi Corbiere 10ml ống', 'Calcium glucoheptonate', '10ml', 'Ống', 8500, 560, 40, 'Sanofi', 'Việt Nam', 'Uống 1-2 ống vào buổi sáng'),
]

STOCK_EVENTS = [
    ('PNK2611_01', 'TH_LOSARTAN', 500, '2026-11-15 08:30:00', 'Nhập lô đầu kỳ tháng 11 từ nhà phân phối MSD', 'duocsi_1'),
    ('PXK2611_01', 'TH_LOSARTAN', -80, '2026-11-22 15:10:00', 'Cấp phát ngoại trú tuần 3 tháng 11', 'duocsi_2'),
    ('PNK2611_02', 'TH_GLICLAZIDE', 600, '2026-11-18 09:05:00', 'Nhập kho định kỳ thuốc nội tiết Servier', 'duocsi_1'),
    ('PXK2611_02', 'TH_GLICLAZIDE', -80, '2026-11-29 16:40:00', 'Xuất cấp phát theo đơn ngoại trú tháng 11', 'duocsi_2'),
    ('PNK2611_03', 'TH_TOBRADEX', 30, '2026-11-20 10:15:00', 'Nhập bổ sung thuốc nhỏ mắt chuyên khoa Mắt', 'duocsi_1'),
    ('PXK2612_01', 'TH_TOBRADEX', -23, '2026-12-03 14:25:00', 'Cấp phát theo đơn chuyên khoa Mắt đầu tháng 12', 'duocsi_1'),
    ('PNK2611_04', 'TH_EMPAGLIFLOZIN', 30, '2026-11-24 08:50:00', 'Nhập lô thuốc điều trị đái tháo đường tuýp 2', 'duocsi_2'),
    ('PXK2612_02', 'TH_EMPAGLIFLOZIN', -21, '2026-12-04 11:20:00', 'Cấp phát đơn bệnh nhân mạn tính tuần 1 tháng 12', 'duocsi_1'),
    ('PNK2612_01', 'TH_CEFUROXIME', 400, '2026-12-01 08:15:00', 'Nhập kho đầu tháng 12 kháng sinh Cefuroxime 500mg', 'duocsi_1'),
    ('PXK2612_03', 'TH_CEFUROXIME', -60, '2026-12-05 16:05:00', 'Xuất cấp phát đơn ngoại trú khoa Nội và TMH', 'duocsi_2'),
    ('PNK2612_02', 'TH_PANTOPRAZOLE', 500, '2026-12-02 09:40:00', 'Nhập kho thuốc tiêu hóa đầu tháng 12', 'duocsi_2'),
    ('PXK2612_04', 'TH_PANTOPRAZOLE', -40, '2026-12-06 10:30:00', 'Xuất cấp phát đơn điều trị dạ dày', 'duocsi_1'),
    ('PNK2612_03', 'TH_MYONAL', 40, '2026-12-02 14:00:00', 'Nhập bổ sung thuốc giãn cơ Cơ xương khớp', 'duocsi_1'),
    ('PXK2612_05', 'TH_MYONAL', -29, '2026-12-07 09:45:00', 'Xuất cấp phát tuần 1 tháng 12 (cảnh báo tồn thấp)', 'duocsi_2'),
    ('PNK2612_04', 'TH_SYSTANE', 200, '2026-12-04 08:20:00', 'Nhập kho dung dịch nhỏ mắt Systane Ultra', 'duocsi_1'),
    ('PXK2612_06', 'TH_SYSTANE', -35, '2026-12-07 15:30:00', 'Cấp phát bệnh nhân khám Mắt', 'duocsi_1'),
    ('PNK2612_05', 'TH_ACETYLCYST', 700, '2026-12-05 10:00:00', 'Nhập kho thuốc long đờm mùa lạnh tháng 12', 'duocsi_2'),
    ('PXK2612_07', 'TH_ACETYLCYST', -50, '2026-12-08 08:40:00', 'Cấp phát đơn hô hấp sáng 08/12', 'duocsi_1'),
    ('PNK2612_06', 'TH_VITAMINC', 1100, '2026-12-06 08:30:00', 'Nhập kho Vitamin C tăng đề kháng tháng 12', 'duocsi_1'),
    ('PNK2612_07', 'TH_MONTELUKAST', 280, '2026-12-07 13:45:00', 'Nhập kho thuốc dự phòng hen phế quản và viêm mũi dị ứng', 'duocsi_2'),
]

DEMO_ENCOUNTERS = [
    {
        'ma_phieu': 'PK2612D01',
        'patient_id': 2,
        'doctor_id': 1,
        'dt_str': '2026-12-02 09:15:00',
        'ly_do': 'Kiểm tra huyết áp định kỳ tháng 12',
        'trieu_chung': 'Đo huyết áp tại nhà 145/90 mmHg, đôi lúc nặng đầu nhẹ',
        'chan_doan': 'Tăng huyết áp vô căn ổn định',
        'icd': 'I10 - Tăng huyết áp vô căn',
        'huong': 'Duy trì thuốc hạ áp và theo dõi huyết áp hàng ngày',
        'loi_dan': 'Uống thuốc đều vào buổi sáng, ăn nhạt, tái khám sau 14 ngày.',
        'tai_kham': '2026-12-16',
        'vitals': ('78', '36.7', '142/88', '98', '18', '160', '56', 142, 88, 78, 36.7, 98, 18, 160, 56),
        'cls_code': 'CD2612D01',
        'service_id': 17,
        'cls_result': 'Nhịp xoang đều 78 ck/phút, chưa ghi nhận thiếu máu cơ tim',
        'rx_code': 'DT2612D01',
        'hdt_code': 'HDT2612D01',
        'hd_code': 'HD2612D01',
        'hinh_thuc_mua': 'Mua tại bệnh viện',
        'rx_status': 'Đã nhận thuốc',
        'hdt_status': PAID,
        'meds': [
            ('TH_LOSARTAN', 14, '1 viên/ngày', 'Uống 1 viên buổi sáng'),
            ('TH_VITAMINC', 14, '1 viên/ngày', 'Uống sau ăn sáng'),
        ],
    },
    {
        'ma_phieu': 'PK2612D02',
        'patient_id': 3,
        'doctor_id': 2,
        'dt_str': '2026-12-03 10:20:00',
        'ly_do': 'Đau thượng vị và ợ chua sau ăn',
        'trieu_chung': 'Đau âm ỉ vùng thượng vị 4 ngày, ợ hơi sau ăn tối',
        'chan_doan': 'Viêm dạ dày trào ngược nhẹ',
        'icd': 'K21.9 - Trào ngược dạ dày thực quản',
        'huong': 'Điều trị giảm tiết axit kết hợp bảo vệ niêm mạc',
        'loi_dan': 'Tránh đồ cay nóng, cà phê, không nằm ngay sau ăn.',
        'tai_kham': '2026-12-17',
        'vitals': ('76', '36.6', '122/78', '99', '18', '168', '64', 122, 78, 76, 36.6, 99, 18, 168, 64),
        'cls_code': 'CD2612D02',
        'service_id': 15,
        'cls_result': 'Gan mật tụy lách kích thước bình thường, không dịch tự do ổ bụng',
        'rx_code': 'DT2612D02',
        'hdt_code': 'HDT2612D02',
        'hd_code': 'HD2612D02',
        'hinh_thuc_mua': 'Mua tại bệnh viện',
        'rx_status': 'Đã nhận thuốc',
        'hdt_status': PAID,
        'meds': [
            ('TH_PANTOPRAZOLE', 14, '1 viên/ngày', 'Uống trước ăn sáng 30 phút'),
            ('TH_DOMPERIDONE', 20, '2 viên/ngày', 'Uống trước ăn trưa và tối 15 phút'),
        ],
    },
    {
        'ma_phieu': 'PK2612D03',
        'patient_id': 4,
        'doctor_id': 16,
        'dt_str': '2026-12-04 14:45:00',
        'ly_do': 'Nghẹt mũi, hắt hơi sổ mũi kéo dài',
        'trieu_chung': 'Hắt hơi buổi sáng, chảy mũi trong, ngứa họng nhẹ',
        'chan_doan': 'Viêm mũi dị ứng theo mùa',
        'icd': 'J30.4 - Viêm mũi dị ứng',
        'huong': 'Kháng histamine thế hệ mới kết hợp xịt mũi ngắn ngày',
        'loi_dan': 'Giữ ấm mũi họng, rửa mũi bằng nước muối sinh lý hàng ngày.',
        'tai_kham': None,
        'vitals': ('80', '36.8', '115/72', '99', '19', '158', '50', 115, 72, 80, 36.8, 99, 19, 158, 50),
        'cls_code': None,
        'service_id': None,
        'cls_result': None,
        'rx_code': 'DT2612D03',
        'hdt_code': None,
        'hd_code': 'HD2612D03',
        'hinh_thuc_mua': 'Tự mua ngoài',
        'rx_status': 'Mua ngoài',
        'hdt_status': None,
        'meds': [
            ('TH_CETIRIZINE', 10, '1 viên/tối', 'Uống 1 viên buổi tối trước ngủ'),
            ('TH_OTRIVIN', 1, 'Xịt 2 lần/ngày', 'Xịt mỗi bên mũi 1 nhát tối đa 5 ngày'),
        ],
    },
    {
        'ma_phieu': 'PK2612D04',
        'patient_id': 5,
        'doctor_id': 20,
        'dt_str': '2026-12-05 09:30:00',
        'ly_do': 'Mỏi mắt, khô rát mắt khi nhìn máy tính',
        'trieu_chung': 'Nhìn lâu mỏi mắt hai bên, không đỏ mắt nhiều',
        'chan_doan': 'Hội chứng khô mắt do điều tiết',
        'icd': 'H04.1 - Rối loạn tuyến lệ và khô mắt',
        'huong': 'Nhỏ nước mắt nhân tạo và nghỉ mắt theo quy tắc 20-20-20',
        'loi_dan': 'Hạn chế màn hình liên tục, giữ đủ ánh sáng làm việc.',
        'tai_kham': None,
        'vitals': ('74', '36.5', '126/80', '99', '17', '170', '66', 126, 80, 74, 36.5, 99, 17, 170, 66),
        'cls_code': None,
        'service_id': None,
        'cls_result': None,
        'rx_code': 'DT2612D04',
        'hdt_code': 'HDT2612D04',
        'hd_code': 'HD2612D04',
        'hinh_thuc_mua': 'Mua tại bệnh viện',
        'rx_status': 'Đã nhận thuốc',
        'hdt_status': PAID,
        'meds': [
            ('TH_SYSTANE', 1, 'Nhỏ 3-4 lần/ngày', 'Nhỏ 1-2 giọt mỗi mắt khi khô mắt'),
        ],
    },
    {
        'ma_phieu': 'PK2612D05',
        'patient_id': 6,
        'doctor_id': 6,
        'dt_str': '2026-12-06 15:15:00',
        'ly_do': 'Đau khớp gối phải khi leo cầu thang',
        'trieu_chung': 'Đau âm ỉ khớp gối phải 1 tuần, không sưng nóng đỏ',
        'chan_doan': 'Thoái hóa khớp gối giai đoạn sớm',
        'icd': 'M17.9 - Thoái hóa khớp gối',
        'huong': 'Giảm đau kháng viêm chọn lọc COX-2 và bổ sung sụn khớp',
        'loi_dan': 'Tránh ngồi xổm, tập co duỗi nhẹ nhàng, tái khám sau 14 ngày.',
        'tai_kham': '2026-12-20',
        'vitals': ('77', '36.6', '128/80', '98', '18', '159', '58', 128, 80, 77, 36.6, 98, 18, 159, 58),
        'cls_code': 'CD2612D03',
        'service_id': 14,
        'cls_result': 'Khe khớp gối phải hẹp nhẹ bờ trong, không gãy xương',
        'rx_code': 'DT2612D05',
        'hdt_code': None,
        'hd_code': 'HD2612D05',
        'hinh_thuc_mua': 'Tự mua ngoài',
        'rx_status': 'Mua ngoài',
        'hdt_status': None,
        'meds': [
            ('TH_CELECOXIB', 10, '1 viên/ngày', 'Uống sau ăn sáng'),
            ('TH_GLUCOSAMINE', 15, '1 gói/ngày', 'Pha uống trong bữa ăn trưa'),
        ],
    },
    {
        'ma_phieu': 'PK2612D06',
        'patient_id': 7,
        'doctor_id': 1,
        'dt_str': '2026-12-07 10:40:00',
        'ly_do': 'Kiểm tra đường huyết định kỳ',
        'trieu_chung': 'Khát nước nhẹ buổi chiều, ăn ngủ bình thường',
        'chan_doan': 'Đái tháo đường tuýp 2 kiểm soát tốt',
        'icd': 'E11 - Đái tháo đường không phụ thuộc insulin',
        'huong': 'Tiếp tục thuốc kiểm soát đường huyết và tiết chế tinh bột',
        'loi_dan': 'Uống thuốc trước ăn sáng, tập đi bộ 30 phút mỗi ngày.',
        'tai_kham': '2026-12-21',
        'vitals': ('75', '36.6', '130/82', '98', '18', '166', '68', 130, 82, 75, 36.6, 98, 18, 166, 68),
        'cls_code': 'CD2612D04',
        'service_id': 9,
        'cls_result': 'Glucose đói: 6.1 mmol/L - trong ngưỡng mục tiêu điều trị',
        'rx_code': 'DT2612D06',
        'hdt_code': 'HDT2612D05',
        'hd_code': 'HD2612D06',
        'hinh_thuc_mua': 'Mua tại bệnh viện',
        'rx_status': 'Chờ duyệt',
        'hdt_status': UNPAID,
        'meds': [
            ('TH_GLICLAZIDE', 15, '1 viên/ngày', 'Uống 1 viên trước ăn sáng'),
            ('TH_METFORMIN', 15, '1 viên/ngày', 'Uống 1 viên sau ăn tối'),
        ],
    },
    {
        'ma_phieu': 'PK2612D07',
        'patient_id': 8,
        'doctor_id': 17,
        'dt_str': '2026-12-08 08:25:00',
        'ly_do': 'Ho có đờm trắng và rát họng',
        'trieu_chung': 'Ho 3 ngày, đờm trắng, không sốt cao',
        'chan_doan': 'Viêm phế quản cấp nhẹ',
        'icd': 'J20.9 - Viêm phế quản cấp',
        'huong': 'Long đờm và kháng sinh đường uống khi cần',
        'loi_dan': 'Uống nhiều nước ấm, đeo khẩu trang khi ra ngoài.',
        'tai_kham': '2026-12-15',
        'vitals': ('82', '37.1', '118/76', '99', '19', '161', '53', 118, 76, 82, 37.1, 99, 19, 161, 53),
        'cls_code': None,
        'service_id': None,
        'cls_result': None,
        'rx_code': 'DT2612D07',
        'hdt_code': 'HDT2612D06',
        'hd_code': 'HD2612D07',
        'hinh_thuc_mua': 'Mua tại bệnh viện',
        'rx_status': 'Đã duyệt đơn thuốc, vui lòng thanh toán hóa đơn và nhận thuốc tại quầy',
        'hdt_status': UNPAID,
        'meds': [
            ('TH_ACETYLCYST', 10, '2 gói/ngày', 'Pha 1 gói nước ấm sáng và tối'),
            ('TH_CEFUROXIME', 10, '2 viên/ngày', 'Uống 1 viên sau ăn sáng và tối'),
        ],
    },
    {
        'ma_phieu': 'PK2612D08',
        'patient_id': 1,
        'doctor_id': 2,
        'dt_str': '2026-12-08 09:05:00',
        'ly_do': 'Đau đầu nhẹ và ho khan thời tiết thay đổi',
        'trieu_chung': 'Mệt nhẹ, ho khan ít về đêm, thân nhiệt ổn định',
        'chan_doan': 'Viêm đường hô hấp trên cấp',
        'icd': 'J06.9 - Nhiễm trùng hô hấp trên cấp',
        'huong': 'Điều trị triệu chứng long đờm và tăng sức đề kháng',
        'loi_dan': 'Nghỉ ngơi đầy đủ, chọn nơi nhận thuốc phù hợp trên cổng bệnh nhân.',
        'tai_kham': '2026-12-18',
        'vitals': ('76', '36.9', '120/78', '99', '18', '172', '67', 120, 78, 76, 36.9, 99, 18, 172, 67),
        'cls_code': None,
        'service_id': None,
        'cls_result': None,
        'rx_code': 'DT2612D08',
        'hdt_code': None,
        'hd_code': 'HD2612D08',
        'hinh_thuc_mua': 'Chưa chọn',
        'rx_status': 'Chờ bệnh nhân xác nhận mua',
        'hdt_status': None,
        'meds': [
            ('TH_ACETYLCYST', 6, '2 gói/ngày', 'Pha uống sáng và tối sau ăn'),
            ('TH_VITAMINC', 10, '1 viên/ngày', 'Uống sau ăn sáng'),
        ],
    },
]


def _rowcount(cursor):
    raw_cur = getattr(cursor, '_cur', None)
    return getattr(raw_cur, 'rowcount', 0) if raw_cur is not None else getattr(cursor, 'rowcount', 0)


def clean_legacy_records(cursor):
    """Chuẩn hóa các chuỗi thừa và dữ liệu thiếu sót từ các đợt seed trước."""
    cursor.execute("""
        UPDATE lich_hen
        SET ly_do_kham = REPLACE(REPLACE(ly_do_kham, N'BS. BS. ', N'BS. '), N'BS. BS.', N'BS.')
        WHERE ly_do_kham LIKE N'%BS. BS.%'
    """)
    fixed_lh = _rowcount(cursor)

    cursor.execute("""
        UPDATE thong_bao
        SET tieu_de = REPLACE(REPLACE(COALESCE(tieu_de, N''), N'BS. BS. ', N'BS. '), N'BS. BS.', N'BS.'),
            noi_dung = REPLACE(REPLACE(COALESCE(noi_dung, N''), N'BS. BS. ', N'BS. '), N'BS. BS.', N'BS.')
        WHERE tieu_de LIKE N'%BS. BS.%' OR noi_dung LIKE N'%BS. BS.%'
    """)
    fixed_tb = _rowcount(cursor)

    cursor.execute("""
        UPDATE chi_tiet_chi_dinh
        SET trang_thai = N'Đã duyệt'
        WHERE trang_thai = N'DA_DUYET'
    """)
    fixed_cls_st = _rowcount(cursor)

    cursor.execute("""
        UPDATE chi_tiet_chi_dinh
        SET ktv_thuc_hien = N'KTV. Võ Anh Đức'
        WHERE (ktv_thuc_hien IS NULL OR LTRIM(RTRIM(ktv_thuc_hien)) = '' OR ktv_thuc_hien = N'None')
          AND trang_thai IN (N'Đã duyệt', N'Đã có kết quả', N'Hoàn thành')
    """)
    fixed_cls_ktv = _rowcount(cursor)

    cursor.execute("""
        UPDATE chi_tiet_hoa_don
        SET loai_khoan_thu = N'Khám bệnh'
        WHERE loai_khoan_thu = N'KhamBenh'
    """)
    fixed_inv_k = _rowcount(cursor)

    cursor.execute("""
        UPDATE chi_tiet_hoa_don
        SET loai_khoan_thu = N'Thuốc'
        WHERE loai_khoan_thu = N'Thuoc'
    """)
    fixed_inv_t = _rowcount(cursor)

    cursor.execute("""
        UPDATE phieu_kham
        SET ly_do_kham = COALESCE(NULLIF(LTRIM(RTRIM(ly_do_kham)), ''), N'Khám chuyên khoa định kỳ'),
            trieu_chung = COALESCE(NULLIF(LTRIM(RTRIM(trieu_chung)), ''), N'Khám sức khỏe theo lịch hẹn'),
            chan_doan_so_bo = COALESCE(NULLIF(LTRIM(RTRIM(chan_doan_so_bo)), ''), N'Sức khỏe ổn định, tiếp tục theo dõi')
        WHERE (trieu_chung IS NULL OR LTRIM(RTRIM(trieu_chung)) = '' OR trieu_chung = N'None')
          AND (ly_do_kham IS NULL OR LTRIM(RTRIM(ly_do_kham)) = '' OR ly_do_kham = N'None')
    """)
    fixed_pk = _rowcount(cursor)

    return {
        'lich_hen': fixed_lh,
        'thong_bao': fixed_tb,
        'cls_status': fixed_cls_st,
        'cls_ktv': fixed_cls_ktv,
        'inv_items': fixed_inv_k + fixed_inv_t,
        'phieu_kham': fixed_pk,
    }


def seed_catalog_medicines(cursor):
    """Bổ sung 24 loại thuốc chuyên khoa vào danh mục thuốc (idempotent theo ma_thuoc)."""
    added = 0
    for row in NEW_MEDICINES:
        ma_thuoc = row[0]
        cursor.execute('SELECT id FROM thuoc WHERE ma_thuoc = ?', (ma_thuoc,))
        if cursor.fetchone():
            continue
        cursor.execute("""
            INSERT INTO thuoc (
                ma_thuoc, ten_thuoc, hoat_chat, ham_luong, don_vi_tinh,
                don_gia, so_luong_ton, ton_kho_toi_thieu, hang_san_xuat,
                nuoc_san_xuat, huong_dan_su_dung, trang_thai
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 1)
        """, row)
        added += 1
    return added


def seed_stock_history(cursor):
    """Bổ sung lịch sử nhập xuất kho nhiều ngày trong audit_log đồng bộ với tồn hiện tại."""
    cursor.execute("""
        SELECT tk.id AS tk_id, tk.username, nv.ho_ten
        FROM tai_khoan tk
        JOIN nhan_vien nv ON nv.tai_khoan_id = tk.id
        WHERE tk.username IN ('duocsi_1', 'duocsi_2')
    """)
    pharmacists = {r['username']: r for r in cursor.fetchall()}

    cursor.execute('SELECT id, ma_thuoc, so_luong_ton FROM thuoc')
    drug_map = {r['ma_thuoc']: dict(r) for r in cursor.fetchall()}

    # Tính tồn giả lập cho mỗi cặp nhập/xuất sao cho dòng cuối khớp tồn hiện tại
    events_by_drug = {}
    for ev in STOCK_EVENTS:
        events_by_drug.setdefault(ev[1], []).append(ev)

    added = 0
    for ma_thuoc, evs in events_by_drug.items():
        drug = drug_map.get(ma_thuoc)
        if not drug:
            continue
        net_delta = sum(e[2] for e in evs)
        running = int(drug['so_luong_ton']) - net_delta
        if running < 0:
            running = 0
        for idx, (receipt, _, delta, ts_str, reason, actor_username) in enumerate(evs):
            before = running
            after = int(drug['so_luong_ton']) if idx == len(evs) - 1 else before + delta
            running = after

            cursor.execute("""
                SELECT id FROM audit_log
                WHERE table_name = 'thuoc' AND row_id = ? AND after_json LIKE ?
            """, (drug['id'], f'%"receipt": "{receipt}"%'))
            if cursor.fetchone():
                continue

            actor = pharmacists.get(actor_username) or {'tk_id': 7, 'ho_ten': 'Dược sĩ Phạm Hoàng Minh'}
            action = 'STOCK_IN' if delta > 0 else 'STOCK_OUT'
            cursor.execute("""
                INSERT INTO audit_log (
                    table_name, row_id, action, performed_by, performed_by_name,
                    performed_at, reason, before_json, after_json
                ) VALUES ('thuoc', ?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                drug['id'],
                action,
                actor['tk_id'],
                actor['ho_ten'],
                ts_str,
                reason,
                json.dumps({'stock': before}, ensure_ascii=False),
                json.dumps({'stock': after, 'delta': delta, 'receipt': receipt}, ensure_ascii=False),
            ))
            added += 1
    return added


def top_up_two_weeks_appointments(cursor):
    """Đảm bảo mỗi ngày trong 2 tuần tới (08/12 - 22/12/2026) có ít nhất 5 lịch hẹn rải đều."""
    today = date(2026, 12, 8)
    target_days = [(today + timedelta(days=offset)).strftime('%Y-%m-%d') for offset in range(15)]

    cursor.execute("""
        SELECT id, ho_ten FROM benh_nhan
        WHERE ho_ten NOT LIKE '%Test%' AND ho_ten NOT LIKE N'%Kiểm Thử%'
        ORDER BY id ASC
    """)
    patients = [dict(r) for r in cursor.fetchall()]
    if not patients:
        return 0

    cursor.execute('SELECT COALESCE(MAX(id), 0) AS max_id FROM lich_hen')
    next_seq = int((cursor.fetchone() or {}).get('max_id') or 0) + 1

    shift_slots = {
        1: ['07:30:00', '08:30:00', '09:30:00', '10:30:00'],
        2: ['13:30:00', '14:30:00', '15:30:00', '16:30:00'],
        3: ['17:45:00', '18:45:00', '19:45:00'],
    }
    reasons = [
        'Khám định kỳ theo dõi huyết áp và tim mạch',
        'Khám Tai Mũi Họng và kiểm tra hô hấp',
        'Tái khám cơ xương khớp định kỳ',
        'Khám tiêu hóa và tư vấn dinh dưỡng',
        'Khám kiểm tra sức khỏe tổng quát tháng 12',
    ]

    added = 0
    for day_idx, day_str in enumerate(target_days):
        cursor.execute("""
            SELECT COUNT(*) AS c FROM lich_hen
            WHERE ngay_hen = ? AND trang_thai NOT IN (N'Đã hủy', N'Hủy')
        """, (day_str,))
        existing_cnt = int((cursor.fetchone() or {}).get('c') or 0)
        if existing_cnt >= 5:
            continue

        cursor.execute("""
            SELECT llv.bac_si_id, llv.ca_lam, llv.phong_kham_id, bs.chuyen_khoa_id
            FROM lich_lam_viec llv
            JOIN bac_si bs ON llv.bac_si_id = bs.id
            WHERE llv.ngay_lam = ? AND llv.bac_si_id IS NOT NULL
              AND llv.trang_thai = 1 AND llv.trang_thai_duyet = 'DA_DUYET'
            ORDER BY bs.chuyen_khoa_id ASC, llv.ca_lam ASC, llv.bac_si_id ASC
        """, (day_str,))
        shifts = [dict(r) for r in cursor.fetchall()]
        if not shifts:
            continue

        needed = 5 - existing_cnt
        tried = 0
        created_here = 0
        while created_here < needed and tried < len(shifts) * 2:
            sh = shifts[(day_idx * 5 + tried * 7) % len(shifts)]
            slots = shift_slots.get(int(sh['ca_lam'] or 1), shift_slots[1])
            gio_hen = slots[(day_idx + tried) % len(slots)]
            patient = patients[(day_idx * 3 + tried * 2 + 1) % len(patients)]
            tried += 1

            cursor.execute("""
                SELECT id FROM lich_hen
                WHERE ngay_hen = ? AND gio_hen = ?
                  AND (bac_si_id = ? OR benh_nhan_id = ?)
                  AND trang_thai NOT IN (N'Đã hủy', N'Hủy')
            """, (day_str, gio_hen, sh['bac_si_id'], patient['id']))
            if cursor.fetchone():
                continue

            if day_idx == 0:
                status = 'Đã tiếp nhận' if created_here % 2 == 0 else 'Đã duyệt'
            else:
                status = 'Đã duyệt' if (day_idx + created_here) % 2 == 0 else 'Chờ xét duyệt'

            ma_lh = f"LH2612{next_seq:04d}"
            next_seq += 1
            reason = reasons[(day_idx + created_here) % len(reasons)]
            cursor.execute("""
                INSERT INTO lich_hen (
                    ma_lich_hen, benh_nhan_id, bac_si_id, chuyen_khoa_id, phong_kham_id,
                    ngay_hen, gio_hen, ly_do_kham, loai_lich_hen, trang_thai, ngay_dat, da_goi_kham
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, 1, ?, GETDATE(), 0)
            """, (
                ma_lh, patient['id'], sh['bac_si_id'], sh['chuyen_khoa_id'],
                sh['phong_kham_id'], day_str, gio_hen, reason, status
            ))
            AppointmentModel.recalculate_daily_stt(
                cursor, day_str, doctor_id=sh['bac_si_id'], chuyen_khoa_id=sh['chuyen_khoa_id']
            )
            created_here += 1
            added += 1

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
    return added


def seed_december_encounters_and_prescriptions(cursor):
    """Tạo các ca khám, CLS, đơn thuốc mua trong/ngoài và hóa đơn đầu tháng 12/2026."""
    cursor.execute('SELECT id, ma_thuoc, ten_thuoc, don_gia FROM thuoc')
    drugs = {r['ma_thuoc']: dict(r) for r in cursor.fetchall()}

    cursor.execute('SELECT id, chuyen_khoa_id, phong_kham_chinh_id FROM bac_si')
    doctors = {r['id']: dict(r) for r in cursor.fetchall()}

    cursor.execute('SELECT id, bhyt FROM benh_nhan')
    patients = {r['id']: dict(r) for r in cursor.fetchall()}

    created_visits = 0
    created_rxs = 0
    created_bills = 0

    for item in DEMO_ENCOUNTERS:
        cursor.execute('SELECT id FROM phieu_kham WHERE ma_phieu = ?', (item['ma_phieu'],))
        existing_pk = cursor.fetchone()
        if existing_pk:
            continue

        doc = doctors[item['doctor_id']]
        pat = patients[item['patient_id']]
        has_bhyt = bool(str(pat.get('bhyt') or '').strip())
        room_id = doc.get('phong_kham_chinh_id') or 1

        # 1. Sinh hiệu
        v = item['vitals']
        cursor.execute("""
            INSERT INTO chi_so_sinh_ton (
                benh_nhan_id, mach, nhiet_do, huyet_ap, spo2, nhip_tho, chieu_cao, can_nang,
                thoi_gian_do, ghi_chu, huyet_ap_tam_thu, huyet_ap_tam_truong, mach_num,
                nhiet_do_num, spo2_num, nhip_tho_num, chieu_cao_num, can_nang_num
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, N'Đo sinh hiệu đầu buổi khám', ?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            item['patient_id'], v[0], v[1], v[2], v[3], v[4], v[5], v[6],
            item['dt_str'], v[7], v[8], v[9], v[10], v[11], v[12], v[13], v[14]
        ))

        # 2. Phiếu khám
        cursor.execute("""
            INSERT INTO phieu_kham (
                ma_phieu, benh_nhan_id, bac_si_id, phong_kham_id, thoi_gian_kham,
                ly_do_kham, trieu_chung, chan_doan_so_bo, chan_doan_icd,
                huong_dieu_tri, loi_dan, ngay_tai_kham, trang_thai, buoc_hien_tai, ktv_hoan_thanh
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, N'Đã khám', 4, 1)
        """, (
            item['ma_phieu'], item['patient_id'], item['doctor_id'], room_id, item['dt_str'],
            item['ly_do'], item['trieu_chung'], item['chan_doan'], item['icd'],
            item['huong'], item['loi_dan'], item['tai_kham']
        ))
        cursor.execute('SELECT id FROM phieu_kham WHERE ma_phieu = ?', (item['ma_phieu'],))
        pk_id = cursor.fetchone()['id']
        created_visits += 1

        # 3. Cận lâm sàng (nếu có)
        cls_srv = None
        if item.get('cls_code') and item.get('service_id'):
            cursor.execute('SELECT id, ten_dich_vu, loai_dich_vu, don_gia, bhyt_chi_tra_pt FROM dich_vu WHERE id = ?', (item['service_id'],))
            cls_srv = dict(cursor.fetchone())
            cursor.execute("""
                INSERT INTO phieu_chi_dinh (ma_chi_dinh, phieu_kham_id, bac_si_id, thoi_gian_chi_dinh, ghi_chu, trang_thai)
                VALUES (?, ?, ?, ?, N'Chỉ định kiểm tra chuyên khoa', N'Đã hoàn thành')
            """, (item['cls_code'], pk_id, item['doctor_id'], item['dt_str']))
            cursor.execute('SELECT id FROM phieu_chi_dinh WHERE ma_chi_dinh = ?', (item['cls_code'],))
            pcd_id = cursor.fetchone()['id']
            cursor.execute("""
                INSERT INTO chi_tiet_chi_dinh (
                    phieu_chi_dinh_id, dich_vu_id, ket_qua, ktv_thuc_hien,
                    thoi_gian_thuc_hien, trang_thai, bac_si_duyet, thoi_gian_duyet, is_panic
                ) VALUES (?, ?, ?, N'KTV. Võ Anh Đức', ?, N'Đã duyệt', N'Bác sĩ phụ trách', ?, 0)
            """, (pcd_id, cls_srv['id'], item['cls_result'], item['dt_str'], item['dt_str']))

        # 4. Hóa đơn khám bệnh + CLS (luôn khớp rule core.billing_policy)
        exam_srv = visit_exam(cursor, pk_id, item['doctor_id'])
        exam_price = consultation_price(cursor, item['doctor_id'], pk_id)
        exam_pct = percent(exam_srv['bhyt_chi_tra_pt']) if (exam_srv and exam_srv.get('bhyt_chi_tra_pt') is not None) else service_bhyt_percent(cursor, doc['chuyen_khoa_id'])
        exam_name = (exam_srv.get('ten_dich_vu') if exam_srv else None) or 'Khám Chuyên Khoa'
        suffix = ' [Có BHYT]' if has_bhyt else ' [Không BHYT]'

        bill_items = [{
            'loai_khoan_thu': 'Khám bệnh',
            'ten_khoan_thu': f'{exam_name}{suffix}',
            'tham_chieu_id': pk_id,
            'so_luong': 1,
            'don_gia': exam_price,
            'thanh_tien': exam_price,
            'bhyt_chi_tra_pt': exam_pct,
        }]
        if cls_srv:
            cls_price = money(cls_srv['don_gia'])
            cls_pct = percent(cls_srv['bhyt_chi_tra_pt']) if cls_srv.get('bhyt_chi_tra_pt') is not None else Decimal(0)
            bill_items.append({
                'loai_khoan_thu': cls_srv['loai_dich_vu'] or 'Cận lâm sàng',
                'ten_khoan_thu': cls_srv['ten_dich_vu'],
                'tham_chieu_id': cls_srv['id'],
                'so_luong': 1,
                'don_gia': cls_price,
                'thanh_tien': cls_price,
                'bhyt_chi_tra_pt': cls_pct,
            })

        gross = sum((it['thanh_tien'] for it in bill_items), Decimal(0))
        totals = invoice_totals(gross, has_bhyt, items=[{'amount': it['thanh_tien'], 'bhyt_chi_tra_pt': it['bhyt_chi_tra_pt']} for it in bill_items])
        cursor.execute("""
            INSERT INTO hoa_don (
                ma_hoa_don, benh_nhan_id, phieu_kham_id, tong_tien, tien_bhyt, giam_gia,
                thanh_tien, hinh_thuc_thanh_toan, trang_thai, thoi_gian_thanh_toan, nhan_vien_thu
            ) VALUES (?, ?, ?, ?, ?, 0, ?, N'Tiền mặt', ?, ?, N'Nguyễn Thị Lan')
        """, (
            item['hd_code'], item['patient_id'], pk_id,
            float(totals['tong_tien']), float(totals['tien_bhyt']), float(totals['thanh_tien']),
            PAID, item['dt_str']
        ))
        cursor.execute('SELECT id FROM hoa_don WHERE ma_hoa_don = ?', (item['hd_code'],))
        hd_id = cursor.fetchone()['id']
        for it in bill_items:
            cursor.execute("""
                INSERT INTO chi_tiet_hoa_don (hoa_don_id, loai_khoan_thu, ten_khoan_thu, tham_chieu_id, so_luong, don_gia, thanh_tien)
                VALUES (?, ?, ?, ?, ?, ?, ?)
            """, (hd_id, it['loai_khoan_thu'], it['ten_khoan_thu'], it['tham_chieu_id'], it['so_luong'], float(it['don_gia']), float(it['thanh_tien'])))
        created_bills += 1

        # 5. Đơn thuốc
        nguoi_duyet = 'Dược sĩ Phạm Hoàng Minh' if item['rx_status'] in ('Đã nhận thuốc', 'Đã duyệt đơn thuốc, vui lòng thanh toán hóa đơn và nhận thuốc tại quầy') else None
        ngay_duyet = item['dt_str'] if nguoi_duyet else None
        cursor.execute("""
            INSERT INTO don_thuoc (
                ma_don_thuoc, phieu_kham_id, bac_si_id, thoi_gian_ke, loi_dan,
                trang_thai, hinh_thuc_mua, nguoi_duyet, ngay_duyet
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            item['rx_code'], pk_id, item['doctor_id'], item['dt_str'], item['loi_dan'],
            item['rx_status'], item['hinh_thuc_mua'], nguoi_duyet, ngay_duyet
        ))
        cursor.execute('SELECT id FROM don_thuoc WHERE ma_don_thuoc = ?', (item['rx_code'],))
        rx_id = cursor.fetchone()['id']
        created_rxs += 1

        med_total = Decimal(0)
        med_lines = []
        for ma_thuoc, qty, lieu, cach_dung in item['meds']:
            d = drugs[ma_thuoc]
            cursor.execute("""
                INSERT INTO chi_tiet_don_thuoc (don_thuoc_id, thuoc_id, so_luong, lieu_dung, cach_dung)
                VALUES (?, ?, ?, ?, ?)
            """, (rx_id, d['id'], qty, lieu, cach_dung))
            unit_p = money(d['don_gia'])
            line_amt = unit_p * qty
            med_total += line_amt
            med_lines.append((d['id'], d['ten_thuoc'], qty, unit_p, line_amt))

        # 6. Hóa đơn thuốc (chỉ tạo khi mua tại bệnh viện)
        if item.get('hdt_code') and item.get('hdt_status'):
            is_paid = item['hdt_status'] == PAID
            cursor.execute("""
                INSERT INTO hoa_don (
                    ma_hoa_don, benh_nhan_id, phieu_kham_id, tong_tien, tien_bhyt, giam_gia,
                    thanh_tien, hinh_thuc_thanh_toan, trang_thai, thoi_gian_thanh_toan,
                    nhan_vien_thu, trang_thai_nhan_thuoc
                ) VALUES (?, ?, ?, ?, 0, 0, ?, N'Tiền mặt', ?, ?, ?, ?)
            """, (
                item['hdt_code'], item['patient_id'], pk_id,
                float(med_total), float(med_total), item['hdt_status'],
                item['dt_str'] if is_paid else None,
                'Nguyễn Thị Lan' if is_paid else None,
                'Đã phát' if item['rx_status'] == 'Đã nhận thuốc' else None,
            ))
            cursor.execute('SELECT id FROM hoa_don WHERE ma_hoa_don = ?', (item['hdt_code'],))
            hdt_id = cursor.fetchone()['id']
            for d_id, d_name, qty, unit_p, line_amt in med_lines:
                cursor.execute("""
                    INSERT INTO chi_tiet_hoa_don (hoa_don_id, loai_khoan_thu, ten_khoan_thu, tham_chieu_id, so_luong, don_gia, thanh_tien)
                    VALUES (?, N'Thuốc', ?, ?, ?, ?, ?)
                """, (hdt_id, d_name, d_id, qty, float(unit_p), float(line_amt)))
            created_bills += 1

    return {'visits': created_visits, 'prescriptions': created_rxs, 'invoices': created_bills}


def main():
    conn = get_db()
    cursor = conn.cursor()
    try:
        cleaned = clean_legacy_records(cursor)
        added_meds = seed_catalog_medicines(cursor)
        added_stock = seed_stock_history(cursor)
        conn.commit()

        added_appts = top_up_two_weeks_appointments(cursor)
        conn.commit()

        demo_stats = seed_december_encounters_and_prescriptions(cursor)
        conn.commit()

        # Xác minh toàn bộ hóa đơn chưa thanh toán hợp lệ
        cursor.execute('SELECT * FROM hoa_don WHERE trang_thai = ?', (UNPAID,))
        unpaid = [dict(r) for r in cursor.fetchall()]
        for bill in unpaid:
            validate_invoice(cursor, bill, check_sources=True)

        print('[December Demo Seed] Cleaned:', cleaned)
        print(f'[December Demo Seed] Added medicines: {added_meds}, Stock logs: {added_stock}, Top-up appts: {added_appts}')
        print(f'[December Demo Seed] Encounters/Rx/Bills: {demo_stats}, Verified unpaid invoices: {len(unpaid)}')
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


if __name__ == '__main__':
    main()
