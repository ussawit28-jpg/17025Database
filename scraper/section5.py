"""ห้องปฏิบัติการที่ขึ้นบัญชีตามมาตรา 5 (ไฟล์ Excel จาก สมอ. ที่ผู้ดูแลวางไว้ในโฟลเดอร์ Google Drive)

ใช้:  python -m scraper.section5 [--config config.json] [--data data] [--strict]

ที่มา: เว็บ www.tisi.go.th มีระบบกันบอท ดึงอัตโนมัติไม่ได้ ผู้ดูแลจึงดาวน์โหลดไฟล์ Excel
ไปวางในโฟลเดอร์ Google Drive ที่แชร์แบบ "ทุกคนที่มีลิงก์ดูได้" (config.json ช่อง "section5_drive_folder")
ระบบอ่านทุกไฟล์ .xlsx ในโฟลเดอร์ (แต่ละไฟล์คือช่วงเลข มอก.) แล้วเขียน data/section5.json

หลักการ (ตามที่ผู้ใช้กำหนด)
- สถานะการแต่งตั้ง แสดงตามที่กรอกในไฟล์ ช่องว่าง = "ถูกเว้นว่างไว้" ให้ผู้ใช้ตรวจสอบเอง
- วันที่หมดอายุ (ภาคผนวก ก.) ที่เป็นวันที่ เก็บไว้ หน้าเว็บติดป้ายเมื่อเลยวันแล้ว (ไม่ตัดทิ้ง)
- แลป = หน่วยงาน (+ ศูนย์/ห้องปฏิบัติการ ถ้ามี)
- จับคู่กับห้องปฏิบัติการ 17025 (ประเภททดสอบ) ด้วยชื่อที่ตรงกันพอดีหลังตัดเว้นวรรค/คำว่า บริษัท จำกัด มหาชน โดย
  และเครื่องหมายวรรคตอน ไม่เดา; ชื่อที่ตรงหลายห้อง หรือเป็นชื่อหน่วยงานใหญ่ที่มีหลายห้อง = "ระบุห้องไม่ได้";
  ชื่อใกล้เคียง (อาจพิมพ์ต่างกัน) แสดงเป็นข้อเสนอให้ใช้วิจารณญาณ ไม่นับเป็นจับคู่ได้
  ผู้ดูแลระบุคู่เองได้ในตารางจับคู่ (Google Sheet, config ช่อง "section5_mapping_csv_url")
- ไม่เก็บที่อยู่และข้อมูลผู้ติดต่อ เก็บเฉพาะจังหวัด
- ดึง/อ่านไม่ได้ -> คงข้อมูลชุดเดิม บันทึกข้อผิดพลาดไว้ให้หน้าเว็บแสดง (ไม่เขียนทับด้วยข้อมูลว่าง)
"""
from __future__ import annotations

import argparse
import difflib
import hashlib
import html
import io
import json
import os
import re
import sys
import time
from datetime import date, datetime, timezone
from pathlib import Path

from .mandatory import tis_number, tis_part
from .thai_text import THAI_DIGITS

FORMAT = 1
KNOWN_STATUSES = {"ปกติ", "ยกเลิก", "พักใช้", "ยังไม่รู้", "ลดขอบข่าย"}
THAI_MONTHS = {m: i for i, m in enumerate(
    ["มกราคม", "กุมภาพันธ์", "มีนาคม", "เมษายน", "พฤษภาคม", "มิถุนายน", "กรกฎาคม",
     "สิงหาคม", "กันยายน", "ตุลาคม", "พฤศจิกายน", "ธันวาคม"], start=1)}


# ------------------------------------------------------------------ ข้อความ
def clean(v) -> str:
    if v is None:
        return ""
    if isinstance(v, datetime):
        return fmt_thai_date(v)
    return re.sub(r"[ \t ]+", " ", str(v).replace("\r", "")).strip()


