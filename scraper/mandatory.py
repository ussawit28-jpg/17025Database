"""รายการ มอก.บังคับ: ดึง CSV จาก Google Sheet (เผยแพร่ไปยังเว็บ) แล้วเก็บสำเนาไว้ใน data/mandatory.json

ใช้:  python -m scraper.mandatory [--config config.json] [--out data/mandatory.json]

- URL ของ CSV ตั้งใน config.json ช่อง "mandatory_csv_url" (ว่าง = ยังไม่ได้ตั้งค่า ข้ามไป)
- คอลัมน์ใน Sheet: เลข มอก. | ชื่อมาตรฐาน | หมวด | หมายเหตุ  (อ่านตามชื่อหัวตารางในแถวแรก สลับลำดับได้;
  ถ้าไม่มีหัวตาราง อ่านตามตำแหน่ง: เลข มอก. | ชื่อมาตรฐาน | หมายเหตุ)
- จับคู่ด้วยเลข มอก. ไม่สนปี; ถ้าแถวระบุเล่ม จับคู่เฉพาะเล่มนั้น ถ้าไม่ระบุเล่ม นับทุกเล่ม
  เช่น "มอก. 60335 เล่ม 2(13)-2564" -> 60335 เล่ม 2(13) เท่านั้น, "มอก. 17-2561" -> 17 ทุกเล่ม
- แถวที่รูปแบบเลขไม่ถูกต้อง/ไม่มีเลข/ซ้ำ (เลขและเล่มเดียวกัน) ถูกรายงานใน problems (หน้า "สถานะข้อมูล" แสดง)
- ดึงไม่ได้ -> คงสำเนาเดิมไว้ ไม่ทำให้การอัปเดตข้อมูลขอบข่ายล้มเหลว (ออกด้วยรหัส 0 พร้อมคำเตือน)
หน้าเว็บใช้กติกาเดียวกันนี้ (assets/common.js) เมื่อดึง CSV สด
"""
from __future__ import annotations

import argparse
import csv
import io
import json
import os
import re
import sys
from datetime import datetime, timezone
from pathlib import Path

from .thai_text import THAI_DIGITS

TIS_RE = re.compile(
    r"(?:มอก\.?|TIS)?\s*(\d{1,5})"
    r"(?:\s*(?:เล่ม|ส่วนที่|ส่วน|part)\s*\d+(?:\s*\(\s*\d+\s*\))?|\s*[-–/.]\s*\d+)*"
    r"(?:\s*\(\s*\d{4}\s*\))?\s*",
    re.I,
)


def _norm(raw: str) -> str:
    return re.sub(r"\s+", " ", (raw or "").translate(THAI_DIGITS)).strip()


def tis_number(raw: str) -> str | None:
    """เลข มอก. หลัก (ไม่มีปี/เล่ม) หรือ None ถ้ารูปแบบไม่ถูกต้อง"""
    m = TIS_RE.fullmatch(_norm(raw))
    return str(int(m.group(1))) if m else None


_YEAR_TAIL = re.compile(r"\s*[-–/]\s*(?:25\d\d|19\d\d|20\d\d)\s*(?:\(\s*\d{4}\s*\))?\s*$|\s*\(\s*\d{4}\s*\)\s*$")


def tis_part(raw: str) -> str | None:
    """เล่มที่ระบุ ในรูปเลขคั่นด้วยจุด เช่น "เล่ม 2(13)-2564" -> "2.13"; ไม่ระบุเล่ม -> None
    (ปี พ.ศ./ค.ศ. ท้ายเลขไม่ถือเป็นเล่ม)"""
    s = _norm(raw)
    if not TIS_RE.fullmatch(s):
        return None
    rest = re.sub(r"^(?:มอก\.?|TIS)?\s*\d{1,5}", "", s, flags=re.I)
    prev = None
    while prev != rest:
        prev, rest = rest, _YEAR_TAIL.sub("", rest)
    groups = re.findall(r"\d+", rest)
    return ".".join(str(int(g)) for g in groups) if groups else None


def key_tis(key: str) -> tuple[str, str | None] | None:
    """key มาตรฐาน "TIS 60335-2(13)" -> ("60335", "2.13"), "TIS 11" -> ("11", None)"""
    m = re.match(r"TIS (\d+)(.*)$", key)
    if not m:
        return None
    groups = re.findall(r"\d+", m.group(2))
    return str(int(m.group(1))), (".".join(str(int(g)) for g in groups) if groups else None)


