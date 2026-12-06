"""ดึงหน้ารายละเอียดทุกห้องปฏิบัติการ (ทดสอบ/สอบเทียบ) เก็บเฉพาะฟิลด์ที่อนุญาตเป็น JSON"""
import json, sys, os
from scraper.tisi import Client, fetch_list, parse_detail, StructureError, FetchError

out_path = sys.argv[1]
c = Client(delay=1.5)
labs = fetch_list(c)
done = {}
if os.path.exists(out_path):
    done = {str(x["id"]): x for x in json.load(open(out_path))}
for i, lab in enumerate(labs):
    if str(lab["id"]) in done and "detail" in done[str(lab["id"])]:
        continue
    try:
        r = c.get(lab["detail_url"])
        lab["detail"] = parse_detail(r.text)
    except (StructureError, FetchError) as e:
        lab["error"] = str(e)
    done[str(lab["id"])] = lab
    if i % 25 == 0:
        json.dump(list(done.values()), open(out_path, "w"), ensure_ascii=False)
        print(i, len(labs), flush=True)
json.dump(list(done.values()), open(out_path, "w"), ensure_ascii=False, indent=0)
print("done", len(done))