def fmt_thai_date(d: datetime | date) -> str:
    y = d.year if d.year > 2400 else d.year + 543
    return f"{d.day} {list(THAI_MONTHS)[d.month - 1]} {y}"


_NAME_DROP = re.compile(r"บริษัท|จำกัด|\(มหาชน\)|มหาชน|โดย|[.,()\"'“”‘’\-–]")


def norm_name(s: str) -> str:
    """ชื่อสำหรับเทียบ: ตัดเว้นวรรค คำว่า บริษัท/จำกัด/มหาชน/โดย และเครื่องหมายวรรคตอน (ตรงกับ assets/section5.js)"""
    s = (s or "").translate(THAI_DIGITS).lower().replace("\u0e4d\u0e32", "\u0e33")  # "ํา" (นิคหิต+สระอา) = "ำ"
    s = re.sub(r"\s+", "", s)
    s = re.sub(r"^(?:บจก\.|บ\.)", "", s)  # ตัวย่อของ "บริษัท ... จำกัด"
    return _NAME_DROP.sub("", s)


def lab_key(org: str, ctr: str) -> str:
    return norm_name(org) + "|" + norm_name(ctr)


def province_only(v: str) -> str:
    """ไฟล์บางแถวใส่ที่อยู่เต็มในช่องจังหวัด: เก็บเฉพาะชื่อจังหวัดที่เขียนไว้ ไม่เก็บที่อยู่"""
    v = clean(v)
    if not re.search(r"ถนน|แขวง|ตำบล|อำเภอ|เขต|หมู่|ซอย|\d", v):
        return v
    if re.search(r"กรุงเทพ", v):
        return "กรุงเทพมหานคร"
    m = re.search(r"จังหวัด\s*([^\s\d]+)", v)
    return m.group(1) if m else ""


# ------------------------------------------------------------------ เลข มอก. ในไฟล์มาตรา 5
def norm_tis(raw: str) -> str:
    """รูปแบบที่พบในไฟล์ สมอ.: "2623 ล.2(1)-2560", "384 เล่ม 1-2567 (ต่อ)", "2395 เล่ม 10 : 2558",
    "2380-เล่ม 2 (75)-2552", "(มอก.285 เล่ม 23-2559)" -> รูปที่ tis_number/tis_part อ่านได้"""
    s = clean(raw).translate(THAI_DIGITS)
    s = re.sub(r"\(\s*ต่อ\s*\)", "", s)
    s = re.sub(r"^\((.*)\)$", r"\1", s.strip())
    s = re.sub(r"ล\.\s*", "เล่ม ", s)
    s = re.sub(r"\s*:\s*(\d{4})\s*$", r"-\1", s)
    s = re.sub(r"-\s*เล่ม", " เล่ม", s)
    s = re.sub(r"(\d)\s+\((\d+)\)", r"\1(\2)", s)
    return s.strip()


# ------------------------------------------------------------------ วันที่หมดอายุ
def parse_expiry(v) -> dict:
    """{"kind": iso17025|old|date|blank|other, "date": "YYYY-MM-DD" (ค.ศ.) ถ้าเป็นวันที่, "raw": ข้อความ}"""
    raw = clean(v)
    if isinstance(v, (datetime, date)):
        y = v.year - 543 if v.year > 2400 else v.year
        return {"kind": "date", "date": f"{y:04d}-{v.month:02d}-{v.day:02d}", "raw": raw}
    if not raw:
        return {"kind": "blank", "date": None, "raw": ""}
    if "17025" in raw:
        return {"kind": "iso17025", "date": None, "raw": raw}
    if "หลักเกณฑ์" in raw and "ไม่หมดอายุ" in raw:
        return {"kind": "old", "date": None, "raw": raw}
    s = raw.translate(THAI_DIGITS)
    m = re.search(r"(\d{1,2})\s*(" + "|".join(THAI_MONTHS) + r")\s*(\d{4})", s)
    if m:
        y = int(m.group(3))
        y = y - 543 if y > 2400 else y
        return {"kind": "date", "date": f"{y:04d}-{THAI_MONTHS[m.group(2)]:02d}-{int(m.group(1)):02d}", "raw": raw}
    m = re.fullmatch(r"(\d{4})-(\d{2})-(\d{2})(?: 00:00:00)?", s)
    if m:
        y = int(m.group(1))
        y = y - 543 if y > 2400 else y
        return {"kind": "date", "date": f"{y:04d}-{m.group(2)}-{m.group(3)}", "raw": raw}
    return {"kind": "other", "date": None, "raw": raw}


