from datetime import datetime

from scraper.mandatory import tis_number, tis_part
from scraper.section5 import build_matcher, norm_name, norm_tis, parse_expiry, province_only


def test_norm_tis_forms_found_in_tisi_files():
    cases = {
        "1001-2533": ("1001", None),
        "2623 ล.2(1)-2560": ("2623", "2.1"),
        "384 เล่ม 1-2567    (ต่อ)": ("384", "1"),
        "2395 เล่ม 10 : 2558": ("2395", "10"),
        "2380-เล่ม 2 (75)-2552": ("2380", "2.75"),
        "(มอก.285 เล่ม 23-2559)": ("285", "23"),
        "61851 ล.24-2560": ("61851", "24"),
    }
    for raw, want in cases.items():
        t = norm_tis(raw)
        assert (tis_number(t), tis_part(t)) == want, raw


def test_parse_expiry():
    assert parse_expiry("แต่งตั้งตาม ISO 17025")["kind"] == "iso17025"
    assert parse_expiry("ไม่หมดอายุตามหลักเกณฑ์เก่า ")["kind"] == "old"
    assert parse_expiry("วันที่ 7 กรกฎาคม 2567") == {"kind": "date", "date": "2024-07-07", "raw": "วันที่ 7 กรกฎาคม 2567"}
    assert parse_expiry("8 กุมภาพันธ์ 2570")["date"] == "2027-02-08"
    assert parse_expiry(datetime(2567, 7, 7))["date"] == "2024-07-07"
    assert parse_expiry(None)["kind"] == "blank"


def test_norm_name_equivalent_spellings_only():
    assert norm_name("บริษัท เน็กซ์ วิกเกอร์ จํากัด") == norm_name("บริษัท เน็กซ์ วิกเกอร์ จำกัด")
    assert norm_name("บ. ศูนย์วิจัยโลหะวิทยา แอลพีเอ็น (ประเทศไทย)") == norm_name("บริษัท ศูนย์วิจัยโลหะวิทยา แอลพีเอ็น (ประเทศไทย) จำกัด")
    assert norm_name("กรมวิทยาศาสตร์บริการ โดยกองวัสดุวิศวกรรม") == norm_name("กรมวิทยาศาสตร์บริการ กองวัสดุวิศวกรรม")
    assert norm_name("บริษัท ก จำกัด สาขา 1") != norm_name("บริษัท ก จำกัด สาขา 2")


def test_matcher_exact_ambiguous_near():
    labs = [
        {"id": 1, "type": "testing", "name": "กรมวิทยาศาสตร์บริการ กองวัสดุวิศวกรรม"},
        {"id": 2, "type": "testing", "name": "กรมวิทยาศาสตร์บริการ ศูนย์อ้างอิงเคมี"},
        {"id": 3, "type": "testing", "name": "บริษัท ไทยคูน เวิลด์ไวด์ กรุ๊ป (ประเทศไทย) จำกัด (มหาชน)"},
        {"id": 4, "type": "calibration", "name": "บริษัท สอบเทียบ จำกัด"},
    ]
    m = build_matcher(labs)
    assert m("กรมวิทยาศาสตร์บริการ", "โดยกองวัสดุวิศวกรรม") == {"kind": "exact", "ids": [1], "near": []}
    amb = m("กรมวิทยาศาสตร์บริการ", "")  # หน่วยงานใหญ่ไม่ระบุศูนย์ -> ระบุห้องไม่ได้
    assert amb["kind"] == "ambiguous" and sorted(amb["ids"]) == [1, 2]
    near = m("บริษัท ไทยคูณ เวิล์ดไวด์ กรุ๊ป (ประเทศไทย) จำกัด", "")  # สะกดต่าง -> ไม่นับ แต่เสนอชื่อใกล้เคียง
    assert near["kind"] == "none" and near["near"][0]["id"] == 3
    assert m("บริษัท สอบเทียบ จำกัด", "")["kind"] == "calib_only"


def test_province_only_drops_address():
    assert province_only("นนทบุรี") == "นนทบุรี"
    assert province_only("ถนนติวานนท์ ตำบลตลาดขวัญ อำเภอเมืองนนทบุรี จังหวัดนนทบุรี") == "นนทบุรี"
    assert province_only("ถนนพระรามที่ 6 แขวงทุ่งพญาไท เขตราชเทวี กรุงเทพฯ") == "กรุงเทพมหานคร"
    assert province_only("668 ถนนสุขุมวิท") == ""
