"""อ่านตารางขอบข่ายจาก PDF (ห้องปฏิบัติการทดสอบ 3 คอลัมน์ / สอบเทียบ 4 คอลัมน์)

ขั้นตอนต่อหน้า:
1. หาแถวหัวตาราง (สาขา…/รายการ…/วิธี… และ CMC สำหรับสอบเทียบ) -> ได้ขอบบนของเนื้อตาราง
2. หาขอบเขตคอลัมน์จากเส้นตั้ง (rect/line บาง ๆ) ในบริเวณตาราง ถ้าไม่มีใช้ตำแหน่งหัวตาราง
3. หาขอบแถวจากจุดที่เส้นตั้งขาด/เริ่มใหม่ และเส้นนอนที่พาดทั้งตาราง
   ถ้าไม่มีเส้นเลย ใช้ "ลำดับข้อ" ในคอลัมน์แรก (1., 2., …) และช่องว่างระหว่างบรรทัด
4. ประกอบตัวอักษรเป็นข้อความต่อเซลล์ (ใช้ลำดับในไฟล์ภายในบรรทัด เพื่อให้สระ/วรรณยุกต์ถูกที่)
5. ข้ามหัวกระดาษ หัวตาราง เลขหน้า ท้ายกระดาษ
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field

import pdfplumber

from . import standards
from .thai_text import THAI_DIGITS, clean

MARKS = set("ัิีึืฺุู็่้๊๋์ํ๎") | {
    chr(c) for c in range(0xF701, 0xF71B) if c not in (0xF70F,)
}

STATUS_OK = "อ่านสำเร็จ"
STATUS_FLAG = "อ่านได้แต่มีข้อสังเกต"
STATUS_IMAGE = "ไฟล์ภาพ อ่านอัตโนมัติไม่ได้"
STATUS_FAIL = "อ่านไม่ได้"

# คำในหัวตาราง (ใช้ระบุคอลัมน์)
HEAD_FIELD = re.compile(r"สาขาการ(?:ทดสอบ|สอบเทียบ)|Field\s+of\s+(?:Testing|Calibration)", re.I)
HEAD_PARAM = re.compile(r"รายการ(?:ทดสอบ|สอบเทียบ)|^\(?Parameter", re.I)
HEAD_CMC = re.compile(r"ขีดความสามารถ|CMC|Calibration\s+and\s+Measurement", re.I)
HEAD_METHOD = re.compile(r"วิธี(?:ทดสอบ|การทดสอบ|การสอบเทียบ|สอบเทียบ)|(?:Test|Calibration)\s+Method", re.I)

FOOTER_RE = re.compile(r"กระทรวงอุตสาหกรรม|Ministry\s+of\s+Industry|หน้าที่\s*\d|Page\s*\d+\s*(?:/|of)", re.I)
CONT_RE = re.compile(r"\s*\((?:ต่อ|cont(?:inued|\.)?)\)\s*|\s+(?:ต่อ|\(?Cont\.?\)?)\s*$", re.I)
FIELD_ROW_RE = re.compile(r"^\s*สาขา\S*")


@dataclass
class Line:
    top: float
    bottom: float
    x0: float
    x1: float
    text: str


@dataclass
class Row:
    page: int
    top: float
    bottom: float
    cells: list  # list[str] ตามจำนวนคอลัมน์


@dataclass
class PageInfo:
    number: int
    columns: list = field(default_factory=list)   # ขอบเขต x ของคอลัมน์ [(x0,x1),...]
    body_top: float = 0
    body_bottom: float = 0
    has_rules: bool = False
    note: str = ""


@dataclass
class ScopeResult:
    status: str
    kind: str = ""          # testing / calibration
    header: dict = field(default_factory=dict)
    rows: list = field(default_factory=list)
    flags: list = field(default_factory=list)
    pages: int = 0
    page_info: list = field(default_factory=list)


# ---------------------------------------------------------------- ประกอบข้อความ

def _line_text(chars: list[dict]) -> str:
    """ประกอบตัวอักษรในบรรทัดเดียว: ใช้ลำดับในไฟล์ถ้าเรียงซ้ายไปขวา มิฉะนั้นเรียงตาม x"""
    if not chars:
        return ""
    base = [c for c in chars if c["text"] not in MARKS]
    xs = [c["x0"] for c in base]
    monotonic = all(b >= a - 1.0 for a, b in zip(xs, xs[1:]))
    if not monotonic:
        # เรียงตาม x โดยให้สระ/วรรณยุกต์ติดกับตัวฐานก่อนหน้าในลำดับไฟล์
        groups: list[list[dict]] = []
        for c in chars:
            if c["text"] in MARKS and groups:
                groups[-1].append(c)
            else:
                groups.append([c])
        groups.sort(key=lambda g: g[0]["x0"])
        chars = [c for g in groups for c in g]
    out = []
    prev = None
    for c in chars:
        t = c["text"]
        if prev is not None and t not in MARKS and t != " " and not out[-1].endswith(" "):
            gap = c["x0"] - prev["x1"]
            size = max(c.get("size", 10), 1)
            if gap > 0.22 * size:
                out.append(" ")
        out.append(t)
        if t not in MARKS:
            prev = c
    return clean("".join(out))


def _group_lines(chars: list[dict], tol: float = 2.5) -> list[list[dict]]:
    """จัดกลุ่มตัวอักษรเป็นบรรทัดตามแนวตั้ง (ใช้ bottom ของตัวฐาน) คงลำดับในไฟล์"""
    rows: list[dict] = []
    for c in chars:
        y = c["bottom"]
        for r in rows:
            if abs(r["y"] - y) <= tol:
                r["chars"].append(c)
                break
        else:
            rows.append({"y": y, "chars": [c]})
    rows.sort(key=lambda r: r["y"])
    return [r["chars"] for r in rows]


def page_lines(chars: list[dict]) -> list[Line]:
    lines = []
    for grp in _group_lines(chars):
        txt = _line_text(grp)
        if txt:
            lines.append(Line(min(c["top"] for c in grp), max(c["bottom"] for c in grp),
                              min(c["x0"] for c in grp), max(c["x1"] for c in grp), txt))
    return lines


# ---------------------------------------------------------------- โครงตาราง

def _vertical_rules(page) -> list[dict]:
    """เส้นตั้ง: rect แคบหรือ line แนวตั้ง"""
    vs = []
    for r in page.rects:
        if r["width"] <= 2.0 and r["height"] > 3:
            vs.append({"x": (r["x0"] + r["x1"]) / 2, "top": r["top"], "bottom": r["bottom"]})
    for ln in page.lines:
        if abs(ln["x0"] - ln["x1"]) <= 1.0 and abs(ln["bottom"] - ln["top"]) > 3:
            vs.append({"x": ln["x0"], "top": ln["top"], "bottom": ln["bottom"]})
    return vs


def _horizontal_rules(page) -> list[dict]:
    hs = []
    for r in page.rects:
        if r["height"] <= 2.0 and r["width"] > 20:
            hs.append({"y": (r["top"] + r["bottom"]) / 2, "x0": r["x0"], "x1": r["x1"]})
    for ln in page.lines:
        if abs(ln["top"] - ln["bottom"]) <= 1.0 and abs(ln["x1"] - ln["x0"]) > 20:
            hs.append({"y": ln["top"], "x0": min(ln["x0"], ln["x1"]), "x1": max(ln["x0"], ln["x1"])})
    return hs


def _cluster(values: list[float], tol: float) -> list[float]:
    vals = sorted(values)
    groups: list[list[float]] = []
    for v in vals:
        if groups and v - groups[-1][-1] <= tol:
            groups[-1].append(v)
        else:
            groups.append([v])
    return [sum(g) / len(g) for g in groups]


def _find_header(lines: list[Line], kind_hint: str | None):
    """หาบรรทัดหัวตาราง คืน (top, bottom, {ชื่อคอลัมน์: x กลาง}) หรือ None"""
    for i, ln in enumerate(lines):
        if HEAD_FIELD.search(ln.text) and (HEAD_METHOD.search(ln.text) or HEAD_PARAM.search(ln.text)):
            # บรรทัดถัดไปมักเป็นภาษาอังกฤษ (Field of Testing) (Parameter) (Test Method)
            bottom = ln.bottom
            j = i + 1
            while j < len(lines) and lines[j].top - bottom < 14 and (
                re.search(r"\((?:Field|Parameter|Test|Calibration|CMC|Range)", lines[j].text, re.I)
                or HEAD_CMC.search(lines[j].text) or re.search(r"Method\)|Capability", lines[j].text)
            ):
                bottom = lines[j].bottom
                j += 1
            return ln.top, bottom, ln.text
    return None


def _header_columns(chars: list[dict], top: float, bottom: float) -> list[tuple[str, float, float]]:
    """ตำแหน่ง x ของแต่ละหัวคอลัมน์ จากคำในแถบหัวตาราง"""
    band = [c for c in chars if top - 1 <= c["top"] and c["bottom"] <= bottom + 1]
    words: list[dict] = []
    for grp in _group_lines(band):
        grp = sorted(grp, key=lambda c: c["x0"])
        cur = None
        for c in grp:
            if cur and c["x0"] - cur["x1"] < 6:
                cur["text"] += c["text"]
                cur["x1"] = max(cur["x1"], c["x1"])
            else:
                if cur:
                    words.append(cur)
                cur = {"text": c["text"], "x0": c["x0"], "x1": c["x1"]}
        if cur:
            words.append(cur)
    cols = []
    for w in words:
        t = clean(w["text"])
        for name, rx in (("field", HEAD_FIELD), ("cmc", HEAD_CMC), ("method", HEAD_METHOD), ("param", HEAD_PARAM)):
            if rx.search(t):
                cols.append((name, w["x0"], w["x1"]))
                break
    return cols


def analyse_page(page, pno: int, kind_hint: str | None) -> tuple[PageInfo, list[Line], list[dict]]:
    chars = [c for c in page.chars if c["text"].strip() or c["text"] == " "]
    lines = page_lines(chars)
    info = PageInfo(number=pno)
    hdr = _find_header(lines, kind_hint)
    if not hdr:
        info.note = "ไม่พบหัวตาราง"
        return info, lines, chars
    htop, hbottom, _ = hdr
    info.body_top = hbottom + 1
    # ท้ายกระดาษ
    foot = [ln.top for ln in lines if ln.top > info.body_top and FOOTER_RE.search(ln.text)]
    info.body_bottom = min(foot) - 1 if foot else page.height - 30

    vrules = [v for v in _vertical_rules(page) if v["bottom"] > htop and v["top"] < info.body_bottom]
    xs = _cluster([v["x"] for v in vrules], 3.0)
    # เก็บเฉพาะเส้นตั้งที่ยาวรวมกันพอสมควร (เส้นตาราง ไม่ใช่กล่องเครื่องหมาย)
    keep = []
    for x in xs:
        total = sum(v["bottom"] - v["top"] for v in vrules if abs(v["x"] - x) <= 3)
        if total > 40:
            keep.append(x)
    hcols = _header_columns(chars, htop, hbottom)
    if len(keep) >= 3:
        info.has_rules = True
        info.columns = list(zip(keep[:-1], keep[1:]))
        # ตัดคอลัมน์ที่ไม่มีหัวตาราง (เช่น ขอบแคบ ๆ) ออก
        if hcols:
            named = []
            for x0, x1 in info.columns:
                if any(x0 - 2 <= (h[1] + h[2]) / 2 <= x1 + 2 for h in hcols):
                    named.append((x0, x1))
            if len(named) >= 2:
                # ขยายให้ครอบคลุมช่องว่างระหว่างคอลัมน์ที่ถูกตัด
                merged = []
                for k, (x0, x1) in enumerate(named):
                    nx0 = merged[-1][1] if merged else x0
                    merged.append((nx0, x1))
                info.columns = merged
    elif hcols:
        centers = sorted((h[1] + h[2]) / 2 for h in hcols)
        bounds = [0.0] + [(a + b) / 2 for a, b in zip(centers, centers[1:])] + [page.width]
        # ขอบซ้ายของคอลัมน์ถัดไปควรอยู่ก่อนจุดเริ่มหัวคอลัมน์นั้น
        starts = sorted(h[1] for h in hcols)
        for k in range(1, len(bounds) - 1):
            bounds[k] = min(bounds[k], starts[k] - 4)
        info.columns = list(zip(bounds[:-1], bounds[1:]))
        info.note = "ไม่มีเส้นตาราง ใช้ตำแหน่งหัวตาราง"
    else:
        info.note = "หาคอลัมน์ไม่ได้"
    info.vrules = vrules  # type: ignore[attr-defined]
    info.hrules = _horizontal_rules(page)  # type: ignore[attr-defined]
    return info, lines, chars


def _row_breaks(info: PageInfo) -> list[float]:
    """ขอบแถวจากเส้นตั้งที่ขาด/เริ่มใหม่ และเส้นนอนที่พาดเกือบทั้งตาราง"""
    if not info.columns:
        return []
    left, right = info.columns[0][0], info.columns[-1][1]
    width = right - left
    ys = []
    for v in getattr(info, "vrules", []):
        for y in (v["top"], v["bottom"]):
            if info.body_top + 2 < y < info.body_bottom - 2:
                ys.append(y)
    for h in getattr(info, "hrules", []):
        if h["x1"] - h["x0"] > 0.5 * width and info.body_top + 2 < h["y"] < info.body_bottom - 2:
            ys.append(h["y"])
    return _cluster(ys, 2.0)


def _col_of(x: float, columns: list[tuple[float, float]]) -> int:
    for i, (a, b) in enumerate(columns):
        if a - 1 <= x < b + 1:
            return i
    if x < columns[0][0]:
        return 0
    return len(columns) - 1


def page_rows(page, pno: int, kind_hint: str | None) -> tuple[PageInfo, list[Row], list[Line]]:
    info, lines, chars = analyse_page(page, pno, kind_hint)
    if not info.columns:
        return info, [], lines
    body = [c for c in chars if info.body_top <= c["top"] and c["bottom"] <= info.body_bottom + 2]
    breaks = _row_breaks(info)
    ncol = len(info.columns)
    # จัดตัวอักษรลงคอลัมน์ (สระ/วรรณยุกต์ตามตัวฐานก่อนหน้า)
    assigned: list[tuple[int, dict]] = []
    last_col = 0
    for c in body:
        if c["text"] in MARKS:
            col = last_col
        else:
            col = _col_of((c["x0"] + c["x1"]) / 2, info.columns)
            last_col = col
        assigned.append((col, c))
    # บรรทัดของแต่ละคอลัมน์
    col_lines: list[list[Line]] = []
    for k in range(ncol):
        cs = [c for col, c in assigned if col == k]
        col_lines.append(page_lines(cs))
    # ขอบแถว: ใช้เส้น ถ้าไม่มีใช้ลำดับข้อในคอลัมน์แรก/ผลิตภัณฑ์ + บรรทัดสาขา
    bounds = [info.body_top] + [b for b in breaks] + [info.body_bottom + 3]
    if len(bounds) <= 2:
        starts = []
        for ln in col_lines[0]:
            if re.match(r"^\s*(?:\d{1,3}[.)]\s|\d{1,3}\.\d|สาขา)", ln.text.translate(THAI_DIGITS)):
                starts.append(ln.top - 1)
        bounds = sorted(set([info.body_top] + [s for s in starts if s > info.body_top + 2] + [info.body_bottom + 3]))
        if len(bounds) > 2:
            info.note = (info.note + "; " if info.note else "") + "แบ่งแถวด้วยลำดับข้อ"
    rows: list[Row] = []
    for top, bottom in zip(bounds[:-1], bounds[1:]):
        cells = []
        for k in range(ncol):
            lns = [ln for ln in col_lines[k] if top - 0.5 <= (ln.top + ln.bottom) / 2 < bottom]
            cells.append("\n".join(ln.text for ln in lns))
        if any(c.strip() for c in cells):
            rows.append(Row(pno, top, bottom, cells))
    return info, rows, lines


# ---------------------------------------------------------------- หัวกระดาษ

HEADER_PATTERNS = {
    "certificate_no": r"(?:ใบรับรองเลขที่|Certification\s+No\.?)\s*[:：]?\s*([0-9๐-๙]{2}\s*-\s*[A-Z]{2}\s*[0-9๐-๙]{3,5})",
    "accreditation_no": r"หมายเลขการรับรองที่\s*[:：]?\s*(?:ทดสอบ|สอบเทียบ)\s*([0-9๐-๙]{1,4})",
    "issue_no": r"ฉบับที่\s*[:：]?\s*([0-9๐-๙]{1,3})",
    "valid_from": r"ออกให้ตั้งแต่วันที่\s*(.+?)\s*ถึงวันที่",
    "valid_to": r"ถึงวันที่\s*(\d{1,2}\s+\S+\s+(?:พ\.ศ\.\s*)?\d{4})",
}


def parse_header(lines: list[Line], body_top: float | None) -> dict:
    txt = "\n".join(ln.text for ln in lines if body_top is None or ln.bottom < body_top)
    out = {}
    for k, p in HEADER_PATTERNS.items():
        m = re.search(p, txt)
        if m:
            v = re.sub(r"\s+", " ", m.group(1)).strip().translate(THAI_DIGITS)
            if k == "certificate_no":
                v = v.replace(" ", "")
            if k in ("accreditation_no",):
                v = v.zfill(4)
            if k == "issue_no":
                v = str(int(v))
            out[k] = v
    m = re.search(r"\(Scope of Accreditation for (Testing|Calibration)", txt, re.I)
    if m:
        out["kind"] = m.group(1).lower()
    return out


# ---------------------------------------------------------------- ประกอบผลทั้งไฟล์

def _is_field_row(cells: list[str]) -> bool:
    first = cells[0].strip()
    others = "".join(c.strip() for c in cells[1:])
    return bool(FIELD_ROW_RE.match(first)) and not others


def _strip_cont(s: str) -> str:
    return CONT_RE.sub(" ", s).strip()


def read_scope(path: str, kind_hint: str | None = None) -> ScopeResult:
    try:
        pdf = pdfplumber.open(path)
    except Exception as e:  # noqa: BLE001
        return ScopeResult(STATUS_FAIL, flags=[f"เปิดไฟล์ไม่ได้: {e}"])
    with pdf:
        npages = len(pdf.pages)
        total_chars = sum(len(p.chars) for p in pdf.pages)
        thai = sum(1 for p in pdf.pages for c in p.chars if "฀" <= c["text"] <= "๿")
        if total_chars < 50 * npages * 0.2 or thai == 0:
            return ScopeResult(STATUS_IMAGE, pages=npages,
                               flags=["ไม่มีชั้นข้อความ (ไฟล์ภาพ/สแกน)"])
        res = ScopeResult(STATUS_OK, pages=npages)
        raw_rows: list[Row] = []
        ncols = set()
        for i, page in enumerate(pdf.pages):
            info, rows, lines = page_rows(page, i + 1, kind_hint)
            if i == 0:
                res.header = parse_header(lines, info.body_top or None)
            res.page_info.append({"page": i + 1, "columns": len(info.columns),
                                  "rules": info.has_rules, "note": info.note})
            if info.columns:
                ncols.add(len(info.columns))
            elif i > 0 and not any(len(ln.text) > 3 for ln in lines if not FOOTER_RE.search(ln.text)):
                continue  # หน้าว่าง
            else:
                res.flags.append(f"หน้า {i + 1}: {info.note or 'อ่านตารางไม่ได้'}")
            raw_rows.extend(rows)
    kind = res.header.get("kind") or kind_hint or ""
    res.kind = kind
    expected = 4 if kind == "calibration" else 3
    if ncols and ncols != {expected}:
        res.flags.append(f"จำนวนคอลัมน์ไม่ตรงที่คาด: พบ {sorted(ncols)} คาด {expected}")
    res.rows = assemble(raw_rows, kind)
    if not res.rows:
        res.status = STATUS_FAIL
        res.flags.append("ไม่พบแถวข้อมูล")
    elif res.flags:
        res.status = STATUS_FLAG
    return res


def assemble(raw_rows: list[Row], kind: str) -> list[dict]:
    """แปลงแถวดิบเป็นรายการขอบข่าย: เก็บสาขาจากแถวสาขา, ผลิตภัณฑ์ว่างใช้ค่าก่อนหน้า"""
    out = []
    field_name = ""
    product = ""
    for r in raw_rows:
        cells = [c.strip() for c in r.cells]
        if _is_field_row(cells):
            field_name = clean(cells[0]).replace("\n", " ")
            product = ""
            continue
        if kind == "calibration":
            ncol = len(cells)
            # สาขา | รายการ(ช่วง) | CMC | วิธี
            first = cells[0]
            if FIELD_ROW_RE.match(first) and ncol >= 4:
                field_name = first.replace("\n", " ")
                first = ""
            item = {
                "page": r.page,
                "field": field_name,
                "field_cell": _strip_cont(first),
                "parameter": cells[1] if ncol > 1 else "",
                "cmc": cells[2] if ncol > 3 else "",
                "method": cells[-1] if ncol > 2 else "",
            }
            if not item["field_cell"]:
                item["field_cell"] = product
            else:
                product = item["field_cell"]
        else:
            first = _strip_cont(cells[0])
            if first:
                product = first
            item = {
                "page": r.page,
                "field": field_name,
                "product": product,
                "parameter": cells[1] if len(cells) > 1 else "",
                "method": cells[-1] if len(cells) > 2 else "",
            }
        item["standards"] = standards.extract(item["method"]) if item["method"] else []
        flags = []
        un = standards.unparsed_segments(item["method"]) if item["method"] else []
        if un:
            item["unparsed"] = un
        if item["method"] and not item["standards"]:
            flags.append("แยกมาตรฐานไม่ได้")
        elif any(u["kind"] == "unknown_code" for u in un):
            flags.append("มีข้อความวิธีที่อาจเป็นมาตรฐานแต่แยกไม่ได้")
        if not item["method"].strip():
            flags.append("ไม่มีข้อความวิธี")
        item["flags"] = flags
        out.append(item)
    return out