# ------------------------------------------------------------------ อ่านไฟล์ Excel
HEADER_RULES = [  # (ช่อง, regex หัวตาราง) ตรวจตามลำดับ
    ("name", r"^ชื่อ\s*มอก"),
    ("tis", r"^มอก\.?$"),
    ("org", r"หน่+วย"),
    ("ctr", r"ศูนย์|ห้องปฏิบัติการ"),
    ("expiry", r"หมดอายุ"),
    ("items", r"รายการที่สามารถทดสอบ"),
    ("gazette", r"ราชกิจจา"),
    ("gdate", r"วันที่ประกาศ"),
    ("province", r"จังหวัด"),
    ("address", r"ที่อยู่"),
    ("status", r"สถานะ"),
]


def map_columns(header_rows: list[list[str]]) -> dict:
    cols: dict = {}
    width = max(len(r) for r in header_rows)
    for j in range(width):
        texts = [clean(r[j]) if j < len(r) else "" for r in header_rows]
        for t in texts:
            if not t:
                continue
            for role, rx in HEADER_RULES:
                if role not in cols and re.search(rx, t):
                    cols[role] = j
                    break
    return cols


def parse_workbook(data: bytes, filename: str) -> dict:
    import warnings

    import openpyxl
    warnings.filterwarnings("ignore", module="openpyxl")  # เตือนเรื่องวันที่ผิดรูปแบบในไฟล์ (เซลล์นั้นได้ค่า #VALUE! และถูกติดธง)
    wb = openpyxl.load_workbook(io.BytesIO(data), read_only=True, data_only=True)
    ws = wb.worksheets[0]
    rows = [list(r) for r in ws.iter_rows(values_only=True)]
    notes, problems, out = [], [], []
    start = next((i for i, r in enumerate(rows[:5]) if r and re.fullmatch(r"มอก\.?", clean(r[0]))), None)
    if start is None:
        raise ValueError(f"{filename}: ไม่พบหัวตาราง 'มอก.' ในแถวแรกๆ")
    # หัวตารางอาจมี 2 แถว (สถานที่ตั้ง -> จังหวัด | ที่อยู่)
    head = rows[start:start + 2]
    cols = map_columns(head)
    for need in ("tis", "org"):
        if need not in cols:
            raise ValueError(f"{filename}: ไม่พบคอลัมน์ {need}")
    if "status" not in cols and "address" in cols:
        # ไฟล์บางไฟล์ไม่มีหัวคอลัมน์สถานะ: ใช้คอลัมน์ถัดจากที่อยู่ เฉพาะเมื่อทุกค่าในคอลัมน์เป็นสถานะที่รู้จัก
        j = cols["address"] + 1
        vals = {clean(r[j]) for r in rows[start + 1:] if j < len(r) and clean(r[j])}
        if vals and vals <= KNOWN_STATUSES and not any(clean(h[j]) for h in head if j < len(h)):
            cols["status"] = j
            notes.append(f"คอลัมน์สถานะไม่มีหัวตาราง — ใช้คอลัมน์ถัดจากที่อยู่ (พบค่า: {', '.join(sorted(vals))})")
    if "status" not in cols:
        notes.append("ไม่พบคอลัมน์สถานะการแต่งตั้ง — ทุกแถวถือว่า 'ถูกเว้นว่างไว้'")
    get = lambda r, role: r[cols[role]] if role in cols and cols[role] < len(r) else None  # noqa: E731
    for i, r in enumerate(rows[start + 1:], start=start + 2):
        tis_raw = clean(get(r, "tis"))
        org = clean(get(r, "org"))
        if not tis_raw and not org:
            continue
        if not re.search(r"\d", tis_raw):
            if not org and not clean(get(r, "name")):
                continue  # แถวหัวตารางย่อย/ว่าง
            problems.append({"file": filename, "row": i, "value": tis_raw[:60], "problem": "ไม่มีเลข มอก. ในคอลัมน์แรก"})
            continue
        t = norm_tis(tis_raw)
        num = tis_number(t)
        flags = []
        if num is None:
            problems.append({"file": filename, "row": i, "value": tis_raw[:60], "problem": "อ่านเลข มอก. ไม่ได้"})
            continue
        if not org:
            problems.append({"file": filename, "row": i, "value": tis_raw[:60], "problem": "ไม่มีชื่อหน่วยงาน"})
            continue
        vals = [clean(x) for x in r]
        if any(v.startswith("#REF") or v.startswith("#N/A") or v.startswith("#VALUE") for v in vals):
            flags.append("มีเซลล์ผิดพลาดในไฟล์ (#REF! ฯลฯ)")
        ctr = clean(get(r, "ctr"))
        out.append({
            "row": i, "tis_raw": tis_raw, "num": num, "part": tis_part(t), "tis_name": clean(get(r, "name")),
            "org": re.sub(r"\s+", " ", org), "ctr": re.sub(r"\s+", " ", ctr),
            "items": clean(get(r, "items")), "status": clean(get(r, "status")),
            "expiry": parse_expiry(get(r, "expiry")) if "expiry" in cols else {"kind": "nocol", "date": None, "raw": ""},
            "gazette": clean(get(r, "gazette")), "gdate": clean(get(r, "gdate")),
            "province": province_only(get(r, "province")), "flags": flags,
        })
    return {"sheet": ws.title, "rows": out, "problems": problems, "notes": notes}


