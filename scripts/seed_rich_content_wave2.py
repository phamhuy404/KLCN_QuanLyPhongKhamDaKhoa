"""Nhân đôi dữ liệu mẫu phong phú cho kho thuốc, nhật ký kho, banner và bài viết y khoa (idempotent)."""
import json
import os
import sys

ROOT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT_DIR not in sys.path:
    sys.path.insert(0, ROOT_DIR)

from core.database import get_db

NEW_MEDICINES_W2 = [
    # Kháng sinh, Kháng nấm, Kháng virus (10)
    ('TH_DOXYCYCLINE', 'Doxycycline 100mg Domesco', 'Doxycycline hyclate', '100mg', 'Viên', 2800, 420, 30, 'Domesco', 'Việt Nam', 'Uống với nhiều nước ở tư thế đứng, tránh nằm ngay trong 30 phút.'),
    ('TH_CIPROFLOXACIN', 'Ciprofloxacin 500mg Stada', 'Ciprofloxacin HCl', '500mg', 'Viên', 4500, 360, 30, 'Stada Việt Nam', 'Việt Nam', 'Uống 1 viên x 2 lần/ngày, tránh dùng cùng sữa hoặc chế phẩm chứa canxi.'),
    ('TH_CEFADROXIL', 'Cefadroxil 500mg Imexpharm', 'Cefadroxil monohydrate', '500mg', 'Viên', 5200, 480, 40, 'Imexpharm', 'Việt Nam', 'Uống 1 viên x 2 lần/ngày cách nhau 12 giờ sau bữa ăn.'),
    ('TH_CEFACLOR', 'Cefaclor 500mg Pymepharco', 'Cefaclor', '500mg', 'Viên', 9800, 290, 25, 'Pymepharco', 'Việt Nam', 'Uống 1 viên x 3 lần/ngày theo chỉ định của bác sĩ.'),
    ('TH_ERYTHROMYCIN', 'Erythromycin 500mg DHG', 'Erythromycin stearate', '500mg', 'Viên', 4200, 340, 30, 'Dược Hậu Giang', 'Việt Nam', 'Uống trước bữa ăn 1 giờ hoặc sau ăn 2 giờ.'),
    ('TH_CLINDAMYCIN', 'Clindamycin 300mg (Dalacin C)', 'Clindamycin HCl', '300mg', 'Viên', 11500, 220, 25, 'Pfizer', 'Bỉ', 'Uống với một ly nước đầy sau bữa ăn để tránh kích ứng thực quản.'),
    ('TH_FLUCONAZOLE', 'Fluconazole 150mg (Diflucan)', 'Fluconazole', '150mg', 'Viên', 19500, 180, 20, 'Pfizer', 'Pháp', 'Uống liều duy nhất hoặc theo phác đồ kháng nấm của bác sĩ.'),
    ('TH_ITRACONAZOLE', 'Itraconazole 100mg (Sporanox)', 'Itraconazole', '100mg', 'Viên', 24000, 160, 20, 'Janssen', 'Ý', 'Uống ngay sau bữa ăn chính để đạt hấp thu tốt nhất.'),
    ('TH_VALACYCLOVIR', 'Valacyclovir 500mg (Valtrex)', 'Valacyclovir HCl', '500mg', 'Viên', 26500, 190, 20, 'GSK', 'Tây Ban Nha', 'Uống sớm ngay khi xuất hiện triệu chứng và uống đủ nước.'),
    ('TH_OSELTAMIVIR', 'Oseltamivir 75mg (Tamiflu)', 'Oseltamivir phosphate', '75mg', 'Viên', 45000, 8, 20, 'Roche', 'Thụy Sĩ', 'Uống 1 viên x 2 lần/ngày trong 5 ngày đối với cúm A/B theo đơn.'),

    # Tim mạch, Huyết áp, Chống đông, Mỡ máu (10)
    ('TH_VALSARTAN', 'Valsartan 80mg (Diovan)', 'Valsartan', '80mg', 'Viên', 13500, 390, 30, 'Novartis', 'Thụy Sĩ', 'Uống 1 viên/ngày vào cùng một thời điểm mỗi ngày.'),
    ('TH_IRBESARTAN', 'Irbesartan 150mg (Aprovel)', 'Irbesartan', '150mg', 'Viên', 15200, 340, 30, 'Sanofi', 'Pháp', 'Uống 1 viên mỗi sáng, không phụ thuộc bữa ăn.'),
    ('TH_NIFEDIPINE', 'Nifedipine LA 30mg (Adalat LA)', 'Nifedipine', '30mg', 'Viên', 9500, 410, 30, 'Bayer', 'Đức', 'Nuốt nguyên viên phóng thích kéo dài vào buổi sáng, không bẻ hoặc nhai.'),
    ('TH_NEBIVOLOL', 'Nebivolol 5mg (Nebilet)', 'Nebivolol HCl', '5mg', 'Viên', 12800, 280, 25, 'Berlin-Chemie', 'Đức', 'Uống 1 viên/ngày, kiểm tra nhịp tim định kỳ khi dùng.'),
    ('TH_CARVEDILOL', 'Carvedilol 6.25mg Stada', 'Carvedilol', '6.25mg', 'Viên', 4800, 350, 30, 'Stada Việt Nam', 'Việt Nam', 'Uống cùng bữa ăn để giảm nguy cơ hạ huyết áp tư thế.'),
    ('TH_INDAPAMIDE', 'Indapamide SR 1.5mg (Natrilix SR)', 'Indapamide', '1.5mg', 'Viên', 7200, 430, 30, 'Servier', 'Pháp', 'Uống 1 viên vào buổi sáng, nuốt nguyên viên.'),
    ('TH_SPIRONOLACTONE', 'Spironolactone 25mg (Aldactone)', 'Spironolactone', '25mg', 'Viên', 3600, 320, 30, 'Pfizer', 'Anh', 'Uống sau ăn sáng, theo dõi nồng độ kali huyết định kỳ.'),
    ('TH_FENOFIBRATE', 'Fenofibrate 145mg (Lipanthyl NT)', 'Fenofibrate', '145mg', 'Viên', 14000, 290, 25, 'Abbott', 'Pháp', 'Uống 1 viên/ngày để kiểm soát triglycerid máu.'),
    ('TH_EZETIMIBE', 'Ezetimibe 10mg (Ezetrol)', 'Ezetimibe', '10mg', 'Viên', 24500, 9, 25, 'MSD', 'Anh', 'Uống 1 viên/ngày phối hợp statin theo đơn Tim mạch.'),
    ('TH_RIVAROXABAN', 'Rivaroxaban 15mg (Xarelto)', 'Rivaroxaban', '15mg', 'Viên', 58000, 7, 20, 'Bayer', 'Đức', 'Bắt buộc uống cùng bữa ăn để đạt hấp thu tối ưu.'),

    # Nội tiết, Đái tháo đường, Chuyển hóa (8)
    ('TH_GLIMEPIRIDE', 'Glimepiride 2mg (Amaryl)', 'Glimepiride', '2mg', 'Viên', 5800, 520, 40, 'Sanofi', 'Việt Nam', 'Uống ngay trước bữa ăn sáng chính, đề phòng hạ đường huyết.'),
    ('TH_VILDAGLIPTIN', 'Vildagliptin 50mg (Galvus)', 'Vildagliptin', '50mg', 'Viên', 14500, 310, 25, 'Novartis', 'Thụy Sĩ', 'Uống 1 viên x 1-2 lần/ngày sáng và tối.'),
    ('TH_LINAGLIPTIN', 'Linagliptin 5mg (Trajenta)', 'Linagliptin', '5mg', 'Viên', 27000, 240, 25, 'Boehringer Ingelheim', 'Đức', 'Uống 1 viên/ngày bất kỳ lúc nào trong ngày.'),
    ('TH_DAPAGLIFLOZIN', 'Dapagliflozin 10mg (Forxiga)', 'Dapagliflozin', '10mg', 'Viên', 29500, 8, 25, 'AstraZeneca', 'Anh', 'Uống 1 viên vào buổi sáng, uống đủ nước mỗi ngày.'),
    ('TH_PIOGLITAZONE', 'Pioglitazone 15mg Stada', 'Pioglitazone HCl', '15mg', 'Viên', 6200, 270, 25, 'Stada Việt Nam', 'Việt Nam', 'Uống 1 viên/ngày theo dõi cân nặng và phù chân.'),
    ('TH_FEBUXOSTAT', 'Febuxostat 40mg (Feburic)', 'Febuxostat', '40mg', 'Viên', 18500, 210, 20, 'Menarini', 'Nhật Bản', 'Uống 1 viên/ngày để hạ acid uric máu bền vững.'),
    ('TH_THIAMAZOLE', 'Thiamazole 5mg (Thyrozol)', 'Thiamazole', '5mg', 'Viên', 3900, 380, 30, 'Merck', 'Đức', 'Uống sau bữa ăn với nhiều nước theo đơn Nội tiết.'),
    ('TH_CARBIMAZOLE', 'Carbimazole 5mg (Neomercazole)', 'Carbimazole', '5mg', 'Viên', 4500, 300, 25, 'Amdipharm', 'Anh', 'Uống đúng lịch bác sĩ Nội tiết, tái khám xét nghiệm công thức máu.'),

    # Hô hấp, Dị ứng, Tai Mũi Họng (9)
    ('TH_DESLORATADINE', 'Desloratadine 5mg (Aerius)', 'Desloratadine', '5mg', 'Viên', 8500, 490, 35, 'Organon', 'Bỉ', 'Uống 1 viên/ngày giảm triệu chứng viêm mũi dị ứng và mày đay.'),
    ('TH_LEVOCETIRIZINE', 'Levocetirizine 5mg (Xyzal)', 'Levocetirizine dihydrochloride', '5mg', 'Viên', 7800, 420, 30, 'UCB', 'Thụy Sĩ', 'Uống 1 viên vào buổi tối.'),
    ('TH_BILASTINE', 'Bilastine 20mg (Bilaxten)', 'Bilastine', '20mg', 'Viên', 11200, 350, 30, 'Menarini', 'Tây Ban Nha', 'Uống 1 giờ trước hoặc 2 giờ sau ăn hoặc uống nước hoa quả.'),
    ('TH_CARBOCISTEINE', 'Carbocisteine 375mg DHG', 'Carbocisteine', '375mg', 'Viên', 3200, 560, 40, 'Dược Hậu Giang', 'Việt Nam', 'Uống 2 viên x 3 lần/ngày để tiêu nhầy đường hô hấp.'),
    ('TH_DEXTROMETHORPHAN', 'Dextromethorphan 15mg', 'Dextromethorphan HBr', '15mg', 'Viên', 1800, 640, 40, 'Domesco', 'Việt Nam', 'Uống giảm ho khan, không dùng cho người có đờm đặc.'),
    ('TH_THEOPHYLLINE', 'Theophylline SR 100mg (Theostat)', 'Theophylline', '100mg', 'Viên', 4600, 240, 25, 'Pierre Fabre', 'Pháp', 'Nuốt nguyên viên mỗi 12 giờ, tránh uống nhiều cà phê.'),
    ('TH_SYMBICORT', 'Symbicort Turbuhaler 160/4.5mcg', 'Budesonide, Formoterol fumarate', '160/4.5mcg', 'Chai', 325000, 5, 15, 'AstraZeneca', 'Thụy Điển', 'Hít 1-2 nhát x 2 lần/ngày, súc miệng sạch sau mỗi lần hít.'),
    ('TH_AVAMYS', 'Xịt mũi Avamys 27.5mcg 120 liều', 'Fluticasone furoate', '27.5mcg/liều', 'Chai', 195000, 145, 15, 'GSK', 'Anh', 'Lắc kỹ trước khi xịt, xịt 1-2 nhát mỗi bên mũi một lần/ngày.'),
    ('TH_OTIPAX', 'Nhỏ tai Otipax 16g giảm đau viêm tai', 'Phenazone, Lidocaine HCl', '40mg/10mg', 'Chai', 88000, 120, 15, 'Biocodex', 'Pháp', 'Nhỏ 4 giọt vào ống tai đau x 2-3 lần/ngày khi màng nhĩ còn nguyên vẹn.'),

    # Tiêu hóa, Gan mật, Men vi sinh (9)
    ('TH_RABEPRAZOLE', 'Rabeprazole 20mg (Pariet)', 'Rabeprazole natri', '20mg', 'Viên', 16500, 380, 30, 'Eisai', 'Nhật Bản', 'Uống nguyên viên trước bữa ăn sáng 30 phút.'),
    ('TH_LANSOPRAZOLE', 'Lansoprazole 30mg Stada', 'Lansoprazole', '30mg', 'Viên', 4900, 540, 40, 'Stada Việt Nam', 'Việt Nam', 'Uống trước bữa ăn sáng 30-60 phút.'),
    ('TH_SUCRALFATE', 'Sucralfate 1g gói hỗn dịch (Ulcar)', 'Sucralfate', '1g/5ml', 'Gói', 6800, 460, 40, 'Sanofi', 'Việt Nam', 'Uống lúc đói trước bữa ăn 1 giờ và trước khi đi ngủ.'),
    ('TH_FAMOTIDINE', 'Famotidine 40mg Pymepharco', 'Famotidine', '40mg', 'Viên', 2600, 430, 30, 'Pymepharco', 'Việt Nam', 'Uống 1 viên vào buổi tối trước khi ngủ.'),
    ('TH_TRIMEBUTINE', 'Trimebutine 100mg (Debridat)', 'Trimebutine maleate', '100mg', 'Viên', 5400, 510, 40, 'Pfizer', 'Pháp', 'Uống 1 viên x 3 lần/ngày trước bữa ăn điều hòa nhu động ruột.'),
    ('TH_MOSAPRIDE', 'Mosapride 5mg (Gasmotin)', 'Mosapride citrate', '5mg', 'Viên', 6900, 390, 30, 'Sumitomo Pharma', 'Nhật Bản', 'Uống 1 viên x 3 lần/ngày trước hoặc sau ăn.'),
    ('TH_SIMETHICONE', 'Simethicone 80mg viên nhai giảm đầy hơi', 'Simethicone', '80mg', 'Viên', 2400, 620, 40, 'Domesco', 'Việt Nam', 'Nhai kỹ 1-2 viên sau bữa ăn khi đầy chướng bụng.'),
    ('TH_DUPHALAC', 'Duphalac 667mg/ml gói 15ml trị táo bón', 'Lactulose', '10g/15ml', 'Gói', 7500, 440, 35, 'Abbott', 'Hà Lan', 'Uống 1-2 gói vào buổi sáng, uống kèm nhiều nước trong ngày.'),
    ('TH_BIOGAIA', 'Men vi sinh BioGaia Protectis 5ml', 'Lactobacillus reuteri DSM 17938', '100 triệu CFU', 'Chai', 390000, 95, 15, 'BioGaia', 'Thụy Điển', 'Nhỏ 5 giọt mỗi ngày hỗ trợ cân bằng hệ vi sinh đường ruột.'),

    # Cơ xương khớp, Giảm đau, Giãn cơ (8)
    ('TH_ETORICOXIB', 'Etoricoxib 60mg (Arcoxia)', 'Etoricoxib', '60mg', 'Viên', 19500, 330, 25, 'MSD', 'Tây Ban Nha', 'Uống 1 viên/ngày trong thời gian ngắn nhất để kiểm soát đau khớp.'),
    ('TH_PIROXICAM', 'Piroxicam 20mg Domesco', 'Piroxicam', '20mg', 'Viên', 2500, 410, 30, 'Domesco', 'Việt Nam', 'Uống 1 viên duy nhất trong ngày ngay sau bữa ăn no.'),
    ('TH_NAPROXEN', 'Naproxen 500mg Stada', 'Naproxen sodium', '500mg', 'Viên', 4900, 370, 30, 'Stada Việt Nam', 'Việt Nam', 'Uống sau ăn no để bảo vệ niêm mạc dạ dày.'),
    ('TH_PARACOD', 'Paracetamol và Codein (Efferalgan Codein)', 'Paracetamol, Codein phosphat', '500mg/30mg', 'Viên', 6200, 280, 25, 'UPSA', 'Pháp', 'Hòa tan trong ly nước đầy, tối thiểu cách 6 giờ giữa các lần dùng.'),
    ('TH_TOLPERISONE', 'Tolperisone 150mg (Mydocalm)', 'Tolperisone HCl', '150mg', 'Viên', 6800, 420, 30, 'Gedeon Richter', 'Hungary', 'Uống sau bữa ăn giúp giãn cơ vân và giảm co cứng cơ.'),
    ('TH_CHONDROITIN', 'Chondroitin và MSM hỗ trợ sụn khớp', 'Chondroitin sulfate, MSM', '400mg', 'Viên', 11000, 310, 25, 'DHG Pharma', 'Việt Nam', 'Uống 1-2 viên/ngày sau ăn theo liệu trình bảo vệ sụn khớp.'),
    ('TH_ALENDRONATE', 'Alendronate 70mg (Fosamax)', 'Alendronic acid', '70mg', 'Viên', 42000, 140, 15, 'Organon', 'Hà Lan', 'Uống 1 viên/tuần lúc sáng sớm đói với ly nước đầy, giữ thẳng lưng 30 phút.'),
    ('TH_METHYLPRED16', 'Methylprednisolone 16mg (Medrol)', 'Methylprednisolone', '16mg', 'Viên', 7500, 360, 30, 'Pfizer', 'Ý', 'Uống vào buổi sáng sau ăn no, không tự ngưng đột ngột khi dùng dài ngày.'),

    # Thần kinh, Giấc ngủ, Tuần hoàn não (7)
    ('TH_PIRACETAM', 'Piracetam 800mg (Nootropil)', 'Piracetam', '800mg', 'Viên', 7200, 450, 35, 'UCB', 'Bỉ', 'Uống vào buổi sáng và trưa sau ăn, tránh uống muộn gây khó ngủ.'),
    ('TH_CINNARIZINE', 'Cinnarizine 25mg (Stugeron)', 'Cinnarizine', '25mg', 'Viên', 2900, 520, 40, 'Janssen', 'Thái Lan', 'Uống sau ăn để giảm hoa mắt chóng mặt và say tàu xe.'),
    ('TH_FLUNARIZINE', 'Flunarizine 5mg (Sibelium)', 'Flunarizine HCl', '5mg', 'Viên', 5500, 340, 30, 'Janssen', 'Bỉ', 'Uống 1 viên vào buổi tối để dự phòng đau nửa đầu Migraine.'),
    ('TH_GINKGO', 'Ginkgo Biloba 40mg (Tanakan)', 'Cao bạch quả chuẩn hóa EGb 761', '40mg', 'Viên', 5800, 480, 35, 'Ipsen', 'Pháp', 'Uống 1 viên x 3 lần/ngày trong bữa ăn hỗ trợ tuần hoàn não.'),
    ('TH_PREGABALIN', 'Pregabalin 75mg (Lyrica)', 'Pregabalin', '75mg', 'Viên', 19800, 9, 25, 'Pfizer', 'Đức', 'Uống theo liều chuyên khoa Thần kinh để kiểm soát đau thần kinh ngoại biên.'),
    ('TH_MELATONIN', 'Melatonin 3mg hỗ trợ điều hòa giấc ngủ', 'Melatonin', '3mg', 'Viên', 6400, 310, 25, 'Natrol', 'Mỹ', 'Uống 1 viên trước khi đi ngủ 30 phút.'),
    ('TH_CITICOLINE', 'Citicoline 500mg bảo vệ tế bào thần kinh', 'Citicoline sodium', '500mg', 'Viên', 26000, 210, 20, 'Ferrer', 'Tây Ban Nha', 'Uống 1 viên x 1-2 lần/ngày theo chỉ định của bác sĩ.'),

    # Nhi khoa (6)
    ('TH_EFFERALGAN150', 'Efferalgan 150mg viên đặt hậu môn cho trẻ', 'Paracetamol', '150mg', 'Viên', 3800, 340, 30, 'UPSA', 'Pháp', 'Đặt hậu môn khi trẻ sốt trên 38.5 độ C, mỗi lần cách nhau ít nhất 6 giờ.'),
    ('TH_NUROFENKID', 'Siro hạ sốt Nurofen Children 100ml', 'Ibuprofen', '100mg/5ml', 'Chai', 115000, 140, 15, 'Reckitt Benckiser', 'Anh', 'Lắc đều trước khi đong liều theo cân nặng trẻ, dùng sau ăn.'),
    ('TH_CEFACLOR125', 'Cefaclor 125mg gói bột pha hỗn dịch', 'Cefaclor', '125mg', 'Gói', 8500, 290, 25, 'Imexpharm', 'Việt Nam', 'Pha với nước lọc uống ngay sau khi pha cho trẻ em.'),
    ('TH_AZITHRO200SUSP', 'Bột pha hỗn dịch Azithromycin 200mg/5ml', 'Azithromycin dihydrat', '200mg/5ml', 'Chai', 76000, 110, 15, 'Pfizer', 'Ý', 'Pha theo vạch nước quy định, cho trẻ uống ngày 1 lần trong 3 ngày.'),
    ('TH_HIDRASEC30', 'Hidrasec 30mg trẻ em điều trị tiêu chảy', 'Racecadotril', '30mg', 'Gói', 11500, 320, 30, 'Abbott', 'Pháp', 'Pha vào ít nước hoặc thức ăn mềm cho trẻ uống 3 lần/ngày.'),
    ('TH_PEDITRAL', 'Peditral gói bù nước điện giải vị cam', 'Glucose, Natri citrat, Kali clorid', 'Gói 5.6g', 'Gói', 4200, 650, 50, 'DHG Pharma', 'Việt Nam', 'Pha 1 gói trong 200ml nước đun sôi để nguội uống từng ngụm nhỏ.'),

    # Sản Phụ khoa và Tiết niệu (6)
    ('TH_UTROGESTAN', 'Utrogestan 200mg viên nang mềm', 'Progesterone tự nhiên', '200mg', 'Viên', 21000, 230, 20, 'Besins', 'Pháp', 'Dùng đường uống hoặc đặt theo đúng phác đồ chuyên khoa Sản.'),
    ('TH_DUPHASTON', 'Duphaston 10mg hỗ trợ hoàng thể', 'Dydrogesterone', '10mg', 'Viên', 18500, 240, 20, 'Abbott', 'Hà Lan', 'Uống đúng khung giờ theo đơn bác sĩ Sản Phụ khoa.'),
    ('TH_TAMSULOSIN', 'Tamsulosin 0.4mg (Harnal Ocas)', 'Tamsulosin HCl', '0.4mg', 'Viên', 17500, 220, 20, 'Astellas', 'Hà Lan', 'Nuốt nguyên viên mỗi ngày một lần sau bữa sáng cho phì đại tiền liệt tuyến.'),
    ('TH_FINASTERIDE', 'Finasteride 5mg (Proscar)', 'Finasteride', '5mg', 'Viên', 22000, 175, 20, 'MSD', 'Anh', 'Uống 1 viên/ngày, phụ nữ mang thai không tiếp xúc trực tiếp viên vỡ.'),
    ('TH_CANESTEN', 'Viên đặt Canesten 500mg', 'Clotrimazole', '500mg', 'Viên', 62000, 130, 15, 'Bayer', 'Đức', 'Đặt liều duy nhất sâu vào buổi tối trước khi đi ngủ.'),
    ('TH_ELEVIT', 'Vitamin tổng hợp Elevit cho bà bầu', 'Acid folic 800mcg, Sắt, Canxi, Iốt', 'Hỗn hợp', 'Viên', 14500, 320, 30, 'Bayer', 'Pháp', 'Uống 1 viên/ngày sau ăn sáng từ giai đoạn chuẩn bị mang thai.'),

    # Mắt, Da liễu, Răng Hàm Mặt (6)
    ('TH_REFRESH_TEARS', 'Nhỏ mắt Refresh Tears 15ml giảm khô mắt', 'Carboxymethylcellulose sodium', '0.5%', 'Chai', 82000, 190, 20, 'Allergan', 'Mỹ', 'Nhỏ 1-2 giọt vào mỗi mắt khi cần, đậy nắp kín ngay sau dùng.'),
    ('TH_PATADAY', 'Nhỏ mắt Pataday 0.2% trị dị ứng mắt', 'Olopatadine HCl', '0.2% 2.5ml', 'Chai', 168000, 6, 20, 'Novartis', 'Mỹ', 'Nhỏ 1 giọt mỗi mắt bị ảnh hưởng một lần mỗi ngày.'),
    ('TH_MUPIROCIN', 'Mỡ bôi kháng sinh Mupirocin 2% 5g', 'Mupirocin', '2%', 'Tuýp', 54000, 160, 15, 'GSK', 'Anh', 'Thoa lượng nhỏ lên vùng da tổn thương 3 lần/ngày.'),
    ('TH_CLOBETASOL', 'Kem bôi Dermovate 0.05% 15g', 'Clobetasol propionate', '0.05%', 'Tuýp', 49000, 145, 15, 'GSK', 'Ba Lan', 'Thoa lớp thật mỏng 1-2 lần/ngày tối đa 2 tuần theo đơn Da liễu.'),
    ('TH_ADAPALENE', 'Gel trị mụn Differin 0.1% 30g', 'Adapalene', '0.1%', 'Tuýp', 142000, 125, 15, 'Galderma', 'Pháp', 'Thoa lớp mỏng vào buổi tối sau khi rửa mặt khô ráo.'),
    ('TH_CHLORHEXIDINE', 'Nước súc miệng Kin Gingival 250ml', 'Chlorhexidine digluconate', '0.12% 250ml', 'Chai', 128000, 135, 15, 'Laboratorios Kin', 'Tây Ban Nha', 'Súc miệng 15ml không pha loãng trong 30 giây sáng và tối sau đánh răng.'),

    # Vitamin, Khoáng chất, Điện giải (6)
    ('TH_NEUROBION', 'Vitamin 3B Neurobion bổ thần kinh', 'Vitamin B1, B6, B12', '100mg/200mg/200mcg', 'Viên', 4500, 580, 40, 'Procter and Gamble', 'Đức', 'Uống 1-3 viên/ngày sau ăn với nhiều nước.'),
    ('TH_OMEGA3', 'Dầu cá Omega-3 Fish Oil 1000mg', 'EPA 180mg, DHA 120mg', '1000mg', 'Viên', 5500, 490, 35, 'Nature Made', 'Mỹ', 'Uống 1-2 viên mỗi ngày ngay trong bữa ăn.'),
    ('TH_COQ10', 'Coenzyme Q10 100mg hỗ trợ tim mạch', 'Ubidecarenone', '100mg', 'Viên', 13500, 260, 25, 'Blackmores', 'Úc', 'Uống 1 viên/ngày cùng bữa ăn có chất béo nhẹ.'),
    ('TH_ZINC50', 'Kẽm picolinate 50mg tăng miễn dịch', 'Kẽm picolinate', '50mg', 'Viên', 4800, 410, 30, 'Now Foods', 'Mỹ', 'Uống 1 viên sau ăn trưa, không uống lúc đói.'),
    ('TH_FOLIC5MG', 'Acid Folic 5mg tạo hồng cầu', 'Acid folic', '5mg', 'Viên', 1200, 680, 40, 'DHG Pharma', 'Việt Nam', 'Uống 1 viên/ngày theo chỉ định bác sĩ.'),
    ('TH_VITAMINE400', 'Vitamin E 400 IU (Enat 400)', 'D-alpha-tocopherol', '400 IU', 'Viên', 5200, 10, 30, 'Mega Lifesciences', 'Thái Lan', 'Uống 1 viên/ngày ngay sau bữa ăn chính.'),
]

