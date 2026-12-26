"use strict";
// โค้ดที่ใช้ร่วมกันทุกหน้า: ข้อความ, โหลดข้อมูล, รายการ มอก.บังคับ
const C = (() => {
  const TYPE_TH = { testing: "ทดสอบ", calibration: "สอบเทียบ" };
  const toArabic = (s) => String(s ?? "").replace(/[๐-๙]/g, (d) => String(d.charCodeAt(0) - 0x0e50));
  const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
  const safeUrl = (u) => (typeof u === "string" && /^https:\/\//i.test(u) ? u : null);
  const lower = (s) => toArabic(s).toLowerCase();
  const hasRows = (lab) => !!(lab.counts && lab.counts.rows);
  const link = (u, text) => { const x = safeUrl(u); return x ? `<a href="${esc(x)}" target="_blank" rel="noopener">${esc(text)}</a>` : ""; };

  function fmtDate(iso) {
    if (!iso) return "-";
    const d = new Date(iso);
    if (isNaN(d)) return esc(iso);
    return d.toLocaleString("th-TH", { dateStyle: "long", timeStyle: "short", timeZone: "Asia/Bangkok" }) + " น.";
  }

  async function getJson(url) {
    const r = await fetch(url, { cache: "no-cache" });
    if (!r.ok) throw new Error(`${url}: HTTP ${r.status}`);
    return r.json();
  }

  // ------------------------------------------------ มอก.บังคับ (กติกาเดียวกับ scraper/mandatory.py)
  const TIS_RE = /^(?:มอก\.?|TIS)?\s*(\d{1,5})(?:\s*(?:เล่ม|ส่วนที่|ส่วน|part)\s*\d+(?:\s*\(\s*\d+\s*\))?|\s*[-–/.]\s*\d+)*(?:\s*\(\s*\d{4}\s*\))?\s*$/i;
  function tisNumber(raw) {
    const s = toArabic(raw).replace(/\s+/g, " ").trim();
    const m = s.match(TIS_RE);
    return m ? String(parseInt(m[1], 10)) : null;
  }
  // เล่มที่ระบุ เช่น "เล่ม 2(13)-2564" -> "2.13"; ไม่ระบุเล่ม -> null (ปีท้ายเลขไม่ถือเป็นเล่ม)
  const YEAR_TAIL = /\s*[-–/]\s*(?:25\d\d|19\d\d|20\d\d)\s*(?:\(\s*\d{4}\s*\))?\s*$|\s*\(\s*\d{4}\s*\)\s*$/;
  function tisPart(raw) {
    const s = toArabic(raw).replace(/\s+/g, " ").trim();
    if (!TIS_RE.test(s)) return null;
    let rest = s.replace(/^(?:มอก\.?|TIS)?\s*\d{1,5}/i, ""), prev = null;
    while (prev !== rest) { prev = rest; rest = rest.replace(YEAR_TAIL, ""); }
    const g = rest.match(/\d+/g);
    return g ? g.map((x) => String(parseInt(x, 10))).join(".") : null;
  }
  const partLabel = (part) => !part ? "ทุกเล่ม" : (([a, ...b]) => "เล่ม " + a + b.map((x) => `(${x})`).join(""))(part.split("."));
  // key มาตรฐาน "TIS 60335-2(13)" -> {num: "60335", part: "2.13"}
  function keyTis(key) {
    const m = /^TIS (\d+)(.*)$/.exec(key);
    if (!m) return null;
    const g = m[2].match(/\d+/g);
    return { num: String(parseInt(m[1], 10)), part: g ? g.map((x) => String(parseInt(x, 10))).join(".") : null };
  }

  function parseCsvText(text) {
    // CSV ตาม RFC 4180 (รองรับเครื่องหมายคำพูดและขึ้นบรรทัดในเซลล์)
    const rows = []; let row = [], cell = "", q = false;
    text = text.replace(/^﻿/, "");
    for (let i = 0; i < text.length; i++) {
      const ch = text[i];
      if (q) {
        if (ch === '"') { if (text[i + 1] === '"') { cell += '"'; i++; } else q = false; }
        else cell += ch;
      } else if (ch === '"') q = true;
      else if (ch === ",") { row.push(cell); cell = ""; }
      else if (ch === "\n" || ch === "\r") {
        if (ch === "\r" && text[i + 1] === "\n") i++;
        row.push(cell); rows.push(row); row = []; cell = "";
      } else cell += ch;
    }
    if (cell !== "" || row.length) { row.push(cell); rows.push(row); }
    return rows;
  }
  // หัวตาราง -> ช่องข้อมูล (ตรวจตามลำดับนี้ ช่องแรกที่ตรงชนะ) — ตรงกับ scraper/mandatory.py
  const HEADER_ROLES = [["category", /หมวด|category/i], ["note", /หมายเหตุ|note/i], ["name", /ชื่อ|name|title/i], ["raw", /มอก|เลข|tis|no\.?$|number/i]];
  function columns(header) {
    const cols = {};
    header.forEach((h, j) => {
      const hit = HEADER_ROLES.find(([, rx]) => rx.test(h));
      if (hit && !(hit[0] in cols)) cols[hit[0]] = j;
    });
    if (!("raw" in cols)) cols.raw = 0;
    return cols;
  }
  function parseMandatory(text) {
    const items = [], problems = [], seen = {};
    let cols = { raw: 0, name: 1, note: 2 }; // ไม่มีหัวตาราง: อ่านตามตำแหน่ง
    parseCsvText(text).forEach((row, idx) => {
      const i = idx + 1;
      const cells = row.map((c) => (c || "").trim());
      const get = (role) => (role in cols ? cells[cols[role]] || "" : "");
      if (!cells.some(Boolean)) return;
      if (i === 1 && !/[0-9๐-๙]/.test(cells[0] || "")) { cols = columns(cells); return; } // หัวตาราง
      const raw = get("raw");
      if (!raw) { problems.push({ row: i, value: "", problem: "ไม่มีเลข มอก." }); return; }
      const num = tisNumber(raw);
      if (num === null) { problems.push({ row: i, value: raw, problem: "รูปแบบเลข มอก. ไม่ถูกต้อง" }); return; }
      const part = tisPart(raw), k = num + "|" + (part || "");
      if (seen[k]) problems.push({ row: i, value: raw, problem: `มอก. ${num} ${partLabel(part)} ซ้ำกับแถว ${seen[k]}` });
      else seen[k] = i;
      items.push({ row: i, raw, number: num, part, name: get("name"), category: get("category"), note: get("note") });
    });
    return { items, problems };
  }

  // ดึง CSV สดจาก Google Sheet ถ้าไม่ได้ใช้สำเนาใน repo (data/mandatory.json)
  async function loadMandatory() {
    let cfg = {};
    try { cfg = await getJson("config.json"); } catch (e) { /* ไม่มีไฟล์ตั้งค่า */ }
    const out = { configured: !!cfg.mandatory_csv_url, sheet_url: safeUrl(cfg.mandatory_sheet_url), source: null,
                  fetched_at: null, items: [], problems: [], error: null };
    if (cfg.mandatory_csv_url) {
      try {
        const ctl = new AbortController();
        const t = setTimeout(() => ctl.abort(), 10000);
        const r = await fetch(cfg.mandatory_csv_url, { signal: ctl.signal, cache: "no-cache" });
        clearTimeout(t);
        if (!r.ok) throw new Error("HTTP " + r.status);
        if (/html/i.test(r.headers.get("content-type") || "")) throw new Error("ได้หน้าเว็บแทน CSV");
        Object.assign(out, parseMandatory(await r.text()), { source: "live", fetched_at: new Date().toISOString() });
        return finish(out);
      } catch (e) {
        out.error = "ดึงรายการจาก Google Sheet ไม่ได้ (" + (e.name === "AbortError" ? "หมดเวลา" : e.message) + ")";
      }
    }
    try {
      const snap = await getJson("data/mandatory.json");
      Object.assign(out, { items: snap.items || [], problems: snap.problems || [], source: "snapshot", fetched_at: snap.fetched_at });
    } catch (e) { /* ยังไม่มีสำเนา */ }
    return finish(out);
  }
  // กติกาจับคู่: เลขเดียวกัน และ (แถวไม่ระบุเล่ม = ทุกเล่ม | เล่มตรงกันพอดี)
  function finish(m) {
    m.rules = new Map();
    for (const x of m.items) {
      if (!m.rules.has(x.number)) m.rules.set(x.number, { all: false, parts: new Set() });
      const r = m.rules.get(x.number);
      if (x.part === undefined || x.part === null) r.all = true; else r.parts.add(x.part);
    }
    return m;
  }
  function isMandatoryKey(m, key) {
    const t = keyTis(key);
    if (!t) return false;
    const r = m.rules.get(t.num);
    return !!r && (r.all || (t.part !== null && r.parts.has(t.part)));
  }

  // กลุ่มรับรองห้องปฏิบัติการ 1/2 ตามสาขา (ห้องทดสอบ) — กลุ่ม 3 = ห้องสอบเทียบ ใช้ร่วมกันหน้าค้นหาและหน้ากำหนดตรวจติดตาม
  const FIELD_GROUPS = [
    { name: "กลุ่มรับรองห้องปฏิบัติการ 1", cls: "g1", fields: ["โยธา", "ไฟฟ้า", "โทรคมนาคม", "เทคโนโลยีสารสนเทศ", "วัสดุและอุปกรณ์ทางการแพทย์",
      "อุตสาหกรรมป้องกันประเทศ", "เครื่องกล", "ยานยนต์", "ชิ้นส่วนยานยนต์", "ยานยนต์ไฟฟ้า", "ระบบและชิ้นส่วนยานยนต์ไฟฟ้า"] },
    { name: "กลุ่มรับรองห้องปฏิบัติการ 2", cls: "g2", fields: ["เคมี", "ปิโตรเลียม", "ปิโตรเคมี", "พอลิเมอร์", "โภคภัณฑ์", "ยางและผลิตภัณฑ์ยาง",
      "อัญมณีและเครื่องประดับ", "สิ่งทอ", "อาหารและผลิตภัณฑ์อาหาร", "เกษตรและผลิตภัณฑ์เกษตร", "สิ่งแวดล้อม"] },
  ];

  return { TYPE_TH, FIELD_GROUPS, toArabic, esc, safeUrl, lower, hasRows, link, fmtDate, getJson, tisNumber, tisPart, partLabel, keyTis, parseMandatory, loadMandatory, isMandatoryKey };
})();
