import docx
from docx.oxml import OxmlElement
from docx.oxml.ns import qn

from scraper.scope_docx import read_docx


def _merge_vertical(cell, start):
    tcPr = cell._tc.get_or_add_tcPr()
    vm = OxmlElement("w:vMerge")
    if start:
        vm.set(qn("w:val"), "restart")
    tcPr.append(vm)


def test_read_docx(tmp_path):
    d = docx.Document()
    hdr = d.sections[0].header
    hdr.paragraphs[0].text = "ใบรับรองเลขที่ 23-LB0108\nหมายเลขการรับรองที่ ทดสอบ 0487\nฉบับที่ 04 ออกให้ตั้งแต่วันที่ 28 พฤศจิกายน พ.ศ. 2566 ถึงวันที่ 11 ตุลาคม พ.ศ. 2571"
    t = d.add_table(rows=5, cols=3)
    t.cell(0, 0).text, t.cell(0, 1).text, t.cell(0, 2).text = "สาขาการทดสอบ", "รายการทดสอบ", "วิธีทดสอบ"
    a = t.cell(1, 0).merge(t.cell(1, 2))
    a.text = "สาขายานยนต์ (Automotive field)"
    t.cell(2, 0).text = "1. หมวกนิรภัย"
    t.cell(2, 1).text = "- มวล"
    t.cell(2, 2).text = "- มอก. 369-2557\n(TIS369-2557(2014))"
    t.cell(3, 1).text = "- Impact"
    t.cell(3, 2).text = "- UN Regulation No.22 Rev.5-06 series"
    _merge_vertical(t.cell(2, 0), True)
    _merge_vertical(t.cell(3, 0), False)
    t.cell(4, 0).text = "2. สวนประกอบ"
    t.cell(4, 1).text = "- ทดสอบ"
    t.cell(4, 2).text = "- มอก. 20-2559 อ้างถึง ASTM E 415-17"
    p = tmp_path / "x.docx"
    d.save(p)
    r = read_docx(str(p))
    assert r["header"]["certificate_no"] == "23-LB0108"
    assert r["header"]["issue_no"] == "4"
    rows = r["rows"]
    assert len(rows) == 3
    assert rows[0]["field"] == "สาขายานยนต์ (Automotive field)"
    assert rows[1]["product"] == "1. หมวกนิรภัย"          # vMerge ต่อเนื่อง ใช้ค่าก่อนหน้า
    assert [s["key"] for s in rows[1]["standards"]] == ["UN R22"]
    assert rows[2]["product"] == "2. ส่วนประกอบ"
    assert [(s["key"], s["role"]) for s in rows[2]["standards"]] == [("TIS 20", "หลัก"), ("ASTM E415", "ถูกอ้างถึง")]
