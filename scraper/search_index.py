"""สร้างไฟล์ดัชนีค้นหา data/search.json สำหรับหน้าเว็บ (โหลดครั้งเดียว ค้นในเบราว์เซอร์)

โครงสร้าง (ย่อเพื่อลดขนาด)
  keys:   [[key, family, [aliases...]], ...]         ตารางมาตรฐาน อ้างด้วยลำดับ
  labs:   [{...ข้อมูลห้องปฏิบัติการ...}, ...]
  blocks: [[lab_index, field, product, rows, field_group], ...]
          หน่วยแสดงผล (ทดสอบ = สาขา+ผลิตภัณฑ์, สอบเทียบ = สาขา)
          field_group = ชื่อสาขาแบบย่อสำหรับตัวกรอง (ข้อความที่แสดงยังเป็นข้อความเดิมจากไฟล์)
  rows:   [parameter, cmc, method, std_refs, flags]
          std_refs: ลำดับใน keys (ค่าลบ ~i = มาตรฐานที่ถูกอ้างถึง ไม่ใช่วิธีหลัก)
"""
from __future__ import annotations

import re

LAB_FIELDS = ("id", "type", "name", "certificate_no", "accreditation_no", "province", "read_status",
              "flags", "scope_url", "extra_scope_urls", "detail_url", "scope_from", "scope_to",
              "same_accreditation_no", "stale", "stale_reason", "header_check", "counts")


# ชื่อสาขาที่ไฟล์เขียนเป็นภาษาอังกฤษอย่างเดียว -> ชื่อไทยที่ใช้ในไฟล์อื่น (เพื่อรวมกลุ่มในตัวกรองเท่านั้น)
_FIELD_EN = {
    "electrical": "ไฟฟ้า", "electricity": "ไฟฟ้า", "temperature": "อุณหภูมิ", "dimension": "มิติ",
    "humidity": "ความชื้น", "chemical": "เคมี", "mass": "มวล", "force": "แรง", "volume": "ปริมาตร",
    "volumn": "ปริมาตร", "pressure": "ความดัน", "flow": "การไหล",
    "agricultural and agricultural products": "เกษตรและผลิตภัณฑ์เกษตร",
}
UNSPECIFIED = "ไม่ระบุสาขา"


def field_group(field: str) -> str:
    """'สาขาโยธา (Civil field)' -> 'โยธา', '1.อุณหภูมิ (1. Temperature)' -> 'อุณหภูมิ'"""
    s = re.sub(r"\s+", " ", field or "").strip()
    head = re.sub(r"^\d+\s*\.?\s*", "", s.split("(")[0]).strip()
    head = re.sub(r"^สาขา\s*", "", head)
    m = re.match(r"[ก-๙\s-]+", head)
    th = re.sub(r"[\s-]+", "", m.group(0)) if m else ""
    if th:
        return th
    m = re.search(r"\(([^()]*)\)", s)
    en = m.group(1) if m else head
    en = re.sub(r"^\d+\s*\.?\s*", "", en).strip().rstrip(".")
    en = re.sub(r"\s*field$", "", en, flags=re.I).strip()
    if not en or en.lower() == "field of calibration":
        return UNSPECIFIED
    return _FIELD_EN.get(en.lower(), en)


def build(labs: list[dict], scopes: dict, meta: dict) -> dict:
    keys: list[list] = []
    key_idx: dict[str, int] = {}

    def ref(s: dict) -> int:
        k = s["key"]
        if k not in key_idx:
            key_idx[k] = len(keys)
            keys.append([k, s.get("family", ""), list(s.get("aliases", []))])
        i = key_idx[k]
        return i if s.get("role") == "หลัก" else ~i

    out_labs, blocks = [], []
    for li, lab in enumerate(labs):
        out_labs.append({k: lab[k] for k in LAB_FIELDS if lab.get(k) not in (None, "", [], {})})
        sc = scopes.get(lab["id"])
        if not sc:
            continue
        for b in sc["blocks"]:
            rows = []
            for r in b["rows"]:
                rows.append([r.get("parameter", ""), r.get("cmc", ""), r.get("method", ""),
                             [ref(s) for s in r.get("standards", [])], r.get("flags", [])])
            blocks.append([li, b.get("field", ""), b.get("product", ""), rows, field_group(b.get("field", ""))])
    return {
        "checked_at": meta.get("checked_at"),
        "parser_version": meta.get("parser_version"),
        "keys": keys,
        "labs": out_labs,
        "blocks": blocks,
    }
