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

FLAG_UNKNOWN_CODE = "มีข้อความวิธีที่อาจเป็นเลขมาตรฐานแต่แยกไม่ได้"   # ควรตรวจ/เพิ่มรูปแบบ
FLAG_DESCRIPTION = "วิธีเป็นคำบรรยาย ไม่มีเลขมาตรฐาน"              # ข้อมูลปกติ ค้นแบบข้อความได้
FLAG_INHOUSE_ONLY = "วิธีภายในของห้องปฏิบัติการ ไม่อ้างถึงมาตรฐาน"

# คำในหัวตาราง (ใช้ระบุคอลัมน์)
HEAD_FIELD = re.compile(r"สาขาการ(?:ทดสอบ|สอบเทียบ)|Field\s+of\s+(?:Testing|Calibration)", re.I)
HEAD_PARAM = re.compile(r"รายการ(?:ทดสอบ|สอบเทียบ)|^\(?Parameter", re.I)
HEAD_CMC = re.compile(r"ขีดความสามารถ|CMC|Calibration\s+and\s+Measurement", re.I)
HEAD_METHOD = re.compile(r"วิธี(?:ทดสอบ|การทดสอบ|การสอบเทียบ|สอบเทียบ)|(?:Test|Calibration)\s+Method", re.I)

FOOTER_RE = re.compile(r"กระทรวงอุตสาหกรรม|Ministry\s+of\s+Industry|หน้าที่\s*\d|Page\s*\d+\s*(?:/|of)", re.I)
CONT_RE = re.compile(r"\s*(?:\(\(\s*(?:ต่อ|cont(?:inued|\.)?)\s*\)\)|\(\s*(?:ต่อ|cont(?:inued|\.)?)\s*\))\s*|\s+(?:ต่อ|\(?Cont\.?\)?)\s*$", re.I)
CONT_END_RE = re.compile(r"(?:\(\s*(?:ต่อ|cont(?:inued|\.)?)\s*\)|\bต่อ|\bCont\.?)\s*$", re.I)
# ขึ้นต้นด้วยลำดับข้อ เช่น "1." "12)" "(3)" "๑." "1.2" = รายการใหม่เสมอ
ITEM_NO_RE = re.compile(r"^\s*(?:\(?\d{1,3}(?:\.\d{1,3})*[.)]|\(?[๐-๙]{1,3}[.)])")
BULLET_RE = re.compile(r"^\s*[-−–•▪●◦]")
CONNECT_END_RE = re.compile(
    r"(?:\b(?:and|or|of|for|with|to|the|in|on|by|from|including|up)|และ|หรือ|[,/\-–])\s*$", re.I)
FIELD_EN_LINE_RE = re.compile(r"^\s*\([^()]*\bfield\s*\)\s*$", re.I)


def continues_previous(prev: str, new_raw: str, consecutive: bool, numbered_doc: bool = False) -> bool:
    """ข้อความใหม่ในคอลัมน์ผลิตภัณฑ์/สาขา เป็นส่วนต่อของชื่อก่อนหน้า (ข้อความยาวจนตกไปแถวย่อยถัดไป) หรือไม่

    ใช้เฉพาะสัญญาณที่มั่นใจสูง; ขึ้นต้นด้วยลำดับข้อ = รายการใหม่เสมอ
    prev = ชื่อก่อนหน้า (ตัดคำว่า ต่อ แล้ว), new_raw = ข้อความใหม่ (ยังไม่ตัด)
    consecutive = แถวก่อนหน้าติดกันมีข้อความในคอลัมน์นี้ (ชื่อยังพิมพ์ต่อเนื่องอยู่)"""
    n = new_raw.strip()
    if not prev or not n or ITEM_NO_RE.match(n):
        return False
    if prev.count("(") > prev.count(")"):
        return True  # วงเล็บของชื่อยังไม่ปิด
    if re.match(r"^[a-z]{2,}\b", n):
        return True  # ประโยคภาษาอังกฤษต่อจากบรรทัดก่อน (ตัวพิมพ์เล็ก)
    if re.match(r"^[:;,)\]]", n):
        return True  # ขึ้นต้นด้วยเครื่องหมายที่ต่อจากข้อความก่อน
    if BULLET_RE.match(n):
        return False
    if CONNECT_END_RE.search(prev.split("\n")[-1]):
        return True  # บรรทัดก่อนจบด้วยคำเชื่อม
    if consecutive and CONT_END_RE.search(n):
        return True  # ส่วนท้ายของชื่อที่พิมพ์ซ้ำต้นหน้าพร้อมคำว่า (ต่อ)
    if consecutive and numbered_doc:
        return True  # ไฟล์ที่ผลิตภัณฑ์ทุกรายการมีลำดับข้อ และพิมพ์ชื่อบรรทัดละแถว
    return False


