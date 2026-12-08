"""Bổ sung dữ liệu mẫu phong phú cho thuốc, nhật ký nhập kho, banner và bài viết y khoa (idempotent)."""
import json
import os
import sys

ROOT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT_DIR not in sys.path:
    sys.path.insert(0, ROOT_DIR)

from core.database import get_db

NEW_MEDICINES = [
    # Kháng sinh và Kháng virus (6)
    ('TH_LEVOFLOXACIN', 'Levofloxacin 500mg Stada', 'Levofloxacin hemihydrate', '500mg', 'Viên', 11000, 320, 30, 'Stada Việt Nam', 'Việt Nam', 'Uống 1 viên/ngày theo chỉ định của bác sĩ, uống đủ nước.'),
    ('TH_CLARITHROMYCIN', 'Clarithromycin 500mg (Klacid)', 'Clarithromycin', '500mg', 'Viên', 16500, 260, 25, 'Abbott', 'Pháp', 'Uống 1 viên x 2 lần/ngày sau ăn hoặc theo phác đồ HP.'),
    ('TH_CEFIXIME', 'Cefixime 200mg Pymepharco', 'Cefixime trihydrate', '200mg', 'Viên', 13500, 380, 30, 'Pymepharco', 'Việt Nam', 'Uống 1 viên x 2 lần/ngày cách nhau 12 giờ.'),
    ('TH_METRONIDAZOLE', 'Metronidazole 250mg (Flagyl)', 'Metronidazole', '250mg', 'Viên', 2500, 620, 40, 'Sanofi', 'Việt Nam', 'Uống trong hoặc ngay sau bữa ăn, không dùng đồ uống có cồn.'),
    ('TH_SPIRAMYCIN', 'Spiramycin 3M IU (Rovamycine)', 'Spiramycin', '3M IU', 'Viên', 19500, 240, 25, 'Sanofi', 'Pháp', 'Uống 1 viên x 2-3 lần/ngày trước ăn hoặc sau ăn 2 giờ.'),
    ('TH_ACYCLOVIR', 'Acyclovir 800mg DHG', 'Acyclovir', '800mg', 'Viên', 7500, 310, 30, 'Dược Hậu Giang', 'Việt Nam', 'Uống theo liệu trình điều trị virus của bác sĩ, uống nhiều nước.'),

    # Tim mạch và Mỡ máu (6)
    ('TH_TELMISARTAN', 'Telmisartan 40mg (Micardis)', 'Telmisartan', '40mg', 'Viên', 15500, 410, 30, 'Boehringer Ingelheim', 'Đức', 'Uống 1 viên vào buổi sáng hằng ngày.'),
    ('TH_PERINDOPRIL', 'Perindopril 5mg (Coversyl)', 'Perindopril arginine', '5mg', 'Viên', 14500, 350, 30, 'Servier', 'Pháp', 'Uống 1 viên mỗi sáng trước bữa ăn.'),
    ('TH_ROSUVASTATIN', 'Rosuvastatin 10mg (Crestor)', 'Rosuvastatin calcium', '10mg', 'Viên', 22500, 8, 25, 'AstraZeneca', 'Anh', 'Uống 1 viên mỗi ngày vào buổi tối, theo dõi men gan định kỳ.'),
    ('TH_ASPIRIN81', 'Aspirin 81mg bao tan trong ruột', 'Acid acetylsalicylic', '81mg', 'Viên', 1800, 850, 50, 'Domesco', 'Việt Nam', 'Uống 1 viên/ngày sau ăn trưa hoặc ăn tối.'),
    ('TH_FUROSEMIDE', 'Furosemide 40mg (Lasix)', 'Furosemide', '40mg', 'Viên', 3200, 290, 25, 'Sanofi', 'Việt Nam', 'Uống vào buổi sáng để tránh tiểu đêm, theo dõi kali máu.'),
    ('TH_TRIMETAZIDINE', 'Trimetazidine MR 35mg (Vastarel)', 'Trimetazidine dihydrochloride', '35mg', 'Viên', 11500, 340, 30, 'Servier', 'Pháp', 'Uống 1 viên x 2 lần/ngày vào bữa ăn sáng và tối.'),

    # Nội tiết và Chuyển hóa (4)
    ('TH_SITAGLIPTIN', 'Sitagliptin 100mg (Januvia)', 'Sitagliptin phosphate', '100mg', 'Viên', 28500, 9, 25, 'MSD', 'Mỹ', 'Uống 1 viên/ngày, có thể uống cùng hoặc không cùng bữa ăn.'),
    ('TH_METFORMIN500', 'Metformin 500mg XR (Glucophage XR)', 'Metformin hydrochloride', '500mg', 'Viên', 4500, 720, 40, 'Merck', 'Pháp', 'Uống nguyên viên không nhai ngay sau bữa ăn tối.'),
    ('TH_LEVOTHYROXINE', 'Levothyroxine 50mcg (Berlthyrox)', 'Levothyroxine sodium', '50mcg', 'Viên', 3800, 460, 30, 'Berlin-Chemie', 'Đức', 'Uống 1 viên vào sáng sớm lúc đói, cách bữa sáng ít nhất 30 phút.'),
    ('TH_ALLOPURINOL', 'Allopurinol 300mg Stada', 'Allopurinol', '300mg', 'Viên', 3500, 390, 30, 'Stada Việt Nam', 'Việt Nam', 'Uống 1 viên/ngày sau ăn no, uống nhiều nước lọc.'),

    # Hô hấp và Tai Mũi Họng (5)
    ('TH_AMBROXOL', 'Ambroxol 30mg Domesco', 'Ambroxol hydrochloride', '30mg', 'Viên', 1500, 920, 50, 'Domesco', 'Việt Nam', 'Uống 1 viên x 3 lần/ngày sau bữa ăn để long đờm.'),
    ('TH_BROMHEXINE', 'Bromhexine 8mg (Bisolvon)', 'Bromhexine hydrochloride', '8mg', 'Viên', 2800, 780, 40, 'Sanofi', 'Việt Nam', 'Uống 1 viên x 3 lần/ngày sau khi ăn.'),
    ('TH_FEXOFENADINE', 'Fexofenadine 180mg (Telfast HD)', 'Fexofenadine hydrochloride', '180mg', 'Viên', 9500, 430, 30, 'Sanofi', 'Việt Nam', 'Uống 1 viên/ngày với nước lọc, không uống cùng nước ép trái cây.'),
    ('TH_NASONEX', 'Xịt mũi Nasonex 50mcg 60 liều', 'Mometasone furoate', '50mcg/liều', 'Chai', 148000, 6, 20, 'Organon', 'Bỉ', 'Lắc đều trước khi dùng, xịt 1-2 nhát mỗi bên mũi một lần mỗi ngày.'),
    ('TH_STREPSILS', 'Viên ngậm Strepsils Original hộp 24v', 'Dichlorobenzyl alcohol, Amylmetacresol', '1.2mg/0.6mg', 'Viên', 3000, 680, 40, 'Reckitt Benckiser', 'Thái Lan', 'Ngậm chậm 1 viên mỗi 2-3 giờ khi đau rát họng.'),

    # Tiêu hóa và Gan mật (5)
    ('TH_OMEPRAZOLE', 'Omeprazole 20mg DHG', 'Omeprazole', '20mg', 'Viên', 3500, 840, 40, 'Dược Hậu Giang', 'Việt Nam', 'Uống 1 viên trước bữa ăn sáng 30 phút.'),
    ('TH_GAVISCON', 'Gaviscon Dual Action gói 10ml', 'Natri alginate, Natri bicarbonat, Calci carbonat', '10ml', 'Gói', 9200, 490, 40, 'Reckitt Benckiser', 'Anh', 'Uống 1-2 gói sau bữa ăn và trước khi đi ngủ khi ợ nóng.'),
    ('TH_SILYMARIN', 'Silymarin 140mg (Legalon)', 'Chiết xuất kế sữa (Silymarin)', '140mg', 'Viên', 10500, 360, 30, 'Madaus', 'Đức', 'Uống 1 viên x 2-3 lần/ngày sau ăn để hỗ trợ bảo vệ tế bào gan.'),
    ('TH_URSODEOXY', 'Ursodeoxycholic Acid 300mg (Ursolvan)', 'Ursodeoxycholic acid', '300mg', 'Viên', 18500, 210, 25, 'Sanofi', 'Pháp', 'Uống vào bữa ăn sáng và tối theo chỉ định chuyên khoa Tiêu hóa.'),
    ('TH_LOPERAMIDE', 'Loperamide 2mg (Imodium)', 'Loperamide hydrochloride', '2mg', 'Viên', 3200, 450, 30, 'Janssen', 'Thái Lan', 'Dùng theo hướng dẫn bác sĩ khi tiêu chảy cấp không do nhiễm khuẩn.'),

    # Cơ xương khớp và Giảm đau (4)
    ('TH_DICLOFENAC', 'Diclofenac 50mg (Voltaren SR)', 'Diclofenac natri', '50mg', 'Viên', 6500, 410, 30, 'Novartis', 'Thụy Sĩ', 'Uống nguyên viên sau bữa ăn no.'),
    ('TH_ALPHACHOAY', 'Alpha Choay 4.2mg giảm phù nề', 'Chymotrypsin', '21 microkatal', 'Viên', 4200, 760, 40, 'Sanofi', 'Việt Nam', 'Uống 2 viên x 3-4 lần/ngày hoặc ngậm dưới lưỡi theo chỉ dẫn.'),
    ('TH_GABAPENTIN', 'Gabapentin 300mg (Neurontin)', 'Gabapentin', '300mg', 'Viên', 12800, 250, 25, 'Pfizer', 'Đức', 'Uống theo liều tăng dần của bác sĩ Thần kinh hoặc Cơ xương khớp.'),
    ('TH_COLCHICINE', 'Colchicine 1mg phòng gút cấp', 'Colchicine', '1mg', 'Viên', 4800, 230, 25, 'Opocalcium', 'Pháp', 'Uống đúng liều kê đơn khi có cơn gút cấp, ngưng ngay nếu tiêu chảy.'),

    # Nhi khoa và Sản Phụ khoa (4)
    ('TH_AUGMENTIN250', 'Augmentin 250mg/31.25mg gói bột', 'Amoxicillin, Acid clavulanic', '250mg', 'Gói', 17500, 310, 30, 'GSK', 'Pháp', 'Pha với ít nước lọc uống ngay trước bữa ăn cho trẻ theo cân nặng.'),
    ('TH_ZINCKID', 'Kẽm uống ZinC Kid 10mg gói', 'Kẽm gluconat', '10mg', 'Gói', 4500, 520, 40, 'Inovance', 'Việt Nam', 'Pha với nước đun sôi để nguội uống sau ăn trưa.'),
    ('TH_OBIMIN', 'Vitamin tổng hợp Obimin cho thai kỳ', 'Vitamin nhóm B, C, D3, Sắt, Acid folic', 'Hỗn hợp', 'Viên', 5800, 480, 30, 'United Pharma', 'Việt Nam', 'Uống 1 viên mỗi ngày ngay sau bữa ăn sáng.'),
    ('TH_FERROVIT', 'Ferrovit bổ sung Sắt và Acid Folic', 'Sắt fumarate, Acid folic, Vitamin B12', '162mg/0.75mg', 'Viên', 4600, 540, 40, 'Mega Lifesciences', 'Thái Lan', 'Uống 1 viên/ngày sau ăn, tránh uống cùng trà hoặc sữa.'),

    # Mắt, Da liễu, Thần kinh và Vitamin (6)
    ('TH_VROHTO', 'Nhỏ mắt V.Rohto Vitamin 13ml', 'Panthenol, Vitamin E, B6, Na Chondroitin', '13ml', 'Chai', 56000, 210, 20, 'Rohto-Mentholatum', 'Việt Nam', 'Nhỏ 2-3 giọt mỗi bên mắt khi mỏi mắt hoặc khô mắt.'),
    ('TH_OFTOFLOX', 'Thuốc nhỏ mắt Ofloxacin 0.3% (Oflovid)', 'Ofloxacin', '0.3% 5ml', 'Chai', 74000, 7, 20, 'Santen', 'Nhật Bản', 'Nhỏ 1 giọt/lần x 3 lần/ngày vào mắt bệnh theo đơn chuyên khoa Mắt.'),
    ('TH_BEPANTHEN', 'Kem dưỡng phục hồi Bepanthen Balm 30g', 'Dexpanthenol', '5%', 'Tuýp', 89000, 155, 15, 'Bayer', 'Đức', 'Thoa lớp mỏng lên vùng da khô hoặc hăm tã 1-2 lần/ngày.'),
    ('TH_BETAHISTINE', 'Betahistine 16mg (Betaserc)', 'Betahistine dihydrochloride', '16mg', 'Viên', 8900, 330, 30, 'Abbott', 'Hà Lan', 'Uống 1 viên x 2-3 lần/ngày trong bữa ăn để giảm chóng mặt.'),
    ('TH_MAGNEB6', 'Magne B6 Corbiere giảm căng thẳng', 'Magie lactat, Vitamin B6', '470mg/5mg', 'Viên', 3600, 610, 40, 'Sanofi', 'Việt Nam', 'Uống 1-2 viên mỗi lần sau bữa ăn với nhiều nước.'),
    ('TH_VITAMIND3K2', 'Vitamin D3 K2 MK7 nhỏ giọt 20ml', 'Cholecalciferol, Menaquinone-7', '400IU/giọt', 'Chai', 165000, 130, 15, 'LineaBon', 'Slovenia', 'Uống trực tiếp hoặc pha với sữa vào buổi sáng theo độ tuổi.'),
]