# ------------------------------------------------------------------ Google Drive
def http_get(url: str, tries: int = 3):
    import requests
    from .tisi import USER_AGENT
    err = None
    for k in range(tries):
        try:
            r = requests.get(url, timeout=60, headers={"User-Agent": USER_AGENT})
            if r.status_code == 200:
                return r
            err = RuntimeError(f"HTTP {r.status_code}")
        except Exception as e:  # noqa: BLE001
            err = e
        time.sleep(2 * (k + 1))
    raise RuntimeError(f"{url}: {err}")


def folder_id_of(v: str) -> str:
    m = re.search(r"folders/([\w-]+)", v or "") or re.fullmatch(r"([\w-]{10,})", v or "")
    if not m:
        raise ValueError("section5_drive_folder ไม่ถูกต้อง")
    return m.group(1)


def list_folder(folder_id: str) -> list[dict]:
    r = http_get(f"https://drive.google.com/embeddedfolderview?id={folder_id}")
    r.encoding = "utf-8"
    s = r.text
    files = [{"id": m.group(1), "name": html.unescape(m.group(2)).strip()}
             for m in re.finditer(r'<div class="flip-entry" id="entry-([\w-]+)".*?<div class="flip-entry-title">(.*?)</div>', s, re.S)]
    if not files and "flip-entry" not in s:
        raise RuntimeError("อ่านรายชื่อไฟล์ในโฟลเดอร์ไม่ได้ (โฟลเดอร์อาจไม่ได้แชร์แบบทุกคนที่มีลิงก์ หรือ Google เปลี่ยนหน้าเว็บ)")
    return files


def download(file_id: str) -> bytes:
    r = http_get(f"https://drive.usercontent.google.com/download?id={file_id}&export=download")
    if not r.content.startswith(b"PK"):
        raise RuntimeError("ไฟล์ที่ได้ไม่ใช่ .xlsx (อาจต้องยืนยันการดาวน์โหลด หรือไม่ได้แชร์)")
    return r.content