NEW_STOCK_IN_W2 = [
    ('PN-DEC-2026-R11', 'TH_DOXYCYCLINE', 200, '2026-11-20 08:20:00', 'Nhập bổ sung Doxycycline 100mg lô tháng 11', 'duocsi_1'),
    ('PN-DEC-2026-R12', 'TH_CIPROFLOXACIN', 180, '2026-11-21 09:10:00', 'Nhập Ciprofloxacin 500mg cho khoa Khám bệnh', 'duocsi_2'),
    ('PN-DEC-2026-R13', 'TH_VALSARTAN', 220, '2026-11-23 08:30:00', 'Nhập Valsartan 80mg phục vụ điều trị tăng huyết áp', 'duocsi_3'),
    ('PN-DEC-2026-R14', 'TH_IRBESARTAN', 160, '2026-11-24 10:15:00', 'Nhập Irbesartan 150mg kho dược chính', 'duocsi_1'),
    ('PN-DEC-2026-R15', 'TH_NIFEDIPINE', 210, '2026-11-25 14:00:00', 'Nhập Adalat LA 30mg bổ sung tồn kho', 'duocsi_2'),
    ('PN-DEC-2026-R16', 'TH_GLIMEPIRIDE', 300, '2026-11-26 08:45:00', 'Nhập Glimepiride 2mg cho đơn đái tháo đường ngoại trú', 'duocsi_3'),
    ('PN-DEC-2026-R17', 'TH_VILDAGLIPTIN', 150, '2026-11-27 09:25:00', 'Nhập Galvus 50mg bổ sung chuyên khoa Nội tiết', 'duocsi_1'),
    ('PN-DEC-2026-R18', 'TH_DESLORATADINE', 240, '2026-11-28 11:10:00', 'Nhập Aerius 5mg phòng dị ứng thời tiết', 'duocsi_2'),
    ('PN-DEC-2026-R19', 'TH_BILASTINE', 170, '2026-11-30 08:50:00', 'Nhập Bilaxten 20mg cho khoa Tai Mũi Họng và Da liễu', 'duocsi_3'),
    ('PN-DEC-2026-R20', 'TH_RABEPRAZOLE', 200, '2026-12-01 09:05:00', 'Nhập Pariet 20mg phục vụ điều trị dạ dày', 'duocsi_1'),
    ('PN-DEC-2026-R21', 'TH_SUCRALFATE', 260, '2026-12-02 13:40:00', 'Nhập Sucralfate 1g hỗn dịch gói', 'duocsi_2'),
    ('PN-DEC-2026-R22', 'TH_TRIMEBUTINE', 250, '2026-12-03 10:20:00', 'Nhập Debridat 100mg cho phòng khám Tiêu hóa', 'duocsi_3'),
    ('PN-DEC-2026-R23', 'TH_ETORICOXIB', 180, '2026-12-04 08:35:00', 'Nhập Arcoxia 60mg cho chuyên khoa Cơ xương khớp', 'duocsi_1'),
    ('PN-DEC-2026-R24', 'TH_TOLPERISONE', 220, '2026-12-04 15:10:00', 'Nhập Mydocalm 150mg bổ sung cuối tuần', 'duocsi_2'),
    ('PN-DEC-2026-R25', 'TH_PIRACETAM', 240, '2026-12-05 09:00:00', 'Nhập Nootropil 800mg cho khoa Thần kinh', 'duocsi_3'),
    ('PN-DEC-2026-R26', 'TH_EFFERALGAN150', 180, '2026-12-06 08:15:00', 'Nhập Efferalgan 150mg cho khoa Nhi', 'duocsi_1'),
    ('PN-DEC-2026-R27', 'TH_ELEVIT', 160, '2026-12-06 14:25:00', 'Nhập vitamin thai kỳ Elevit kho nhà thuốc', 'duocsi_2'),
    ('PN-DEC-2026-R28', 'TH_REFRESH_TEARS', 110, '2026-12-07 09:50:00', 'Nhập Refresh Tears 15ml cho chuyên khoa Mắt', 'duocsi_3'),
    ('PN-DEC-2026-R29', 'TH_NEUROBION', 280, '2026-12-08 08:10:00', 'Nhập Vitamin 3B Neurobion lô đầu tuần', 'duocsi_1'),
    ('PN-DEC-2026-R30', 'TH_OMEGA3', 240, '2026-12-08 09:40:00', 'Nhập bổ sung Omega-3 Fish Oil 1000mg', 'duocsi_2'),
]