NEW_STOCK_IN_EVENTS = [
    ('PN-DEC-2026-R01', 'TH_LEVOFLOXACIN', 120, '2026-12-02 08:15:00', 'Nhập lô bổ sung kháng sinh tháng 12/2026', 'duocsi_1'),
    ('PN-DEC-2026-R02', 'TH_CEFIXIME', 180, '2026-12-02 09:05:00', 'Nhập bổ sung Cefixime 200mg cuối năm', 'duocsi_3'),
    ('PN-DEC-2026-R03', 'TH_TELMISARTAN', 200, '2026-12-03 08:40:00', 'Nhập kho thuốc tim mạch điều trị dài ngày', 'duocsi_1'),
    ('PN-DEC-2026-R04', 'TH_METFORMIN500', 300, '2026-12-04 10:10:00', 'Nhập kho Metformin XR theo kế hoạch Nội tiết', 'duocsi_3'),
    ('PN-DEC-2026-R05', 'TH_FEXOFENADINE', 150, '2026-12-05 09:20:00', 'Nhập thuốc dị ứng mùa lạnh', 'duocsi_1'),
    ('PN-DEC-2026-R06', 'TH_GAVISCON', 220, '2026-12-05 14:30:00', 'Nhập thuốc dạ dày Gaviscon Dual Action', 'duocsi_3'),
    ('PN-DEC-2026-R07', 'TH_ALPHACHOAY', 260, '2026-12-06 08:50:00', 'Nhập bổ sung kháng viêm chống phù nề', 'duocsi_1'),
    ('PN-DEC-2026-R08', 'TH_OBIMIN', 180, '2026-12-07 09:45:00', 'Nhập vitamin thai kỳ cho khoa Sản Phụ khoa', 'duocsi_3'),
    ('PN-DEC-2026-R09', 'TH_BETAHISTINE', 130, '2026-12-07 15:10:00', 'Nhập thuốc tiền đình thần kinh tháng 12/2026', 'duocsi_1'),
    ('PN-DEC-2026-R10', 'TH_VROHTO', 90, '2026-12-08 08:30:00', 'Nhập dung dịch nhỏ mắt bổ sung đầu tuần', 'duocsi_1'),
]

