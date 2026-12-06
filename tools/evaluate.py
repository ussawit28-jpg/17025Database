"""ระยะ 1.5: วัดความแม่นยำของตัวอ่าน PDF เทียบกับไฟล์ .docx (เฉลย)

ใช้: python -m tools.evaluate <pairs.json> <out.html>
pairs.json = [{"lab": "ทดสอบ 0487", "docx": "...", "pdf": "...", "url": "..."}]

ตัวชี้วัด
(ก) ความครบของชุดมาตรฐาน (key) ต่อห้องปฏิบัติการ: recall / precision
(ข) สัดส่วนมาตรฐาน (ใน .docx) ที่ PDF ผูกกับผลิตภัณฑ์ถูกแถว
(ค) ความถูกต้องของบทบาทหลัก/ถูกอ้างถึง (นับเฉพาะคู่ที่ผูกถูกแถวแล้ว)
(ง) ความคล้ายของข้อความผลิตภัณฑ์/รายการทดสอบ (แถวต่อแถว)
(จ) จำนวนไฟล์ภาพที่อ่านไม่ได้
"""
from __future__ import annotations

import difflib
import html
import json
import statistics
import sys

from scraper.scope_docx import read_docx
from scraper.scope_pdf import STATUS_IMAGE, read_scope
from scraper.thai_text import search_form

SIM_PRODUCT = 0.85


def sim(a: str, b: str) -> float:
    a, b = search_form(a), search_form(b)
    if not a and not b:
        return 1.0
    return difflib.SequenceMatcher(None, a, b, autojunk=False).ratio()


def keyset(rows):
    return {s["key"] for r in rows for s in r.get("standards", [])}


def bindings(rows):
    """[(product, key, role)]"""
    return [(r["product"], s["key"], s["role"]) for r in rows for s in r.get("standards", [])]


def align_rows(gt_rows, pdf_rows):
    """จับคู่แถวเฉลยกับแถว PDF ตามลำดับ (ความคล้ายของผลิตภัณฑ์+รายการทดสอบ+วิธี)"""
    # ไม่ใช้ชื่อผลิตภัณฑ์ในการจับคู่ (วัดแยกในข้อ ง) เพื่อไม่ให้ความต่างของชื่อทำให้จับคู่หลุดทั้งชุด
    sig = lambda r: search_form(r["parameter"] + r["method"])  # noqa: E731
    a = [sig(r) for r in gt_rows]
    b = [sig(r) for r in pdf_rows]
    pairs = []
    j0 = 0
    for i, sa in enumerate(a):
        best, bj = 0.0, None
        for j in range(j0, min(len(b), j0 + 15)):
            s = difflib.SequenceMatcher(None, sa, b[j], autojunk=False).ratio()
            if s > best:
                best, bj = s, j
        if not sa and j0 < len(b) and not b[j0]:
            bj, best = j0, 1.0  # แถวว่างทั้งคู่
        if bj is not None and best >= 0.5:
            pairs.append((i, bj, best))
            j0 = bj + 1
        else:
            pairs.append((i, None, best))
    return pairs


def evaluate_pair(gt, pr):
    res = {}
    gk, pk = keyset(gt["rows"]), keyset(pr["rows"])
    inter = gk & pk
    res["gt_keys"], res["pdf_keys"] = len(gk), len(pk)
    res["recall"] = len(inter) / len(gk) if gk else 1.0
    res["precision"] = len(inter) / len(pk) if pk else (1.0 if not gk else 0.0)
    res["missing_keys"] = sorted(gk - pk)
    res["extra_keys"] = sorted(pk - gk)

    # (ข) และ (ค)
    pb = bindings(pr["rows"])
    ok_bind = ok_role = 0
    bad_bind, bad_role = [], []
    gb = bindings(gt["rows"])
    for prod, key, role in gb:
        cands = [(p, k, r) for p, k, r in pb if k == key and sim(p, prod) >= SIM_PRODUCT]
        if cands:
            ok_bind += 1
            if any(r == role for _, _, r in cands):
                ok_role += 1
            else:
                bad_role.append((prod, key, role, cands[0][2]))
        else:
            others = [p for p, k, _ in pb if k == key]
            bad_bind.append((prod, key, others[:2]))
    res["bindings"] = len(gb)
    res["bind_ok"] = ok_bind
    res["role_ok"] = ok_role
    res["bad_bind"] = bad_bind[:15]
    res["bad_role"] = bad_role[:15]

    # (ง)
    sims_p, sims_par, worst = [], [], []
    for i, j, _ in align_rows(gt["rows"], pr["rows"]):
        g = gt["rows"][i]
        if j is None:
            sims_p.append(0.0)
            sims_par.append(0.0)
            worst.append((0.0, g, None))
            continue
        p = pr["rows"][j]
        sp, sq = sim(g["product"], p["product"]), sim(g["parameter"], p["parameter"])
        sims_p.append(sp)
        sims_par.append(sq)
        worst.append((min(sp, sq), g, p))
    res["rows_gt"], res["rows_pdf"] = len(gt["rows"]), len(pr["rows"])
    res["sim_product"] = statistics.mean(sims_p) if sims_p else 1.0
    res["sim_parameter"] = statistics.mean(sims_par) if sims_par else 1.0
    worst.sort(key=lambda x: x[0])
    res["worst_rows"] = [(s, g, p) for s, g, p in worst[:5] if s < 0.9]
    return res