# ------------------------------------------------------------------ จับคู่กับห้องปฏิบัติการ 17025
def build_matcher(labs: list[dict]):
    tests = [l for l in labs if l.get("type") == "testing"]
    calib = {norm_name(l["name"]) for l in labs if l.get("type") == "calibration"}
    by = {}
    for l in tests:
        by.setdefault(norm_name(l["name"]), []).append(l["id"])
    names = [(norm_name(l["name"]), l["id"]) for l in tests]

    def match(org: str, ctr: str) -> dict:
        full = norm_name(org + ctr)
        exact = by.get(full, [])
        res = {"kind": "none", "ids": [], "near": []}
        if exact:
            # ชื่อหน่วยงานใหญ่ (ไม่ระบุศูนย์) ที่มีห้อง 17025 อื่นขึ้นต้นด้วยชื่อเดียวกัน -> ระบุห้องไม่ได้
            longer = [i for n, i in names if n.startswith(full) and n != full] if not ctr else []
            if len(exact) == 1 and not longer:
                return {"kind": "exact", "ids": exact, "near": []}
            return {"kind": "ambiguous", "ids": exact + longer, "near": []}
        if not ctr:
            longer = [i for n, i in names if n.startswith(full)]
            if longer and len(full) >= 6:
                return {"kind": "ambiguous", "ids": longer, "near": []}
        if full in calib:
            res["kind"] = "calib_only"
        # ชื่อใกล้เคียง: ข้อเสนอให้ผู้ใช้ตรวจเอง (ไม่นับว่าจับคู่ได้)
        cand = []
        for n, i in names:
            if abs(len(n) - len(full)) > max(8, len(full) * 0.3):
                continue
            sm = difflib.SequenceMatcher(None, full, n)
            if sm.real_quick_ratio() < 0.85 or sm.quick_ratio() < 0.85:
                continue
            sc = sm.ratio()
            if sc >= 0.85:
                cand.append((sc, i))
        if len(full) >= 10:
            for n, i in names:
                if len(n) >= 10 and (full in n or n in full) and all(i != c[1] for c in cand):
                    cand.append((0.8, i))
        cand.sort(key=lambda x: -x[0])
        res["near"] = [{"id": i, "score": round(sc, 2)} for sc, i in cand[:3]]
        return res

    return match


# ------------------------------------------------------------------ หลัก
def build(files_data: list[dict], labs: list[dict], prev_files: dict) -> dict:
    match = build_matcher(labs)
    lab_index, labs_out, rows_out, problems, files_out = {}, [], [], [], []
    now = datetime.now(timezone.utc).isoformat(timespec="seconds")
    for fi, f in enumerate(files_data):
        p = f["parsed"]
        old = prev_files.get(f["id"])
        first_seen = old["first_seen"] if old and old.get("sha256") == f["sha256"] else now
        files_out.append({"id": f["id"], "name": f["name"], "sheet": p["sheet"], "rows": len(p["rows"]),
                          "sha256": f["sha256"], "first_seen": first_seen, "notes": p["notes"],
                          "problems": len(p["problems"])})
        problems += p["problems"]
        for r in p["rows"]:
            k = lab_key(r["org"], r["ctr"])
            if k not in lab_index:
                lab_index[k] = len(labs_out)
                labs_out.append({"key": k, "org": r["org"], "ctr": r["ctr"], "match": match(r["org"], r["ctr"])})
            ex = r["expiry"]
            rows_out.append([lab_index[k], r["num"], r["part"], r["tis_raw"], r["tis_name"], r["items"], r["status"],
                             ex["kind"], ex["date"], ex["raw"], r["gazette"], r["gdate"], r["province"], fi, r["row"], r["flags"]])
    return {"format": FORMAT, "generated_at": now, "error": None, "files": files_out, "labs": labs_out,
            "row_fields": ["lab", "num", "part", "tis_raw", "tis_name", "items", "status", "expiry_kind", "expiry_date",
                           "expiry_raw", "gazette", "gazette_date", "province", "file", "file_row", "flags"],
            "rows": rows_out, "problems": problems}