def is_numbered_doc(first_cells: list[tuple[str, bool]]) -> bool:
    """ผลิตภัณฑ์ในไฟล์นี้ขึ้นต้นด้วยลำดับข้อเกือบทั้งหมดหรือไม่
    first_cells = [(ข้อความคอลัมน์แรก, แถวก่อนหน้าติดกันมีข้อความในคอลัมน์แรกหรือไม่)]
    นับเฉพาะจุดเริ่มกลุ่ม (แถวก่อนหน้าว่าง หรือขึ้นหน้า/สาขาใหม่)"""
    starts = [t for t, consecutive in first_cells if t.strip() and not consecutive]
    numbered = sum(1 for t in starts if ITEM_NO_RE.match(t))
    return numbered >= 3 and numbered >= 0.9 * len(starts)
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
    merged: bool = False  # แถวที่ผสานเต็มความกว้าง
    # ข้อความคอลัมน์แรกเป็นส่วนต่อของเซลล์ผสานแนวตั้งจากแถวก่อน (ล้นลงมา) ไม่ใช่รายการใหม่
    first_cont: bool = False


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
    notes: list = field(default_factory=list)


# ---------------------------------------------------------------- ประกอบข้อความ

def _line_text(chars: list[dict]) -> str:
    """ประกอบตัวอักษรในบรรทัดเดียว: ใช้ลำดับในไฟล์ถ้าเรียงซ้ายไปขวา มิฉะนั้นเรียงตาม x"""
    if not chars:
        return ""
    # ตัดอักขระเว้นวรรคที่ซ้อนทับตัวอักษรจริง (เว้นวรรคค้างจากการจัดหน้า/แท็บ)
    glyphs = [c for c in chars if c["text"] != " " and c["text"] not in MARKS]
    def _overlaps(sp):
        w = max(sp["x1"] - sp["x0"], 0.1)
        return any(min(sp["x1"], g["x1"]) - max(sp["x0"], g["x0"]) > 0.3 * w for g in glyphs)
    chars = [c for c in chars if c["text"] != " " or not _overlaps(c)]
    base = [c for c in chars if c["text"] not in MARKS and c["text"] != " "]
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
    # ถ้าไฟล์มีอักขระเว้นวรรคจริง ให้เชื่ออักขระนั้น และเติมเว้นวรรคเองเฉพาะช่องว่างกว้างมาก
    factor = 0.5 if any(c["text"] == " " for c in chars) else 0.22
    for c in chars:
        t = c["text"]
        if prev is not None and t not in MARKS and t != " " and not out[-1].endswith(" "):
            gap = c["x0"] - prev["x1"]
            size = max(c.get("size", 10), 1)
            if gap > factor * size:
                out.append(" ")
        out.append(t)
        if t not in MARKS:
            prev = c
    return clean("".join(out))


