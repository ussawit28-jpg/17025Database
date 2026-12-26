"""อัปเดตข้อมูลขอบข่ายห้องปฏิบัติการจากเว็บไซต์ สมอ. (รันทุกคืนบน GitHub Actions)

ใช้:  python -m scraper.update [--data data] [--pdf-cache .cache/pdfs] [--workers N] [--limit N]

ลำดับงาน
1. ตรวจ robots.txt แล้วดึงรายชื่อ (คำขอเดียว) และหน้ารายละเอียดของทุกห้องปฏิบัติการทดสอบ/สอบเทียบ
2. ดาวน์โหลด PDF ขอบข่ายเฉพาะไฟล์ใหม่หรือเปลี่ยน (ชื่อไฟล์บนเว็บมีวันเวลาที่อัปโหลด จึงเทียบด้วย URL)
   ไฟล์ที่ URL เดิมและตัวอ่านรุ่นเดิม ใช้ผลอ่านครั้งก่อนจาก data/ โดยไม่ดาวน์โหลด
3. อ่าน PDF แล้วเขียน data/ ใหม่ทั้งชุดแบบสลับโฟลเดอร์ (ไม่มีสถานะเขียนค้างครึ่งทาง)

ความปลอดภัยของข้อมูล
- ดึงรายชื่อไม่ได้ / โครงสร้างหน้าเว็บเปลี่ยน / ล้มเหลวเกินเกณฑ์ / จำนวนลดผิดปกติ -> ไม่เขียนอะไรเลย ออกด้วยรหัส 1
- ล้มเหลวบางห้อง -> เก็บข้อมูลดีล่าสุดของห้องนั้นไว้ (ติดธง stale) เขียนข้อมูลส่วนอื่น แล้วออกด้วยรหัส 2
  (workflow จะ commit ข้อมูลแล้วแสดงสถานะล้มเหลวเพื่อแจ้งเตือน)
- ไม่เก็บ PDF ใน repo (เก็บใน cache ของ Actions เท่านั้น) และไม่เก็บข้อมูลบุคคลที่ติดต่อ
"""
from __future__ import annotations

import argparse
import difflib
import hashlib
import json
import os
import re
import shutil
import sys
import time
import urllib.robotparser
from concurrent.futures import ProcessPoolExecutor
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlsplit

from . import search_index, tisi
from .scope_pdf import STATUS_FAIL, STATUS_IMAGE, read_scope
from .thai_text import THAI_DIGITS

ROOT = Path(__file__).resolve().parent
PARSER_FILES = ["scope_pdf.py", "standards.py", "thai_text.py"]
# เพิ่มเลขนี้เมื่อแก้ to_blocks/build_scope (รูปแบบไฟล์ขอบข่าย) เพื่อให้อ่านใหม่ทั้งชุด
SCOPE_FORMAT = 1

STATUS_NO_LINK = "ไม่มีลิงก์ขอบข่ายบนเว็บ"
STATUS_DOWNLOAD_FAIL = "ดาวน์โหลดไม่ได้"
STATUS_NOT_PDF = "ไฟล์ที่ลิงก์ไม่ใช่ PDF"
STATUS_DETAIL_FAIL = "เปิดหน้ารายละเอียดไม่ได้"

# เกณฑ์หยุดทั้งหมด (ไม่เขียนข้อมูล)
MAX_FAIL_RATIO = 0.2       # ล้มเหลวเกิน 20% ของห้องปฏิบัติการ
MAX_STRUCTURE_ERRORS = 5   # หน้ารายละเอียดโครงสร้างผิดปกติเกิน 5 หน้า
MIN_COUNT_RATIO = 0.8      # จำนวนห้องปฏิบัติการลดลงเหลือน้อยกว่า 80% ของครั้งก่อน

