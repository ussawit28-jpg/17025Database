"""ดึงข้อมูลรายชื่อและหน้ารายละเอียดห้องปฏิบัติการจากเว็บไซต์ สมอ.

หลักการ:
- เว้นระยะระหว่างคำขอ (ค่าเริ่มต้น 1.5 วินาที) และระบุ User-Agent ของระบบ
- ลองซ้ำแบบหน่วงเวลาเพิ่มขึ้นเมื่อผิดพลาด
- ไม่เก็บข้อมูลบุคคลที่ติดต่อ: ตัด HTML ทิ้งตั้งแต่ป้าย "บุคคลที่ติดต่อ" ก่อนแยกข้อมูล
  และเลือกเก็บเฉพาะฟิลด์ที่อยู่ในรายการที่อนุญาต
"""
from __future__ import annotations

import html as htmlmod
import json
import re
import time
from dataclasses import dataclass, field
from urllib.parse import urlsplit, urlunsplit

import requests

BASE = "https://center.tisi.go.th"
LIST_URL = (
    BASE + "/report/certificate/data_list?draw=1"
    "&columns[0][data]=DT_RowIndex&columns[1][data]=certificate_no"
    "&columns[2][data]=certify_type&columns[3][data]=name"
    "&columns[4][data]=accereditatio_no&columns[5][data]=action"
    "&start=0&length=-1&sort=Lab-Test&filter_search=&filter_type_unit=&filter_province="
)
USER_AGENT = (
    "TISI-17025-ScopeIndex/0.1 (+https://github.com/ussawit28-jpg/17025Database; "
    "nightly scope index, 1 req/1.5s)"
)
LAB_TYPES = {
    "ห้องปฏิบัติการทดสอบ": "testing",
    "ห้องปฏิบัติการสอบเทียบ": "calibration",
}

THAI_DIGITS = str.maketrans("๐๑๒๓๔๕๖๗๘๙", "0123456789")


class FetchError(RuntimeError):
    pass


class StructureError(RuntimeError):
    """โครงสร้างหน้าเว็บต้นทางไม่เป็นไปตามที่คาด"""


class Client:
    def __init__(self, delay: float = 1.5, retries: int = 4, timeout: float = 60):
        self.s = requests.Session()
        self.s.headers["User-Agent"] = USER_AGENT
        self.delay = delay
        self.retries = retries
        self.timeout = timeout
        self._last = 0.0

    def raw_get(self, url: str) -> requests.Response:
        """GET ครั้งเดียว (เว้นระยะเหมือนกัน) คืนผลทุกรหัสสถานะ ใช้กับ robots.txt"""
        wait = self.delay - (time.monotonic() - self._last)
        if wait > 0:
            time.sleep(wait)
        try:
            return self.s.get(url, timeout=self.timeout)
        finally:
            self._last = time.monotonic()

    def get(self, url: str, **kw) -> requests.Response:
        err: Exception | None = None
        for attempt in range(self.retries + 1):
            wait = self.delay - (time.monotonic() - self._last)
            if wait > 0:
                time.sleep(wait)
            try:
                r = self.s.get(url, timeout=self.timeout, **kw)
                self._last = time.monotonic()
                if r.status_code == 200:
                    return r
                if r.status_code in (404, 410):
                    raise FetchError(f"HTTP {r.status_code}: {url}")
                err = FetchError(f"HTTP {r.status_code}: {url}")
            except requests.RequestException as e:
                self._last = time.monotonic()
                err = e
            if attempt < self.retries:
                time.sleep(min(5 * 2**attempt, 120))
        raise FetchError(f"ล้มเหลวหลังลอง {self.retries + 1} ครั้ง: {url}: {err}")


def accreditation_number(raw: str) -> str | None:
    """'ทดสอบ ๐๕๘๙' -> '0589' (เลขอารบิก 4 หลัก)"""
    m = re.search(r"\d+", (raw or "").translate(THAI_DIGITS))
    return m.group(0).zfill(4) if m else None


def fetch_list(client: Client) -> list[dict]:
    r = client.get(LIST_URL)
    try:
        data = r.json()["data"]
    except Exception as e:  # noqa: BLE001
        raise StructureError(f"อ่าน JSON รายชื่อไม่ได้: {e}") from e
    out = []
    for row in data:
        lab_type = LAB_TYPES.get(row.get("certify_type"))
        if not lab_type:
            continue
        m = re.search(r'href="([^"]+)"', row.get("action") or "")
        if not m:
            raise StructureError(f"ไม่พบลิงก์หน้ารายละเอียด id={row.get('id')}")
        out.append(
            {
                "id": row["id"],
                "type": lab_type,
                "name": (row.get("name") or "").strip(),
                "certificate_no": (row.get("certificate_no") or "").strip(),
                "accreditation_raw": (row.get("accereditatio_no") or "").strip(),
                "accreditation_no": accreditation_number(row.get("accereditatio_no") or ""),
                "detail_url": htmlmod.unescape(m.group(1)),
            }
        )
    return out


