"""แยกเลขมาตรฐานออกจากข้อความคอลัมน์ "วิธีทดสอบ/วิธีการสอบเทียบ"

แต่ละมาตรฐานที่พบให้ค่า:
    raw    ข้อความต้นฉบับของมาตรฐานนั้น
    key    องค์กร + เลข + เล่ม/part (ตัดปี/edition ออก) เช่น "IEC 60076-1", "TIS 384-1"
    family องค์กร + เลขหลัก เช่น "IEC 60076", "TIS 384"
    role   "หลัก" หรือ "ถูกอ้างถึง"
    aliases key อื่นที่ควรค้นเจอ เช่น "BS EN ISO 6892-1" -> ["EN ISO 6892-1", "ISO 6892-1"]

วิธีเพิ่มองค์กร/รูปแบบมาตรฐาน: เพิ่มรายการใน ORGS ด้านล่าง (ดู README หัวข้อ "แก้รูปแบบมาตรฐาน")
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field

from .thai_text import THAI_DIGITS, clean

ROLE_MAIN = "หลัก"
ROLE_REF = "ถูกอ้างถึง"

# คำที่ใช้แบ่ง: ข้อความหลังคำเหล่านี้ (ภายในหัวข้อย่อยเดียวกัน) เป็นมาตรฐานที่ "ถูกอ้างถึง"
REFERENCE_WORDS = [
    r"อ้างถึง", r"อ้างอิง(?:จาก|ตาม)?", r"refer(?:s|red)?\s+to", r"referenced?\s+(?:to|from)",
    r"according\s+to", r"base[sd]?\s+(?:on|upon)",
]
REF_RE = re.compile("|".join(f"(?:{w})" for w in REFERENCE_WORDS), re.I)


@dataclass
class Org:
    canonical: str            # ชื่อองค์กรรูปมาตรฐานใน key
    prefix: str               # regex ของคำนำหน้า (ไม่รวมเลข)
    style: str                # วิธีแยกปี: "colon" | "dash_year" | "astm" | "simple"
    number: str = r"[A-Z]{0,3}\s?\d+(?:[.\-]\d+[A-Z]?)*"   # รูปแบบเลขมาตรฐาน
    aliases_from: tuple = ()  # คำนำหน้าย่อยที่ให้สร้าง alias เช่น BS EN ISO -> EN ISO, ISO


# ลำดับสำคัญ: คำนำหน้าที่ยาวกว่า/เฉพาะกว่าต้องมาก่อน
ORGS: list[Org] = [
    Org("TIS", r"(?:มอก\.?|ม\.อ\.ก\.|TIS\.?)", "dash_year", number=r"\d+"),
    Org("ETSI", r"ETSI\s*(?:TS|EN|TR|ES)?", "simple", number=r"\d{3}\s?\d{3}(?:-\d+)*"),
    Org("BS EN ISO", r"BS\s*EN\s*ISO", "colon", aliases_from=("EN ISO", "ISO")),
    Org("BS EN IEC", r"BS\s*EN\s*IEC", "colon", aliases_from=("EN IEC", "IEC")),
    Org("BS EN", r"BS\s*EN", "colon", aliases_from=("EN",)),
    Org("DIN EN ISO", r"DIN\s*EN\s*ISO", "colon", aliases_from=("EN ISO", "ISO")),
    Org("DIN EN", r"DIN\s*EN", "colon", aliases_from=("EN",)),
    Org("EN ISO", r"EN\s*ISO", "colon", aliases_from=("ISO",)),
    Org("EN IEC", r"EN\s*IEC", "colon", aliases_from=("IEC",)),
    # มาตรฐานระดับประเทศที่รับมาตรฐานสากลมาใช้ เช่น MS IEC 60335-1, PNS ISO 5151, AS/NZS IEC 62552.1
    # key เก็บตามที่เขียน (ไม่ตัดคำนำหน้าประเทศ) และมี alias เป็นเลขสากล เพื่อค้นด้วยเลขสากลแล้วพบ
    Org("ADOPT", r"(?:AS\s*/\s*NZS|QS\s*SASO|UAE\.?\s?S|MS|PNS|SASO|GSO|TCVN|SNI|KS\s?C|KS|UNE|NF|SS|SLS|IS|CNS|BS|DIN|AS|NM|NBR|PS)"
        r"(?:\s*/?\s*(?:GSO|SASO|EN))?"
        r"\s*/?\s*(?P<intl>ISO\s*/\s*IEC|EN\s*ISO|EN\s*IEC|IEC\s*CISPR|ISO|IEC|CISPR|EN)", "colon",
        number=r"\d+(?:[.\-]\d+)*"),
    Org("ISO/IEC", r"ISO\s*/\s*IEC", "colon"),
    Org("IEC/IEEE", r"IEC\s*/\s*IEEE", "colon", aliases_from=("IEC",)),
    Org("IEC/EN", r"IEC\s*/\s*EN", "colon", aliases_from=("IEC",)),
    Org("AS/NZS", r"AS\s*/\s*NZS", "colon", number=r"(?:CISPR\s?)?\d+(?:[.\-]\d+)*"),
    Org("ANSI/AHRI", r"ANSI\s*/\s*AHRI", "dash_year", number=r"\d+(?:/\d+)?", aliases_from=("AHRI",)),
    Org("ANSI/ASHRAE", r"ANSI\s*/\s*ASHRAE(?:\s*Standard)?", "colon", number=r"\d+(?:\.\d+)?", aliases_from=("ASHRAE",)),
    Org("IES", r"(?:ANSI\s*/\s*)?IES(?:NA)?", "dash_year", number=r"(?:LM|TM|RP)\s?-\s?\d+(?:\.\d+)?"),
    Org("ICEA", r"(?:ANSI\s*/\s*)?ICEA", "dash_year", number=r"[STP]\s?-\s?\d+\s?-\s?\d+"),
    Org("ANSI/UL", r"ANSI\s*/\s*UL", "colon", aliases_from=("UL",)),
    Org("ANSI/IEEE", r"ANSI\s*/\s*IEEE(?:\s*Std\.?)?", "dash_year", number=r"[A-Z]?\d+(?:\.\d+)*",
        aliases_from=("IEEE",)),
    Org("ISO", r"ISO(?:\s*/\s*(?:TS|TR|PAS))?", "colon"),
    Org("IEC", r"IEC(?:\s*/\s*(?:TS|TR|PAS))?", "colon"),
    Org("CISPR", r"CISPR", "colon"),
    Org("EN", r"EN", "colon"),
    Org("BS", r"BS", "colon"),
    Org("DIN", r"DIN", "colon"),
    Org("JIS", r"JIS", "colon", number=r"[A-Z]\s?\d+(?:-\d+)*"),
    Org("ASTM", r"ASTM", "astm", number=r"[A-Z]\s?\d+(?:\.\d+)?(?:/[A-Z]\s?\d+M?)?M?"),
    Org("UL", r"UL", "colon", number=r"\d+[A-Z]?(?:-\d+)*"),
    Org("IEEE", r"IEEE(?:\s*Std\.?)?", "dash_year", number=r"[A-Z]?\d+(?:\.\d+)*"),
    Org("ANSI", r"ANSI", "dash_year", number=r"[A-Z]?\s?\d+(?:\.\d+)*"),
    Org("GB/T", r"GB\s*/\s*T", "dash_year", number=r"\d+(?:\.\d+)*"),
    Org("GB", r"GB", "dash_year", number=r"\d+(?:\.\d+)*"),
    Org("GSO ECE", r"GSO\s*(?:UN\s*)?ECE\s*R?", "simple", number=r"\d+"),
    Org("GSO", r"GSO", "dash_year", number=r"\d+"),
    Org("UN R", r"(?:UN\s*/?\s*ECE|UNECE|UN|ECE)\s*(?:Regulation|Reg\.)?\s*(?:No\.?)?\s*R?", "un",
        number=r"\d+(?:-[A-Z])?"),
    Org("FMVSS", r"(?:FMVSS|Federal\s+Motor\s+Vehicle\s+Safety\s+Standard)\s*(?:No\.?)?", "simple", number=r"\d+[a-z]?"),
    Org("OIML", r"OIML", "colon", number=r"[RDG]\s?\d+(?:-\d+)*"),
    Org("EURAMET cg-", r"EURAMET\s*(?:/\s*)?(?:Calibration\s+Guide\s*(?:No\.?)?|cg\s*-?)", "simple",
        number=r"\d+"),
    Org("DKD-R", r"DKD\s*[-–]?\s*R", "colon", number=r"\d+(?:-\d+)*"),
    Org("NIST", r"NIST\s*(?:SP|Special\s+Publication|Technical\s+Note|TN|Handbook|HB|IR)", "simple",
        number=r"\d+(?:-\d+)?"),
    Org("ILAC", r"ILAC\s*-?", "simple", number=r"[GP]\s?\d+"),
    Org("AOAC", r"AOAC[\s\S]{0,80}?", "simple", number=r"\d{3,4}\.\d{2}(?![\d])"),
    Org("US EPA", r"(?:U\.?S\.?\s*)?EPA\s*,?\s*(?:Compendium\s+)?(?:Method)?", "simple", number=r"(?:TO-)?\d+(?:\.\d+)?[A-Z]?"),
    Org("AWWA", r"(?:ANSI\s*/\s*)?AWWA", "dash_year", number=r"[A-Z]\d{3}"),
    Org("APHA", r"(?:(?:APHA|AWWA|Standard\s+Methods\s+for\s+the\s+Examination)[\s\S]{0,200}?(?:Part|Section|Method)|SM)",
        "simple", number=r"\d{4}(?:\s?-?\s?[A-Z][A-Za-z0-9+\-]*)?(?:\s?[A-H](?:\.\d+)?)?(?![\d])"),
    Org("SASO", r"SASO", "dash_year", number=r"\d+"),
    Org("INMETRO", r"INMETRO(?:\s+REGULATION|\s+Portaria|\s+Ordinance)?\s*(?:No\.?)?\s*#?", "simple", number=r"\d+"),
    Org("CFR", r"(?:\d+\s*)?CFR\s*(?:Part)?", "simple", number=r"\d+(?:\.\d+)?"),
    Org("GIT", r"(?:สวอ\.?|GIT)", "dash_year", number=r"\d+"),
    Org("PEA", r"(?:PEA|Provincial\s+Electricity\s+Authority)\s*(?:Specification|Spec\.?)?\s*(?:No\.?\s*:?)?", "simple",
        number=r"[A-Z]{1,6}\s?-\s?\d+"),
    Org("MEA", r"(?:MEA|Metropolitan\s+Electricity\s+Authority)\s*(?:Specification|Spec\.?)?\s*(?:No\.?\s*:?)?", "simple",
        number=r"(?:[A-Z]{1,6}\s?-\s?)?\d+(?:-\d+)?"),
    Org("ANSI/NEMA", r"ANSI\s*/\s*NEMA", "dash_year", number=r"[A-Z]{0,2}\s?\d+(?:\.\d+)*[A-Z]?",
        aliases_from=("NEMA",)),
    Org("NEMA", r"NEMA", "dash_year", number=r"[A-Z]{0,2}\s?\d+(?:\.\d+)*[A-Z]?"),
    Org("SANS", r"SANS", "colon"),
    Org("SPAN TS", r"SPAN\s*TS", "colon", number=r"\d+"),
    Org("SS", r"SS", "colon", number=r"\d+(?=\s*:\s*(?:19|20)\d{2})"),
    Org("MIL-STD", r"MIL\s*-?\s*STD\s*-?", "simple", number=r"\d+[A-Z]?(?:-\d+)?"),
    Org("Telcordia GR", r"(?:Telcordia\s*)?GR\s*-", "simple", number=r"\d+\s*-\s*CORE"),
    Org("USP", r"(?:USP|United\s+States\s+Pharmacopeia)[^<(\n]{0,25}?", "simple", number=r"[<(]\s*\d+\s*[>)]"),
    # ASME BPVC: Section II Part A SA-370 (วัสดุ) และเลขหมวดโรมัน เช่น ASME IX, ASME Section V, ASME VIII Division 1
    Org("ASME SA", r"ASME\s*(?:BPVC\s*)?(?:Sec(?:tion|\.)?\s*)?II\s*,?\s*(?:Part\s*)?[A-D]\s*[-–:,]?", "simple",
        number=r"S[AFB]\s?-?\s?\d+[A-Z]?"),
    Org("ASME BPVC", r"ASME\s*BPVC[^\n]{0,80}?Method", "simple", number=r"S[AE]-\d+"),
    Org("ASME BPVC Sec", r"ASME\s*(?:BPVC\s*|B&PV\s*Code\s*)?(?:Sec(?:tion|\.)?\s*)?", "simple",
        number=r"(?:XIII|XII|XI|IX|VIII|VII|VI|IV|V|III|II|I)(?![A-Za-z0-9])(?:\s*,?\s*Div(?:ision|\.)?\s*\d)?"),
    Org("ASME", r"ASME", "simple", number=r"(?:[A-Z]{1,2}\s?-?\s?)?\d+(?:\.\d+)*"),
    Org("DNV", r"DNV\s*(?:GL)?\s*-?", "simple", number=r"(?:OS|ST|RP|CG|RU)\s?-\s?[A-Z]\d+"),
    Org("API MPMS", r"(?:API\s*MPMS|Manual\s+of\s+Petroleum\s+Measurement\s+Standards?)\s*,?\s*(?:Chapter|Ch\.?)?",
        "simple", number=r"\d+(?:\.\d+)*"),
    Org("API", r"API\s*(?:SPECIFICATION|SPEC\.?|STANDARD|STD\.?|RP|Recommended\s+Practice|MPMS)?", "simple",
        number=r"\d+[A-Z]{0,2}(?:\.\d+)*"),
    Org("AASHTO/AWS", r"AASHTO\s*/\s*AWS", "colon", number=r"[A-Z]\d+(?:\.\d+)*(?:/[A-Z]\d+(?:\.\d+)*M)?",
        aliases_from=("AWS",)),
    Org("AASHTO", r"AASHTO", "colon", number=r"[A-Z]\s?\d+(?:-\d+)?"),
    Org("AWS", r"AWS", "colon", number=r"[A-Z]\d+(?:\.\d+)*(?:/[A-Z]\d+(?:\.\d+)*M)?"),
    Org("CSA", r"(?:CAN\s*/\s*)?CSA\s*-?", "colon", number=r"[A-Z]\d+(?:\.\d+)*(?:\s*No\.?\s*\d+(?:[.\-]\d+)*)?"),
    Org("AS", r"AS", "colon", number=r"\d+(?:[.\-]\d+)*"),
    Org("UKAS LAB", r"UKAS\s*LAB", "colon", number=r"\d+"),
    Org("SMM", r"SMM\s*-?", "simple", number=r"\d{2}-\d+"),
    Org("ICUMSA", r"ICUMSA\.?\s*(?:Method)?", "simple", number=r"(?:SPS|GS)\s?-?\s?\d+(?:/\d+)*(?:-\d+)?"),
    Org("EGAT", r"EGAT", "simple", number=r"[A-Z]{2,4}(?=\s*ed\.?\s*\d)"),
    Org("CEC", r"CEC", "simple", number=r"[A-Z]-\d+(?=-\d{2}\b)"),
    Org("NBTC TS", r"(?:NBTC\s*TS|NTC\s*TS|ก(?:ส)?ทช\.?\s*มท\.?)", "dash_year", number=r"\d{4}"),
    Org("CPSC", r"(?:US\s*)?CPSC\s*-?\s*", "simple", number=r"CH-[A-Z]\s?\d{4}-\d+(?:\.\d+)?"),
    Org("3GPP TS", r"3GPP\s*TS", "simple", number=r"\d{2}\.\d{3}(?:-\d+)?"),
    Org("Ph. Eur.", r"(?:European\s+Pharmacopoeia|Ph\.?\s*Eur\.?)", "simple", number=r"\d{1,2}\.\d"),
    Org("ANSI/AAMI", r"ANSI\s*/\s*AAMI", "colon", number=r"[A-Z]{1,3}\s?\d+(?:-\d+)?"),
    Org("SAE", r"SAE", "simple", number=r"[JA]\s?\d+"),
    Org("AATCC", r"AATCC(?:\s*(?:TM|test\s+method|Test\s+Method))?", "dash_year", number=r"\d+"),
    Org("UAE.S", r"UAE\.?\s?S", "colon", number=r"\d+(?:-\d+)*"),
    Org("PNS", r"PNS", "colon", number=r"\d+(?:-\d+)*"),
    Org("TCVN", r"TCVN", "colon", number=r"\d+(?:-\d+)*"),
    Org("QC/T", r"QC\s*/\s*T", "dash_year", number=r"\d+"),
    Org("AHRI", r"AHRI(?:\s*Standard)?", "dash_year", number=r"\d+(?:/\d+)?"),
    Org("ASHRAE", r"ASHRAE(?:\s*Standard)?", "colon", number=r"\d+(?:\.\d+)?"),
    Org("NACE", r"NACE\s*(?:Standard)?", "dash_year", number=r"(?:TM|MR|SP|RP)\s?\d{4}"),
    Org("IPC", r"IPC\s*-?", "simple",
        number=r"TM\s?-\s?650(?:[\s,]*(?:method(?:\s+number)?|No\.?)?\s*\d+(?:\.\d+)+[A-Z]?)?"),
    Org("CIE", r"CIE", "colon", number=r"(?:S\s?)?\d+(?:-\d+)?"),
    Org("UOP", r"UOP", "dash_year", number=r"\d{3,4}"),
    Org("EU Directive", r"(?:EU\s*)?(?:Council\s+)?Directive\s*(?:\(E[CU]\)|E[CU])?", "simple",
        number=r"\d{2,4}/\d{1,4}/(?:EEC|EC|EU)"),
    Org("EU Regulation", r"(?:Commission\s+)?Regulation\s*(?:\(E[CU]\)|E[CU])", "simple", number=r"\d{1,4}/\d{2,4}"),
    Org("CEN/TS", r"CEN\s*/\s*TS", "colon"),
    Org("ABS", r"ABS(?:\s+Rules[^\n]{0,60}?)?", "simple", number=r"Part\s*\d+"),
    Org("BV", r"(?:BUREAU\s+VERITAS|BV)", "simple", number=r"NR\s?\d+"),
    Org("KR", r"KR", "simple", number=r"Part\s*\d+"),
    Org("ClassNK", r"(?:Class\s*)?NK", "simple", number=r"Part\s*[A-Z]{1,2}(?![A-Za-z])"),
    Org("Lloyd's Register", r"Lloyd[’']?s\s+Register(?:\s+Rulefinder)?", "simple",
        number=r"(?=\s*:?\s*(?:19|20)\d{2})"),
    Org("NORSOK", r"NORSOK(?:\s*Standard)?\s*:?", "colon", number=r"[A-Z]\s?-\s?\d+"),
    Org("TLAS", r"TLAS", "simple", number=r"G\s?-?\s?\d+"),
    Org("EA", r"EA\s*-", "simple", number=r"\d+/\d+"),
    Org("ASM Handbook", r"ASM\s+Handbook\s*,?\s*(?:Vol(?:ume|\.)?)?", "simple", number=r"\d+[A-Z]?"),
    Org("OPK", r"OPK", "simple", number=r"\d{6}"),
    Org("GAFTA", r"GAFTA", "simple", number=r"\d+"),
    Org("EFC", r"EFC", "simple", number=r"\d+"),
    Org("AAMA", r"AAMA", "dash_year", number=r"\d+(?:\.\d+)?"),
    Org("KWS", r"KWS", "colon", number=r"\d+(?:-\d+)*"),
    Org("AHAM", r"(?:ANSI\s*/\s*)?AHAM", "dash_year", number=r"[A-Z]{2,4}\s?-\s?\d+"),
    Org("GMW", r"GMW", "colon", number=r"\d+"),
    Org("NOM", r"NOM\s*-", "simple", number=r"\d{3}\s?-\s?[A-Z]{3,5}(?:/\d+)?"),
    Org("NF", r"NF", "colon", number=r"[A-Z]\s?\d{2}-\d{3}(?:-\d+)*"),
    Org("IP", r"IP", "simple", number=r"\d{2,3}(?=\s*[-/]\s*\d{2}\b)"),
    Org("IS", r"IS", "colon", number=r"\d+(?:\s*\(Part\s*\d+\))?"),
    Org("MS", r"MS", "colon", number=r"\d+(?:-\d+)*"),
    Org("SNI", r"SNI", "colon", number=r"\d+(?:-\d+)*"),
    Org("KS", r"KS", "colon", number=r"(?:[A-Z]\s?)?\d+(?:-\d+)*"),
    Org("CNS", r"CNS", "colon", number=r"\d+"),
    Org("JASO", r"JASO", "colon", number=r"[A-Z]\s?\d+"),
    Org("FDA BAM", r"(?:US\s*)?FDA\s*(?:BAM|Bacteriological\s+Analytical\s+Manual)[^0-9]{0,40}?(?:Chapter|Ch\.)?", "simple", number=r"\d+"),
]

# วิธีภายในของห้องปฏิบัติการ
INHOUSE_RE = re.compile(
    r"(?:in[\s\-]?house\s*(?:method)?|วิธีภายใน(?:ของห้องปฏิบัติการ)?|laboratory\s+(?:developed\s+)?method)"
    r"(?:\s*[:\-]?\s*(?P<code>[A-Z][A-Z0-9]*(?:[\-/.][A-Z0-9]+)+|[A-Z]{1,6}\d{2,}[A-Z0-9]*))?",
    re.I,
)

_YEAR = r"(?:19|20)\d{2}|25\d{2}|24\d{2}"


@dataclass
class Std:
    raw: str
    key: str
    family: str
    role: str
    org: str
    aliases: list = field(default_factory=list)
    start: int = 0
    end: int = 0

    def as_dict(self) -> dict:
        d = {"raw": self.raw, "key": self.key, "family": self.family, "role": self.role}
        if self.aliases:
            d["aliases"] = self.aliases
        return d


# องค์กรที่คำนำหน้าเป็นคำภาษาอังกฤษทั่วไป ให้จับแบบไม่สนตัวพิมพ์เล็ก/ใหญ่
_CASE_INSENSITIVE = {"EURAMET cg-", "INMETRO", "USP", "Telcordia GR", "PEA", "MEA", "ICUMSA", "FMVSS", "Ph. Eur.", "AATCC", "NIST", "AOAC", "APHA", "FDA BAM", "US EPA", "UN R",
                     "UKAS LAB", "API", "ASME SA", "ASME BPVC Sec", "EU Directive", "EU Regulation", "BV",
                     "Lloyd's Register", "NORSOK", "ASM Handbook", "IPC", "CFR", "API MPMS"}
# องค์กรที่ key ไม่มีเลข (ชื่อเอกสารเป็นชื่อเฉพาะ)
_NO_NUMBER = {"EGAT", "Lloyd's Register", "ClassNK"}


def _compile():
    pats = []
    for o in ORGS:
        # ขอบซ้าย: ต้องไม่ติดตัวอักษร/ตัวเลขอังกฤษ (ไม่ให้ "UL" จับใน "MODULE")
        rx = re.compile(
            r"(?<![A-Za-z0-9])" + f"(?P<prefix>{o.prefix})"
            + r"[\s.:#\-]*(?:No\.?\s*|Std\.?\s*)?" + f"(?P<num>{o.number})",
            re.I if o.canonical in _CASE_INSENSITIVE else 0,
        )
        pats.append((o, rx))
    return pats


_PATTERNS = _compile()


def _norm_num(num: str) -> str:
    num = num.translate(THAI_DIGITS)
    num = re.sub(r"\s+", "", num)
    return num.upper()


def _tis_key(text: str, m: re.Match) -> tuple[str, str, int]:
    """มอก. <เลข> [เล่ม|Part <n>[(m)]] [-ปี]  คืน (key, family, end)"""
    num = _norm_num(m.group("num"))
    end = m.end()
    rest = text[end:end + 40]
    part = None
    pm = re.match(r"\s*(?:เล่ม|Part|ส่วนที่|ภาค)\s*(\d+(?:\s*\(\s*\d+\s*\))?)", rest, re.I)
    if pm:
        part = re.sub(r"\s+", "", pm.group(1))
        end += pm.end()
        rest = text[end:end + 30]
    ym = re.match(r"\s*[-–]\s*(?:" + _YEAR + r")(?:\s*\(\s*\d{4}\s*\))?", rest)
    if ym:
        end += ym.end()
    family = f"TIS {num}"
    key = family + (f"-{part}" if part else "")
    return key, family, end


def _split_year(num: str, style: str) -> str:
    """ตัดปีที่ติดมากับเลข (เช่น 'E415-17', '2978-2008')"""
    if style == "astm":
        num = re.sub(r"-\d{2}(?:\d{2})?[A-Za-zε]?\d?$", "", num)
    elif style in ("dash_year", "colon"):
        parts = num.split("-")
        if len(parts) >= 2 and re.fullmatch(_YEAR, parts[-1]):
            num = "-".join(parts[:-1])
    return num


def _family(org: Org, num: str) -> str:
    if org.canonical in ("ASTM", "FMVSS", "ILAC", "AOAC", "US EPA", "SAE", "KS", "JASO", "CNS",
                         "FDA BAM", "AATCC", "GSO", "GSO ECE", "SASO", "INMETRO"):
        return f"{org.canonical} {num}"
    if org.canonical in ("NBTC TS", "CPSC", "ETSI", "3GPP TS", "Ph. Eur.", "ANSI/AAMI"):
        return f"{org.canonical} {num}"
    if org.canonical in ("UKAS LAB", "SMM", "ICUMSA", "ASME BPVC", "EGAT", "CEC"):
        return f"{org.canonical} {num}"
    if org.canonical in ("PEA", "MEA", "DNV", "SPAN TS", "SS", "SANS", "USP", "API", "GIT"):
        return f"{org.canonical} {num}" if org.canonical not in ("SANS",) else f"SANS {num.split('-')[0]}"
    if org.canonical == "MIL-STD":
        return f"MIL-STD-{num.split('-')[0]}"
    if org.canonical == "Telcordia GR":
        return f"Telcordia GR-{num}-CORE"
    if org.canonical in ("ANSI/NEMA", "NEMA", "AWS", "AASHTO/AWS", "AS", "CSA", "ASME", "ICEA", "NOM", "NACE",
                         "QC/T", "AHRI", "ANSI/AHRI", "ASHRAE", "ANSI/ASHRAE", "OPK", "GAFTA", "EFC", "AAMA",
                         "EU Directive", "EU Regulation", "ASM Handbook", "PEA", "CIE", "IP", "KWS", "TCVN", "PNS",
                         "AHAM", "GMW", "AWWA", "UOP", "API MPMS"):
        return f"{org.canonical} {num}"
    if org.canonical == "EURAMET cg-":
        return f"EURAMET cg-{num}"
    if org.canonical == "CFR":
        return f"CFR {num.split('.')[0]}"
    if org.canonical == "APHA":
        return f"APHA {num[:4]}"
    if org.canonical == "UN R":
        return f"UN R{num.split('-')[0]}"
    if org.canonical == "DKD-R":
        return f"DKD-R {num.split('-')[0]}"
    if org.canonical == "JIS":
        return f"JIS {num.split('-')[0]}"
    if org.canonical in ("GB", "GB/T", "IEEE", "ANSI", "ANSI/IEEE", "AS/NZS"):
        head = re.split(r"[.\-]", num)[0]
        return f"{org.canonical} {head}"
    if org.canonical == "OIML":
        return f"OIML {num.split('-')[0]}"
    head = num.split("-")[0]
    return f"{org.canonical} {head}"


def _consume_tail(text: str, pos: int) -> int:
    """ขยายช่วง raw ให้รวมปี/ฉบับ/แก้ไขที่ตามมา เช่น ':2004', ' Edition 3.0 2011-04', '+A1:2012'"""
    tail = re.compile(
        r"(?:\s*[:\-–]\s*(?:" + _YEAR + r")(?:[-/]\d{2})?[a-z]?"
        r"|\s*\(\s*(?:" + _YEAR + r")\s*\)"
        r"|\s*(?:Edition|Ed\.|Ed)\s*\d+(?:\.\d+)?"
        r"|\s*(?:Rev(?:ision)?\.?)\s*\d+(?:\.\d+)?(?:\s*-\s*\d+\s*series)?"
        r"|\s*\d{2}\s*series(?:\s+of\s+amendments)?"
        r"|\s*(?:\+|/)\s*(?:A|AMD|Amd|AC|COR|Cor)\s*\d+(?:\s*:\s*(?:" + _YEAR + r"))?"
        r"|\s+(?:" + _YEAR + r")(?:-\d{2})?(?![\d.])"
        r"|-\d{2}[a-z]?(?:ε\d)?(?![\d.])"
        r"|\s*:\s*\d{2}(?![\d.])"
        r"|\s*\((?:R|Reconfirmed|reaffirmed|Amended)\s*\d{4}\)"
        r"|\s*\(\s*Reapproved\s*\d{4}\s*\)"
        r"|[a-z](?=\W|$)"
        r")",
        re.I,
    )
    while True:
        m = tail.match(text, pos)
        if not m or m.end() == pos:
            return pos
        pos = m.end()


def _intl(m: re.Match) -> str:
    """ชื่อมาตรฐานสากลที่ถูกรับมาใช้ (ใช้ทำ alias/family) เช่น IEC CISPR -> CISPR"""
    v = re.sub(r"\s*/\s*", "/", re.sub(r"\s+", " ", m.group("intl").upper()))
    return "CISPR" if v == "IEC CISPR" else v


def _special_key(org: Org, m: re.Match, num: str) -> tuple[str, str] | None:
    """key ของรูปแบบที่ไม่ใช่ '<องค์กร> <เลข>' คืน (key, เลขที่ใช้ทำ alias)"""
    c = org.canonical
    if c == "ADOPT":
        nat = re.sub(r"\s*/\s*", "/", re.sub(r"\s+", " ", m.group("prefix")[: m.start("intl") - m.start()].strip().upper()))
        nat = nat.rstrip("/ ")
        nat = {"UAE.S": "UAE.S", "UAES": "UAE.S", "UAE. S": "UAE.S", "KSC": "KS C"}.get(nat.replace(" ", "") if nat.startswith("UAE") else nat, nat)
        return f"{nat} {_intl(m)} {num}", num
    if c == "ASME SA":
        mm = re.match(r"(S[AFB])-?(\d+[A-Z]?)", num)
        return (f"ASME {mm.group(1)}-{mm.group(2)}", num) if mm else None
    if c == "ASME BPVC Sec":
        mm = re.match(r"([IVX]+)(?:,?DIV(?:ISION|\.)?(\d))?", num)
        if not mm:
            return None
        return f"ASME BPVC {mm.group(1)}" + (f" Div {mm.group(2)}" if mm.group(2) else ""), num
    if c in ("ABS", "KR"):
        return f"{c} Part {re.sub(r'\D', '', num)}", num
    if c == "ClassNK":
        return f"ClassNK Part {num.replace('PART', '')}", num
    if c == "BV":
        return f"BV NR{re.sub(r'\D', '', num)}", num
    if c == "Lloyd's Register":
        return "Lloyd's Register", ""
    if c == "IPC":
        mm = re.search(r"(\d+(?:\.\d+)+[A-Z]?)$", num)
        return ("IPC-TM-650" + (f" {mm.group(1)}" if mm else ""), num)
    if c in ("TLAS", "NORSOK"):
        return f"{c} {re.sub(r'^([A-Z])-?', r'\1-', num)}", num
    if c == "EA":
        return f"EA-{num}", num
    if c == "IES":
        return f"IES {num}", num
    return None


def _special_family(org: Org, key: str, num: str, m: re.Match) -> str:
    if org.canonical == "ADOPT":
        return f"{_intl(m)} {num.split('-')[0].split('.')[0]}"
    if org.canonical == "ASME BPVC Sec":
        return key.split(" Div")[0]
    if org.canonical == "IPC":
        return "IPC-TM-650"
    return key


def find_standards(text: str) -> list[Std]:
    """หามาตรฐานทั้งหมดในข้อความ (ยังไม่กำหนดบทบาท)"""
    text = clean(text)
    found: list[Std] = []
    taken: list[tuple[int, int]] = []

    def overlaps(a, b):
        return any(not (b <= s or a >= e) for s, e in taken)

    for org, rx in _PATTERNS:
        for m in rx.finditer(text):
            if overlaps(m.start(), m.end()):
                continue
            if org.canonical == "TIS":
                key, family, end = _tis_key(text, m)
                end = _consume_tail(text, end)
                aliases = []
            else:
                num = _norm_num(m.group("num"))
                if org.canonical == "APHA":
                    num = num.replace("-", "")
                if org.canonical in ("ASTM", "AWS", "AASHTO/AWS"):
                    num = re.sub(r"/[A-Z]\d+(?:\.\d+)*M?$", "", num)  # E8/E8M -> E8
                if org.canonical == "USP":
                    num = "<" + re.sub(r"\D", "", num) + ">"
                if org.canonical == "ETSI":
                    num = re.sub(r"^(\d{3})(\d{3})", r"\1 \2", num.replace(" ", ""))
                if org.canonical in ("SMM", "ICUMSA"):
                    num = re.sub(r"[\s]", "", num)
                    num = re.sub(r"^(SPS|GS)-?", r"\1-", num) if org.canonical == "ICUMSA" else num
                if org.canonical == "CSA":
                    num = re.sub(r"NO\.?", " NO. ", num).replace("  ", " ").strip()
                num = _split_year(num, org.style)
                num = num.rstrip(".-")
                if org.canonical == "AS":
                    num = num.replace("-", ".")  # AS 1544-2 = AS 1544.2
                if not re.search(r"\d", num) and org.canonical not in _NO_NUMBER and org.canonical != "ASME BPVC Sec":
                    continue
                key = f"{org.canonical} {num}"
                special = _special_key(org, m, num)
                if special:
                    key, num = special
                if org.canonical in ("UN R", "EURAMET cg-"):
                    key = f"{org.canonical}{num}"
                elif org.canonical == "MIL-STD":
                    key = f"MIL-STD-{num}"
                elif org.canonical == "Telcordia GR":
                    num = re.sub(r"-?CORE", "", num)
                    key = f"Telcordia GR-{num}-CORE"
                if org.canonical == "DKD-R":
                    key = f"DKD-R {num}"
                family = _family(org, num) if not special else _special_family(org, key, num, m)
                end = _consume_tail(text, m.end())
                aliases = [f"{a} {num}" for a in org.aliases_from]
                if org.canonical == "ADOPT":
                    aliases = [f"{_intl(m)} {num}"]
                # เลข IEC แบบเก่าก่อนปี 2540 (1997) ไม่มี 60000 นำหน้า เช่น IEC 227-2 = IEC 60227-2
                if org.canonical in ("IEC", "BS EN IEC", "EN IEC", "IEC/EN") or "IEC" in org.aliases_from or (
                        org.canonical == "ADOPT" and _intl(m) == "IEC"):
                    mm = re.match(r"(\d{1,4})((?:-.*)?)$", num)
                    if mm and int(mm.group(1)) < 1000 and (org.canonical != "ADOPT" or _intl(m) == "IEC"):
                        aliases.append(f"IEC {60000 + int(mm.group(1))}{mm.group(2)}")
            raw = text[m.start():end].strip()
            found.append(Std(raw=raw, key=key, family=family, role=ROLE_MAIN, org=org.canonical,
                             aliases=aliases, start=m.start(), end=end))
            taken.append((m.start(), end))
    for m in INHOUSE_RE.finditer(text):
        if overlaps(m.start(), m.end()):
            continue
        code = (m.group("code") or "").upper()
        key = f"IN-HOUSE {code}".strip()
        found.append(Std(raw=m.group(0).strip(), key=key, family="IN-HOUSE", role=ROLE_MAIN,
                         org="IN-HOUSE", start=m.start(), end=m.end()))
        taken.append((m.start(), m.end()))
    found.sort(key=lambda s: s.start)
    return found


_BULLET = re.compile(r"^\s*(?:[-–•▪●*]|\d{1,2}[.)]\s|\(\d{1,2}\)|[a-z]\))\s*")


# บรรทัดที่จบด้วยคำนำหน้าองค์กรที่ยังไม่มีเลข เช่น "... based on BS" + บรรทัดถัดไป "EN 14582" = มาตรฐานเดียวกันที่ขึ้นบรรทัด
_DANGLING_PREFIX = re.compile(
    r"(?<![A-Za-z])(?:BS|DIN|EN|ANSI|ASTM|ISO|IEC|JIS|US|U\.S\.|NF|UNE|AS\s*/\s*NZS|AS|MS|GSO|SASO|PNS|UL|IEEE|มอก\.?)\s*$")


def split_segments(text: str) -> list[str]:
    """แบ่งข้อความในเซลล์เป็นหัวข้อย่อย: ขึ้นหัวข้อใหม่เมื่อบรรทัดเริ่มด้วยขีด/ลำดับ
    หรือบรรทัดเริ่มด้วยเลขมาตรฐานใหม่ (ยกเว้นบรรทัดก่อนหน้าลงท้ายด้วยคำอ้างถึง)"""
    lines = [l for l in clean(text).split("\n") if l.strip()]
    segs: list[str] = []
    for line in lines:
        starts_new = bool(_BULLET.match(line))
        if not starts_new and segs:
            prev = segs[-1].rstrip()
            ends_with_ref = bool(re.search(f"(?:{REF_RE.pattern})\\s*[:\\-]?$", prev, re.I)) or \
                prev.endswith((",", "/", "and", "และ", "&")) or bool(_DANGLING_PREFIX.search(prev))
            begins_std = bool(find_standards(line)) and find_standards(line)[0].start <= 2
            starts_new = begins_std and not ends_with_ref
        if starts_new or not segs:
            segs.append(line)
        else:
            segs[-1] += "\n" + line
    return segs


_LAB_CODE = re.compile(r"(?<![A-Za-z0-9ก-๙])[A-Zก-ฮ]{1,6}\.?(?:\d+(?:\.\d+)*)?(?:[-/][A-Z0-9ก-ฮ]{1,8}\.?){1,6}(?![A-Za-z0-9])")
_CODE_LIKE = re.compile(r"(?<![A-Za-z])[A-Z]{2,}[\s.\-/#]*(?:No\.?\s*)?[A-Z]?\s?\d")


def unparsed_segments(text: str) -> list[dict]:
    """หัวข้อย่อยที่ไม่พบมาตรฐานเลย แยกเป็น 'อาจเป็นมาตรฐานที่ยังไม่รู้จัก' กับ 'คำบรรยาย'"""
    out = []
    for seg in split_segments(text):
        if find_standards(seg) or extract(seg):
            continue
        body = _BULLET.sub("", seg).strip()
        if not body or re.fullmatch(r"[-–\s.]*", body):
            continue
        kind = "unknown_code" if _CODE_LIKE.search(body) else "description"
        out.append({"text": body, "kind": kind})
    return out


def inhouse_only(text: str) -> bool:
    """ข้อความวิธีระบุวิธีภายในของห้องปฏิบัติการ แต่ไม่มีมาตรฐานภายนอกเลย"""
    return bool(INHOUSE_RE.search(clean(text))) and not extract(text)


def extract(text: str) -> list[dict]:
    """แยกมาตรฐานพร้อมบทบาทจากข้อความวิธี คืนรายการ dict (รวมรายการ key ซ้ำในแถวเดียวกัน
    โดยบทบาท "หลัก" มีลำดับเหนือกว่า "ถูกอ้างถึง")"""
    out: dict[str, Std] = {}
    for seg in split_segments(text):
        stds = find_standards(seg)
        refm = REF_RE.search(clean(seg))
        cut = refm.start() if refm else None
        if cut is not None and not any(s.start < cut for s in stds):
            # ส่วนก่อนคำอ้างถึงไม่มีมาตรฐานที่รู้จัก แต่มีรหัสวิธี เช่น "WI-EIE-WW-03 based on ..."
            # ถือเป็นวิธีภายในของห้องปฏิบัติการ (หลัก)
            head = clean(seg)[:cut]
            cm = _LAB_CODE.search(head)
            if cm:
                code = cm.group(0).upper()
                stds.insert(0, Std(raw=cm.group(0), key=f"IN-HOUSE {code}", family="IN-HOUSE",
                                   role=ROLE_MAIN, org="IN-HOUSE", start=cm.start(), end=cm.end()))
        if stds and all(s.org == "IN-HOUSE" for s in stds):
            # วิธีภายในที่ไม่อ้างถึงมาตรฐานใด ไม่นับเป็นมาตรฐาน (ติดธงแยกที่ตัวอ่านขอบข่าย)
            continue
        for s in stds:
            role = ROLE_REF if (cut is not None and s.start >= cut) else ROLE_MAIN
            s.role = role
            prev = out.get(s.key)
            if prev is None:
                out[s.key] = s
            elif prev.role == ROLE_REF and role == ROLE_MAIN:
                s.raw = prev.raw if len(prev.raw) > len(s.raw) else s.raw
                out[s.key] = s
            elif s.raw not in prev.raw and len(prev.raw) < 200:
                # มอก. กับ TIS ซ้ำกัน: เก็บข้อความ raw ทั้งสองแบบ
                prev.raw = f"{prev.raw} | {s.raw}"
    return [s.as_dict() for s in out.values()]
