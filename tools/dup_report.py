"""ตรวจหมายเลขการรับรองที่ซ้ำ (ไม่ตัด/ไม่รวมข้อมูล แค่รายงาน)

ใช้: python -m tools.dup_report <details.json>
"""
import collections
import json
import sys


def classify(group):
    ds = [g.get("detail", {}) for g in group]
    addrs = {(d.get("address") or "").strip() for d in ds}
    scopes = {tuple(d.get("scope_urls") or []) for d in ds}
    certs = {g["certificate_no"] for g in group}
    names = {g["name"] for g in group}
    if len(certs) == 1 and len(scopes) == 1:
        return "ข้อมูลซ้ำ (ใบรับรองและขอบข่ายเดียวกัน)"
    if len(addrs) > 1:
        return "หลายที่ตั้ง (ที่อยู่ต่างกัน)"
    if len(names) > 1:
        return "ที่อยู่เดียวกัน ชื่อหน่วยงานต่างกัน (อาจเปลี่ยนชื่อ/โอนใบรับรอง)"
    return "ที่อยู่และชื่อเดียวกัน แต่หลายใบรับรอง"


def main():
    labs = json.load(open(sys.argv[1]))
    for kind in ("testing", "calibration"):
        g = collections.defaultdict(list)
        for l in labs:
            if l["type"] == kind:
                g[l["accreditation_no"]].append(l)
        dups = {k: v for k, v in g.items() if len(v) > 1}
        print(f"\n## {kind}: {sum(1 for l in labs if l['type']==kind)} รายการ, "
              f"{len(g)} หมายเลข, ซ้ำ {len(dups)} หมายเลข")
        cnt = collections.Counter()
        for k, v in sorted(dups.items()):
            c = classify(v)
            cnt[c] += 1
            print(f"\n### {k}: {c}")
            for l in v:
                d = l.get("detail", {})
                print(f"- id={l['id']} {l['certificate_no']} | {l['name']} | {d.get('address','')} | "
                      f"รับรองครั้งแรก {d.get('first_accredited','')} ล่าสุด {d.get('last_accredited','')} | "
                      f"ขอบข่าย {d.get('scope_from','')}–{d.get('scope_to','')} | "
                      f"{(d.get('scope_urls') or ['-'])[0][-60:]}")
        print("\nสรุป:", dict(cnt))


if __name__ == "__main__":
    main()