NEW_BANNERS_W2 = [
    (
        'Phòng Khám Cơ Xương Khớp và Phục Hồi Chức Năng',
        'Điều trị thoái hóa và đau cột sống',
        'Thăm khám chuyên sâu cơ xương khớp, loãng xương, thoát vị đĩa đệm và tư vấn bài tập vận động phục hồi chức năng an toàn.',
        '/static/img/articles/xuong-khop.jpg',
        '/departments',
        'TÌM HIỂU CHUYÊN KHOA',
        11,
        1,
    ),
    (
        'Khoa Tai Mũi Họng Nội Soi Ống Mềm Không Đau',
        'Chẩn đoán chính xác viêm xoang và họng',
        'Trang bị hệ thống nội soi Tai Mũi Họng độ phân giải cao, quan sát hình ảnh trực tiếp và lưu kết quả trên hồ sơ bệnh án điện tử.',
        '/static/img/articles/cam-cum.jpg',
        '/booking',
        'ĐẶT LỊCH NỘI SOI',
        12,
        1,
    ),
    (
        'Chăm Sóc Sức Khỏe Tinh Thần và Giấc Ngủ Khoa Học',
        'Đồng hành giải tỏa căng thẳng',
        'Tư vấn rối loạn giấc ngủ, căng thẳng kéo dài và kiệt sức nghề nghiệp cùng bác sĩ Nội thần kinh và chuyên viên tâm lý.',
        '/static/img/articles/stress.jpg',
        '/articles?category=tam-than',
        'XEM BÀI VIẾT TƯ VẤN',
        13,
        1,
    ),
    (
        'Nha Khoa Kỹ Thuật Cao Cho Cả Gia Đình',
        'Nhẹ nhàng, vô trùng tuyệt đối',
        'Khám răng định kỳ cho trẻ em và người lớn, lấy cao răng siêu âm, điều trị tủy và phục hình thẩm mỹ với chi phí niêm yết.',
        '/static/img/articles/rang-mieng-tre.jpg',
        '/pricing',
        'XEM BẢNG GIÁ NHA KHOA',
        14,
        1,
    ),
    (
        'Nhà Thuốc Chuẩn GPP — Kết Nối Trực Tiếp Đơn Điện Tử',
        'Cảnh báo dị ứng chéo và minh bạch giá',
        'Quản lý chặt chẽ 170 danh mục thuốc chính hãng, liên thông đơn thuốc EMR tức thì và cho phép bệnh nhân chủ động chọn nơi mua thuốc.',
        '/static/img/articles/tieu-duong.jpg',
        '/patient/records',
        'TRA CỨU ĐƠN THUỐC',
        15,
        1,
    ),
    (
        'Màn Hình Kiosk Gọi Số Tự Động Minh Bạch Tại Sảnh',
        'Theo dõi hàng đợi theo thời gian thực',
        'Cập nhật liên tục số thứ tự đang khám và chuẩn bị vào buồng khám tại từng chuyên khoa, giảm tối đa thời gian chờ đợi.',
        '/static/img/articles/kham-tong-quat.jpg',
        '/kiosk',
        'XEM MÀN HÌNH KIOSK',
        16,
        1,
    ),
    (
        'Tầm Soát Huyết Áp Miễn Phí Cuối Tuần Cho Người Cao Tuổi',
        'Chương trình cộng đồng tháng 12',
        'Hỗ trợ đo huyết áp, kiểm tra đường huyết mao mạch và tư vấn chế độ ăn giảm muối cho người cao tuổi vào sáng thứ Bảy.',
        '/static/img/articles/cao-huyet-ap.jpg',
        '/booking',
        'ĐĂNG KÝ NGAY',
        17,
        0,
    ),
    (
        'Gói Khám Tiền Hôn Nhân và Thai Sản Trọn Gói',
        'Chuẩn bị hành trình làm cha mẹ an toàn',
        'Sàng lọc bệnh lý di truyền, nhóm máu, miễn dịch và theo dõi sức khỏe thai kỳ toàn diện cùng bác sĩ Sản Phụ khoa.',
        '/static/img/articles/tim-mach.jpg',
        '/pricing',
        'XEM CHI TIẾT GÓI',
        18,
        0,
    ),
    (
        'Tư Vấn Dinh Dưỡng Tăng Chiều Cao Cho Trẻ Tuổi Học Đường',
        'Phát triển thể chất toàn diện',
        'Đánh giá chỉ số BMI theo tuổi, vi chất sắt, kẽm, vitamin D3 K2 và xây dựng thực đơn học đường phù hợp từng thể trạng.',
        '/static/img/articles/dinh-duong-tre-em.jpg',
        '/departments',
        'XEM CHUYÊN KHOA NHI',
        19,
        0,
    ),
    (
        'Khám Mắt Khúc Xạ và Tầm Soát Glôcôm Công Nghệ Mới',
        'Bảo vệ đôi mắt sáng khỏe lâu dài',
        'Đo thị lực điện tử, soi đáy mắt và kiểm tra nhãn áp định kỳ cho học sinh, nhân viên văn phòng và người có tiền sử tiểu đường.',
        '/static/img/articles/cham-soc-da.jpg',
        '/doctors',
        'CHỌN BÁC SĨ CHUYÊN KHOA',
        20,
        0,
    ),
]

