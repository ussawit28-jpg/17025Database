"""ใส่เลขเวอร์ชัน (?v=แฮชของไฟล์) ให้ลิงก์ CSS/JS ในทุกหน้า HTML
เพื่อให้เบราว์เซอร์โหลดไฟล์ใหม่ทันทีหลังแก้ ไม่ใช้ไฟล์เก่าที่เก็บไว้ (cache)

ใช้:  python tools/bump_assets.py   (รันทุกครั้งหลังแก้ไฟล์ใน assets/ แล้วค่อย commit)
"""
import hashlib
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
REF = re.compile(r'((?:src|href)=")(assets/[\w.-]+\.(?:css|js))(?:\?v=[0-9a-f]+)?(")')


def main() -> None:
    for page in sorted(ROOT.glob("*.html")):
        text = page.read_text(encoding="utf-8")

        def repl(m):
            h = hashlib.sha256((ROOT / m.group(2)).read_bytes()).hexdigest()[:10]
            return f"{m.group(1)}{m.group(2)}?v={h}{m.group(3)}"

        new = REF.sub(repl, text)
        if new != text:
            page.write_text(new, encoding="utf-8")
            print("อัปเดต", page.name)


if __name__ == "__main__":
    main()