NEW_BANNERS = [
    (
        'Gói Khám Sức Khỏe Tổng Quát Cuối Năm 2026',
        'Tầm soát toàn diện 30 danh mục',
        'Kiểm tra chức năng gan, thận, mỡ máu, đường huyết, điện tâm đồ và siêu âm ổ bụng tổng quát với bảng giá niêm yết minh bạch.',
        '/static/img/articles/kham-tong-quat.jpg',
        '/pricing',
        'XEM BẢNG GIÁ GÓI KHÁM',
        4,
        1,
    ),
    (
        'Tầm Soát Tim Mạch và Huyết Áp Chuyên Sâu',
        'Đồng hành bảo vệ trái tim khỏe',
        'Đội ngũ bác sĩ Nội Tim mạch trực tiếp thăm khám, đo điện tim ECG, siêu âm Doppler tim mạch và tư vấn kiểm soát huyết áp dài hạn.',
        '/static/img/articles/tim-mach.jpg',
        '/patient/booking',
        'ĐẶT LỊCH TẦM SOÁT',
        5,
        1,
    ),
    (
        'Chăm Sóc Nhi Khoa Toàn Diện và Dinh Dưỡng Cho Bé',
        'Thân thiện và an toàn cho trẻ nhỏ',
        'Phòng khám Nhi tiêu chuẩn sạch khuẩn, theo dõi chỉ số tăng trưởng, tư vấn dinh dưỡng theo từng giai đoạn phát triển của trẻ.',
        '/static/img/articles/dinh-duong-tre-em.jpg',
        '/departments',
        'KHÁM PHÁ CHUYÊN KHOA',
        6,
        1,
    ),
    (
        'Kiểm Soát Đái Tháo Đường và Rối Loạn Chuyển Hóa',
        'Phác đồ cá nhân hóa theo HbA1c',
        'Theo dõi đường huyết liên tục trên cổng bệnh nhân, kết hợp tư vấn dinh dưỡng chỉ số đường huyết thấp và đơn thuốc ngoại trú an toàn.',
        '/static/img/articles/tieu-duong.jpg',
        '/articles',
        'ĐỌC CẨM NANG Y KHOA',
        7,
        1,
    ),
    (
        'Thanh Toán Viện Phí Không Tiền Mặt Qua VietQR và BHYT',
        'Nhanh chóng, tự động trừ BHYT',
        'Tự động khấu trừ quyền lợi BHYT đúng tỷ lệ từng dịch vụ kỹ thuật và xuất mã VietQR chuẩn EMVCo trực tiếp trên cổng bệnh nhân.',
        '/static/img/articles/cao-huyet-ap.jpg',
        '/patient/billing',
        'TRA CỨU VIỆN PHÍ',
        8,
        1,
    ),
    (
        'Chiến Dịch Phòng Cúm Mùa Đông 2026 Cho Gia Đình',
        'Chủ động bảo vệ đường hô hấp',
        'Tư vấn phòng ngừa cúm mùa, viêm mũi xoang và phân biệt triệu chứng hô hấp trên cho người lớn tuổi và trẻ nhỏ.',
        '/static/img/articles/cam-cum.jpg',
        '/booking',
        'ĐĂNG KÝ TƯ VẤN',
        9,
        0,
    ),
    (
        'Chương Trình Chăm Sóc Da Liễu và Răng Hàm Mặt',
        'Làn da khỏe và nụ cười rạng rỡ',
        'Tư vấn điều trị viêm da mùa hanh khô, lấy cao răng siêu âm nhẹ nhàng và chăm sóc nha khoa phòng ngừa định kỳ.',
        '/static/img/articles/cham-soc-da.jpg',
        '/pricing',
        'XEM ƯU ĐÃI',
        10,
        0,
    ),
]

