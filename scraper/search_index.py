"""สร้างไฟล์ดัชนีค้นหา data/search.json สำหรับหน้าเว็บ (โหลดครั้งเดียว ค้นในเบราว์เซอร์)

โครงสร้าง (ย่อเพื่อลดขนาด)
  keys:   [[key, family, [aliases...]], ...]         ตารางมาตรฐาน อ้างด้วยลำดับ
  labs:   [{...ข้อมูลห้องปฏิบัติการ...}, ...]
  blocks: [[lab_index, field, product, rows], ...]   หน่วยแสดงผล (ทดสอบ = สาขา+ผลิตภัณฑ์, สอบเทียบ = สาขา)
  rows:   [parameter, cmc, method, std_refs, flags]
          std_refs: ลำดับใน keys (ค่าลบ ~i = มาตรฐานที่ถูกอ้างถึง ไม่ใช่วิธีหลัก)
"""
from __future__ import annotations

LAB_FIELDS = ("id", "type", "name", "certificate_no", "accreditation_no", "province", "read_status",
              "flags", "scope_url", "extra_scope_urls", "detail_url", "scope_from", "scope_to",
              "same_accreditation_no", "stale", "stale_reason", "header_check", "counts")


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
            blocks.append([li, b.get("field", ""), b.get("product", ""), rows])
    return {
        "checked_at": meta.get("checked_at"),
        "parser_version": meta.get("parser_version"),
        "keys": keys,
        "labs": out_labs,
        "blocks": blocks,
    }
