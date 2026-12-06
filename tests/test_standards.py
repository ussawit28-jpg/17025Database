import pytest

from scraper.standards import extract
from scraper.thai_text import clean, search_form


def keys(text):
    return [(d["key"], d["role"]) for d in extract(text)]


@pytest.mark.parametrize("text,expected", [
    ("มอก. 369-2557 (TIS369-2557(2014))", [("TIS 369", "หลัก")]),
    ("มอก. 384 เล่ม 1 -2567 (TIS 384 Part 1-2567 (2024))", [("TIS 384-1", "หลัก")]),
    ("IEC 60076-1 Edition 3.0 2011-04", [("IEC 60076-1", "หลัก")]),
    ("- มอก. 20-2559 อ้างถึง ASTM E 415-17", [("TIS 20", "หลัก"), ("ASTM E415", "ถูกอ้างถึง")]),
    ("UN Regulation No.22 Rev.5-06 series", [("UN R22", "หลัก")]),
    ("FMVSS No.218 (TP-218-07)", [("FMVSS 218", "หลัก")]),
    ("OIML R111-1:2004", [("OIML R111-1", "หลัก")]),
    ("ISO 8655-6:2002", [("ISO 8655-6", "หลัก")]),
    ("EURAMET cg-15", [("EURAMET cg-15", "หลัก")]),
    ("Direct measurement with certified reference material (CRM)", []),
    ("IEC 60335-2-24:2010+A1:2012", [("IEC 60335-2-24", "หลัก")]),
    ("GB/T 2978-2008", [("GB/T 2978", "หลัก")]),
    ("JIS K 6251:2017", [("JIS K6251", "หลัก")]),
    ("DKD-R 6-1:2014", [("DKD-R 6-1", "หลัก")]),
])
def test_extract(text, expected):
    assert keys(text) == expected


def test_family():
    d = extract("IEC 60076-1 Edition 3.0 2011-04")[0]
    assert d["family"] == "IEC 60076"
    d = extract("มอก. 384 เล่ม 1 -2567")[0]
    assert d["family"] == "TIS 384"


def test_bullets_separate_reference_scope():
    t = "- ISO 1234 อ้างถึง\nASTM D 100-10\n- ISO 5678"
    assert keys(t) == [("ISO 1234", "หลัก"), ("ASTM D100", "ถูกอ้างถึง"), ("ISO 5678", "หลัก")]


@pytest.mark.parametrize("raw,fixed", [
    ("ก าหนด", "กำหนด"), ("จํากัด", "จำกัด"), ("น ้า", "น้ำ"), ("สวน", "ส่วน"),
])
def test_thai_clean(raw, fixed):
    assert clean(raw) == fixed


def test_search_form():
    assert search_form("IEC 60076-1") == search_form("iec60076 1") == "iec600761"


def test_lab_code_before_reference_is_inhouse():
    t = "- WI-EIE-WW-03 based on\nStandard Methods for the\nExamination of Water and\nWastewater, APHA, AWWA,\nWEF, 24th edition 2023,\npart 5220B"
    assert keys(t) == [("IN-HOUSE WI-EIE-WW-03", "หลัก"), ("APHA 5220B", "ถูกอ้างถึง")]


def test_old_iec_number_alias():
    d = extract("IEC 227-2:1979/AMD2:1995")[0]
    assert d["key"] == "IEC 227-2" and "IEC 60227-2" in d["aliases"]


# รูปแบบที่พบจากการตรวจทานแบบอิสระ (ระยะ 1.5)
@pytest.mark.parametrize("text,expected", [
    ("- MS ISO 6892-1:2017", [("MS ISO 6892-1", "หลัก")]),
    ("- AS/NZS IEC 62552.1 : 2018", [("AS/NZS IEC 62552.1", "หลัก")]),
    ("- UNE EN 14511-1 : 2019", [("UNE EN 14511-1", "หลัก")]),
    ("- ETSI EN 300 328 V1.8.1", [("ETSI 300 328", "หลัก")]),
    ("- ASME IX : 2010 Edition", [("ASME BPVC IX", "หลัก")]),
    ("ASME BPVC Section IX : 2021", [("ASME BPVC IX", "หลัก")]),
    ("- ASME VIII Division 1 : 2007", [("ASME BPVC VIII Div 1", "หลัก")]),
    ("- ASME section II Part A - SA370", [("ASME SA-370", "หลัก")]),
    ("ABS Part 2 : 2016", [("ABS Part 2", "หลัก")]),
    ("- BUREAU VERITAS NR 216 DT", [("BV NR216", "หลัก")]),
    ("- Lloyd’s Register : 2013", [("Lloyd's Register", "หลัก")]),
    ("- Class NK Part K Chapter 2", [("ClassNK Part K", "หลัก")]),
    ("- Norsok Standard M-601 : 2016", [("NORSOK M-601", "หลัก")]),
    ("PEA spec no. R-167/2542", [("PEA R-167", "หลัก")]),
    ("ANSI C 37.32 (2002)", [("ANSI C37.32", "หลัก")]),
    ("- ANSI/IES LM-79-19", [("IES LM-79", "หลัก")]),
    ("- IPC-TM-650 method number 2.6.8 Rev. E", [("IPC-TM-650 2.6.8", "หลัก")]),
    ("- Directive 84/500/EEC", [("EU Directive 84/500/EEC", "หลัก")]),
    ("- Regulation (EU) No 10/2011", [("EU Regulation 10/2011", "หลัก")]),
    ("WI7.2-02 based on\nIEC 61284-1997", [("IN-HOUSE WI7.2-02", "หลัก"), ("IEC 61284", "ถูกอ้างถึง")]),
    ("IP 68 rating", []),
    ("ABS plastic", []),
])
def test_extract_more(text, expected):
    assert keys(text) == expected


def test_national_adoption_alias():
    d = extract("- MS IEC 60335-1 : 2015")[0]
    assert d["family"] == "IEC 60335" and d["aliases"] == ["IEC 60335-1"]


def test_inhouse_rules():
    # วิธีภายในอย่างเดียว ไม่นับเป็นมาตรฐาน
    assert keys("In-house method : WI-LAB-01") == []
    assert keys("วิธีภายใน") == []
    # วิธีภายในที่อ้างถึงมาตรฐาน: เก็บทั้งรหัสวิธีและมาตรฐานที่อ้างถึง (ค้นด้วยมาตรฐานแล้วพบแถวนี้)
    assert keys("WI-LAB08 based on IEC 61284") == [("IN-HOUSE WI-LAB08", "หลัก"), ("IEC 61284", "ถูกอ้างถึง")]
    assert keys("In house method : WL2206\nbase on JIS G 1253 : 2002") == [
        ("IN-HOUSE WL2206", "หลัก"), ("JIS G1253", "ถูกอ้างถึง")]
