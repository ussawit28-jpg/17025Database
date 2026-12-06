"""สร้างรายงานสรุประยะ 1 (HTML ภาษาไทย)
ใช้: python -m tools.phase1_report <survey.json> <all.json> <dups.json> <out.html>"""
import collections
import html
import json
import sys


def esc(s):
    return html.escape(str(s if s is not None else "")).replace("\n", "<br>")


def table(headers, rows):
    h = ["<div class='scroll'><table><tr>" + "".join(f"<th>{esc(x)}</th>" for x in headers) + "</tr>"]
    for r in rows:
        h.append("<tr>" + "".join(f"<td>{x if isinstance(x, Raw) else esc(x)}</td>" for x in r) + "</tr>")
    h.append("</table></div>")
    return "\n".join(h)


class Raw(str):
    pass


def main():
    survey = json.load(open(sys.argv[1]))
    allr = json.load(open(sys.argv[2]))
    dups = json.load(open(sys.argv[3]))
    out = sys.argv[4]
    H = [
        "<!DOCTYPE html><html lang='th'><head><meta charset='utf-8'><meta name='robots' content='noindex'>"
        "<meta name='viewport' content='width=device-width,initial-scale=1'>"
        "<title>รายงานระยะ 1 ขอบข่าย 17025</title>"
        "<link href='https://fonts.googleapis.com/css2?family=Sarabun:wght@400;600;700&display=swap' rel='stylesheet'>"
        "<style>/* VOICE: บันทึกเสนอเพื่อตัดสินใจ ตรงไปตรงมา\n IDEA: บันทึกข้อความราชการ ตารางเส้นเรียบ\n"
        " PICTURE: แถบตัวเลขหลักเป็นภาพแรก\n COLOUR: ขาว ดำ แดงอิฐสำหรับเรื่องที่ต้องตัดสินใจ\n LAYOUT: คอลัมน์เดียว */\n"
        ":root{color-scheme:light dark;--bg:light-dark(#fff,#171513);--ink:light-dark(#1b1b1b,#ece8e2);"
        "--mut:light-dark(#666,#a9a39b);--line:light-dark(#d8d4ce,#3a3632);--head:light-dark(#efece7,#24211e);"
        "--acc:#c8371e;--q:light-dark(#fbefe9,#2c1d18)}"
        ":root[data-theme=light]{color-scheme:light}:root[data-theme=dark]{color-scheme:dark}*{box-sizing:border-box;min-width:0}"
        "body{margin:0;background:var(--bg);color:var(--ink);font:16px/1.6 Sarabun,'Noto Sans Thai',sans-serif;overflow-x:clip}"
        "main{max-width:1180px;margin:auto;padding:clamp(20px,4vw,48px) max(4vw,14px)}"
        "h1{font-size:clamp(28px,4vw,40px);line-height:1.15;margin:.2em 0;text-wrap:balance}"
        "h2{font-size:24px;border-bottom:2px solid var(--ink);padding-bottom:.2em;margin-top:2em}h3{font-size:18px;margin:1.4em 0 .4em}"
        ".scroll{overflow-x:auto}table{border-collapse:collapse;width:100%;margin:.6em 0 1.2em}"
        "td,th{border-bottom:1px solid var(--line);padding:5px 8px;font-size:14px;vertical-align:top;text-align:left}"
        "th{background:var(--head);font-weight:600}.q{background:var(--q);border-left:4px solid var(--acc);padding:.7em 1em;margin:1em 0}"
        ".bad{color:var(--acc)}small,.mut{color:var(--mut)}a{color:inherit}"
        ".kpi{display:grid;grid-template-columns:repeat(auto-fit,minmax(170px,1fr));gap:1px;background:var(--line);border:1px solid var(--line);margin:1em 0}"
        ".kpi div{background:var(--bg);padding:12px 14px}.kpi b{display:block;font-size:30px;line-height:1.1}"
        "nav{display:flex;flex-wrap:wrap;gap:.3em 1.2em;font-size:14px;margin:.6em 0 0}"
        "</style></head><body><main>"
    ]
    H.append("<h1>รายงานระยะ 1: ตัวอ่าน PDF ขอบข่าย ISO/IEC 17025 — ผลสำรวจและเรื่องที่ต้องตัดสินใจ</h1>")
    H.append("<p><small>สร้างอัตโนมัติจากข้อมูลบนเว็บ สมอ. ที่ดึงเมื่อ 6 ธ.ค. 2569 — ไม่มีข้อมูลบุคคลที่ติดต่อ</small></p>")
    if len(sys.argv) > 5:
        H.append(open(sys.argv[5], encoding="utf-8").read())

    # ---------- 1. ภาพรวม
    st = collections.Counter(x["status"] for x in allr)
    by_type = collections.defaultdict(collections.Counter)
    for x in allr:
        by_type[x["type"]][x["status"]] += 1
    statuses = sorted(st, key=lambda k: -st[k])
    H.append("<h2 id='s1'>1. ผลการอ่าน PDF ขอบข่ายทุกห้องปฏิบัติการ (ทดสอบ + สอบเทียบ)</h2>")
    H.append(table(["สถานะ", "ทดสอบ", "สอบเทียบ", "รวม"],
                   [[s, by_type["testing"][s], by_type["calibration"][s], st[s]] for s in statuses]
                   + [["รวม", sum(by_type["testing"].values()), sum(by_type["calibration"].values()), len(allr)]]))
    ok = [x for x in allr if x.get("rows")]
    rows = sum(x["rows"] for x in ok)
    nstd = sum(x["n_std"] for x in ok)
    unk = sum(x["rows_unknown"] for x in ok)
    nostd = sum(x["rows_nostd"] for x in ok)
    H.append(f"<p>อ่านได้ {len(ok)} ไฟล์ รวม {rows:,} แถวขอบข่าย, มาตรฐานที่แยกได้ {nstd:,} รายการ (นับซ้ำต่อแถว), "
             f"แถวที่ไม่มีเลขมาตรฐานเลย {nostd:,} แถว (ส่วนใหญ่เป็นวิธีแบบคำบรรยายของงานสอบเทียบ), "
             f"แถวที่มีข้อความคล้ายเลขมาตรฐานแต่แยกไม่ได้ {unk:,} แถว</p>")

    # ---------- 2. ตรวจไขว้หัวกระดาษ
    mm = [x for x in allr if x.get("header_mismatch")]
    acc_mm = [x for x in mm if "accreditation_no" in x["header_mismatch"]]
    H.append("<h2 id='s2'>2. ตรวจไขว้หัวกระดาษ PDF กับข้อมูลหน้าเว็บ</h2>")
    H.append(f"<p>ไม่ตรงกัน {len(mm)} ไฟล์ ในจำนวนนี้ <b class='bad'>{len(acc_mm)} ไฟล์หมายเลขการรับรองใน PDF "
             f"ไม่ใช่ของห้องปฏิบัติการนั้น</b> (ลิงก์ขอบข่ายบนเว็บชี้ไปไฟล์ของห้องปฏิบัติการอื่น)</p>")
    tr = []
    for x in sorted(mm, key=lambda x: ("accreditation_no" not in x["header_mismatch"], x["type"], x["acc"])):
        m = x["header_mismatch"]
        tr.append([("ทดสอบ " if x["type"] == "testing" else "สอบเทียบ ") + x["acc"], x["cert"], x["name"][:60],
                   " / ".join(f"{k}: เว็บ {a} ≠ PDF {b if b else '(อ่านไม่ได้/ค่าแม่แบบ)'}" for k, (a, b) in m.items()),
                   ", ".join(x.get("header", {}).get("template_values", [])) or "",
                   Raw(f"<a href='{esc(x['url'])}'>PDF</a>")])
    H.append(table(["ห้องปฏิบัติการ", "ใบรับรอง (เว็บ)", "ชื่อ", "ที่ไม่ตรง", "ค่าแม่แบบค้าง", "ไฟล์"], tr))

    # ---------- 3. ไฟล์ที่อ่านไม่ได้ / มีข้อสังเกต
    H.append("<h2 id='s3'>3. ไฟล์ที่อ่านไม่ได้หรือมีข้อสังเกต</h2>")
    tr = []
    for x in allr:
        if x["status"] != "อ่านสำเร็จ":
            tr.append([("ทดสอบ " if x["type"] == "testing" else "สอบเทียบ ") + x["acc"], x["cert"], x["name"][:60], x["status"],
                       "; ".join(x.get("flags", [])[:3]),
                       Raw(f"<a href='{esc(x['url'])}'>PDF</a>") if x.get("url") else "-"])
    H.append(table(["ห้องปฏิบัติการ", "ใบรับรอง", "ชื่อ", "สถานะ", "รายละเอียด", "ไฟล์"], tr))

    # ---------- 4. ข้อความที่อาจเป็นมาตรฐานแต่แยกไม่ได้
    c = collections.Counter()
    where = collections.defaultdict(set)
    for x in ok:
        for u in x.get("unknown", []):
            k = u.replace("\n", " ")[:120]
            c[k] += 1
            where[k].add(x["acc"])
    H.append("<h2 id='s4'>4. ข้อความวิธีที่อาจเป็นเลขมาตรฐานแต่ยังแยกไม่ได้ (ตัวอย่างสูงสุด 80 รายการ)</h2>")
    H.append("<p>รายการเหล่านี้ยังค้นได้แบบข้อความอิสระ และติดธงในข้อมูล — ถ้าเป็นองค์กรมาตรฐานที่ต้องการให้ค้นแบบเลขมาตรฐานได้ "
             "สามารถเพิ่มรูปแบบใน <code>scraper/standards.py</code></p>")
    H.append(table(["ข้อความ", "จำนวน", "ห้องปฏิบัติการ"],
                   [[k, v, ", ".join(sorted(where[k]))[:60]] for k, v in c.most_common(80)]))

    # ---------- 5. มาตรฐานที่พบบ่อย
    orgs = collections.Counter()
    for x in ok:
        for k in x.get("keys", []):
            orgs[k.split(" ")[0] if not k.startswith(("UN R", "EURAMET")) else k.split(" ")[0]] += 1
    H.append("<h2 id='s5'>5. องค์กรมาตรฐานที่พบ (นับจำนวน key ที่ไม่ซ้ำต่อห้องปฏิบัติการ)</h2>")
    H.append(table(["องค์กร", "จำนวน"], [[k, v] for k, v in orgs.most_common(60)]))

    # ---------- 6. การสำรวจ 40 ไฟล์
    H.append("<h2 id='s6'>6. ผลสำรวจรูปแบบ 40 ไฟล์ (ทดสอบ 20 / สอบเทียบ 20)</h2>")
    tr = []
    for r in survey:
        tr.append([r["type"][:4], r["accreditation_no"], r["source"], f"{r.get('bytes', 0):,}", r.get("pages"),
                   "มี" if r.get("text_layer") else "ไม่มี (ภาพ)", r.get("pua_chars"), r.get("columns_page1"),
                   "มี" if r.get("has_rules") else "ไม่มี", (r.get("creator") or "")[:28]])
    H.append(table(["ประเภท", "หมายเลข", "แหล่งไฟล์", "ไบต์", "หน้า", "ชั้นข้อความ", "อักษร PUA", "คอลัมน์", "เส้นตาราง",
                    "โปรแกรมที่สร้าง"], tr))

    # ---------- 7. หมายเลขการรับรองซ้ำ
    H.append("<h2 id='s7'>7. หมายเลขการรับรองที่ซ้ำ (ยังไม่ได้ตัดหรือรวม)</h2>")
    tr = []
    for d in dups:
        a, b = d["recs"][0], d["recs"][1]
        if any(r.get("rows") is None for r in d["recs"]):
            cat = "รายการเก่าไม่มีลิงก์ขอบข่าย"
        elif d["same_pdf"]:
            cat = "ลิงก์ไปไฟล์ PDF เดียวกัน (ของใบรับรองใหม่)"
        elif any((r.get("header") or {}).get("accreditation_no") not in (None, d["acc"]) for r in d["recs"]):
            cat = "ลิงก์ของรายการเก่าชี้ไป PDF ของห้องปฏิบัติการอื่น"
        elif d["same_text"]:
            cat = "PDF ต่างไฟล์ เนื้อหาเหมือนกัน (ออกฉบับใหม่ภายใต้ใบรับรองใหม่)"
        elif not d["keys_only_old"] and not d["keys_only_new"]:
            cat = "เนื้อหาต่างเล็กน้อย ชุดมาตรฐานเหมือนกัน"
        else:
            cat = "ขอบข่ายต่างกัน"
        def desc(r):
            hd = r.get("header") or {}
            return (f"{r['cert']} | {r['name'][:45]} | PDF: {hd.get('certificate_no', '-')} ฉบับ {hd.get('issue_no', '-')} | "
                    f"{r.get('rows', '-')} แถว | ขอบข่าย {r.get('scope_from') or '-'}–{r.get('scope_to') or '-'}")
        tr.append([("ทดสอบ " if d["kind"] == "testing" else "สอบเทียบ ") + d["acc"], cat, desc(a), desc(b),
                   f"เก่ามีเพิ่ม {len(d['keys_only_old'])} / ใหม่มีเพิ่ม {len(d['keys_only_new'])}"])
    H.append(table(["หมายเลข", "กรณี", "รายการที่ 1 (เก่า)", "รายการที่ 2 (ใหม่)", "มาตรฐานต่างกัน"], tr))
    H.append("</main></body></html>")
    open(out, "w", encoding="utf-8").write("\n".join(H))


if __name__ == "__main__":
    main()