def _esc(s):
    return html.escape(s or "").replace("\n", "<br>")


def render(results, summary, out):
    h = [
        "<!DOCTYPE html><html lang='th'><head><meta charset='utf-8'>"
        "<meta name='robots' content='noindex'><title>รายงานความแม่นยำตัวอ่าน PDF</title>"
        "<style>body{font-family:'Sarabun',sans-serif;max-width:1200px;margin:auto;padding:1em}"
        "table{border-collapse:collapse;width:100%;margin:.5em 0}td,th{border:1px solid #ccc;padding:4px;"
        "vertical-align:top;font-size:14px}th{background:#eee}.bad{background:#fde}.ok{background:#efe}"
        "details{margin:.4em 0}code{background:#f4f4f4}</style></head><body>",
        "<h1>รายงานความแม่นยำตัวอ่าน PDF เทียบไฟล์ .docx (เฉลย)</h1>",
        "<h2>สรุป</h2><table>",
    ]
    for k, v in summary.items():
        h.append(f"<tr><th style='text-align:left'>{_esc(k)}</th><td>{_esc(str(v))}</td></tr>")
    h.append("</table><h2>รายห้องปฏิบัติการ</h2><table><tr><th>ห้องปฏิบัติการ</th><th>สถานะ</th>"
             "<th>แถว เฉลย/PDF</th><th>(ก) recall</th><th>(ก) precision</th><th>(ข) ผูกถูกแถว</th>"
             "<th>(ค) บทบาทถูก</th><th>(ง) ผลิตภัณฑ์</th><th>(ง) รายการ</th></tr>")
    for r in results:
        if "error" in r:
            h.append(f"<tr class='bad'><td>{_esc(r['lab'])}</td><td colspan=8>{_esc(r['error'])}</td></tr>")
            continue
        m = r["m"]
        cls = "bad" if m["recall"] < 0.95 or (m["bindings"] and m["bind_ok"] / m["bindings"] < 0.9) else "ok"
        h.append(
            f"<tr class='{cls}'><td><a href='#{_esc(r['lab'])}'>{_esc(r['lab'])}</a></td><td>{_esc(r['status'])}</td>"
            f"<td>{m['rows_gt']}/{m['rows_pdf']}</td><td>{m['recall']:.1%}</td><td>{m['precision']:.1%}</td>"
            f"<td>{m['bind_ok']}/{m['bindings']}</td><td>{m['role_ok']}/{m['bind_ok']}</td>"
            f"<td>{m['sim_product']:.1%}</td><td>{m['sim_parameter']:.1%}</td></tr>")
    h.append("</table><h2>ตัวอย่างกรณีที่ผิด</h2>")
    for r in results:
        if "error" in r:
            continue
        m = r["m"]
        h.append(f"<h3 id='{_esc(r['lab'])}'>{_esc(r['lab'])}</h3>")
        h.append(f"<p>ไฟล์ PDF: <a href='{_esc(r.get('url'))}'>{_esc(r.get('url'))}</a> | docx: {_esc(r['docx'])}</p>")
        if r.get("header_mismatch"):
            h.append(f"<p class='bad'>หัวกระดาษไม่ตรงกัน: {_esc(json.dumps(r['header_mismatch'], ensure_ascii=False))}</p>")
        if m["missing_keys"]:
            h.append(f"<p><b>มาตรฐานที่ PDF ขาด:</b> {_esc(', '.join(m['missing_keys']))}</p>")
        if m["extra_keys"]:
            h.append(f"<p><b>มาตรฐานที่ PDF เกิน:</b> {_esc(', '.join(m['extra_keys']))}</p>")
        if m["bad_bind"]:
            h.append("<details><summary>ผูกผิดแถว</summary><table><tr><th>ผลิตภัณฑ์ (เฉลย)</th><th>มาตรฐาน</th><th>ผลิตภัณฑ์ที่ PDF ผูกไว้</th></tr>")
            for prod, key, others in m["bad_bind"]:
                h.append(f"<tr><td>{_esc(prod)}</td><td>{_esc(key)}</td><td>{'<hr>'.join(_esc(o) for o in others) or '-'}</td></tr>")
            h.append("</table></details>")
        if m["bad_role"]:
            h.append("<details><summary>บทบาทผิด</summary><table><tr><th>ผลิตภัณฑ์</th><th>มาตรฐาน</th><th>เฉลย</th><th>PDF</th></tr>")
            for prod, key, a, b in m["bad_role"]:
                h.append(f"<tr><td>{_esc(prod)}</td><td>{_esc(key)}</td><td>{a}</td><td>{b}</td></tr>")
            h.append("</table></details>")
        if m["worst_rows"]:
            h.append("<details><summary>แถวที่ข้อความต่างมากที่สุด</summary><table><tr><th>คล้าย</th><th>เฉลย (.docx)</th><th>PDF</th></tr>")
            for s, g, p in m["worst_rows"]:
                fmt = lambda x: (f"<b>ผลิตภัณฑ์:</b> {_esc(x['product'])}<br><b>รายการ:</b> {_esc(x['parameter'])}"  # noqa: E731
                                 f"<br><b>วิธี:</b> {_esc(x['method'])}") if x else "(ไม่พบแถวคู่)"
                h.append(f"<tr><td>{s:.0%}</td><td>{fmt(g)}</td><td>{fmt(p)}</td></tr>")
            h.append("</table></details>")
    h.append("</body></html>")
    open(out, "w", encoding="utf-8").write("\n".join(h))


