"""อ่าน PDF ที่ดาวน์โหลดไว้แล้วทั้งหมดซ้ำแบบขนาน (ไม่ดึงจากเว็บ)
ใช้: python -m tools.reparse_all <all.json> <out.json> [workers]"""
import json
import sys
from concurrent.futures import ProcessPoolExecutor

from scraper.scope_pdf import FLAG_UNKNOWN_CODE, read_scope


def work(rec):
    fn = rec.get("file")
    if not fn or rec["status"] in ("ไม่มีลิงก์ขอบข่ายบนเว็บ", "ดาวน์โหลดไม่ได้", "ไม่ใช่ไฟล์ PDF"):
        return rec
    r = read_scope(fn, rec["type"])
    rec.update(status=r.status, pages=r.pages, flags=r.flags, header=r.header, rows=len(r.rows),
               n_std=sum(len(x["standards"]) for x in r.rows),
               rows_unknown=sum(1 for x in r.rows if FLAG_UNKNOWN_CODE in x["flags"]),
               rows_nostd=sum(1 for x in r.rows if not x["standards"]),
               unknown=[u["text"] for x in r.rows for u in x.get("unparsed", []) if u["kind"] == "unknown_code"][:30],
               keys=sorted({s["key"] for x in r.rows for s in x["standards"]}))
    h = r.header
    rec["header_mismatch"] = {k: (v, h.get(k)) for k, v in (("certificate_no", rec["cert"]), ("accreditation_no", rec["acc"]))
                              if h.get(k) and h.get(k) != v}
    if not h.get("certificate_no"):
        rec["header_mismatch"]["certificate_no"] = (rec["cert"], None)
    return rec


if __name__ == "__main__":
    recs = json.load(open(sys.argv[1]))
    pdf_dir = "/tmp/claude-0/s/532179480815/scratchpad/pdfs/all"
    for r in recs:
        if r.get("url"):
            r["file"] = f"{pdf_dir}/{r['type'][0]}{r['acc']}_{r['id']}.pdf"
    with ProcessPoolExecutor(int(sys.argv[3]) if len(sys.argv) > 3 else 4) as ex:
        out = list(ex.map(work, recs, chunksize=4))
    json.dump(out, open(sys.argv[2], "w"), ensure_ascii=False, indent=0)
    print("done", len(out))