# ตัวกรองข้อมูลติดต่อ (ป้องกันไว้ แม้ปัจจุบันไม่พบในข้อมูล)
_EMAIL = re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+")
_PHONE = re.compile(
    r"(?:(?:โทร(?:ศัพท์|สาร)?|Tel|Fax|แฟกซ์|มือถือ|Mobile)\.?\s*[:：]?\s*)?"
    r"(?:\+66[\s-]?\d[\d\s-]{7,11}\d|\b0[2-9]\d?[\s-]\d{3}[\s-]\d{3,4}\b|\b0[689]\d{8}\b)",
    re.I,
)
REDACTED = "[ตัดข้อมูลติดต่อออก]"


class Fatal(RuntimeError):
    """หยุดโดยไม่เขียนข้อมูล"""


def parser_version() -> str:
    h = hashlib.sha256(f"format{SCOPE_FORMAT}".encode())
    for f in PARSER_FILES:
        h.update((ROOT / f).read_bytes())
    return h.hexdigest()[:12]


_NO_SCRUB = {"url", "stable_url", "scope_url", "detail_url", "cert_urls", "extra_scope_urls", "sha256"}


def scrub(value, hits: list):
    """ตัดอีเมล/เบอร์โทรออกจากข้อความทุกช่อง (ซ้อนใน dict/list ได้) ยกเว้นลิงก์"""
    if isinstance(value, str):
        new = _PHONE.sub(REDACTED, _EMAIL.sub(REDACTED, value))
        if new != value:
            hits.append(value[:60])
        return new
    if isinstance(value, list):
        return [scrub(v, hits) for v in value]
    if isinstance(value, dict):
        return {k: (v if k in _NO_SCRUB else scrub(v, hits)) for k, v in value.items()}
    return value


# ---------------------------------------------------------------- robots.txt

class Robots:
    def __init__(self, client: tisi.Client):
        self.client = client
        self.cache: dict[str, urllib.robotparser.RobotFileParser | bool] = {}

    def allowed(self, url: str) -> bool:
        host = urlsplit(url).netloc
        if host not in self.cache:
            rp = urllib.robotparser.RobotFileParser()
            try:
                r = self.client.raw_get(f"https://{host}/robots.txt")
            except Exception as e:  # noqa: BLE001
                raise tisi.FetchError(f"อ่าน robots.txt ของ {host} ไม่ได้: {e}") from e
            if r.status_code == 200 and "text/plain" in r.headers.get("content-type", ""):
                rp.parse(r.text.splitlines())
                self.cache[host] = rp
            elif r.status_code in (401, 403):
                self.cache[host] = False      # ตามมาตรฐาน: ห้ามทั้งหมด
            elif r.status_code < 500:
                self.cache[host] = True       # ไม่มี robots.txt: อนุญาต
            else:
                raise tisi.FetchError(f"robots.txt ของ {host} ตอบ HTTP {r.status_code}")
        v = self.cache[host]
        if isinstance(v, bool):
            return v
        return v.can_fetch(tisi.USER_AGENT, url)


# ---------------------------------------------------------------- ข้อมูลครั้งก่อน

def scope_filename(lab: dict) -> str:
    return f"scopes/{lab['type']}-{lab['accreditation_no'] or 'xxxx'}-{lab['id']}.json"


def load_previous(data_dir: Path) -> tuple[dict, dict, dict]:
    labs, scopes, meta = {}, {}, {}
    if (data_dir / "labs.json").exists():
        for lab in json.loads((data_dir / "labs.json").read_text(encoding="utf-8")):
            labs[lab["id"]] = lab
            if lab.get("scope_file") and (data_dir / lab["scope_file"]).exists():
                scopes[lab["id"]] = json.loads((data_dir / lab["scope_file"]).read_text(encoding="utf-8"))
    if (data_dir / "meta.json").exists():
        meta = json.loads((data_dir / "meta.json").read_text(encoding="utf-8"))
    return labs, scopes, meta


# ---------------------------------------------------------------- จัดรูปผลอ่าน

def _merge_standards(rows: list[dict]) -> list[dict]:
    out: dict[str, dict] = {}
    for r in rows:
        for s in r.get("standards", []):
            prev = out.get(s["key"])
            if prev is None:
                out[s["key"]] = {k: s[k] for k in ("key", "family", "role", "aliases") if k in s}
            elif prev["role"] != s["role"] and s["role"] == "หลัก":
                prev["role"] = "หลัก"
    return list(out.values())