NEW_ARTICLES = [
    (
        'bs_noi_1',
        '10 thói quen bảo vệ tim mạch bền vững mỗi ngày',
        '10-thoi-quen-bao-ve-tim-mach-ben-vung',
        'Tim mạch',
        'Duy trì vận động đều đặn, ăn nhạt dưới 5g muối mỗi ngày và ngủ đủ giấc giúp giảm đáng kể nguy cơ biến cố tim mạch.',
        """<h2>1. Kiểm soát lượng muối và chất béo bão hòa</h2>
<p>Chế độ ăn giàu rau xanh, cá béo và ngũ cốc nguyên hạt giúp ổn định huyết áp và giảm cholesterol LDL trong máu.</p>
<h2>2. Vận động ít nhất 150 phút mỗi tuần</h2>
<ul><li>Đi bộ nhanh 30 phút vào buổi sáng hoặc chiều mát.</li><li>Duy trì cân nặng hợp lý với chỉ số BMI trong ngưỡng 18.5 đến 24.9.</li><li>Tránh hút thuốc lá chủ động và thụ động.</li></ul>
<h2>3. Khám sàng lọc tim mạch định kỳ</h2>
<p>Đo huyết áp, điện tâm đồ và xét nghiệm mỡ máu mỗi 6 đến 12 tháng giúp phát hiện sớm rối loạn nhịp và xơ vữa mạch.</p>""",
        'tim-mach.jpg',
        412,
        '2026-12-07 09:15:00',
        1,
    ),
    (
        'bs_noi_2',
        'Kiểm soát tăng huyết áp tại nhà: đo đúng giờ và ghi chép chỉ số',
        'kiem-soat-tang-huyet-ap-tai-nha',
        'Tim mạch',
        'Hướng dẫn tư thế đo huyết áp chuẩn, thời điểm đo sáng tối và những dấu hiệu cảnh báo cần tái khám sớm.',
        """<h2>Cách đo huyết áp chính xác tại nhà</h2>
<p>Ngồi nghỉ yên tĩnh ít nhất 5 phút trước khi đo, tựa lưng thẳng, đặt vòng bít ngang mức tim và không uống cà phê trước 30 phút.</p>
<h2>Thời điểm ghi nhật ký huyết áp</h2>
<ul><li>Buổi sáng trước khi uống thuốc huyết áp và trước bữa ăn sáng.</li><li>Buổi tối trước khi đi ngủ để bác sĩ đánh giá dao động huyết áp 24 giờ.</li></ul>
<p>Không tự ý ngưng hoặc giảm liều thuốc ngay cả khi chỉ số huyết áp đã về ngưỡng 120/80 mmHg.</p>""",
        'cao-huyet-ap.jpg',
        365,
        '2026-12-05 14:20:00',
        1,
    ),
    (
        'bs_nhi_1',
        'Thực đơn dinh dưỡng cân bằng giúp trẻ tăng đề kháng mùa lạnh',
        'thuc-don-dinh-duong-tang-de-khang-cho-tre',
        'Nhi khoa',
        'Gợi ý nhóm thực phẩm giàu kẽm, vitamin C, vitamin D và lợi khuẩn giúp trẻ hạn chế nhiễm khuẩn hô hấp và tiêu hóa.',
        """<h2>Bốn nhóm dưỡng chất thiết yếu theo độ tuổi</h2>
<p>Khẩu phần mỗi ngày của trẻ cần đủ tinh bột phức hợp, đạm dễ tiêu từ thịt cá trứng, chất béo lành mạnh và rau củ nhiều màu sắc.</p>
<h2>Bổ sung vi chất đúng cách</h2>
<ul><li>Tăng cường thực phẩm giàu vitamin C và kẽm để nâng cao miễn dịch niêm mạc.</li><li>Đảm bảo trẻ uống đủ nước ấm và ngủ đúng giờ để hormone tăng trưởng tiết đều.</li></ul>""",
        'dinh-duong-tre-em.jpg',
        298,
        '2026-12-04 10:00:00',
        1,
    ),
    (
        'bs_noi_3',
        'Chăm sóc da mùa hanh khô: phục hồi hàng rào ẩm đúng chuẩn y khoa',
        'cham-soc-da-mua-hanh-kho-chuan-y-khoa',
        'Da liễu',
        'Thời tiết khô lạnh dễ làm da mất nước, bong tróc và kích ứng viêm da cơ địa; dưỡng ẩm ngay sau tắm là bước then chốt.',
        """<h2>Nguyên nhân hàng rào bảo vệ da suy yếu</h2>
<p>Độ ẩm không khí thấp kết hợp thói quen tắm nước quá nóng khiến lớp lipid tự nhiên trên biểu bì bị rửa trôi nhanh chóng.</p>
<h2>Quy tắc 3 bước dưỡng ẩm phục hồi</h2>
<ul><li>Dùng sữa rửa mặt dịu nhẹ không chứa hương liệu mạnh.</li><li>Thoa kem dưỡng chứa ceramide hoặc dexpanthenol trong vòng 3 phút sau tắm.</li><li>Chống nắng đầy đủ ngay cả khi trời râm mát.</li></ul>""",
        'cham-soc-da.jpg',
        244,
        '2026-12-02 16:40:00',
        1,
    ),
    (
        'bs_ngoai_1',
        'Thoái hóa khớp gối ở người làm việc văn phòng và cách phòng ngừa',
        'thoai-hoa-khop-goi-o-nguoi-lam-viec-van-phong',
        'Xương khớp',
        'Ngồi lâu ít vận động làm yếu khối cơ tứ đầu đùi, tăng áp lực lên sụn khớp gối; tập đúng tư thế giúp bảo vệ khớp sớm.',
        """<h2>Dấu hiệu nhận biết sớm</h2>
<p>Cứng khớp buổi sáng dưới 30 phút, đau tăng khi leo cầu thang hoặc nghe tiếng lạo xạo nhẹ ở khớp gối khi co duỗi.</p>
<h2>Bài tập bảo vệ khớp mỗi ngày</h2>
<ul><li>Đứng lên vận động nhẹ 5 phút sau mỗi 60 phút ngồi liên tục.</li><li>Ưu tiên bơi lội, đạp xe chậm và nâng chân thẳng tăng sức mạnh cơ đùi.</li></ul>""",
        'xuong-khop.jpg',
        318,
        '2026-12-01 08:30:00',
        1,
    ),
    (
        'bs_ngoai_2',
        'Đau thắt lưng cấp và sai tư thế sinh hoạt thường gặp',
        'dau-that-lung-cap-va-tu-the-sinh-hoat',
        'Xương khớp',
        'Cúi gập lưng mang vật nặng hoặc ngồi sai tư thế lâu ngày dễ gây co cứng cơ cạnh sống và thoát vị đĩa đệm sớm.',
        """<h2>Nguyên tắc nâng vật nặng an toàn</h2>
<p>Luôn khuỵu gối hạ trọng tâm, giữ lưng thẳng và ôm sát vật vào thân mình thay vì cúi gập cột sống thắt lưng.</p>
<h2>Khi nào cần gặp bác sĩ chuyên khoa</h2>
<ul><li>Đau lưng lan xuống mông, đùi hoặc tê bì bàn chân.</li><li>Đau kéo dài quá 1 tuần không giảm dù đã nghỉ ngơi hợp lý.</li></ul>""",
        'xuong-khop.jpg',
        210,
        '2026-11-26 11:15:00',
        1,
    ),
    (
        'bs_noi_4',
        'Ăn uống theo chỉ số đường huyết cho người đái tháo đường tuýp 2',
        'an-uong-theo-chi-so-duong-huyet-dai-thao-duong-tuyp-2',
        'Nội tiết',
        'Phân bổ tinh bột hợp lý, tăng chất xơ hòa tan trước bữa chính giúp hạn chế tăng vọt đường huyết sau ăn 2 giờ.',
        """<h2>Nguyên tắc đĩa ăn cân bằng</h2>
<p>Một nửa đĩa là rau xanh ít tinh bột, một phần tư là đạm nạc từ cá, đậu phụ hoặc ức gà và một phần tư là tinh bột GI thấp.</p>
<h2>Theo dõi đường huyết và HbA1c định kỳ</h2>
<ul><li>Thử đường huyết lúc đói và sau ăn 2 giờ theo lịch bác sĩ Nội tiết.</li><li>Đi bộ nhẹ nhàng 20-30 phút sau bữa ăn tối.</li></ul>""",
        'tieu-duong.jpg',
        452,
        '2026-11-29 09:00:00',
        1,
    ),
    (
        'bs_noi_5',
        'Bệnh lý tuyến giáp thường gặp: phân biệt suy giáp và cường giáp',
        'phan-biet-suy-giap-va-cuong-giap',
        'Nội tiết',
        'Mệt mỏi kéo dài, tăng giảm cân bất thường hay hồi hộp tim đập nhanh có thể là dấu hiệu rối loạn hormone tuyến giáp.',
        """<h2>Triệu chứng gợi ý suy giáp và cường giáp</h2>
<p>Suy giáp thường gây mệt mỏi, sợ lạnh, tăng cân và da khô; trong khi cường giáp gây sụt cân nhanh, run tay và nhịp tim nhanh.</p>
<h2>Xét nghiệm tầm soát đơn giản</h2>
<ul><li>Xét nghiệm TSH, FT4 và siêu âm tuyến giáp độ phân giải cao.</li><li>Uống thuốc tuyến giáp vào sáng sớm lúc đói để đạt hiệu quả hấp thu tối ưu.</li></ul>""",
        'tieu-duong.jpg',
        276,
        '2026-11-22 15:10:00',
        1,
    ),
    (
        'bs_noi_1',
        'Danh mục xét nghiệm cần thiết khi khám sức khỏe tổng quát định kỳ',
        'danh-muc-xet-nghiem-kham-suc-khoe-tong-quat',
        'Sức khoẻ tổng quát',
        'Tổng hợp các xét nghiệm cơ bản từ công thức máu, đường huyết, mỡ máu, men gan đến chức năng thận theo từng nhóm tuổi.',
        """<h2>Nhóm xét nghiệm sinh hóa cốt lõi</h2>
<ul><li>Công thức máu toàn phần phát hiện thiếu máu và nhiễm trùng tiềm ẩn.</li><li>Glucose đói, HbA1c, bộ mỡ máu và men gan AST/ALT.</li><li>Creatinin, eGFR đánh giá mức lọc cầu thận và tổng phân tích nước tiểu.</li></ul>
<p>Người bệnh nên nhịn ăn 8 tiếng trước khi lấy máu buổi sáng và chỉ uống nước lọc.</p>""",
        'kham-tong-quat.jpg',
        390,
        '2026-11-24 08:45:00',
        1,
    ),
    (
        'bs_noi_2',
        'Giải tỏa căng thẳng và cải thiện giấc ngủ bằng kỹ thuật thở 4-7-8',
        'giai-toa-cang-thang-va-cai-thien-giac-ngu',
        'Sức khoẻ tâm thần',
        'Căng thẳng kéo dài làm rối loạn nhịp sinh học và chất lượng giấc ngủ; luyện thở chậm giúp kích hoạt hệ thần kinh phó giao cảm.',
        """<h2>Thực hành bài tập thở 4-7-8 trước khi ngủ</h2>
<p>Hít vào nhẹ nhàng bằng mũi trong 4 giây, giữ hơi 7 giây và thở ra từ từ qua miệng trong 8 giây, lặp lại 4 chu kỳ.</p>
<h2>Vệ sinh giấc ngủ mỗi tối</h2>
<ul><li>Tắt màn hình điện tử trước giờ ngủ ít nhất 45 phút.</li><li>Giữ phòng ngủ yên tĩnh, thoáng mát và tránh caffeine sau 14 giờ.</li></ul>""",
        'stress.jpg',
        488,
        '2026-11-30 20:00:00',
        1,
    ),
    (
        'admin',
        'Quy trình 5 bước khám bệnh ngoại trú nhanh gọn tại H2T Healthcare',
        'quy-trinh-5-buoc-kham-benh-ngoai-tru-nhanh-gon',
        'Hướng Dẫn Khám Bệnh',
        'Từ đặt lịch trực tuyến theo ca trực bác sĩ, quét mã tiếp đón, theo dõi số thứ tự trên Kiosk đến nhận đơn thuốc và hóa đơn điện tử.',
        """<h2>Năm bước trải nghiệm dịch vụ không chờ đợi</h2>
<ul><li><strong>Bước 1:</strong> Đặt lịch trực tuyến trên cổng bệnh nhân theo ngày và bác sĩ mong muốn.</li><li><strong>Bước 2:</strong> Xuất trình mã lịch hẹn tại quầy tiếp đón và đo chỉ số sinh hiệu.</li><li><strong>Bước 3:</strong> Theo dõi số thứ tự gọi khám trực tiếp trên màn hình Kiosk sảnh chờ.</li><li><strong>Bước 4:</strong> Thực hiện khám chuyên khoa và cận lâm sàng theo chỉ định.</li><li><strong>Bước 5:</strong> Chọn nơi mua thuốc phù hợp và thanh toán viện phí tích hợp BHYT/VietQR.</li></ul>""",
        'kham-tong-quat.jpg',
        540,
        '2026-12-06 09:30:00',
        1,
    ),
    (
        'admin',
        'Lưu ý chuẩn bị trước khi lấy mẫu xét nghiệm máu và siêu âm ổ bụng',
        'luu-y-chuan-bi-truoc-khi-lay-mau-xet-nghiem-va-sieu-am',
        'Hướng Dẫn Khám Bệnh',
        'Hướng dẫn thời gian nhịn ăn, mức uống nước phù hợp và những thuốc cần thông báo trước khi lấy mẫu xét nghiệm buổi sáng.',
        """<h2>Chuẩn bị trước khi lấy máu xét nghiệm</h2>
<p>Nhịn ăn ít nhất 8 giờ trước khi xét nghiệm đường huyết đói và bộ mỡ máu; có thể uống nước lọc bình thường nhưng tránh sữa và cà phê.</p>
<h2>Chuẩn bị trước khi siêu âm ổ bụng và tiểu khung</h2>
<ul><li>Siêu âm gan mật tụy cho hình ảnh rõ nhất khi nhịn ăn buổi sáng.</li><li>Siêu âm đường tiết niệu hoặc phụ khoa cần uống nước và nhịn tiểu vừa đủ trước giờ thực hiện.</li></ul>""",
        'cao-huyet-ap.jpg',
        332,
        '2026-11-28 07:45:00',
        1,
    ),
    (
        'bs_tmh_1',
        'Phân biệt cảm lạnh thông thường và viêm xoang cấp mùa giao mùa',
        'phan-biet-cam-lanh-va-viem-xoang-cap',
        'Cẩm Nang Y Tế',
        'Nhận diện sớm các triệu chứng nghẹt mũi kéo dài quá 10 ngày, đau nhức vùng mặt và hướng dẫn rửa mũi bằng nước muối sinh lý đúng cách.',
        """<h2>Khi nào nghẹt mũi không còn là cảm lạnh đơn thuần</h2>
<p>Cảm lạnh thường tự thuyên giảm sau 5 đến 7 ngày, trong khi viêm xoang cấp có thể gây đau nhức vùng trán hoặc gò má kèm dịch mũi đặc kéo dài.</p>
<h2>Chăm sóc mũi họng an toàn tại nhà</h2>
<ul><li>Rửa mũi bằng dung dịch nước muối sinh lý đẳng trương ấm.</li><li>Giữ ấm vùng cổ ngực và thăm khám Tai Mũi Họng nếu sốt cao hoặc đau mặt tăng dần.</li></ul>""",
        'cam-cum.jpg',
        405,
        '2026-12-03 13:25:00',
        1,
    ),
    (
        'bs_mat_1',
        'Bảo vệ thị lực khi làm việc với máy tính theo quy tắc 20-20-20',
        'bao-ve-thi-luc-quy-tac-20-20-20',
        'Cẩm Nang Y Tế',
        'Mỏi mắt kỹ thuật số và khô mắt văn phòng ngày càng phổ biến; điều chỉnh ánh sáng màn hình và nhỏ nước mắt nhân tạo giúp mắt dễ chịu hơn.',
        """<h2>Áp dụng quy tắc 20-20-20</h2>
<p>Cứ sau 20 phút nhìn màn hình máy tính, hãy phóng tầm mắt ra xa ít nhất 6 mét (20 feet) trong tối thiểu 20 giây để cơ điều tiết được thả lỏng.</p>
<h2>Lưu ý phòng ngừa khô mắt</h2>
<ul><li>Đặt tâm màn hình thấp hơn tầm mắt khoảng 10 đến 15 độ.</li><li>Khám chuyên khoa Mắt định kỳ để kiểm tra tật khúc xạ và nhãn áp.</li></ul>""",
        'cham-soc-da.jpg',
        289,
        '2026-11-21 16:00:00',
        1,
    ),
    (
        'admin',
        'H2T Healthcare mở rộng lịch khám tất cả các ngày cuối tuần tháng 12/2026',
        'mo-rong-lich-kham-cuoi-tuan-thang-12-2026',
        'Tin Tức Phòng Khám',
        'Bố trí tăng cường bác sĩ tại 7 chuyên khoa lâm sàng cùng khu Cận lâm sàng và Nhà thuốc trực đủ 3 ca từ 08/12 đến 22/12/2026.',
        """<h2>Phục vụ liên tục Sáng, Chiều và Tối</h2>
<p>Nhằm đáp ứng nhu cầu khám sức khỏe tổng quát và tái khám cuối năm, H2T Healthcare tăng cường lịch trực bác sĩ trên toàn bộ 7 chuyên khoa.</p>
<ul><li>Bệnh nhân dễ dàng chọn khung giờ rảnh và bác sĩ trực tuyến trên Cổng Bệnh Nhân.</li><li>Quầy tiếp đón, phòng xét nghiệm và nhà thuốc hoạt động xuyên suốt các ca trực đã công bố.</li></ul>""",
        'kham-tong-quat.jpg',
        615,
        '2026-12-08 08:00:00',
        1,
    ),
    (
        'admin',
        'Kế hoạch nâng cấp cổng tra cứu bệnh án điện tử quý I/2027 (Bản nháp)',
        'ke-hoach-nang-cap-emr-quy-1-2027-nhap',
        'Tin Tức Phòng Khám',
        'Tài liệu nội bộ dự thảo lộ trình bổ sung biểu đồ theo dõi đường huyết liên tục và tối ưu tốc độ tải phim cận lâm sàng.',
        """<h2>Định hướng tính năng mới</h2>
<p>Bản nháp kế hoạch cải tiến trải nghiệm xem chỉ số xét nghiệm và đồng bộ thông báo tái khám cho phiên bản đầu năm 2027.</p>""",
        'kham-tong-quat.jpg',
        142,
        '2026-12-08 09:00:00',
        0,
    ),
]


