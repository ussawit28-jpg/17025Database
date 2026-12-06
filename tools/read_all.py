"""ดาวน์โหลดและอ่าน PDF ขอบข่ายทุกห้องปฏิบัติการ (ทดสอบ/สอบเทียบ) เพื่อสรุปสถิติระยะ 1
ใช้: python -m tools.read_all <details.json> <pdf_dir> <out.json>
(ดาวน์โหลดซ้ำเฉพาะไฟล์ที่ยังไม่มี; เว้นระยะ 1.5 วินาทีต่อคำขอ)"""
import hashlib
import json
import os
import sys

from scraper.scope_pdf import FLAG_UNKNOWN_CODE, read_scope
from scraper.tisi import Client, FetchError, stable_url


def main():
    labs = json.load(open(sys.argv[1]))
    pdf_dir, out_path = sys.argv[2], sys.argv[3]
    os.makedirs(pdf_dir, exist_ok=True)
    c = Client(delay=1.5)
    out = []
    for i, l in enumerate(labs):
        urls = l["detail"].get("scope_urls") or []
        rec = {"id": l["id"], "type": l["type"], "acc": l["accreditation_no"], "cert": l["certificate_no"],
               "name": l["name"], "url": urls[0] if urls else None}
        if not urls:
            rec["status"] = "ไม่มีลิงก์ขอบข่ายบนเว็บ"
            out.append(rec)
            continue
        rec["stable_url"] = stable_url(urls[0])
        fn = os.path.join(pdf_dir, f"{l['type'][0]}{l['accreditation_no']}_{l['id']}.pdf")
        try:
            if not os.path.exists(fn):
                data = c.get(urls[0]).content
                open(fn, "wb").write(data)
            data = open(fn, "rb").read()
        except FetchError as e:
            rec["status"] = "ดาวน์โหลดไม่ได้"
            rec["error"] = str(e)
            out.append(rec)
            continue
        rec["bytes"] = len(data)
        rec["sha256"] = hashlib.sha256(data).hexdigest()
        if data[:5] != b"%PDF-":
            rec["status"] = "ไม่ใช่ไฟล์ PDF"
            out.append(rec)
            continue
        r = read_scope(fn, l["type"])
        rec.update(status=r.status, pages=r.pages, flags=r.flags, header=r.header, rows=len(r.rows),
                   n_std=sum(len(x["standards"]) for x in r.rows),
                   rows_unknown=sum(1 for x in r.rows if FLAG_UNKNOWN_CODE in x["flags"]),
                   rows_nostd=sum(1 for x in r.rows if not x["standards"]),
                   unknown=[u["text"] for x in r.rows for u in x.get("unparsed", []) if u["kind"] == "unknown_code"][:30],
                   keys=sorted({s["key"] for x in r.rows for s in x["standards"]}))
        h = r.header
        rec["header_mismatch"] = {k: (v, h.get(k)) for k, v in
                                  (("certificate_no", l["certificate_no"]), ("accreditation_no", l["accreditation_no"]))
                                  if h.get(k) and h.get(k) != v}
        if not h.get("certificate_no"):
            rec["header_mismatch"]["certificate_no"] = (l["certificate_no"], None)
        out.append(rec)
        if i % 20 == 0:
            json.dump(out, open(out_path, "w"), ensure_ascii=False)
            print(i, len(labs), flush=True)
    json.dump(out, open(out_path, "w"), ensure_ascii=False, indent=0)
    print("done", len(out), flush=True)


if __name__ == "__main__":
    main()