def to_blocks(rows: list[dict], kind: str) -> list[dict]:
    """จัดแถวย่อยเป็นกลุ่ม: ทดสอบ = สาขา + ผลิตภัณฑ์, สอบเทียบ = สาขาการสอบเทียบ
    เก็บแถวย่อยไว้ครบสำหรับแสดงผล (ข้อความแต่ละกลุ่มไม่ถูกแยกไปจับคู่ทีละบรรทัด)"""
    blocks: list[dict] = []
    for r in rows:
        key = (r.get("field", ""), r.get("product", "")) if kind != "calibration" else (r.get("field", ""),)
        if not blocks or blocks[-1]["_k"] != key:
            b = {"_k": key, "field": r.get("field", "")}
            if kind != "calibration":
                b["product"] = r.get("product", "")
            b["page"] = r.get("page")
            b["rows"] = []
            blocks.append(b)
        row = {k: r[k] for k in ("page", "parameter", "cmc", "method", "lines", "standards", "flags", "unparsed")
               if k in r and r[k] not in (None, "", [])}
        blocks[-1]["rows"].append(row)
    for b in blocks:
        del b["_k"]
        b["standards"] = _merge_standards(b["rows"])
    return blocks


def _name_key(s: str) -> str:
    """รูปชื่อสำหรับเทียบ: ไม่สนเว้นวรรค จุด จุลภาค วงเล็บ เลขไทย/อารบิก สระซ้อน และ ํา/ำ"""
    s = (s or "").translate(THAI_DIGITS).replace("\u0e4d\u0e32", "\u0e33").replace("จ้ากัด", "จำกัด")
    s = re.sub(r"([\u0e31\u0e34-\u0e3a\u0e47-\u0e4e])\1+", r"\1", s)
    return re.sub(r"[\s.,()\-–\"'“”]", "", s)


def name_match(pdf_name: str | None, web_name: str | None) -> str:
    """same = ตรงกัน, minor = ต่างเล็กน้อย (สะกด/ส่วนขยาย), diff = ไม่ตรงกัน, unread = อ่านชื่อในไฟล์ไม่ได้

    ไม่ตัดสินแทนผู้ใช้: ทุกกรณีที่ไม่ตรงพอดีจะแสดงทั้งสองชื่อให้ตรวจเอง
    """
    if not pdf_name:
        return "unread"
    a, b = _name_key(pdf_name), _name_key(web_name or "")
    if a == b:
        return "same"
    if a and b and (a in b or b in a or difflib.SequenceMatcher(None, a, b).ratio() >= 0.95):
        return "minor"
    return "diff"


def header_check(lab: dict, header: dict) -> tuple[dict, list[str]]:
    """เทียบเลขและชื่อในหัวกระดาษ PDF กับเว็บ คืน (ข้อมูล, ธง)"""
    flags = []
    info = {"pdf_certificate_no": header.get("certificate_no"),
            "pdf_accreditation_no": header.get("accreditation_no"),
            "pdf_issue_no": header.get("issue_no"),
            "pdf_valid_from": header.get("valid_from"),
            "pdf_valid_to": header.get("valid_to"),
            "pdf_lab_name": header.get("lab_name")}
    # ชื่อ: ไฟล์ที่อ่านด้วยตัวอ่านรุ่นก่อนไม่มีคีย์ lab_name -> ไม่ใส่ผลเทียบ (รอรอบอ่านใหม่)
    # ตัวอ่านรุ่นนี้ใส่ lab_name เสมอ (None = อ่านชื่อไม่ได้)
    if "lab_name" in header:
        info["name_match"] = name_match(header.get("lab_name"), lab.get("name"))
        if info["name_match"] == "diff":
            flags.append(f"ชื่อห้องปฏิบัติการในไฟล์ขอบข่าย ({header['lab_name']}) ไม่ตรงกับเว็บ")
    info = {k: v for k, v in info.items() if v not in (None, "")}
    if header.get("accreditation_no") and lab.get("accreditation_no") and \
            header["accreditation_no"] != lab["accreditation_no"]:
        flags.append(f"หมายเลขการรับรองในไฟล์ขอบข่าย ({header['accreditation_no']}) "
                     f"ไม่ตรงกับเว็บ ({lab['accreditation_no']}) อาจเป็นไฟล์ของห้องปฏิบัติการอื่น")
    if not header.get("certificate_no"):
        flags.append("ไม่พบเลขที่ใบรับรองในหัวกระดาษไฟล์ขอบข่าย")
    elif lab.get("certificate_no") and header["certificate_no"] != lab["certificate_no"]:
        flags.append(f"เลขที่ใบรับรองในไฟล์ขอบข่าย ({header['certificate_no']}) "
                     f"ไม่ตรงกับเว็บ ({lab['certificate_no']})")
    if header.get("template_values"):
        flags.append("หัวกระดาษไฟล์ขอบข่ายมีค่าแม่แบบค้าง (เช่น XX)")
    return info, flags