def seed_medicines(cursor):
    added = 0
    for item in NEW_MEDICINES:
        ma_thuoc = item[0]
        cursor.execute('SELECT id FROM thuoc WHERE ma_thuoc = ?', (ma_thuoc,))
        if cursor.fetchone():
            continue
        cursor.execute(
            """
            INSERT INTO thuoc (
                ma_thuoc, ten_thuoc, hoat_chat, ham_luong, don_vi_tinh,
                don_gia, so_luong_ton, ton_kho_toi_thieu,
                hang_san_xuat, nuoc_san_xuat, huong_dan_su_dung, trang_thai
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 1)
            """,
            item,
        )
        added += 1
    return added


def seed_stock_in_logs(cursor):
    cursor.execute("""
        SELECT tk.id AS tk_id, tk.username, nv.ho_ten
        FROM tai_khoan tk
        JOIN nhan_vien nv ON nv.tai_khoan_id = tk.id
        WHERE tk.username IN ('duocsi_1', 'duocsi_3')
    """)
    actors = {r['username']: dict(r) for r in cursor.fetchall()}

    cursor.execute('SELECT id, ma_thuoc, so_luong_ton FROM thuoc')
    drugs = {r['ma_thuoc']: dict(r) for r in cursor.fetchall()}

    added = 0
    for receipt, ma_thuoc, delta, ts_str, reason, actor_username in NEW_STOCK_IN_EVENTS:
        drug = drugs.get(ma_thuoc)
        if not drug:
            continue
        cursor.execute(
            """
            SELECT id FROM audit_log
            WHERE table_name = 'thuoc'
              AND action = 'STOCK_IN'
              AND JSON_VALUE(after_json, '$.receipt') = ?
            """,
            (receipt,),
        )
        if cursor.fetchone():
            continue

        after_stock = int(drug['so_luong_ton'] or 0)
        before_stock = max(0, after_stock - int(delta))
        actor = actors.get(actor_username) or {'tk_id': 7, 'ho_ten': 'Dược sĩ Phạm Hoàng Minh'}

        cursor.execute(
            """
            INSERT INTO audit_log (
                table_name, row_id, action, performed_by, performed_by_name,
                performed_at, reason, before_json, after_json
            ) VALUES ('thuoc', ?, 'STOCK_IN', ?, ?, ?, ?, ?, ?)
            """,
            (
                drug['id'],
                actor['tk_id'],
                actor['ho_ten'],
                ts_str,
                reason,
                json.dumps({'stock': before_stock}, ensure_ascii=False),
                json.dumps({'stock': after_stock, 'delta': int(delta), 'receipt': receipt}, ensure_ascii=False),
            ),
        )
        added += 1
    return added


