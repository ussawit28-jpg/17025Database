"""ชื่อห้องปฏิบัติการจากหัวกระดาษไฟล์ขอบข่าย และการเทียบกับชื่อบนเว็บ"""
from scraper.scope_pdf import lab_name
from scraper.update import header_check, name_match


def test_name_same_line_with_english_below():
    lines = ["ใบรับรองเลขที่ 25-LB0031", "ชื่อห้องปฏิบัติการ บริษัท การบินไทย จำกัด (มหาชน)",
             "(Laboratory Name) (Thai Airways International Public Company Limited)",
             "หมายเลขการรับรองที่ สอบเทียบ 0003"]
    assert lab_name(lines) == "บริษัท การบินไทย จำกัด (มหาชน)"


def test_name_continues_after_label_line():
    lines = ["ชื่อห้องปฏิบัติการ การประปาส่วนภูมิภาคเขต 7 กองระบบผลิตและควบคุมคุณภาพน้ำ",
             "(Laboratory Name) งานควบคุมคุณภาพน้ำ 3",
             "(Provincial Waterworks Authority Regional Office 7, Water Production and Quality Control Division,",
             "หมายเลขการรับรองที่ ทดสอบ 0453"]
    assert lab_name(lines) == "การประปาส่วนภูมิภาคเขต 7 กองระบบผลิตและควบคุมคุณภาพน้ำ งานควบคุมคุณภาพน้ำ 3"


def test_name_on_line_before_label():
    lines = ["(Certification no. 22-LB0108)", "บริษัท โคเซอิชะ จำกัด", "ชื่อห้องปฏิบัติการ (Kohseisha Co.,Ltd. )",
             "(Laboratory Name)", "สอบเทียบ 0418", "หมายเลขการรับรองที่ (Calibration 0418)"]
    assert lab_name(lines) == "บริษัท โคเซอิชะ จำกัด"


def test_name_stops_at_address():
    lines = ["ชื่อห้องปฏิบัติการ บริษัท อินทรอนิคส์ จำกัด ที่อยู่ เลขที่ 222 หมู่ที่ 13", "หมายเลขการรับรองที่ ทดสอบ 0676"]
    assert lab_name(lines) == "บริษัท อินทรอนิคส์ จำกัด"


def test_name_unreadable_is_none():
    assert lab_name(["ใบรับรองเลขที่ 22-LB0001", "หมายเลขการรับรองที่ ทดสอบ 0001"]) is None


def test_name_match_categories():
    assert name_match("บริษัท ลินเด้ (ประเทศไทย) จํากัด (มหาชน)", "บริษัท ลินเด้ (ประเทศไทย) จำกัด (มหาชน)") == "same"
    assert name_match("ศูนย์วิทยาศาสตร์การแพทย์ที่ 12/1 ตรัง", "ศูนย์วิทยาศาสตร์การแพทย์ที่ ๑๒/๑ ตรัง") == "same"
    assert name_match("บริษัท เทสติ้ง เซอรวิส เอเชีย จำกัด", "บริษัท เทสติ้ง เซอร์วิส เอเชีย จำกัด") == "minor"
    assert name_match("การไฟฟ้านครหลวง ฝ่ายวิจัยและนวัตกรรมระบบไฟฟ้า", "การไฟฟ้านครหลวง") == "minor"
    # ห้องคนละห้องในหน่วยงานเดียวกัน ต้องเป็น "ไม่ตรงกัน" ไม่ใช่ต่างเล็กน้อย
    assert name_match("สถาบันวิจัยวิทยาศาสตร์และเทคโนโลยีแห่งประเทศไทย ศูนย์ทดสอบและมาตรวิทยา ห้องปฏิบัติการชีวเคมีและจุลชีววิทยา",
                      "สถาบันวิจัยวิทยาศาสตร์และเทคโนโลยีแห่งประเทศไทย ศูนย์ทดสอบและมาตรวิทยา ห้องปฏิบัติการเคมีวิเคราะห์") == "diff"
    assert name_match("บริษัท ไทยโพลิเอททีลีน จำกัด", "บริษัท ทองเสียง จำกัด") == "diff"
    assert name_match(None, "บริษัท ก จำกัด") == "unread"


def test_header_check_name_flag_and_old_parser():
    lab = {"name": "บริษัท ทองเสียง จำกัด", "accreditation_no": "0483", "certificate_no": "22-LB0001"}
    info, flags = header_check(lab, {"certificate_no": "22-LB0001", "accreditation_no": "0483",
                                     "lab_name": "บริษัท ไทยโพลิเอททีลีน จำกัด", "valid_to": "1 มกราคม พ.ศ. 2572"})
    assert info["name_match"] == "diff" and info["pdf_valid_to"] == "1 มกราคม พ.ศ. 2572"
    assert any("ไม่ตรงกับเว็บ" in f and "ไทยโพลิเอททีลีน" in f for f in flags)
    info, flags = header_check(lab, {"certificate_no": "22-LB0001", "accreditation_no": "0483"})  # ตัวอ่านรุ่นก่อน
    assert "name_match" not in info and not flags
