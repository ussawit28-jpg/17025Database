# CLAUDE.md — ระบบค้นหาขอบข่ายห้องปฏิบัติการ ISO/IEC 17025 (สมอ.)

คู่มือสำหรับ Claude เมื่อทำงานใน repo นี้ ผู้ใช้สื่อสารภาษาไทย ให้ตอบเป็นภาษาไทย
รายละเอียดสำหรับผู้ดูแล (วิธีตั้งค่า Sheet/Drive, workflow) อยู่ใน `README.md`

## ภาพรวม

- เว็บ static บน GitHub Pages (ไม่มี build) สร้างจาก branch หลัก `claude/zen-fermat-j2v942`
  https://ussawit28-jpg.github.io/17025Database/
- GitHub Actions อัปเดตข้อมูลทุกคืน 02:00 น. เวลาไทย แล้ว commit ไฟล์ JSON ใน `data/`
- หน้าเว็บโหลด JSON แล้วค้น/คำนวณในเบราว์เซอร์ทั้งหมด

| หน้า | JS | หน้าที่ |
|---|---|---|
| `index.html` | `assets/app.js` | ค้นจากมาตรฐาน/ข้อความ ตัวกรอง ส่งออก Excel, ภาพรวมจำนวนห้องตามกลุ่มรับรอง (`FIELD_GROUPS`) |
| `mandatory-stats.html` | `assets/mandstats.js` | เมนู "สถิติ มอก.บังคับ" (หัว: สถิติ ISO/IEC 17025 กับ มอก.บังคับ): tiles, histogram, ตารางระบายสี หมวด × ช่วงจำนวนห้อง |
| `section5.html` | `assets/section5.js` | เมนู "สถิติแลปมาตรา 5" (หัว: สถิติ ISO/IEC 17025 กับ ห้องปฏิบัติการมาตรา 5), ช่องติ๊ก "เฉพาะ มอก.บังคับ" |
| `mandatory-section5.html` | `assets/mands5.js` | เมนู "สถิติ มอก.บังคับ x มาตรา 5": แลปมาตรา 5 ต่อ มอก.บังคับ แยก ได้ 17025 / ยังระบุไม่ได้ / ไม่พบ 17025 + ห้อง 17025 ในขอบข่าย |
| `surveillance.html` | `assets/surveil.js` | เมนู "กำหนดตรวจติดตาม": เลือกกลุ่ม 1/2/3 → ตรวจติดตามรายปี, แจ้งเตือนต่ออายุ, ข้อสังเกต (ชื่อ/เลข/วันในไฟล์ไม่ตรงเว็บ) |
| `mandatory.html` | (ในหน้า) | รายการ มอก.บังคับ จาก Google Sheet |
| `status.html` | `assets/status.js` | สถานะการอ่านข้อมูล |

ลำดับเมนู (ทุกหน้าต้องเหมือนกัน): ค้นหา · สถิติ มอก.บังคับ · สถิติแลปมาตรา 5 · สถิติ มอก.บังคับ x มาตรา 5 · รายการ มอก.บังคับ · กำหนดตรวจติดตาม · สถานะข้อมูล
หน้าค้นหาและหน้าสถิติใช้หัวแบบเน้น `<header class="top hero">`

ใช้ร่วมกัน: `assets/common.js` (ตัวแปร global `C`: `FIELD_GROUPS` (กลุ่มรับรอง 1/2), `getJson`, `esc`, `toArabic`, `loadMandatory`, `isMandatoryKey`, `tisNumber`, `tisPart`, `partLabel`, …),
`assets/xlsx.js` (สร้าง .xlsx ฝั่งเบราว์เซอร์), `assets/s5data.js` (ตัวแปร `S5`: โหลด/จับคู่ข้อมูลมาตรา 5 ใช้ร่วมกันสองหน้า), `assets/style.css`

## กฎที่ผู้ใช้กำหนด (ต้องทำตามเสมอ)

- **ห้ามเก็บข้อมูลบุคคลที่ติดต่อ (ชื่อ เบอร์โทร มือถือ อีเมล) ไม่ว่ากรณีใด** และห้ามเผยแพร่ข้อมูลส่วนบุคคลของผู้ติดต่อ
- **ถ้าข้อมูลกำกวมหรือมีหลายทางเลือกที่มีผลต่อความถูกต้อง ให้ถามผู้ใช้ก่อนลงมือ อย่าเดาแล้วทำไปก่อน**
- **ความถูกต้องสำคัญกว่าความครบ** ถ้าอ่านไม่แน่ใจให้ติดธง (flag) และแสดงให้เห็น ห้ามแสดงข้อมูลที่เดาขึ้นเอง
- รายการซ้ำ (เช่น หมายเลขการรับรองซ้ำ, ชื่อสาขาสะกดต่างกัน): **ห้ามตัดหรือรวมเอง** แสดงทุกรายการพร้อมป้ายเตือน
- มารยาทการดึงข้อมูล: ตรวจ robots.txt, เว้น 1–2 วินาทีต่อคำขอ, ใช้ User-Agent ที่ระบุตัวตน (`scraper/tisi.py: USER_AGENT`),
  ดึงวันละครั้ง, โหลดเฉพาะไฟล์ใหม่/เปลี่ยน, retry แบบ backoff