def seed_banners(cursor):
    added = 0
    for item in NEW_BANNERS:
        tieu_de = item[0]
        cursor.execute('SELECT id FROM banner WHERE tieu_de = ?', (tieu_de,))
        if cursor.fetchone():
            continue
        cursor.execute(
            """
            INSERT INTO banner (
                tieu_de, phu_de, mo_ta, hinh_anh, link_lien_ket,
                text_nut, thu_tu, trang_thai
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            item,
        )
        added += 1
    return added


def seed_articles(cursor):
    cursor.execute("""
        SELECT nv.id AS nv_id, tk.username
        FROM nhan_vien nv
        JOIN tai_khoan tk ON nv.tai_khoan_id = tk.id
    """)
    staff_by_user = {r['username']: int(r['nv_id']) for r in cursor.fetchall()}

    added = 0
    for author_user, tieu_de, slug, danh_muc, tom_tat, noi_dung, hinh_anh, luot_xem, ngay_dang, trang_thai in NEW_ARTICLES:
        cursor.execute('SELECT id FROM bai_viet WHERE slug = ?', (slug,))
        if cursor.fetchone():
            continue
        tac_gia_id = staff_by_user.get(author_user, 1)
        cursor.execute(
            """
            INSERT INTO bai_viet (
                tac_gia_id, tieu_de, slug, danh_muc, tom_tat,
                noi_dung, hinh_anh, luot_xem, ngay_dang, trang_thai
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (tac_gia_id, tieu_de, slug, danh_muc, tom_tat, noi_dung, hinh_anh, luot_xem, ngay_dang, trang_thai),
        )
        added += 1
    return added


def run():
    conn = get_db()
    cursor = conn.cursor()
    try:
        med_added = seed_medicines(cursor)
        stock_added = seed_stock_in_logs(cursor)
        banner_added = seed_banners(cursor)
        article_added = seed_articles(cursor)
        conn.commit()

        cursor.execute('SELECT COUNT(*) AS cnt FROM thuoc')
        total_meds = cursor.fetchone()['cnt']
        cursor.execute('SELECT COUNT(*) AS cnt FROM thuoc WHERE so_luong_ton <= ton_kho_toi_thieu')
        low_meds = cursor.fetchone()['cnt']
        cursor.execute('SELECT COUNT(*) AS cnt FROM banner')
        total_banners = cursor.fetchone()['cnt']
        cursor.execute('SELECT COUNT(*) AS cnt FROM banner WHERE trang_thai = 1')
        active_banners = cursor.fetchone()['cnt']
        cursor.execute('SELECT COUNT(*) AS cnt FROM bai_viet')
        total_articles = cursor.fetchone()['cnt']
        cursor.execute('SELECT COUNT(*) AS cnt FROM bai_viet WHERE trang_thai = 1')
        pub_articles = cursor.fetchone()['cnt']
        cursor.execute("SELECT COUNT(*) AS cnt FROM audit_log")
        total_audit = cursor.fetchone()['cnt']

        print(f"[OK] Added: medicines={med_added}, stock_in_logs={stock_added}, banners={banner_added}, articles={article_added}")
        print(f"[Totals] thuoc={total_meds} (low_stock={low_meds}), banner={total_banners} (active={active_banners}), bai_viet={total_articles} (published={pub_articles}), audit_log={total_audit}")
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


if __name__ == '__main__':
    run()
