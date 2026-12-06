"""ระยะ 1.1: สุ่ม PDF ขอบข่าย (ทดสอบ 20 / สอบเทียบ 20) จากทุกแหล่ง แล้วสรุปรูปแบบ

ใช้: python -m tools.survey <details.json> <pdf_dir> <out.json> [seed]
"""
import collections
import hashlib
import json
import os
import random
import sys
from urllib.parse import urlsplit

import pdfplumber

from scraper.scope_pdf import _find_header, _header_columns, analyse_page, page_lines, read_scope
from scraper.tisi import Client, stable_url


def source_of(url: str) -> str:
    p = urlsplit(url)
    if "na6701" in p.netloc:
        return "na6701/itisi-attach"
    if "get-view" in p.path:
        return "center/get-view"
    if "/certify/" in p.path:
        return "center/certify"
    return p.netloc + "/" + p.path.split("/")[1]


def pick(labs, kind, n, rng):
    pool = [l for l in labs if l["type"] == kind and l.get("detail", {}).get("scope_urls")]
    by_src = collections.defaultdict(list)
    for l in pool:
        by_src[source_of(l["detail"]["scope_urls"][0])].append(l)
    # สุ่มแบบกระจายตามแหล่ง (อย่างน้อย 3 ไฟล์ต่อแหล่งถ้ามี)
    chosen = []
    for src, ls in by_src.items():
        rng.shuffle(ls)
        chosen += ls[: min(3, len(ls))]
    rest = [l for l in pool if l not in chosen]
    rng.shuffle(rest)
    chosen += rest[: max(0, n - len(chosen))]
    return chosen[:n] if len(chosen) > n else chosen


def download(client, url, dest):
    if os.path.exists(dest) and os.path.getsize(dest) > 0:
        return open(dest, "rb").read()
    r = client.get(url)
    open(dest, "wb").write(r.content)
    return r.content


def describe(path, kind):
    info = {}
    with pdfplumber.open(path) as pdf:
        info["pages"] = len(pdf.pages)
        info["producer"] = (pdf.metadata.get("Producer") or "")[:60]
        info["creator"] = (pdf.metadata.get("Creator") or "")[:60]
        chars = sum(len(p.chars) for p in pdf.pages)
        info["chars"] = chars
        info["images"] = sum(len(p.images) for p in pdf.pages)
        info["text_layer"] = chars > 100
        pua = sum(1 for p in pdf.pages for c in p.chars if "" <= c["text"] <= "")
        info["pua_chars"] = pua
        if not info["text_layer"]:
            return info
        p0 = pdf.pages[0]
        lines = page_lines(p0.chars)
        hdr = _find_header(lines, kind)
        info["header_line"] = hdr[2] if hdr else None
        if hdr:
            info["header_cols"] = [h[0] for h in _header_columns(p0.chars, hdr[0], hdr[1])]
        pi, _, _ = analyse_page(p0, 1, kind)
        info["columns_page1"] = len(pi.columns)
        info["has_rules"] = pi.has_rules
        info["rects"] = len(p0.rects)
        info["lines"] = len(p0.lines)
        info["first_lines"] = [l.text for l in lines[:8]]
    return info


def main():
    details, pdf_dir, out = sys.argv[1:4]
    seed = int(sys.argv[4]) if len(sys.argv) > 4 else 17025
    rng = random.Random(seed)
    labs = json.load(open(details))
    os.makedirs(pdf_dir, exist_ok=True)
    sample = pick(labs, "testing", 20, rng) + pick(labs, "calibration", 20, rng)
    client = Client(delay=1.5)
    results = []
    for lab in sample:
        url = lab["detail"]["scope_urls"][0]
        fn = os.path.join(pdf_dir, f"{lab['type'][0]}{lab['accreditation_no']}_{lab['id']}.pdf")
        rec = {"id": lab["id"], "type": lab["type"], "accreditation_no": lab["accreditation_no"],
               "certificate_no": lab["certificate_no"], "name": lab["name"], "url": url,
               "stable_url": stable_url(url), "source": source_of(url), "file": fn,
               "n_scope_links": len(lab["detail"]["scope_urls"])}
        try:
            data = download(client, url, fn)
            rec["bytes"] = len(data)
            rec["sha256"] = hashlib.sha256(data).hexdigest()
            rec["is_pdf"] = data[:5] == b"%PDF-"
            if rec["is_pdf"]:
                rec.update(describe(fn, lab["type"]))
                res = read_scope(fn, lab["type"])
                rec["read_status"] = res.status
                rec["read_rows"] = len(res.rows)
                rec["read_flags"] = res.flags
                rec["read_header"] = res.header
        except Exception as e:  # noqa: BLE001
            rec["error"] = str(e)
        results.append(rec)
        print(rec["type"], rec["accreditation_no"], rec["source"], rec.get("bytes"), rec.get("read_status"),
              rec.get("read_rows"), flush=True)
    json.dump(results, open(out, "w"), ensure_ascii=False, indent=1)


if __name__ == "__main__":
    main()