- **ห้ามหลบระบบป้องกันบอท** (www.tisi.go.th ใช้ Incapsula — ไม่ดึงจากที่นั่น จึงให้ผู้ใช้วางไฟล์ Excel มาตรา 5 ใน Google Drive แทน)
- แหล่งข้อมูลล่ม/อ่านไม่ได้: **ห้ามเขียนทับด้วยข้อมูลว่าง** เก็บข้อมูลชุดล่าสุดที่ดีไว้ และบันทึก error ให้หน้าเว็บแสดง
- ห้ามเก็บ PDF หรือไฟล์ Excel ต้นฉบับใน repo (`.gitignore` กัน `*.pdf`, `*.docx`)
- ไฟล์ .docx (เฉลยวัดความแม่นยำ) อยู่เฉพาะใน repo ส่วนตัว `17025-docx-answers` — **ห้ามนำเข้า repo นี้ ห้ามเผยแพร่ไฟล์หรือรายงานที่สร้างจาก docx**
- มาตรา 5: ไม่เก็บที่อยู่หรือผู้ติดต่อ เก็บเฉพาะจังหวัด (`province_only()`)
- Repo นี้เป็น public — ห้าม commit ข้อมูลส่วนตัวของผู้ใช้หรือความลับ

## ข้อมูล

- `data/search.json` (ดัชนีย่อ):
  - `keys: [[key, family, aliases]]` — key มาตรฐาน เช่น `"TIS 60335-2(13)"`
  - `labs: [{id, type: testing|calibration, name, certificate_no, accreditation_no, province, detail_url, scope_url, flags, same_accreditation_no, read_status, ...}]`
  - `blocks: [[lab_index, field, product, rows, field_group]]` — `field_group` = ชื่อสาขาที่ทำความสะอาดแล้ว (เช่น "ไฟฟ้า", "ไม่ระบุสาขา")
  - `rows: [param, cmc, method, refs, flags]` — ref `x >= 0` = มาตรฐานหลัก, `~x` (ค่าลบ) = ถูกอ้างถึง
- `data/labs.json`, `data/scopes/*.json`, `data/meta.json` — รายชื่อ ขอบข่ายรายห้อง สถานะ
- `data/mandatory.json` — สำเนา มอก.บังคับ `items: [{row, raw, number, part, name, category, note}]`
- `data/section5.json` — `files`, `labs: [{key, org, ctr, match:{kind, ids, near}}]`, `row_fields` + `rows`, `problems`, `mapping`, `error`

### กติกาที่ต้องสอดคล้องกันทุกหน้า

- **นับห้องปฏิบัติการ** ตามหมายเลขการรับรอง (บริษัทเดียวหลายห้องนับแยก) ห้องเดียวมีได้หลายสาขา → ยอดรวมกลุ่มนับห้องไม่ซ้ำ
- **มอก.บังคับ**: เลขตรงกัน และ (แถวใน Sheet ไม่ระบุเล่ม = ทุกเล่ม | ระบุเล่ม = เฉพาะเล่มนั้นพอดี) ไม่สนปี
  ส่วน (part) เขียนแบบ `"2.13"` = เล่ม 2(13) ทั้งใน mandatory.json และ section5.json
- **อ่าน Google Sheet ตามชื่อหัวคอลัมน์** (หมวด / หมายเหตุ / ชื่อ / มอก.) ไม่ใช่ตามตำแหน่ง — Python (`scraper/mandatory.py`) และ JS (`common.js`) ต้องตรงกัน
- **มาตรา 5 จับคู่ด้วยชื่อ** (`norm_name` ใน `scraper/section5.py` และ `normName` ใน `section5.js` ต้องตรงกัน):
  นับเฉพาะ exact และตารางจับคู่ (mapping) — ambiguous / near (ชื่อใกล้เคียง) แสดงเป็นข้อเสนอพร้อมคำเตือน **ไม่นับ**
  3 ส่วน (`S5.GROUPS`): ได้ 17025 = exact+mapped · ยังระบุไม่ได้ = ambiguous+near · ไม่พบ 17025 = none+mapped_none
- **ตรวจติดตาม**: รอบ 5 ปี นับถอยจากวันหมดอายุ (PDF ก่อน แล้วจึงเว็บ) ครั้งที่ 1 = หมดอายุ − 3 ปี + 1 วัน, ครั้งที่ 2 = หมดอายุ − 1 ปี + 1 วัน, ปีปฏิทิน พ.ศ.
  ต่ออายุ: ยื่นได้ 180 วันก่อนหมดอายุ ต้องยื่นไม่น้อยกว่า 120 วัน — คำนวณกับวันนี้ (เวลาไทย) ในเบราว์เซอร์
