"""ดาวน์โหลดและเปรียบเทียบ PDF ขอบข่ายของคู่หมายเลขการรับรองที่ซ้ำ
ใช้: python -m tools.dup_compare <details.json> <pdf_dir> <out.json>"""
import collections, hashlib, json, os, sys
from scraper.tisi import Client
from scraper.scope_pdf import read_scope
from scraper.thai_text import search_form

labs = json.load(open(sys.argv[1])); pdf_dir = sys.argv[2]; os.makedirs(pdf_dir, exist_ok=True)
c = Client(delay=1.5)
g = collections.defaultdict(list)
for l in labs:
    g[(l["type"], l["accreditation_no"])].append(l)
out = []
for (kind, acc), v in sorted(g.items()):
    if len(v) < 2:
        continue
    recs = []
    for l in v:
        urls = l["detail"].get("scope_urls") or []
        rec = {"id": l["id"], "cert": l["certificate_no"], "name": l["name"], "address": l["detail"].get("address"),
               "scope_from": l["detail"].get("scope_from"), "scope_to": l["detail"].get("scope_to"), "url": urls[0] if urls else None}
        if urls:
            fn = os.path.join(pdf_dir, f"{kind[0]}{acc}_{l['id']}.pdf")
            if not os.path.exists(fn):
                open(fn, "wb").write(c.get(urls[0]).content)
            data = open(fn, "rb").read()
            rec["sha"] = hashlib.sha256(data).hexdigest()[:12]
            r = read_scope(fn, kind)
            rec.update(status=r.status, header=r.header, rows=len(r.rows),
                       keys=sorted({s["key"] for x in r.rows for s in x["standards"]}),
                       text=search_form(" ".join(x.get("product", x.get("field", "")) + x["parameter"] + x["method"] for x in r.rows)))
        recs.append(rec)
    a, b = recs[0], recs[1]
    same_text = a.get("text") == b.get("text") and a.get("text") is not None
    ka, kb = set(a.get("keys", [])), set(b.get("keys", []))
    for r in recs:
        r.pop("text", None)
    out.append({"kind": kind, "acc": acc, "same_pdf": a.get("sha") == b.get("sha"), "same_text": same_text,
                "keys_only_old": sorted(ka - kb), "keys_only_new": sorted(kb - ka), "recs": recs})
    print(kind, acc, "samePDF" if out[-1]["same_pdf"] else "", "sameText" if same_text else "",
          [(r["cert"], r.get("header", {}).get("certificate_no"), r.get("header", {}).get("issue_no"), r.get("rows")) for r in recs],
          "onlyOld", len(ka - kb), "onlyNew", len(kb - ka), flush=True)
json.dump(out, open(sys.argv[3], "w"), ensure_ascii=False, indent=1)
