"""ปรับข้อความภาษาไทยที่ได้จาก PDF/Word ให้เป็นรูปมาตรฐาน"""
from __future__ import annotations

import re
import unicodedata

# อักษรไทยช่วง Private Use Area (รูปแบบ Microsoft/Adobe) -> อักขระมาตรฐาน
PUA_MAP = {
    0xF700: "ฐ", 0xF701: "ิ", 0xF702: "ี", 0xF703: "ึ",
    0xF704: "ื", 0xF705: "่", 0xF706: "้", 0xF707: "๊",
    0xF708: "๋", 0xF709: "์", 0xF70A: "่", 0xF70B: "้",
    0xF70C: "๊", 0xF70D: "๋", 0xF70E: "์", 0xF70F: "ญ",
    0xF710: "ั", 0xF711: "ํ", 0xF712: "็", 0xF713: "่",
    0xF714: "้", 0xF715: "๊", 0xF716: "๋", 0xF717: "์",
    0xF718: "ุ", 0xF719: "ู", 0xF71A: "ฺ",
}
_PUA_TABLE = {k: v for k, v in PUA_MAP.items()}

CONS = "ก-ฮ"          # ก-ฮ
TONE = "่-๋"          # ่ ้ ๊ ๋
ABOVE = "ัิ-ื็์ํ"   # ั ิ ี ึ ื ็ ์ ํ
BELOW = "ุ-ฺ"         # ุ ู ฺ
NIKHAHIT = "ํ"
SARA_AA = "า"
SARA_AM = "ำ"

_ws = re.compile(r"[ \t  -  　]+")
_zw = re.compile(r"[​-‍﻿­]")


_SYMBOL_PUA = re.compile("[\uF000-\uF0FF]")


def map_pua(s: str) -> str:
    # อักษร PUA จากฟอนต์ Symbol/Wingdings (หัวข้อย่อย ช่องติ๊ก) -> "•"
    return _SYMBOL_PUA.sub("•", s.translate(_PUA_TABLE))


def fix_sara_am(s: str) -> str:
    # ํ + า (มีวรรณยุกต์คั่นได้) -> ำ   เช่น "จํากัด" -> "จำกัด", "นํ้า" -> "น้ำ"
    s = re.sub(f"{NIKHAHIT}([{TONE}]?){SARA_AA}", lambda m: m.group(1) + SARA_AM, s)
    s = re.sub(f"([{TONE}]){NIKHAHIT}", lambda m: m.group(1) + NIKHAHIT, s)
    # "ก าหนด" -> "กำหนด", "น ้า" -> "น้ำ": พยัญชนะ (+วรรณยุกต์) + เว้นวรรค + า
    # ในภาษาไทยไม่มีคำที่ขึ้นต้นด้วย "า" จึงแก้ได้ปลอดภัย
    s = re.sub(f"([{CONS}])[ ]?([{TONE}]?)[ ]+{SARA_AA}", r"\1\2" + SARA_AM, s)
    s = re.sub(f"([{CONS}])[ ]+([{TONE}]){SARA_AA}", r"\1\2" + SARA_AM, s)
    return s


def reorder_marks(s: str) -> str:
    """จัดลำดับ: พยัญชนะ + สระบน/ล่าง + วรรณยุกต์ (วรรณยุกต์ที่มาก่อนสระบน/ล่างจะถูกสลับ)"""
    s = re.sub(f"([{TONE}])([{BELOW}ัิ-ื])", r"\2\1", s)
    # ซ้ำกัน (ซ้อนสองตัวเหมือนกัน) ให้เหลือตัวเดียว
    s = re.sub(f"([{TONE}{ABOVE}{BELOW}])\\1+", r"\1", s)
    return s


def clean(s: str) -> str:
    """ข้อความสำหรับแสดงผล"""
    if not s:
        return ""
    s = unicodedata.normalize("NFC", s)
    s = map_pua(s)
    s = _zw.sub("", s)
    s = s.replace("\r", "\n")
    s = fix_sara_am(s)
    s = reorder_marks(s)
    s = "\n".join(_ws.sub(" ", line).strip() for line in s.split("\n"))
    s = re.sub(r"\n{3,}", "\n\n", s)
    return s.strip()


THAI_DIGITS = str.maketrans("๐๑๒๓๔๕๖๗๘๙", "0123456789")


def search_form(s: str) -> str:
    """รูปสำหรับค้นหา: ตัวพิมพ์เล็ก เลขอารบิก ตัดเว้นวรรค/ขีด/จุด"""
    s = clean(s).lower().translate(THAI_DIGITS)
    return re.sub(r"[\s\-‐‑–—_./,:;()\[\]]+", "", s)