def _parse_job(args):
    path, kind = args
    try:
        r = read_scope(path, kind)
    except Exception as e:  # noqa: BLE001
        return {"status": STATUS_FAIL, "flags": [f"อ่านไม่ได้: {type(e).__name__}: {e}"], "rows": [],
                "header": {}, "notes": [], "pages": 0, "kind": kind}
    return {"status": r.status, "flags": r.flags, "rows": r.rows, "header": r.header,
            "notes": r.notes, "pages": r.pages, "kind": r.kind or kind}


def build_scope(lab: dict, parsed: dict, source: dict, pver: str) -> dict:
    kind = lab["type"]
    blocks = to_blocks(parsed["rows"], kind)
    return {
        "id": lab["id"], "type": kind, "accreditation_no": lab["accreditation_no"],
        "source": source, "parser_version": pver,
        "status": parsed["status"], "pages": parsed["pages"], "flags": parsed["flags"],
        "header": parsed["header"], "notes": parsed["notes"], "blocks": blocks,
    }


# ---------------------------------------------------------------- งานหลัก

def run(data_dir: Path, cache_dir: Path, workers: int, limit: int | None, delay: float) -> int:
    t0 = time.time()
    pver = parser_version()
    prev_labs, prev_scopes, prev_meta = load_previous(data_dir)
    client = tisi.Client(delay=delay)
    robots = Robots(client)
    failures: list[dict] = []
    structure_errors = 0

    if not robots.allowed(tisi.LIST_URL):
        raise Fatal("robots.txt ไม่อนุญาตให้ดึงรายชื่อ")
    try:
        listing = tisi.fetch_list(client)
    except (tisi.FetchError, tisi.StructureError) as e:
        raise Fatal(f"ดึงรายชื่อไม่ได้: {e}") from e
    if limit:
        listing = listing[:limit]
    if not listing:
        raise Fatal("รายชื่อว่าง")
    if prev_labs and not limit and len(listing) < MIN_COUNT_RATIO * len(prev_labs):
        raise Fatal(f"จำนวนห้องปฏิบัติการลดลงผิดปกติ: {len(prev_labs)} -> {len(listing)}")

    cache_dir.mkdir(parents=True, exist_ok=True)
    labs: list[dict] = []
    jobs: list[tuple[dict, str, dict]] = []   # (lab, pdf_path, source)
    reused: dict[int, dict] = {}
    used_cache: set[str] = set()

    for i, item in enumerate(listing):
        if i and i % 50 == 0:
            print(f"[{i}/{len(listing)}] รออ่าน {len(jobs)} ใช้ผลเดิม {len(reused)} "
                  f"ล้มเหลว {len(failures)} ({round(time.time() - t0)} วินาที)", flush=True)
        lab = {k: item[k] for k in ("id", "type", "name", "certificate_no", "accreditation_raw",
                                    "accreditation_no", "detail_url")}
        prev = prev_labs.get(lab["id"])
        try:
            if not robots.allowed(item["detail_url"]):
                raise tisi.FetchError("robots.txt ไม่อนุญาต")
            detail = tisi.parse_detail(client.get(item["detail_url"]).text)
        except tisi.StructureError as e:
            structure_errors += 1
            failures.append({"id": lab["id"], "stage": "detail", "error": str(e)})
            if structure_errors > MAX_STRUCTURE_ERRORS:
                raise Fatal(f"โครงสร้างหน้ารายละเอียดเปลี่ยน ({structure_errors} หน้า): {e}") from e
            detail = None
        except tisi.FetchError as e:
            failures.append({"id": lab["id"], "stage": "detail", "error": str(e)})
            detail = None
        if detail is None:
            if prev:   # เก็บข้อมูลดีล่าสุด
                keep = dict(prev, stale=True, stale_reason=STATUS_DETAIL_FAIL)
                labs.append(keep)
                if lab["id"] in prev_scopes:
                    reused[lab["id"]] = prev_scopes[lab["id"]]
            else:
                labs.append(dict(lab, read_status=STATUS_DETAIL_FAIL, scope_url=None, flags=[]))
            continue

        for k in ("address", "province", "capability", "standard", "first_accredited", "last_accredited",
                  "scope_from", "scope_to", "cert_urls"):
            lab[k] = detail.get(k, "" if k != "cert_urls" else [])
        # ค่าจากหน้ารายละเอียดเป็นค่าหลัก ถ้าต่างจากรายชื่อให้บันทึกไว้
        for k in ("certificate_no", "name", "accreditation_no"):
            if detail.get(k) and detail[k] != lab[k]:
                lab.setdefault("list_differs", {})[k] = lab[k]
                lab[k] = detail[k]
        urls = detail.get("scope_urls") or []
        lab["scope_url"] = urls[0] if urls else None
        if len(urls) > 1:
            lab["extra_scope_urls"] = urls[1:]
        lab["flags"] = []
        if not urls:
            lab["read_status"] = STATUS_NO_LINK
            labs.append(lab)
            continue

        stable = tisi.stable_url(urls[0])
        old = prev_scopes.get(lab["id"])
        cpath = cache_dir / (hashlib.sha1(stable.encode()).hexdigest() + ".pdf")
        if old and old.get("source", {}).get("stable_url") == stable and old.get("parser_version") == pver:
            reused[lab["id"]] = old
            used_cache.add(cpath.name)
            labs.append(lab)
            continue
        try:
            if cpath.exists():
                data = cpath.read_bytes()
            else:
                if not robots.allowed(urls[0]):
                    raise tisi.FetchError("robots.txt ไม่อนุญาต")
                data = client.get(urls[0]).content
                if data[:5] != b"%PDF-":
                    lab["read_status"] = STATUS_NOT_PDF
                    labs.append(lab)
                    continue
                tmp = cpath.with_suffix(".part")
                tmp.write_bytes(data)
                tmp.replace(cpath)
        except tisi.FetchError as e:
            failures.append({"id": lab["id"], "stage": "pdf", "error": str(e)})
            if old:   # เก็บผลอ่านดีล่าสุด
                reused[lab["id"]] = old
                lab["stale"] = True
                lab["stale_reason"] = STATUS_DOWNLOAD_FAIL
            else:
                lab["read_status"] = STATUS_DOWNLOAD_FAIL
            labs.append(lab)
            continue
        used_cache.add(cpath.name)
        source = {"url": urls[0], "stable_url": stable, "sha256": hashlib.sha256(data).hexdigest(),
                  "bytes": len(data)}
        jobs.append((lab, str(cpath), source))
        labs.append(lab)

    if len(failures) > MAX_FAIL_RATIO * len(listing):
        raise Fatal(f"ล้มเหลว {len(failures)} จาก {len(listing)} ห้องปฏิบัติการ (เกินเกณฑ์)")

    # อ่าน PDF แบบขนาน
    print(f"อ่าน PDF {len(jobs)} ไฟล์ ด้วย {workers} โปรเซส", flush=True)
    with ProcessPoolExecutor(max_workers=workers) as ex:
        parsed_all = list(ex.map(_parse_job, [(p, lab["type"]) for lab, p, _ in jobs], chunksize=2))
    new_scopes = {lab["id"]: build_scope(lab, parsed, src, pver)
                  for (lab, _, src), parsed in zip(jobs, parsed_all)}

    # ประกอบข้อมูลรายห้องปฏิบัติการ
    scopes: dict[int, dict] = {**reused, **new_scopes}
    contact_hits: list[str] = []
    for lab in labs:
        sc = scopes.get(lab["id"])
        if sc is None:
            lab["scope_file"] = None
            continue
        lab["scope_file"] = scope_filename(lab)
        lab["read_status"] = sc["status"]
        if sc["status"] == STATUS_IMAGE:
            lab["flags"] = ["ไฟล์ภาพ ไม่มีชั้นข้อความ (ไม่ทำ OCR)"]
        elif sc["status"] == STATUS_FAIL:
            lab["flags"] = list(sc.get("flags", []))
        else:
            info, hflags = header_check(lab, sc.get("header", {}))
            lab["header_check"] = info
            lab["flags"] = hflags + list(sc.get("flags", []))   # ข้อสังเกตจากการอ่าน เช่น หน้าที่ไม่พบหัวตาราง
        nrows = sum(len(b["rows"]) for b in sc["blocks"])
        keys = {s["key"] for b in sc["blocks"] for s in b["standards"]}
        lab["counts"] = {"blocks": len(sc["blocks"]), "rows": nrows, "standards": len(keys)}

    # เลขหมายการรับรองซ้ำ: เก็บทุกรายการ และระบุรายการอื่นที่ใช้เลขเดียวกัน (ไม่ตัด ไม่รวม)
    groups: dict[tuple, list] = {}
    for lab in labs:
        groups.setdefault((lab["type"], lab.get("accreditation_no")), []).append(lab["id"])
    for lab in labs:
        others = [x for x in groups[(lab["type"], lab.get("accreditation_no"))] if x != lab["id"]]
        if others and lab.get("accreditation_no"):
            lab["same_accreditation_no"] = others
        else:
            lab.pop("same_accreditation_no", None)

    labs = scrub(labs, contact_hits)
    scopes = {k: scrub(v, contact_hits) for k, v in scopes.items()}
    if contact_hits:
        print(f"ตัดข้อความที่อาจเป็นข้อมูลติดต่อ {len(contact_hits)} จุด", flush=True)

    labs.sort(key=lambda x: (x["type"], x.get("accreditation_no") or "", x["id"]))
    ids_now = {lab["id"] for lab in labs}
    changed = sorted(new_scopes)
    meta = {
        "source": tisi.BASE,
        "checked_at": datetime.now(timezone.utc).replace(microsecond=0).isoformat(),
        "parser_version": pver,
        "counts": _counts(labs),
        "added": sorted(ids_now - set(prev_labs)) if prev_labs else [],
        "removed": sorted(set(prev_labs) - ids_now) if not limit else [],
        "scopes_reparsed": changed,
        "failures": failures,
        "contact_redactions": len(contact_hits),
        "duration_s": round(time.time() - t0),
    }
    write_data(data_dir, labs, scopes, meta)
    if not limit and not failures:   # ลบเฉพาะเมื่อรันครบและไม่มีรายการล้มเหลว
        prune_cache(cache_dir, used_cache)
    summary(meta, prev_meta)
    return 2 if failures else 0


