"""อ่านขอบข่ายจากไฟล์ .docx (ใช้เป็นเฉลยสำหรับวัดความแม่นยำของตัวอ่าน PDF)

ข้อควรระวังที่ทราบ:
- ข้อมูลหัวกระดาษ (เลขใบรับรอง ฉบับที่ วันที่) อยู่ใน header XML ของแต่ละ section
- บาง section มีค่าแม่แบบค้าง เช่น "21LBxxxx" -> ข้าม
- มีอักษร PUA เช่น "ส\\uF70Aวน" -> clean() แปลงให้
- ตาราง 3 คอลัมน์ มีเซลล์ผสาน (python-docx คืนเซลล์เดียวกันซ้ำ) -> ตัดซ้ำตาม id ของ XML
"""
from __future__ import annotations

import re

import docx
from docx.oxml.ns import qn

from . import standards
from .scope_pdf import CONT_RE, FIELD_ROW_RE, HEAD_FIELD, HEAD_METHOD, HEADER_PATTERNS
from .thai_text import THAI_DIGITS, clean


def _xml_text(el) -> str:
    """ข้อความของ element (ย่อหน้าละบรรทัด)"""
    paras = []
    for p in el.iter(qn("w:p")):
        t = []
        for node in p.iter():
            if node.tag == qn("w:t"):
                t.append(node.text or "")
            elif node.tag in (qn("w:tab"),):
                t.append(" ")
            elif node.tag in (qn("w:br"), qn("w:cr")):
                t.append("\n")
            elif node.tag == qn("w:sym"):
                pass
        paras.append("".join(t))
    return clean("\n".join(paras))


def read_header(d) -> dict:
    texts = []
    for sec in d.sections:
        for hdr in (sec.first_page_header, sec.header):
            try:
                if hdr is not None and not hdr.is_linked_to_previous or hdr is sec.header:
                    texts.append(_xml_text(hdr._element))
            except Exception:  # noqa: BLE001
                continue
    # ข้อความในเนื้อเอกสารก่อนตาราง (บางไฟล์ใส่หัวไว้ในเนื้อ)
    body_pre = []
    for el in d.element.body.iterchildren():
        if el.tag == qn("w:tbl"):
            break
        body_pre.append(_xml_text(el))
    texts.append("\n".join(body_pre))
    out: dict = {}
    for k, p in HEADER_PATTERNS.items():
        for txt in texts:
            for m in re.finditer(p, txt):
                v = re.sub(r"\s+", " ", m.group(1)).strip().translate(THAI_DIGITS)
                if k == "certificate_no":
                    v = v.replace(" ", "")
                    if "x" in v.lower():
                        continue  # ค่าแม่แบบค้าง
                if "xx" in v.lower():
                    continue
                if k == "accreditation_no":
                    v = v.zfill(4)
                if k == "issue_no":
                    v = str(int(v))
                out.setdefault(k, v)
    # เลขใบรับรองรูปแบบไม่มีขีด เช่น 21LB0001
    if "certificate_no" not in out:
        for txt in texts:
            m = re.search(r"\b(\d{2})\s*-?\s*LB\s*(\d{4})\b", txt.translate(THAI_DIGITS))
            if m:
                out["certificate_no"] = f"{m.group(1)}-LB{m.group(2)}"
                break
    return out


def _table_rows(tbl) -> list[list[str]]:
    rows = []
    for tr in tbl.iterchildren(qn("w:tr")):
        cells = []
        for tc in tr.iterchildren(qn("w:tc")):
            tcpr = tc.find(qn("w:tcPr"))
            span = 1
            vmerge_cont = False
            if tcpr is not None:
                gs = tcpr.find(qn("w:gridSpan"))
                if gs is not None:
                    span = int(gs.get(qn("w:val")))
                vm = tcpr.find(qn("w:vMerge"))
                if vm is not None and vm.get(qn("w:val")) in (None, "continue"):
                    vmerge_cont = True
            txt = "" if vmerge_cont else _xml_text(tc)
            cells.append(txt)
            for _ in range(span - 1):
                cells.append(None)  # ส่วนที่ผสานแนวนอน
        rows.append(cells)
    return rows


def read_docx(path: str) -> dict:
    d = docx.Document(path)
    header = read_header(d)
    items = []
    field_name = ""
    product = ""
    header_seen = False
    for tbl in d.element.body.iter(qn("w:tbl")):
        for cells in _table_rows(tbl):
            vals = [c for c in cells if c is not None]
            joined = " ".join(vals)
            if HEAD_FIELD.search(joined) and HEAD_METHOD.search(joined):
                header_seen = True
                continue
            if not header_seen:
                continue
            if len(vals) == 1 or (vals and all(not v for v in vals[1:])):
                if FIELD_ROW_RE.match(vals[0]):
                    field_name = vals[0].replace("\n", " ")
                    product = ""
                    continue
            if len(vals) < 3:
                if any(v.strip() for v in vals):
                    items.append({"field": field_name, "product": product, "parameter": "",
                                  "method": "", "odd": vals})
                continue
            first = CONT_RE.sub(" ", vals[0]).strip()
            if first:
                product = first
            method = vals[-1]
            if not (first or vals[1].strip() or method.strip()):
                continue
            items.append({
                "field": field_name,
                "product": product,
                "parameter": vals[1],
                "method": method,
                "standards": standards.extract(method) if method else [],
            })
    return {"header": header, "rows": items}