def part_label(part: str | None) -> str:
    if not part:
        return "ทุกเล่ม"
    g = part.split(".")
    return "เล่ม " + g[0] + "".join(f"({x})" for x in g[1:])


# หัวตาราง -> ช่องข้อมูล (ตรวจตามลำดับนี้ ช่องแรกที่ตรงชนะ)
_HEADER_ROLES = [("category", re.compile(r"หมวด|category", re.I)),
                 ("note", re.compile(r"หมายเหตุ|note", re.I)),
                 ("name", re.compile(r"ชื่อ|name|title", re.I)),
                 ("raw", re.compile(r"มอก|เลข|tis|no\.?$|number", re.I))]


def _columns(header: list[str]) -> dict:
    cols: dict = {}
    for j, h in enumerate(header):
        for role, rx in _HEADER_ROLES:
            if rx.search(h):
                cols.setdefault(role, j)
                break
    cols.setdefault("raw", 0)
    return cols


def parse_csv(text: str) -> dict:
    rows = list(csv.reader(io.StringIO(text.lstrip("\ufeff"))))
    items, problems, seen = [], [], {}
    cols = {"raw": 0, "name": 1, "note": 2}  # ไม่มีหัวตาราง: อ่านตามตำแหน่ง
    for i, row in enumerate(rows, start=1):
        cells = [(c or "").strip() for c in row]
        get = lambda role: cells[cols[role]] if role in cols and cols[role] < len(cells) else ""  # noqa: E731
        if not any(cells):
            continue
        if i == 1 and not re.search(r"[0-9๐-๙]", cells[0] if cells else ""):
            cols = _columns(cells)  # หัวตาราง
            continue
        raw = get("raw")
        if not raw:
            problems.append({"row": i, "value": "", "problem": "ไม่มีเลข มอก."})
            continue
        num = tis_number(raw)
        if num is None:
            problems.append({"row": i, "value": raw, "problem": "รูปแบบเลข มอก. ไม่ถูกต้อง"})
            continue
        part = tis_part(raw)
        k = (num, part)
        if k in seen:
            problems.append({"row": i, "value": raw,
                             "problem": f"มอก. {num} {part_label(part)} ซ้ำกับแถว {seen[k]}"})
        else:
            seen[k] = i
        items.append({"row": i, "raw": raw, "number": num, "part": part, "name": get("name"),
                      "category": get("category"), "note": get("note")})
    return {"items": items, "problems": problems}


def fetch(url: str) -> str:
    import requests
    from .tisi import USER_AGENT
    err = None
    for _ in range(3):
        try:
            r = requests.get(url, timeout=30, headers={"User-Agent": USER_AGENT})
            if r.status_code != 200:
                raise RuntimeError(f"HTTP {r.status_code}")
            if "html" in r.headers.get("content-type", "").lower():
                raise RuntimeError("ได้หน้าเว็บแทน CSV (ตรวจว่า Sheet ถูก 'เผยแพร่ไปยังเว็บ' เป็น CSV แล้ว)")
            r.encoding = "utf-8"
            return r.text
        except Exception as e:  # noqa: BLE001
            err = e
    raise RuntimeError(f"ดึง CSV ไม่ได้: {err}")


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="ดึงรายการ มอก.บังคับ")
    ap.add_argument("--config", default="config.json")
    ap.add_argument("--out", default="data/mandatory.json")
    a = ap.parse_args(argv)
    cfg = json.loads(Path(a.config).read_text(encoding="utf-8"))
    url = (cfg.get("mandatory_csv_url") or "").strip()
    lines = []
    if not url:
        lines.append("- รายการ มอก.บังคับ: ยังไม่ได้ตั้งค่า mandatory_csv_url ใน config.json")
    else:
        try:
            res = parse_csv(fetch(url))
            out = {"source_url": url,
                   "fetched_at": datetime.now(timezone.utc).replace(microsecond=0).isoformat(), **res}
            p = Path(a.out)
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
            lines.append(f"- รายการ มอก.บังคับ: {len(res['items'])} รายการ, แถวที่มีปัญหา {len(res['problems'])}")
        except Exception as e:  # noqa: BLE001
            lines.append(f"- ⚠ รายการ มอก.บังคับ: {e} (ใช้สำเนาเดิมต่อ)")
    text = "\n".join(lines) + "\n"
    print(text)
    if os.environ.get("GITHUB_STEP_SUMMARY"):
        with open(os.environ["GITHUB_STEP_SUMMARY"], "a", encoding="utf-8") as f:
            f.write(text)
    return 0


if __name__ == "__main__":
    sys.exit(main())
