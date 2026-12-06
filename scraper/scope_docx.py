"""อ่านขอบข่ายจากไฟล์ .docx (ใช้เป็นเฉลยสำหรับวัดความแม่นยำของตัวอ่าน PDF)

ข้อควรระวังที่ทราบ:
- ข้อมูลหัวกระดาษ (เลขใบรับรอง ฉบับที่ วันที่) อยู่ใน header XML ของแต่ละ section
- บาง section มีค่าแม่แบบค้าง เช่น "21LBxxxx" -> ข้าม
- มีอักษร PUA เช่น "ส\\uF70Aวน" -> clean() แปลงให้
- บางไฟล์มีข้อความซ่อน (w:vanish ขีดฆ่า) ของฉบับเก่า -> ไม่นับ เพราะไม่ปรากฏใน PDF
- ตาราง 3 คอลัมน์ มีเซลล์ผสาน (python-docx คืนเซลล์เดียวกันซ้ำ) -> ตัดซ้ำตาม id ของ XML
"""
from __future__ import annotations

import re

import docx
from docx.oxml.ns import qn

from . import standards
from .scope_pdf import (CONT_RE, FIELD_EN_LINE_RE, FIELD_ROW_RE, HEAD_FIELD, HEAD_METHOD, HEADER_PATTERNS,
                        ITEM_NO_RE, continues_previous, is_numbered_doc, strip_cont)
from .thai_text import THAI_DIGITS, clean


def _hidden(run) -> bool:
    """run ที่ไม่แสดงในเอกสารพิมพ์: ข้อความซ่อน (w:vanish) หรือถูกลบแบบติดตามการแก้ไข (w:del)"""
    rpr = run.find(qn("w:rPr"))
    if rpr is not None:
        v = rpr.find(qn("w:vanish"))
        if v is not None and v.get(qn("w:val")) not in ("0", "false", "off"):
            return True
    parent = run.getparent()
    while parent is not None and parent.tag != qn("w:p"):
        if parent.tag in (qn("w:del"), qn("w:moveFrom")):
            return True
        parent = parent.getparent()
    return False


def _xml_text(el) -> str:
    """ข้อความที่แสดงจริงของ element (ย่อหน้าละบรรทัด) ข้ามข้อความซ่อนและข้อความที่ถูกลบ"""
    paras = []
    for p in el.iter(qn("w:p")):
        t = []
        any_run = hidden_only = False
        for r in p.iter(qn("w:r")):
            if _hidden(r):
                hidden_only = hidden_only or not any_run
                continue
            any_run = True
            hidden_only = False
            for node in r.iter():
                if node.tag == qn("w:t"):
                    t.append(node.text or "")
                elif node.tag == qn("w:tab"):
                    t.append(" ")
                elif node.tag in (qn("w:br"), qn("w:cr")):
                    t.append("\n")
        if hidden_only and not any_run:
            continue  # ทั้งย่อหน้าเป็นข้อความซ่อน ไม่นับเป็นบรรทัด
        paras.append("".join(t))
    return clean("\n".join(paras))


def read_header(d) -> dict:
    # หัวกระดาษหลักก่อน; หัวกระดาษหน้าแรกใช้เฉพาะ section ที่ตั้ง "หน้าแรกต่างกัน" ไว้จริง
    # (บางไฟล์มีหัวกระดาษหน้าแรกของฉบับเก่าค้างอยู่แต่ไม่แสดงผล)
    texts = []
    for sec in d.sections:
        try:
            texts.append(_xml_text(sec.header._element))
        except Exception:  # noqa: BLE001
            pass
    for sec in d.sections:
        try:
            if sec.different_first_page_header_footer:
                texts.append(_xml_text(sec.first_page_header._element))
        except Exception:  # noqa: BLE001
            pass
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


def _body_rows(d) -> list[list[str]]:
    """แถวข้อมูลของทุกตาราง (หลังแถวหัวตาราง) [] = แถวหัวตาราง/สาขา (ตัดความต่อเนื่อง)"""
    out = []
    header_seen = False
    for tbl in d.element.body.iter(qn("w:tbl")):
        for cells in _table_rows(tbl):
            vals = [c for c in cells if c is not None]
            joined = " ".join(vals)
            if HEAD_FIELD.search(joined) and HEAD_METHOD.search(joined):
                header_seen = True
                out.append([])
                continue
            if header_seen:
                out.append(vals)
    return out


def read_docx(path: str) -> dict:
    d = docx.Document(path)
    header = read_header(d)
    firsts = []
    prev = False
    for vals in _body_rows(d):
        if not vals or (vals and FIELD_ROW_RE.match(vals[0])):
            prev = False
            continue
        t = "\n".join(ln for ln in vals[0].split("\n") if not FIELD_EN_LINE_RE.match(ln)).strip()
        firsts.append((t, prev))
        prev = bool(t)
    numbered_doc = is_numbered_doc(firsts)
    items = []
    field_name = ""
    product = ""
    header_seen = False
    block: list[dict] = []
    prev_had_first = False
    for tbl in d.element.body.iter(qn("w:tbl")):
        for cells in _table_rows(tbl):
            vals = [c for c in cells if c is not None]
            joined = " ".join(vals)
            if HEAD_FIELD.search(joined) and HEAD_METHOD.search(joined):
                header_seen = True
                prev_had_first = False
                continue
            if not header_seen:
                continue
            if len(vals) == 1 or (vals and all(not v for v in vals[1:])):
                if FIELD_ROW_RE.match(vals[0]):
                    field_name = vals[0].replace("\n", " ")
                    product = ""
                    prev_had_first = False
                    continue
            if len(vals) < 3:
                if any(v.strip() for v in vals):
                    items.append({"field": field_name, "product": product, "parameter": "",
                                  "method": "", "odd": vals})
                continue
            lead = vals[0].split("\n")
            while lead and FIELD_EN_LINE_RE.match(lead[0]):
                lead = lead[1:]
            raw_first = "\n".join(lead)
            first = strip_cont(raw_first)
            if first and product and not ITEM_NO_RE.match(first) and continues_previous(product, raw_first, prev_had_first, numbered_doc):
                # ชื่อผลิตภัณฑ์ยาวต่อหลายแถว (บางไฟล์พิมพ์บรรทัดละแถว)
                product = f"{product}\n{first}"
                for it in block:
                    it["product"] = product
            elif first:
                product = first
                block = []
            prev_had_first = bool(first)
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
            block.append(items[-1])
    return {"header": header, "rows": items}