def main():
    pairs = json.load(open(sys.argv[1]))
    results = []
    images = 0
    for p in pairs:
        r = {"lab": p["lab"], "docx": p["docx"], "url": p.get("url")}
        try:
            gt = read_docx(p["docx"])
            pr_res = read_scope(p["pdf"], "testing")
            r["status"] = pr_res.status
            if pr_res.status == STATUS_IMAGE:
                images += 1
                r["error"] = STATUS_IMAGE
                results.append(r)
                continue
            pr = {"header": pr_res.header, "rows": pr_res.rows}
            mism = {k: (gt["header"].get(k), pr["header"].get(k)) for k in ("certificate_no", "issue_no")
                    if gt["header"].get(k) and pr["header"].get(k) and gt["header"][k] != pr["header"][k]}
            r["header_mismatch"] = mism
            r["m"] = evaluate_pair(gt, pr)
        except Exception as e:  # noqa: BLE001
            r["error"] = f"{type(e).__name__}: {e}"
        results.append(r)
    ok = [r for r in results if "m" in r]
    tot = lambda k: sum(r["m"][k] for r in ok)  # noqa: E731
    summary = {
        "จำนวนคู่ห้องปฏิบัติการที่ประเมิน": len(ok),
        "(ก) recall เฉลี่ยรายห้องปฏิบัติการ": f"{statistics.mean(r['m']['recall'] for r in ok):.1%}" if ok else "-",
        "(ก) recall รวม (micro)": f"{sum(r['m']['gt_keys'] * r['m']['recall'] for r in ok) / max(1, tot('gt_keys')):.1%}",
        "(ก) precision เฉลี่ยรายห้องปฏิบัติการ": f"{statistics.mean(r['m']['precision'] for r in ok):.1%}" if ok else "-",
        "(ข) มาตรฐานที่ผูกกับผลิตภัณฑ์ถูกแถว": f"{tot('bind_ok')}/{tot('bindings')} = {tot('bind_ok') / max(1, tot('bindings')):.1%}",
        "(ค) บทบาทถูกต้อง (ในคู่ที่ผูกถูก)": f"{tot('role_ok')}/{tot('bind_ok')} = {tot('role_ok') / max(1, tot('bind_ok')):.1%}",
        "(ง) ความคล้ายข้อความผลิตภัณฑ์ (เฉลี่ย)": f"{statistics.mean(r['m']['sim_product'] for r in ok):.1%}" if ok else "-",
        "(ง) ความคล้ายข้อความรายการทดสอบ (เฉลี่ย)": f"{statistics.mean(r['m']['sim_parameter'] for r in ok):.1%}" if ok else "-",
        "(จ) ไฟล์ภาพที่อ่านไม่ได้": images,
        "คู่ที่หัวกระดาษไม่ตรงกัน": sum(1 for r in ok if r.get("header_mismatch")),
    }
    render(results, summary, sys.argv[2])
    print(json.dumps(summary, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
