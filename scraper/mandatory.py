"""รายการ มอก.บังคับ: ดึง CSV จาก Google Sheet (เผยแพร่ไปยังเว็บ) แล้วเก็บสำเนาไว้ใน data/mandatory.json

ใช้:  python -m scraper.mandatory [--config config.json] [--out data/mandatory.json]

- URL ของ CSV ตั้งใน config.json ช่อง "mandatory_csv_url" (ว่าง = ยังไม่ได้ตั้งค่า ข้ามไป)
- คอลัมน์ใน Sheet: เลข มอก. | ชื่อมาตรฐาน (ไม่บังคับ) | หมายเหตุ  (แถวแรกเป็นหัวตารางได้)
- จับคู่ด้วยเลข มอก. อย่างเดียว ไม่สนปี/เล่ม เช่น "มอก. 11 เล่ม 1-2553" -> 11
- แถวที่รูปแบบเลขไม่ถูกต้อง/ไม่มีเลข/เลขซ้ำ ถูกรายงานใน problems (หน้า "สถานะข้อมูล" แสดง)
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


def tis_number(raw: str) -> str | None:
    """เลข มอก. หลัก (ไม่มีปี/เล่ม) หรือ None ถ้ารูปแบบไม่ถูกต้อง"""
    s = re.sub(r"\s+", " ", (raw or "").translate(THAI_DIGITS)).strip()
    m = TIS_RE.fullmatch(s)
    return str(int(m.group(1))) if m else None


def parse_csv(text: str) -> dict:
    rows = list(csv.reader(io.StringIO(text.lstrip("﻿"))))
    items, problems, seen = [], [], {}
    for i, row in enumerate(rows, start=1):
        cells = [(c or "").strip() for c in row] + ["", "", ""]
        raw, name, note = cells[0], cells[1], cells[2]
        if not any(cells):
            continue
        if i == 1 and not re.search(r"[0-9๐-๙]", raw):
            continue  # หัวตาราง
        if not raw:
            problems.append({"row": i, "value": "", "problem": "ไม่มีเลข มอก."})
            continue
        num = tis_number(raw)
        if num is None:
            problems.append({"row": i, "value": raw, "problem": "รูปแบบเลข มอก. ไม่ถูกต้อง"})
            continue
        if num in seen:
            problems.append({"row": i, "value": raw, "problem": f"เลข มอก. {num} ซ้ำกับแถว {seen[num]}"})
        else:
            seen[num] = i
        items.append({"row": i, "raw": raw, "number": num, "name": name, "note": note})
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