- **ชื่อในไฟล์ขอบข่าย**: `header_check.pdf_lab_name` + `name_match` (same/minor/diff/unread) คำนวณใน `scraper/update.py: name_match` — diff ติดธงใน `flags`
- สถานะมาตรา 5 ว่าง → แสดง "ถูกเว้นว่างไว้" ให้ตรวจสอบเอง, วันหมดอายุที่เลยแล้ว → นับ แต่ติดป้ายเตือน

## คำสั่ง

```bash
pip install -r requirements.txt -r requirements-dev.txt
```

```bash
python -m pytest -q tests
```

```bash
python -m scraper.update --data data --pdf-cache .cache/pdfs
```

```bash
python -m scraper.mandatory --config config.json --out data/mandatory.json
```

```bash
python -m scraper.section5 --config config.json --data data
```

```bash
python3 tools/bump_assets.py
```

```bash
python3 -m http.server 8765 --bind 127.0.0.1
```

- **ทุกครั้งที่แก้ไฟล์ใน `assets/` ต้องรัน `tools/bump_assets.py`** (เติม `?v=<hash>` ในทุก *.html) ไม่งั้นเบราว์เซอร์ผู้ใช้ใช้ cache เดิม
- ทดสอบหน้าเว็บด้วย Playwright ผ่าน `http://127.0.0.1:8765/` (ตั้ง proxy `bypass: '127.0.0.1,localhost'`) ตรวจทั้งจอกว้างและมือถือ (390px) และดู console error
- แก้ตัวอ่าน (`scope_pdf.py`, `standards.py`, `thai_text.py`) → รอบถัดไปอ่าน PDF ใหม่ทั้งหมด ควรรวมการแก้ไว้ครั้งเดียว และเพิ่มตัวอย่างใน `tests/`
- ไลบรารี Python ตรึงรุ่นใน `requirements.txt` (ผลอ่าน PDF ขึ้นกับรุ่น pdfplumber/pdfminer)

## Workflow

- `.github/workflows/update-data.yml` — รายคืน (cron `0 19 * * *` UTC): pytest → `scraper.update` → `scraper.mandatory` → `scraper.section5` (`if: always()`) → commit `data/`
- `.github/workflows/section5.yml` — กดรันเอง: อ่านไฟล์มาตรา 5 ด้วย `--strict` (ใช้กลุ่ม concurrency เดียวกับรายคืน)
- เครือข่ายของ environment อนุญาต: center.tisi.go.th, na6701.tisi.go.th, docs.google.com, doc-00-54-sheets.googleusercontent.com, drive.google.com, drive.usercontent.google.com

## แนวทางหน้าเว็บ / กราฟ

- ข้อความบนหน้าเป็นภาษาไทย บอกหน่วยให้ชัด (เช่น "ตัวเลขในตาราง = จำนวน มอก.") และอธิบายวิธีนับใต้กราฟ
- กราฟทำด้วย HTML/CSS ธรรมดา tooltip ผ่าน `[data-tip]` + `#tip`, คลิกกราฟเพื่อกรองรายการด้านล่าง, มีมุมมองตาราง/ส่งออก Excel พร้อมชีต "เกี่ยวกับข้อมูล"
- ฟอนต์ Sarabun (OFL) เก็บใน `assets/fonts/` ประกาศ `@font-face` ต้น `style.css` — ห้ามเปลี่ยนไปโหลดจาก Google Fonts (ผู้ใช้เลือกเก็บใน repo เอง) · ตัวอักษรพื้นฐาน 17px
- สีอ่อนแบบสีเดียวต่อกลุ่ม (แดง/ส้ม/เขียว/ฟ้าอ่อน) ให้อ่านตัวหนังสือในช่องได้ง่าย — ผู้ใช้ไม่ต้องการไล่เฉดสีฟ้า
- ผู้ใช้ไม่อยากให้หน้ายาว: ตัวเลือกเสริมใช้ช่องติ๊ก/ส่วนพับได้ แทนการเพิ่มกราฟใหม่
- ทุกหน้ามีแถบเตือน: ข้อมูลอ่านอัตโนมัติ อาจคลาดเคลื่อน ควรตรวจกับต้นฉบับก่อนใช้อ้างอิงทางราชการ

## Git

- พัฒนาและ push ที่ `claude/zen-fermat-j2v942` (branch นี้ deploy เป็น GitHub Pages)
- ห้ามสร้าง PR เว้นแต่ผู้ใช้ขอ
- หลังแก้ข้อมูล/ฟีเจอร์ ให้อัปเดต `README.md` ในส่วนที่เกี่ยวข้อง