NEW_ARTICLES_W2 = [
    (
        'bs_noi_1',
        'Rối loạn mỡ máu và cách đọc chỉ số LDL, HDL và Triglycerid',
        'roi-loan-mo-mau-va-cach-doc-chi-so-ldl-hdl',
        'Tim mạch',
        'Giải thích ý nghĩa bộ 4 chỉ số mỡ máu trong xét nghiệm sinh hóa và ngưỡng mục tiêu cần kiểm soát để ngừa xơ vữa động mạch.',
        """<h2>Hiểu đúng về Cholesterol toàn phần, LDL, HDL và Triglycerid</h2>
<p>LDL-C là thành phần dễ lắng đọng gây mảng xơ vữa thành mạch, trong khi HDL-C đóng vai trò thu gom cholesterol dư thừa về gan xử lý.</p>
<h2>Khi nào cần điều trị kết hợp thuốc hạ mỡ máu</h2>
<ul><li>Thay đổi chế độ ăn giảm mỡ bão hòa, tăng chất xơ hòa tan trong 3 tháng.</li><li>Dùng statin hoặc ezetimibe đúng giờ buổi tối theo đơn bác sĩ Tim mạch.</li></ul>""",
        'tim-mach.jpg',
        375,
        '2026-12-06 11:20:00',
        1,
    ),
    (
        'bs_nhi_2',
        'Xử trí sốt cao ở trẻ nhỏ an toàn tại nhà và dấu hiệu cần đưa đi khám',
        'xu-tri-sot-cao-o-tre-nho-an-toan-tai-nha',
        'Nhi khoa',
        'Hướng dẫn đo thân nhiệt chính xác, lau mát bằng nước ấm và nhận biết các dấu hiệu cảnh báo ở trẻ em.',
        """<h2>Chăm sóc đúng cách khi trẻ sốt trên 38.5 độ C</h2>
<p>Mặc quần áo thoáng mát, cho trẻ uống nhiều nước hoặc Oresol, sử dụng thuốc hạ sốt theo đúng cân nặng 10 đến 15mg/kg mỗi 4 đến 6 giờ.</p>
<h2>Dấu hiệu cần đưa trẻ tới phòng khám ngay</h2>
<ul><li>Trẻ dưới 3 tháng tuổi sốt trên 38 độ C.</li><li>Co giật, li bì khó đánh thức, thở nhanh hoặc phát ban bất thường.</li></ul>""",
        'dinh-duong-tre-em.jpg',
        462,
        '2026-12-03 09:40:00',
        1,
    ),
    (
        'bs_noi_3',
        'Viêm da cơ địa tái phát khi trời trở lạnh: phòng ngừa và chăm sóc',
        'viem-da-co-dia-tai-phat-khi-troi-tro-lanh',
        'Da liễu',
        'Giữ ẩm đều đặn, tránh xà phòng kiềm mạnh và tuân thủ thuốc bôi kháng viêm ngắn ngày giúp giảm ngứa rõ rệt.',
        """<h2>Vì sao viêm da cơ địa dễ bùng phát vào mùa đông</h2>
<p>Không khí hanh khô làm tăng mất nước qua biểu bì, khiến da nứt nẻ, kích hoạt chu trình ngứa và gãi gây tổn thương hàng rào da.</p>
<h2>Cách chăm sóc hằng ngày</h2>
<ul><li>Tắm nước ấm vừa trong 5 đến 10 phút và thoa dưỡng ẩm không mùi ngay sau tắm.</li><li>Dùng thuốc bôi chứa corticoid nhẹ hoặc kháng sinh tại chỗ đúng thời gian bác sĩ kê.</li></ul>""",
        'cham-soc-da.jpg',
        284,
        '2026-11-30 14:15:00',
        1,
    ),
    (
        'bs_noi_4',
        'Mụn trứng cá tuổi dậy thì và những sai lầm khi tự ý nặn mụn',
        'mun-trung-ca-tuoi-day-thi-va-sai-lam-khi-nan-mun',
        'Da liễu',
        'Tự nặn mụn bằng tay chưa sát khuẩn dễ đẩy vi khuẩn xuống sâu hơn, gây sẹo rỗ và thâm kéo dài.',
        """<h2>Nguyên nhân hình thành mụn viêm</h2>
<p>Tăng tiết bã nhờn kết hợp sừng hóa cổ nang lông tạo điều kiện cho vi khuẩn C. acnes phát triển.</p>
<h2>Phác đồ chăm sóc khoa học</h2>
<ul><li>Rửa mặt dịu nhẹ 2 lần mỗi ngày, tránh tẩy tế bào chết vật lý quá mạnh.</li><li>Sử dụng gel chứa adapalene vào buổi tối và chống nắng phổ rộng ban ngày.</li></ul>""",
        'cham-soc-da.jpg',
        319,
        '2026-11-25 10:30:00',
        1,
    ),
    (
        'bs_ngoai_3',
        'Phòng ngừa loãng xương ở phụ nữ sau tuổi 45 bằng dinh dưỡng và vận động',
        'phong-ngua-loang-xuong-o-phu-nu-sau-tuoi-45',
        'Xương khớp',
        'Suy giảm nội tiết estrogen làm tăng tốc độ mất xương; đo mật độ xương định kỳ và bổ sung canxi, vitamin D3 K2 giúp xương chắc khỏe.',
        """<h2>Loãng xương tiến triển âm thầm không triệu chứng sớm</h2>
<p>Nhiều người chỉ phát hiện khi đo mật độ xương DXA hoặc sau một chấn thương nhẹ dẫn đến gãy cổ xương đùi, xẹp đốt sống.</p>
<h2>Ba trụ cột bảo vệ mật độ xương</h2>
<ul><li>Cung cấp đủ 1000 đến 1200mg canxi mỗi ngày qua thực phẩm và viên uống phù hợp.</li><li>Tập bài tập chịu trọng lực nhẹ như đi bộ nhanh, yoga và tập tạ nhẹ 3 buổi/tuần.</li></ul>""",
        'xuong-khop.jpg',
        351,
        '2026-11-27 08:50:00',
        1,
    ),
    (
        'bs_noi_5',
        'Tiền đái tháo đường: thời điểm vàng để đảo ngược bằng điều chỉnh lối sống',
        'tien-dai-thao-duong-thoi-diem-vang-de-dao-nguoc',
        'Nội tiết',
        'Khi đường huyết đói từ 100 đến 125 mg/dL hoặc HbA1c từ 5.7% đến 6.4%, can thiệp sớm giúp ngăn tiến triển thành đái tháo đường thực thụ.',
        """<h2>Nhận diện giai đoạn tiền đái tháo đường</h2>
<p>Đa số người bệnh không khát nước nhiều hay sụt cân ở giai đoạn này mà chỉ phát hiện tình cờ khi khám sức khỏe tổng quát.</p>
<h2>Mục tiêu thay đổi lối sống trong 6 tháng</h2>
<ul><li>Giảm 5% đến 7% cân nặng ở người thừa cân thông qua tiết chế tinh bột nhanh.</li><li>Duy trì đi bộ 30 phút sau bữa ăn để tăng nhạy cảm insulin cơ vân.</li></ul>""",
        'tieu-duong.jpg',
        429,
        '2026-11-24 13:10:00',
        1,
    ),
    (
        'bs_noi_2',
        'Uống đủ nước mỗi ngày và vai trò bảo vệ chức năng lọc của thận',
        'uong-du-nuoc-moi-ngay-va-bao-ve-chuc-nang-than',
        'Sức khoẻ tổng quát',
        'Phân bổ lượng nước uống đều đặn từ sáng tới chiều giúp phòng ngừa sỏi tiết niệu và giảm áp lực cô đặc nước tiểu cho cầu thận.',
        """<h2>Lượng nước khuyến nghị theo thể trạng</h2>
<p>Người trưởng thành khỏe mạnh cần khoảng 30 đến 35ml nước cho mỗi kg cân nặng, tăng thêm khi vận động ngoài trời hoặc sốt.</p>
<h2>Thói quen uống nước có lợi cho thận</h2>
<ul><li>Uống từng ngụm nhỏ rải đều cả ngày, tránh dồn một lúc quá nhiều vào sát giờ ngủ.</li><li>Theo dõi màu nước tiểu vàng nhạt là dấu hiệu cơ thể đủ nước.</li></ul>""",
        'kham-tong-quat.jpg',
        268,
        '2026-11-23 09:20:00',
        1,
    ),
    (
        'bs_noi_1',
        'Chỉ số BMI, vòng eo và cảnh báo sớm hội chứng chuyển hóa',
        'chi-so-bmi-vong-eo-va-hoi-chung-chuyen-hoa',
        'Sức khoẻ tổng quát',
        'Kết hợp theo dõi BMI, tỷ lệ vòng eo trên chiều cao, huyết áp và đường huyết giúp phát hiện sớm nguy cơ tim mạch chuyển hóa.',
        """<h2>Bốn yếu tố cấu thành hội chứng chuyển hóa</h2>
<p>Tích mỡ vùng bụng, tăng huyết áp, rối loạn đường huyết đói và tăng triglycerid máu thường xuất hiện đồng thời ở người ít vận động.</p>
<h2>Cách tự theo dõi đơn giản</h2>
<ul><li>Đo vòng eo ngang rốn vào buổi sáng trước ăn mỗi tháng một lần.</li><li>Kiểm tra lại chỉ số BMI và sinh hiệu lưu trên Cổng Bệnh Nhân sau mỗi đợt khám.</li></ul>""",
        'kham-tong-quat.jpg',
        312,
        '2026-11-19 15:00:00',
        1,
    ),
    (
        'bs_noi_3',
        'Nhận diện sớm hội chứng kiệt sức nghề nghiệp (Burnout) và cách phục hồi',
        'nhan-dien-som-hoi-chung-kiet-suc-nghe-nghiep',
        'Sức khoẻ tâm thần',
        'Mệt mỏi kiệt quệ về cảm xúc, giảm hiệu suất công việc và khó ngủ kéo dài là những tín hiệu cần thiết lập lại ranh giới nghỉ ngơi.',
        """<h2>Ba dấu hiệu điển hình của kiệt sức nghề nghiệp</h2>
<p>Cảm giác cạn kiệt năng lượng kéo dài, mất hứng thú với công việc quen thuộc và dễ cáu gắt khi giao tiếp.</p>
<h2>Chiến lược phục hồi từng bước</h2>
<ul><li>Thiết lập khung giờ ngắt kết nối công việc vào buổi tối.</li><li>Kết hợp vận động nhẹ ngoài trời 20 phút mỗi ngày để tái tạo serotonin.</li></ul>""",
        'stress.jpg',
        384,
        '2026-11-28 19:30:00',
        1,
    ),
    (
        'bs_noi_2',
        'Rối loạn lo âu lan tỏa: phân biệt với lo lắng thông thường và hướng điều trị',
        'roi-loan-lo-au-lan-toa-va-huong-dieu-tri',
        'Sức khoẻ tâm thần',
        'Khi cảm giác bồn chồn, tim đập nhanh, căng cơ kéo dài trên 6 tháng ảnh hưởng sinh hoạt, người bệnh nên trao đổi sớm với bác sĩ.',
        """<h2>Biểu hiện cơ thể thường đi kèm rối loạn lo âu</h2>
<p>Hồi hộp trống ngực, đau đầu căng cơ, rối loạn tiêu hóa chức năng và thức giấc giữa đêm dù không có nguyên nhân thực thể rõ ràng.</p>
<h2>Hướng tiếp cận đa mô thức</h2>
<ul><li>Liệu pháp tâm lý nhận thức hành vi kết hợp luyện thở thư giãn sâu.</li><li>Thăm khám bác sĩ để loại trừ cường giáp hoặc thiếu máu trước khi kết luận.</li></ul>""",
        'stress.jpg',
        347,
        '2026-11-18 20:10:00',
        1,
    ),
    (
        'admin',
        'Hướng dẫn tra cứu kết quả cận lâm sàng và tải đơn thuốc PDF trên cổng bệnh nhân',
        'huong-dan-tra-cuu-ket-qua-cls-va-tai-don-thuoc-pdf',
        'Hướng Dẫn Khám Bệnh',
        'Chi tiết các thao tác xem phim X-quang, xét nghiệm máu đã được bác sĩ duyệt, chọn nơi mua thuốc và xuất bản in PDF ngay tại nhà.',
        """<h2>Bước 1: Đăng nhập Cổng Thông Tin Bệnh Nhân</h2>
<p>Sau khi đăng nhập bằng tên tài khoản hoặc số điện thoại, hệ thống mở ngay Bảng điều khiển cá nhân hiển thị lịch hẹn và đợt khám gần nhất.</p>
<h2>Bước 2: Xem kết quả và chọn hình thức nhận thuốc</h2>
<ul><li>Mục <strong>Kết quả Cận lâm sàng</strong> hiển thị trạng thái duyệt chi tiết từng chỉ định và hình ảnh đính kèm.</li><li>Mục <strong>Bệnh án và Đơn thuốc</strong> cho phép tải toa thuốc PDF hoặc chọn <em>Mua tại bệnh viện</em> / <em>Tự mua ngoài</em>.</li></ul>""",
        'kham-tong-quat.jpg',
        518,
        '2026-12-04 14:45:00',
        1,
    ),
    (
        'admin',
        'Quyền lợi khấu trừ BHYT theo tỷ lệ từng danh mục dịch vụ kỹ thuật',
        'quyen-loi-khau-tru-bhyt-theo-ty-le-dich-vu',
        'Hướng Dẫn Khám Bệnh',
        'Giải thích cách tính mức BHYT chi trả cho công khám và từng dịch vụ cận lâm sàng theo bảng giá niêm yết của phòng khám.',
        """<h2>Minh bạch từng khoản thu trước khi thanh toán</h2>
<p>Mỗi dịch vụ khám và kỹ thuật cận lâm sàng được niêm yết rõ giá gốc và tỷ lệ % Quỹ BHYT chi trả ngay trên trang Bảng giá công khai.</p>
<h2>Quy trình áp dụng khi xuất hóa đơn</h2>
<ul><li>Bệnh nhân đã cập nhật mã thẻ BHYT hợp lệ sẽ được tự động tính phần khấu trừ BHYT trên hóa đơn khám và CLS.</li><li>Hóa đơn thuốc ngoại trú được tách riêng mã HDT để đối chiếu rõ ràng với quầy dược.</li></ul>""",
        'cao-huyet-ap.jpg',
        476,
        '2026-12-01 10:15:00',
        1,
    ),
    (
        'bs_noi_4',
        'Sử dụng kháng sinh có trách nhiệm: uống đủ liều và không tự mua theo đơn cũ',
        'su-dung-khang-sinh-co-trach-nhiem-ngan-khang-thuoc',
        'Cẩm Nang Y Tế',
        'Ngưng kháng sinh sớm khi vừa hết sốt hoặc tự dùng lại đơn cũ làm gia tăng vi khuẩn kháng thuốc, khiến các đợt nhiễm khuẩn sau khó điều trị hơn.',
        """<h2>Nguyên tắc vàng khi dùng thuốc kháng sinh</h2>
<p>Kháng sinh chỉ có tác dụng đối với vi khuẩn và hoàn toàn không diệt được virus gây cảm cúm thông thường.</p>
<h2>Ba việc cần tuân thủ</h2>
<ul><li>Uống đúng khoảng cách giờ ghi trên nhãn đơn thuốc để giữ nồng độ thuốc ổn định.</li><li>Hoàn tất trọn số ngày bác sĩ kê ngay cả khi triệu chứng đã giảm sau 2 đến 3 ngày.</li></ul>""",
        'cam-cum.jpg',
        445,
        '2026-11-27 16:20:00',
        1,
    ),
    (
        'bs_noi_5',
        'Trào ngược dạ dày thực quản (GERD): điều chỉnh bữa tối và tư thế ngủ',
        'trao-nguoc-da-day-thuc-quan-dieu-chinh-bua-toi',
        'Cẩm Nang Y Tế',
        'Ợ chua, nóng rát sau xương ức và ho khan về đêm thường cải thiện rõ khi ăn tối trước giờ ngủ ít nhất 3 tiếng và kê cao đầu giường.',
        """<h2>Những thực phẩm dễ kích thích cơ thắt thực quản dưới</h2>
<p>Cà phê, socola, đồ chiên rán nhiều dầu mỡ, nước có ga và gia vị cay nóng dễ làm tăng áp lực trào ngược dịch vị.</p>
<h2>Thay đổi thói quen buổi tối</h2>
<ul><li>Không nằm ngay sau khi ăn no; duy trì tư thế ngồi hoặc đi bộ nhẹ 20 đến 30 phút.</li><li>Kê cao đầu giường khoảng 15cm hoặc nằm nghiêng trái khi ngủ.</li></ul>""",
        'kham-tong-quat.jpg',
        396,
        '2026-11-23 18:05:00',
        1,
    ),
    (
        'admin',
        'Triển khai hệ thống cảnh báo dị ứng thuốc và xung đột chéo trên EMR',
        'trien-khai-canh-bao-di-ung-thuoc-tren-emr',
        'Tin Tức Phòng Khám',
        'Hồ sơ bệnh nhân chuẩn hóa nhóm máu, dị ứng và bệnh lý nền giúp màn hình EMR tự động bật cảnh báo nguy cơ sốc phản vệ khi bác sĩ kê đơn.',
        """<h2>An toàn người bệnh là ưu tiên số một</h2>
<p>Thông tin dị ứng được chuẩn hóa từ danh mục y tế dùng chung, liên kết trực tiếp giữa hồ sơ bệnh nhân, phòng khám EMR và quầy dược sĩ.</p>
<ul><li>Bác sĩ quan sát cố định bảng sinh hiệu và hộp cảnh báo dị ứng suốt quá trình khám 4 bước.</li><li>Hệ thống đối chiếu hoạt chất thuốc kê đơn với danh sách dị ứng đã ghi nhận trước đó.</li></ul>""",
        'tim-mach.jpg',
        532,
        '2026-12-05 08:30:00',
        1,
    ),
    (
        'duocsi_1',
        'Bổ sung danh mục 170 thuốc chuyên khoa chuẩn GPP phục vụ khám ngoại trú',
        'bo-sung-danh-muc-170-thuoc-chuyen-khoa-chuan-gpp',
        'Tin Tức Phòng Khám',
        'Kho dược mở rộng thêm thuốc điều trị Tim mạch, Nội tiết, Hô hấp, Nhi khoa và Mắt kèm hệ thống theo dõi nhập xuất tồn theo ngày.',
        """<h2>Đáp ứng đầy đủ nhu cầu điều trị đa chuyên khoa</h2>
<p>Danh mục kho dược được cập nhật đồng bộ cùng ngưỡng tồn tối thiểu nhằm cảnh báo nhập bù kịp thời trước các đợt khám cao điểm.</p>
<ul><li>Mọi giao dịch nhập kho trực tiếp, nhập CSV và cấp phát theo đơn đã thanh toán đều được lưu nhật ký kiểm toán.</li><li>Ngăn chặn tuyệt đối tình trạng kê vượt tồn hoặc cấp phát trùng lặp trên cùng một đơn thuốc.</li></ul>""",
        'tieu-duong.jpg',
        487,
        '2026-12-07 15:45:00',
        1,
    ),
    (
        'admin',
        'H2T Healthcare tối ưu lưu trữ ảnh y tế WebP và phân quyền bảo mật hồ sơ',
        'toi-uu-luu-tru-anh-y-te-webp-va-bao-mat-ho-so',
        'Tin Tức Phòng Khám',
        'Tất cả ảnh tải lên đều được chuẩn hóa và nén sang định dạng WebP dung lượng nhẹ, trong khi ảnh cận lâm sàng được lưu tại vùng bảo vệ riêng.',
        """<h2>Tối ưu tốc độ tải và bảo vệ dữ liệu nhạy cảm</h2>
<p>Hình ảnh bài viết, banner, ảnh đại diện được chuyển đổi sang WebP giúp tiết kiệm băng thông hiển thị trên cả trình duyệt máy tính và điện thoại.</p>
<ul><li>Ảnh X-quang, siêu âm và nội soi chỉ được cấp phát qua tuyến kiểm tra quyền sở hữu hoặc vai trò chuyên môn hợp lệ.</li><li>Kết hợp sao lưu toàn bộ CSDL và kho ảnh y tế thành gói lưu trữ an toàn cục bộ.</li></ul>""",
        'kham-tong-quat.jpg',
        409,
        '2026-12-08 07:50:00',
        1,
    ),
    (
        'admin',
        'Dự thảo chương trình khám sức khỏe doanh nghiệp quý II/2027 (Bản nháp)',
        'du-thao-chuong-trinh-kham-suc-khoe-doanh-nghiep-2027',
        'Tin Tức Phòng Khám',
        'Tài liệu nội bộ chuẩn bị các gói tầm soát định kỳ cho khối doanh nghiệp và trường học trong năm 2027.',
        """<h2>Nội dung dự kiến trong gói doanh nghiệp</h2>
<p>Tích hợp tiếp nhận danh sách nhân sự theo lô CSV, trả kết quả tổng hợp bảo mật và tư vấn bác sĩ sau khám.</p>""",
        'kham-tong-quat.jpg',
        118,
        '2026-12-08 09:15:00',
        0,
    ),
    (
        'bs_noi_1',
        'Tài liệu nội bộ hướng dẫn theo dõi chỉ số sinh hiệu sau khám (Bản nháp)',
        'tai-lieu-huong-dan-theo-doi-sinh-hieu-sau-kham',
        'Cẩm Nang Y Tế',
        'Ghi chú biên tập nội bộ về quy chuẩn ghi nhận mạch, huyết áp tâm thu, huyết áp tâm trương, SpO2 và BMI.',
        """<h2>Chuẩn hóa dữ liệu sinh hiệu số</h2>
<p>Bản nháp tài liệu hướng dẫn nhập đồng bộ cả chuỗi hiển thị và giá trị số để phục vụ thống kê cảnh báo ngưỡng lâm sàng.</p>""",
        'cao-huyet-ap.jpg',
        95,
        '2026-12-08 09:25:00',
        0,
    ),
]


def seed_medicines(cursor):
    added = 0
    for item in NEW_MEDICINES_W2:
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
        WHERE tk.username IN ('duocsi_1', 'duocsi_2', 'duocsi_3')
    """)
    actors = {r['username']: dict(r) for r in cursor.fetchall()}

    cursor.execute('SELECT id, ma_thuoc, so_luong_ton FROM thuoc')
    drugs = {r['ma_thuoc']: dict(r) for r in cursor.fetchall()}

    added = 0
    for receipt, ma_thuoc, delta, ts_str, reason, actor_username in NEW_STOCK_IN_W2:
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
    for item in NEW_BANNERS_W2:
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
    for author_user, tieu_de, slug, danh_muc, tom_tat, noi_dung, hinh_anh, luot_xem, ngay_dang, trang_thai in NEW_ARTICLES_W2:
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
        cursor.execute('SELECT COUNT(*) AS cnt FROM audit_log')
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