def _group_lines(chars: list[dict], tol: float = 2.5) -> list[list[dict]]:
    """จัดกลุ่มตัวอักษรเป็นบรรทัดตามแนวตั้ง คงลำดับในไฟล์
    ตัวอักษรขนาดเล็ก (ตัวยก/ตัวห้อย เช่น 'th', '2') ผนวกเข้ากับบรรทัดที่ซ้อนทับ"""
    if not chars:
        return []
    sizes = sorted(c.get("size", 10) for c in chars)
    med = sizes[len(sizes) // 2]
    normal = [c for c in chars if c.get("size", med) >= 0.75 * med]
    small = [c for c in chars if c.get("size", med) < 0.75 * med]
    rows: list[dict] = []
    for c in normal:
        y = c["bottom"]
        for r in rows:
            if abs(r["y"] - y) <= tol:
                r["chars"].append(c)
                break
        else:
            rows.append({"y": y, "chars": [c], "top": c["top"]})
    for c in small:
        best = None
        for r in rows:
            top = min(x["top"] for x in r["chars"])
            if top - 2 <= (c["top"] + c["bottom"]) / 2 <= r["y"] + 2:
                best = r
                break
        if best is None:
            rows.append({"y": c["bottom"], "chars": [c]})
        else:
            best["chars"].append(c)
    order = {id(c): i for i, c in enumerate(chars)}
    for r in rows:
        r["chars"].sort(key=lambda c: order[id(c)])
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


HEAD_ANY = re.compile(
    r"สาขาการ|^(?:ทดสอบ|สอบเทียบ)$|รายการ(?:ทดสอบ|สอบเทียบ)|วิธี(?:การ)?(?:ทดสอบ|สอบเทียบ)|ขีดความสามารถ"
    r"|การสอบเทียบและการวัด|\(Field\s+of|\(?Parameter\)|Method\)|Measurement\s+Capability|^\(?(?:Testing|Calibration)\)?$"
    r"|ช่วงการวัด|\(?Range\)?|ผลิตภัณฑ์\s*$|\(Product",
    re.I,
)


def _find_header(lines: list[Line], kind_hint: str | None):
    """หาแถบหัวตาราง (ข้อความในหัวตารางอาจอยู่คนละระดับเพราะจัดกึ่งกลางแนวตั้ง)
    คืน (top, bottom, ข้อความ) หรือ None"""
    for i, ln in enumerate(lines):
        if not HEAD_ANY.search(ln.text) or "สถานภาพ" in ln.text:
            continue
        band = [ln]
        j = i + 1
        while j < len(lines) and lines[j].top - band[-1].bottom < 16:
            if HEAD_ANY.search(lines[j].text) or (lines[j].bottom - band[0].top < 30):
                band.append(lines[j])
                j += 1
            else:
                break
        text = " ".join(b.text for b in band)
        has_field = bool(HEAD_FIELD.search(text) or re.search(r"สาขาการ|\(\S.*field\)", text, re.I))
        has_param = bool(HEAD_PARAM.search(text) or re.search(r"\(Parameter\)", text, re.I))
        has_method = bool(HEAD_METHOD.search(text))
        has_cmc = bool(HEAD_CMC.search(text))
        # ต้องพบหัวคอลัมน์อย่างน้อย 2 ใน 4 ชนิด (บางหน้าพิมพ์หัวตารางไม่ครบหรือพิมพ์ผิด)
        if sum([has_field, has_param, has_method, has_cmc]) >= 2 and (has_param or has_method):
            return band[0].top, max(b.bottom for b in band), text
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
    if vrules:
        # ตารางจบที่ปลายเส้นตั้ง (ข้อความใต้ตาราง เช่น หมายเหตุ CMC ไม่ใช่ข้อมูลแถว)
        rule_bottom = max(v["bottom"] for v in vrules)
        if rule_bottom - info.body_top > 20:
            info.body_bottom = min(info.body_bottom, rule_bottom)
            info.below_table = [ln.text for ln in lines if rule_bottom < ln.top and not FOOTER_RE.search(ln.text)]  # type: ignore[attr-defined]
        # หัวตารางจบที่จุดขาดแรกของเส้นตั้ง (ขอบล่างของแถวหัวตาราง)
        cand = [y for v in vrules for y in (v["top"], v["bottom"]) if hbottom - 3 <= y <= hbottom + 25]
        if cand:
            info.body_top = max(info.body_top, min(cand) + 0.5)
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
        expected = {"calibration": 4, "testing": 3}.get(kind_hint or "")
        # ตัดคอลัมน์ที่ไม่มีหัวตาราง (เช่น ขอบแคบ ๆ) ออก — ยกเว้นจำนวนคอลัมน์ตรงกับที่คาดอยู่แล้ว
        if hcols and len(info.columns) != expected:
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


def _align_grid(per_col: list[list[Line]], tol: float = 4.0) -> list[list[str]]:
    """จัดบรรทัดของทุกคอลัมน์ในแถวให้ตรงกันตามตำแหน่งแนวตั้ง (เช่น ช่วงการวัด ↔ CMC)"""
    ys = _cluster([(ln.top + ln.bottom) / 2 for col in per_col for ln in col], tol)
    grid = [["" for _ in per_col] for _ in ys]
    for k, col in enumerate(per_col):
        for ln in col:
            y = (ln.top + ln.bottom) / 2
            i = min(range(len(ys)), key=lambda j: abs(ys[j] - y))
            grid[i][k] = (grid[i][k] + " " + ln.text).strip()
    return grid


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
    interior = [b for _, b in info.columns[:-1]]
    vr = getattr(info, "vrules", [])
    rows: list[Row] = []
    prev_first_bottom = None  # ขอบล่างบรรทัดสุดท้ายของคอลัมน์แรกในแถวก่อนหน้า (หน้าเดียวกัน)
    for top, bottom in zip(bounds[:-1], bounds[1:]):
        mid = (top + bottom) / 2
        if info.has_rules and interior and not any(
            abs(v["x"] - xb) <= 3 and v["top"] <= mid <= v["bottom"] for v in vr for xb in interior
        ):
            # แถวที่ผสานเต็มความกว้าง (ไม่มีเส้นตั้งภายใน): แถวสาขา หรือ หมายเหตุใต้ตาราง
            band = [c for c in body if top - 0.5 <= (c["top"] + c["bottom"]) / 2 < bottom]
            txt = "\n".join(ln.text for ln in page_lines(band))
            if txt.strip():
                rows.append(Row(pno, top, bottom, [txt] + [""] * (ncol - 1), merged=True))
            prev_first_bottom = None
            continue
        cells = []
        per_col = []
        for k in range(ncol):
            lns = [ln for ln in col_lines[k] if top - 0.5 <= (ln.top + ln.bottom) / 2 < bottom]
            per_col.append(lns)
            cells.append("\n".join(ln.text for ln in lns))
        if any(c.strip() for c in cells):
            row = Row(pno, top, bottom, cells)
            row.grid = _align_grid(per_col)  # type: ignore[attr-defined]
            row.first_cont = _is_overflow(per_col, top, prev_first_bottom)
            rows.append(row)
            if per_col[0]:
                prev_first_bottom = per_col[0][-1].bottom
    return info, rows, lines


def _is_overflow(per_col: list[list[Line]], top: float, prev_bottom: float | None) -> bool:
    """ข้อความคอลัมน์แรกของแถวนี้ล้นมาจากเซลล์ผสานแนวตั้งของแถวก่อนหรือไม่

    ใน Word เซลล์ผสานแนวตั้งพิมพ์ข้อความต่อเนื่องข้ามขอบแถวย่อย (เส้นนอนซ่อน) ดังนั้นบรรทัดที่ล้นมา
    (1) ชิดบรรทัดสุดท้ายของแถวก่อน (ระยะห่างไม่เกินระยะบรรทัดปกติ) และ
    (2) ไม่ได้เริ่มที่ระยะขอบบนปกติของแถว ซึ่งคอลัมน์อื่นในแถวเดียวกันเริ่ม
    รายการใหม่จะเริ่มที่ระยะขอบบนเท่ากับคอลัมน์อื่นเสมอ"""
    if prev_bottom is None or not per_col[0]:
        return False
    first = per_col[0][0]
    others = [c[0].top - top for c in per_col[1:] if c]
    if not others:
        return False
    gap = first.top - prev_bottom
    deviation = abs((first.top - top) - min(others))
    return gap < 4.0 and deviation > 1.5



# ---------------------------------------------------------------- หัวกระดาษ

HEADER_PATTERNS = {
    "certificate_no": r"(?:ใบรับรองเลขที่|Certification\s+No\.?)\s*[:：]?\s*([0-9๐-๙]{2}\s*-\s*[A-Z]{2}\s*[0-9๐-๙Xx]{3,5}|[0-9๐-๙]{2}[A-Z]\d{3}/\d{3,5})",
    "accreditation_no": r"หมายเลขการรับรองที่\s*[:：]?\s*(?:ทดสอบ|สอบเทียบ)\s*([0-9๐-๙]{1,4}|[Xx]{3,4})",
    "issue_no": r"ฉบับที่\s*[:：]?\s*([0-9๐-๙]{1,3})",
    "valid_from": r"ออกให้ตั้งแต่วันที่\s*(.+?)\s*ถึงวันที่",
    "valid_to": r"ถึงวันที่\s*(\d{1,2}\s+\S+\s+(?:พ\.ศ\.\s*)?\d{4})",
}


_TH_CHAR = re.compile(r"[\u0e00-\u0e7f]")
_NAME_LABEL = re.compile(r"ชื่อห้อง\s*ปฏิบัติการ\s*[:：]?\s*")
_NAME_STOP = re.compile(r"หมายเลขการรับรอง|Accreditation|^(?:ทดสอบ|สอบเทียบ)\s*[0-9๐-๙]|ฉบับที่|ออกให้ตั้งแต่")
_NAME_HEAD = re.compile(r"ใบรับรอง|Certification|Scope of|รายละเอียดสาขา")


def _thai_part(s: str) -> str:
    """ส่วนภาษาไทยของบรรทัด: ตัดตั้งแต่วงเล็บภาษาอังกฤษ และตั้งแต่คำว่า "ที่อยู่" """
    s = re.split(r"\(\s*[A-Za-z]|ที่อยู่", s)[0].strip()
    return s if _TH_CHAR.search(s) and not s.startswith("(") else ""


def lab_name(header_lines: list[str]) -> str | None:
    """ชื่อห้องปฏิบัติการ (ภาษาไทย) จากหัวกระดาษ — อ่านไม่ได้คืน None ไม่เดา

    ชื่ออาจอยู่หลังคำว่า "ชื่อห้องปฏิบัติการ" หรือบรรทัดก่อนหน้า (ข้อความแนวตั้งไม่ตรงกัน)
    และอาจต่อบรรทัดถัดไป (หลัง "(Laboratory Name)") จนถึงชื่อภาษาอังกฤษในวงเล็บ
    """
    for i, t in enumerate(header_lines):
        m = _NAME_LABEL.search(t)
        if not m:
            continue
        parts = []
        first = _thai_part(t[m.end():])
        if first:
            parts.append(first)
        elif i > 0 and _TH_CHAR.search(header_lines[i - 1]) and not _NAME_HEAD.search(header_lines[i - 1]) \
                and not _NAME_STOP.search(header_lines[i - 1]):
            parts.append(_thai_part(header_lines[i - 1]))
        for t2 in header_lines[i + 1:i + 5]:
            r = re.sub(r"^\(\s*Laboratory\s+Name\s*\)\s*", "", t2, flags=re.I).strip()
            if _NAME_STOP.search(r):
                break
            if not r:
                continue
            p = _thai_part(r)
            if not p:
                break
            parts.append(p)
            if p != r:
                break
        name = " ".join(x for x in parts if x).strip()
        return name or None
    return None


def parse_header(lines: list[Line], body_top: float | None) -> dict:
    hlines = [ln.text for ln in lines if body_top is None or ln.bottom < body_top]
    txt = "\n".join(hlines)
    out = {}
    out["lab_name"] = lab_name(hlines)   # None = อ่านชื่อไม่ได้ (ไม่เดา)
    for k, p in HEADER_PATTERNS.items():
        m = re.search(p, txt)
        if m:
            v = re.sub(r"\s+", " ", m.group(1)).strip().translate(THAI_DIGITS)
            if k == "certificate_no":
                v = v.replace(" ", "")
            if "x" in v.lower():
                out.setdefault("template_values", []).append(k)  # ค่าแม่แบบค้าง เช่น 26-LB00XX
                continue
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


def _split_field_lines(text: str) -> tuple[str, str]:
    """แยก 'สาขา… / (… field)' ที่อยู่ต้นเซลล์ออกจากข้อความที่เหลือ"""
    lines = text.split("\n")
    k = 0
    if lines and FIELD_ROW_RE.match(lines[0]):
        k = 1
        while k < len(lines) and re.match(r"^\s*\(?[^()]*\bfield\s*\)?\s*$", lines[k], re.I):
            k += 1
        # ชื่อสาขาภาษาไทยยาวจนขึ้นบรรทัดใหม่ เช่น "สาขาเกษตรและ / ผลิตภัณฑ์เกษตร / (agriculture field)"
        if k == 1 and len(lines) > 2 and re.search(r"field\s*\)?\s*$", lines[2], re.I):
            k = 3
    return " ".join(l.strip() for l in lines[:k]), "\n".join(lines[k:]).strip()


def _strip_cont(s: str) -> str:
    """ตัดคำว่า (ต่อ)/(cont.) ที่พิมพ์ซ้ำต้นหน้า"""
    s = CONT_RE.sub(" ", s)
    s = re.sub(r"[ \t]+\)", ")", s)
    return re.sub(r"[ \t]+\n|[ \t]{2,}", lambda m: "\n" if "\n" in m.group() else " ", s).strip()


strip_cont = _strip_cont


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
            page = page.dedupe_chars(tolerance=1)  # ตัวอักษรซ้ำจากตัวหนาจำลอง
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
    res.rows = assemble(raw_rows, kind, res.notes)
    if not res.rows:
        res.status = STATUS_FAIL
        res.flags.append("ไม่พบแถวข้อมูล")
    elif res.flags:
        res.status = STATUS_FLAG
    return res


def _first_cells(raw_rows: list[Row]) -> list[tuple[str, bool]]:
    out = []
    prev_had = False
    prev_page = None
    for r in raw_rows:
        if r.page != prev_page:
            prev_had, prev_page = False, r.page
        first = r.cells[0].strip() if r.cells else ""
        if r.merged or _is_field_row([c.strip() for c in r.cells]) or FIELD_ROW_RE.match(first):
            prev_had = False
            continue
        lines = [ln for ln in first.split("\n") if not FIELD_EN_LINE_RE.match(ln)]
        first = "\n".join(lines).strip()
        out.append((first, prev_had))
        prev_had = bool(first)
    return out


def assemble(raw_rows: list[Row], kind: str, notes: list | None = None) -> list[dict]:
    """แปลงแถวดิบเป็นรายการขอบข่าย: เก็บสาขาจากแถวสาขา, ผลิตภัณฑ์ว่างใช้ค่าก่อนหน้า
    แถวผสานเต็มความกว้างที่ไม่ใช่สาขา เก็บเป็นหมายเหตุใน notes"""
    if notes is None:
        notes = []
    out = []
    field_name = ""
    product = ""
    block: list[dict] = []  # รายการในกลุ่มผลิตภัณฑ์ (หรือสาขาสอบเทียบ) ปัจจุบัน
    numbered_doc = kind != "calibration" and is_numbered_doc(_first_cells(raw_rows))
    prev_had_first = False
    prev_page = None
    for r in raw_rows:
        if r.page != prev_page:
            prev_had_first = False
            prev_page = r.page
        cells = [c.strip() for c in r.cells]
        if _is_field_row(cells):
            field_name = clean(cells[0]).replace("\n", " ")
            product = ""
            prev_had_first = False
            continue
        if r.merged:
            notes.append({"page": r.page, "text": cells[0]})
            prev_had_first = False
            continue
        # แถวที่ขึ้นต้นคอลัมน์แรกด้วยชื่อสาขา ตามด้วยผลิตภัณฑ์ในแถวเดียวกัน
        if kind != "calibration" and FIELD_ROW_RE.match(cells[0]):
            fl, rest = _split_field_lines(cells[0])
            if fl:
                field_name = fl
                product = ""
                cells[0] = rest
                if not "".join(cells).strip():
                    continue
        if kind == "calibration":
            ncol = len(cells)
            # สาขาการสอบเทียบ | รายการสอบเทียบ (ช่วงการวัด) | CMC | วิธีการสอบเทียบ
            first = _strip_cont(cells[0]).replace("\n", " ")
            if first and getattr(r, "first_cont", False) and field_name and not ITEM_NO_RE.match(first):
                field_name = f"{field_name} {first}"
                for it in block:
                    it["field"] = field_name
            elif first:
                field_name = first
                block = []
            item = {
                "page": r.page,
                "field": field_name,
                "parameter": cells[1] if ncol > 1 else "",
                "cmc": cells[2] if ncol > 3 else "",
                "method": cells[-1] if ncol > 2 else "",
                # บรรทัดที่จัดตรงกัน [รายการ/ช่วงการวัด, CMC, วิธี] สำหรับแสดงผล
                "lines": [g[1:] for g in getattr(r, "grid", []) if any(x for x in g[1:])],
            }
        else:
            raw_first = cells[0]
            # บรรทัดภาษาอังกฤษของชื่อสาขาที่ตกมาอยู่ต้นเซลล์ผลิตภัณฑ์ เช่น "(food and food products field)"
            lead = raw_first.split("\n")
            while lead and FIELD_EN_LINE_RE.match(lead[0]):
                if "field" not in field_name.lower():
                    field_name = f"{field_name} {lead[0].strip()}".strip()
                lead = lead[1:]
            raw_first = "\n".join(lead)
            first = _strip_cont(raw_first)
            cont = bool(first) and bool(product) and not ITEM_NO_RE.match(first) and (
                getattr(r, "first_cont", False) or continues_previous(product, raw_first, prev_had_first, numbered_doc))
            if cont:
                product = f"{product}\n{first}"
                for it in block:
                    it["product"] = product
            elif first:
                product = first
                block = []
            prev_had_first = bool(first)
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
        if item["method"] and not item["standards"] and standards.inhouse_only(item["method"]):
            flags.append(FLAG_INHOUSE_ONLY)
        elif any(u["kind"] == "unknown_code" for u in un):
            flags.append(FLAG_UNKNOWN_CODE)
        elif item["method"] and not item["standards"]:
            flags.append(FLAG_DESCRIPTION)
        if not item["method"].strip():
            flags.append("ไม่มีข้อความวิธี")
        item["flags"] = flags
        out.append(item)
        block.append(item)
    return out
