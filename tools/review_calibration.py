"""ระยะ 1.5 (สอบเทียบ): สร้างหน้า HTML แสดงภาพหน้า PDF คู่กับผลการอ่าน เพื่อให้ตรวจด้วยตา

ใช้: python -m tools.review_calibration <reread.json> <out.html> [จำนวนไฟล์=10] [หน้าสูงสุดต่อไฟล์=3]
"""
import base64
import html
import io
import json
import sys

import pdfplumber

from scraper.scope_pdf import read_scope

PREFERRED = ["0512", "0230", "0289", "0183", "0247", "0043", "0388", "0475", "0326", "0471"]


def esc(s):
    return html.escape(s or "").replace("\n", "<br>")


def page_png(pdf, i, res=80):
    im = pdf.pages[i].to_image(resolution=res).original
    buf = io.BytesIO()
    im.convert("L").save(buf, format="PNG", optimize=True)
    return base64.b64encode(buf.getvalue()).decode()


def main():
    rr = json.load(open(sys.argv[1]))
    n = int(sys.argv[3]) if len(sys.argv) > 3 else 10
    maxp = int(sys.argv[4]) if len(sys.argv) > 4 else 3
    cal = {x["acc"]: x for x in rr if x["type"] == "calibration"}
    chosen = [cal[a] for a in PREFERRED if a in cal][:n]
    h = ["<!DOCTYPE html><html lang='th'><head><meta charset='utf-8'><meta name='robots' content='noindex'>"
         "<title>ตรวจผลการอ่านขอบข่ายสอบเทียบ</title><style>"
         "body{font-family:sans-serif;margin:0;padding:1em;background:#fafafa}"
         ".pg{display:grid;grid-template-columns:minmax(0,1fr) minmax(0,1fr);gap:1em;margin:1em 0;border-top:2px solid #888;padding-top:.5em}"
         "img{width:100%;border:1px solid #ccc;background:#fff}table{border-collapse:collapse;width:100%;background:#fff}"
         "td,th{border:1px solid #ddd;padding:1px 3px;font-size:12px;vertical-align:top}th{background:#eee}"
         ".std{display:inline-block;background:#dfe;border:1px solid #9c9;border-radius:3px;padding:0 3px;margin:1px;font-size:11px}"
         ".ref{background:#eef;border-color:#99c}.flag{color:#b00}</style></head><body>"
         "<h1>ตรวจผลการอ่านขอบข่ายห้องปฏิบัติการสอบเทียบ (10 ไฟล์)</h1>"
         "<p>ซ้าย: ภาพหน้า PDF ต้นฉบับ | ขวา: สิ่งที่ตัวอ่านดึงได้ (หน่วย = 1 แถวของตาราง) "
         "ป้ายเขียว = มาตรฐานหลัก, ป้ายน้ำเงิน = ถูกอ้างถึง, ข้อความแดง = ข้อสังเกต</p><ul>"]
    for x in chosen:
        h.append(f"<li><a href='#c{x['acc']}'>สอบเทียบ {x['acc']}</a> ({x['pages']} หน้า, {x['rows']} แถว)</li>")
    h.append("</ul>")
    for x in chosen:
        res = read_scope(x["file"], "calibration")
        h.append(f"<h2 id='c{x['acc']}'>สอบเทียบ {x['acc']} — {esc(res.header.get('certificate_no'))} ฉบับที่ "
                 f"{esc(res.header.get('issue_no'))} — สถานะ: {esc(res.status)}</h2>")
        if res.notes:
            h.append("<p><b>หมายเหตุใต้ตาราง (ไม่นับเป็นแถวข้อมูล):</b> " + esc(res.notes[0]["text"][:300]) + "</p>")
        with pdfplumber.open(x["file"]) as pdf:
            for i in range(min(maxp, len(pdf.pages))):
                rows = [r for r in res.rows if r["page"] == i + 1]
                t = ["<table><tr><th>สาขา</th><th>รายการสอบเทียบ (ช่วงการวัด)</th><th>CMC</th><th>วิธีการสอบเทียบ</th><th>มาตรฐานที่แยกได้</th></tr>"]
                for r in rows:
                    tags = "".join(f"<span class='std {'ref' if s['role'] != 'หลัก' else ''}'>{esc(s['key'])}</span>"
                                   for s in r["standards"])
                    fl = "".join(f"<div class='flag'>{esc(f)}</div>" for f in r["flags"])
                    lines = r.get("lines") or [[r["parameter"], r["cmc"], r["method"]]]
                    for k, (pa, cm, me) in enumerate(lines):
                        first = f"<td rowspan='{len(lines)}'>{esc(r['field'])}</td>" if k == 0 else ""
                        last = f"<td rowspan='{len(lines)}'>{tags}{fl}</td>" if k == 0 else ""
                        t.append(f"<tr>{first}<td>{esc(pa)}</td><td>{esc(cm)}</td><td>{esc(me)}</td>{last}</tr>")
                t.append("</table>")
                h.append(f"<div class='pg'><div><img alt='หน้า {i + 1}' src='data:image/png;base64,{page_png(pdf, i)}'>"
                         f"</div><div><b>หน้า {i + 1}</b>{''.join(t)}</div></div>")
    h.append("</body></html>")
    open(sys.argv[2], "w", encoding="utf-8").write("\n".join(h))


if __name__ == "__main__":
    main()
