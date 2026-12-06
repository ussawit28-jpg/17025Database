"""อ่าน PDF ที่ดาวน์โหลดไว้แล้วซ้ำ (ไม่ดึงจากเว็บ) แล้วสรุปผล
ใช้: python -m tools.reread <survey.json> <out.json>"""
import collections, json, sys
from scraper.scope_pdf import read_scope

s = json.load(open(sys.argv[1]))
out = []
for r in s:
    if not r.get("is_pdf"):
        continue
    res = read_scope(r["file"], r["type"])
    rows = res.rows
    nstd = sum(len(x["standards"]) for x in rows)
    unk = [u["text"] for x in rows for u in x.get("unparsed", []) if u["kind"] == "unknown_code"]
    desc = [u["text"] for x in rows for u in x.get("unparsed", []) if u["kind"] == "description"]
    norow = sum(1 for x in rows if not x["standards"])
    hdr_ok = (res.header.get("certificate_no") == r["certificate_no"],
              res.header.get("accreditation_no") == r["accreditation_no"])
    out.append(dict(id=r["id"], type=r["type"], acc=r["accreditation_no"], file=r["file"], status=res.status,
                    pages=res.pages, rows=len(rows), stds=nstd, rows_nostd=norow, unknown=unk, desc=desc[:5],
                    flags=res.flags, notes=len(res.notes), header=res.header, hdr_ok=hdr_ok,
                    cols=sorted({p["columns"] for p in res.page_info}),
                    rules=sorted({p["rules"] for p in res.page_info})))
    print(f"{r['type'][:4]} {r['accreditation_no']} {res.status:<22} p={res.pages:<3} rows={len(rows):<4} std={nstd:<4} "
          f"noStd={norow:<3} unk={len(unk):<3} cols={out[-1]['cols']} rules={out[-1]['rules']} hdr={hdr_ok} {res.flags[:2]}")
json.dump(out, open(sys.argv[2], "w"), ensure_ascii=False, indent=1)