# ป้ายกำกับในหน้ารายละเอียด -> ชื่อฟิลด์ (รายการที่อนุญาตให้เก็บ)
DETAIL_LABELS = {
    "เลขที่ใบรับรอง": "certificate_no",
    "ความสามารถห้องปฏิบัติการ": "capability",
    "ชื่อห้องปฏิบัติการ": "name",
    "สถานะที่ตั้งห้องปฏิบัติการ": "address",
    "หมายเลขการรับรองที่": "accreditation_raw",
    "มาตรฐานการรับรอง": "standard",
    "วันที่ได้รับการรับรองครั้งแรก": "first_accredited",
    "วันที่ได้รับการรับรองล่าสุด": "last_accredited",
}
SCOPE_LABEL = "ขอบข่ายการรับรองระบบงาน"
CERT_FILE_LABEL = "ไฟล์ใบรับรองระบบงาน"
PERIOD_LABEL = "วันที่ใช้งานขอบข่ายตั้งแต่วันที่"
CONTACT_LABEL = "บุคคลที่ติดต่อ"


def _text(fragment: str) -> str:
    t = re.sub(r"<[^>]+>", " ", fragment)
    t = htmlmod.unescape(t).replace("\xa0", " ")
    return re.sub(r"\s+", " ", t).strip()


def parse_detail(page: str) -> dict:
    """แยกข้อมูลจากหน้ารายละเอียด โดยอ้างอิงป้ายกำกับ ไม่ใช่ลำดับลิงก์"""
    cut = page.find(CONTACT_LABEL)
    if cut < 0:
        raise StructureError("ไม่พบป้าย 'บุคคลที่ติดต่อ' (โครงสร้างหน้าอาจเปลี่ยน)")
    page = page[:cut]  # ทิ้งส่วนข้อมูลบุคคลที่ติดต่อทั้งหมด
    page = re.sub(r"<script.*?</script>|<style.*?</style>", "", page, flags=re.S)

    # แบ่งเป็นบล็อก <div class="col-sm-12"> ... แต่ละบล็อกมีป้าย + ค่า
    blocks = re.split(r'<div class="col-sm-12">', page)
    out: dict = {"scope_urls": [], "cert_urls": []}
    seen_scope_label = False
    for b in blocks:
        # บาง <p> ไม่มีแท็กปิด จึงตัดที่ </p>, <p ถัดไป หรือ </div>
        ps = re.findall(r"<p[^>]*>(.*?)(?=</p>|<p[\s>]|</div>|$)", b, flags=re.S)
        if not ps:
            continue
        label = _text(ps[0]).rstrip(":").strip()
        values = [_text(p) for p in ps[1:]]
        hrefs = [htmlmod.unescape(h) for h in re.findall(r'href="([^"]+)"', b)]
        if label in DETAIL_LABELS:
            out[DETAIL_LABELS[label]] = " ".join(v for v in values if v)
        elif label == SCOPE_LABEL:
            seen_scope_label = True
            out["scope_urls"] = hrefs
        elif label == CERT_FILE_LABEL:
            out["cert_urls"] = hrefs
        elif label == PERIOD_LABEL:
            vals = [v for v in values if v and v != "ถึง"]
            # ค่าอาจว่าง
            out["scope_from"] = vals[0] if len(vals) > 0 else ""
            out["scope_to"] = vals[1] if len(vals) > 1 else ""
    if "certificate_no" not in out or not seen_scope_label:
        raise StructureError("ไม่พบป้าย 'เลขที่ใบรับรอง' หรือ 'ขอบข่ายการรับรองระบบงาน'")
    out["accreditation_no"] = accreditation_number(out.get("accreditation_raw", ""))
    out["province"] = province_of(out.get("address", ""))
    return out


def province_of(address: str) -> str:
    a = address or ""
    m = re.search(r"(?:จังหวัด|จ\.)\s*([ก-๙]+)", a)
    if m:
        return m.group(1)
    if re.search(r"กรุงเทพ|กทม|เขต\s*\S+", a):
        return "กรุงเทพมหานคร"
    return ""


# ส่วนท้ายของ URL ที่เปลี่ยนทุกครั้งที่เปิดหน้า (ตรวจพบภายหลังจะเพิ่มที่นี่)
_VOLATILE_QUERY = re.compile(r"^(?:_|t|ts|token|expires|signature|sig|v)$", re.I)


def stable_url(url: str) -> str:
    """ตัดส่วนที่เปลี่ยนทุกครั้งออก เพื่อใช้ตรวจว่าไฟล์เปลี่ยนหรือไม่"""
    p = urlsplit(url)
    q = "&".join(
        kv for kv in p.query.split("&") if kv and not _VOLATILE_QUERY.match(kv.split("=")[0])
    )
    return urlunsplit((p.scheme, p.netloc, p.path, q, ""))


if __name__ == "__main__":  # pragma: no cover - สำหรับทดลอง
    import sys

    c = Client()
    labs = fetch_list(c)
    print(json.dumps(labs[:2], ensure_ascii=False, indent=1))
    print(len(labs), file=sys.stderr)