def _counts(labs: list[dict]) -> dict:
    out: dict = {"labs": len(labs), "by_type": {}, "by_status": {}}
    for lab in labs:
        out["by_type"][lab["type"]] = out["by_type"].get(lab["type"], 0) + 1
        st = lab.get("read_status", "")
        out["by_status"][st] = out["by_status"].get(st, 0) + 1
    out["rows"] = sum(lab.get("counts", {}).get("rows", 0) for lab in labs)
    out["stale"] = sum(1 for lab in labs if lab.get("stale"))
    return out


def _dump(path: Path, obj) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(obj, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")


def write_data(data_dir: Path, labs: list[dict], scopes: dict, meta: dict) -> None:
    """เขียนชุดใหม่ลงโฟลเดอร์ชั่วคราวแล้วสลับ ไม่ให้มีสถานะเขียนครึ่งทาง"""
    tmp = data_dir.with_name(data_dir.name + ".new")
    if tmp.exists():
        shutil.rmtree(tmp)
    for lab in labs:
        if lab.get("scope_file"):
            _dump(tmp / lab["scope_file"], scopes[lab["id"]])
    _dump(tmp / "labs.json", labs)
    _dump(tmp / "meta.json", meta)
    # ดัชนีค้นหาสำหรับหน้าเว็บ (ไม่เว้นวรรค เพื่อลดขนาด)
    (tmp / "search.json").write_text(
        json.dumps(search_index.build(labs, scopes, meta), ensure_ascii=False, separators=(",", ":")),
        encoding="utf-8")
    old = data_dir.with_name(data_dir.name + ".old")
    if old.exists():
        shutil.rmtree(old)
    if data_dir.exists():
        data_dir.rename(old)
    tmp.rename(data_dir)
    if old.exists():
        shutil.rmtree(old)


def prune_cache(cache_dir: Path, used: set[str]) -> None:
    for p in cache_dir.glob("*"):
        if p.name not in used:
            p.unlink()


def summary(meta: dict, prev_meta: dict) -> None:
    c = meta["counts"]
    lines = [
        "## ผลอัปเดตข้อมูลขอบข่าย",
        f"- ตรวจเมื่อ {meta['checked_at']} (UTC) ใช้เวลา {meta['duration_s']} วินาที",
        f"- ห้องปฏิบัติการ {c['labs']} ({', '.join(f'{k} {v}' for k, v in c['by_type'].items())}) "
        f"แถวข้อมูล {c['rows']}",
        f"- อ่าน PDF ใหม่ {len(meta['scopes_reparsed'])} ไฟล์, เพิ่ม {len(meta['added'])}, ถูกนำออกจากเว็บ {len(meta['removed'])}",
        f"- ใช้ข้อมูลดีล่าสุดแทน (stale) {c['stale']} ห้อง, ล้มเหลว {len(meta['failures'])} รายการ",
        "",
        "| สถานะการอ่าน | จำนวน |", "|---|---|",
        *[f"| {k or '-'} | {v} |" for k, v in sorted(c["by_status"].items())],
    ]
    if meta["failures"]:
        lines += ["", "### รายการที่ล้มเหลว", *[f"- id {f['id']} ({f['stage']}): {f['error'][:200]}"
                                               for f in meta["failures"][:50]]]
    text = "\n".join(lines) + "\n"
    print(text)
    if os.environ.get("GITHUB_STEP_SUMMARY"):
        with open(os.environ["GITHUB_STEP_SUMMARY"], "a", encoding="utf-8") as f:
            f.write(text)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--data", default="data")
    ap.add_argument("--pdf-cache", default=".cache/pdfs")
    ap.add_argument("--workers", type=int, default=os.cpu_count() or 2)
    ap.add_argument("--limit", type=int, help="ทดลองกับ N รายการแรก")
    ap.add_argument("--delay", type=float, default=1.5, help="วินาทีระหว่างคำขอ (1-2)")
    a = ap.parse_args(argv)
    if not 1.0 <= a.delay <= 5.0:
        ap.error("--delay ต้องอยู่ระหว่าง 1 ถึง 5 วินาที")
    try:
        return run(Path(a.data), Path(a.pdf_cache), a.workers, a.limit, a.delay)
    except Fatal as e:
        msg = f"หยุดโดยไม่เปลี่ยนข้อมูล: {e}"
        print(msg, file=sys.stderr)
        if os.environ.get("GITHUB_STEP_SUMMARY"):
            with open(os.environ["GITHUB_STEP_SUMMARY"], "a", encoding="utf-8") as f:
                f.write(f"## ❌ {msg}\n")
        return 1


if __name__ == "__main__":
    sys.exit(main())
