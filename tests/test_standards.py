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