def fetch_mapping(url: str) -> dict:
    r = http_get(url)
    if "html" in r.headers.get("content-type", "").lower():
        raise RuntimeError("ได้หน้าเว็บแทน CSV (ตรวจว่า Sheet ถูกเผยแพร่เป็น CSV แล้ว)")
    r.encoding = "utf-8"
    return {"csv": r.text, "fetched_at": datetime.now(timezone.utc).isoformat(timespec="seconds")}


def write_json(path: Path, obj) -> None:
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(obj, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    os.replace(tmp, path)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="อ่านไฟล์แลปมาตรา 5 จากโฟลเดอร์ Google Drive")
    ap.add_argument("--config", default="config.json")
    ap.add_argument("--data", default="data")
    ap.add_argument("--strict", action="store_true", help="ออกด้วยรหัส 1 เมื่อดึง/อ่านไม่ได้ (ใช้กับการกดรันเอง)")
    a = ap.parse_args(argv)
    cfg = json.loads(Path(a.config).read_text(encoding="utf-8")) if Path(a.config).exists() else {}
    data = Path(a.data)
    out = data / "section5.json"
    prev = json.loads(out.read_text(encoding="utf-8")) if out.exists() else None
    folder = cfg.get("section5_drive_folder")
    if not folder:
        print("- แลปมาตรา 5: ยังไม่ได้ตั้งค่า section5_drive_folder ข้าม")
        return 0
    try:
        labs = json.loads((data / "labs.json").read_text(encoding="utf-8"))
        files = [f for f in list_folder(folder_id_of(folder))]
        xlsx = [f for f in files if f["name"].lower().endswith(".xlsx")]
        skipped = [f["name"] for f in files if f not in xlsx]
        if not xlsx:
            raise RuntimeError("ไม่พบไฟล์ .xlsx ในโฟลเดอร์")
        got = []
        for f in sorted(xlsx, key=lambda f: f["name"]):
            content = download(f["id"])
            parsed = parse_workbook(content, f["name"])
            if not parsed["rows"]:
                raise RuntimeError(f"{f['name']}: ไม่มีแถวข้อมูล")
            got.append({**f, "sha256": hashlib.sha256(content).hexdigest(), "parsed": parsed})
            time.sleep(1.5)
        prev_files = {f["id"]: f for f in (prev or {}).get("files", [])}
        res = build(got, labs, prev_files)
        res["skipped_files"] = skipped
        res["mapping"] = (prev or {}).get("mapping")
    except Exception as e:  # noqa: BLE001
        msg = f"อัปเดตข้อมูลมาตรา 5 ไม่สำเร็จ ใช้ข้อมูลชุดเดิม: {e}"
        print("::warning::" + msg if os.environ.get("GITHUB_ACTIONS") else msg, file=sys.stderr)
        if prev:
            prev["error"] = {"message": str(e), "at": datetime.now(timezone.utc).isoformat(timespec="seconds")}
            write_json(out, prev)
        return 1 if a.strict else 0
    # ตารางจับคู่ (ไม่บังคับ): ดึงไม่ได้ = ใช้สำเนาเดิม
    if cfg.get("section5_mapping_csv_url"):
        try:
            res["mapping"] = fetch_mapping(cfg["section5_mapping_csv_url"])
        except Exception as e:  # noqa: BLE001
            print(f"ดึงตารางจับคู่ไม่ได้ ใช้สำเนาเดิม: {e}", file=sys.stderr)
    write_json(out, res)
    kinds = {}
    for l in res["labs"]:
        kinds[l["match"]["kind"]] = kinds.get(l["match"]["kind"], 0) + 1
    print(f"- แลปมาตรา 5: {len(res['files'])} ไฟล์, {len(res['rows'])} แถว, {len(res['labs'])} แลป, "
          f"จับคู่ {kinds}, แถวที่มีปัญหา {len(res['problems'])}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
