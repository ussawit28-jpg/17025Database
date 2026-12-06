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
  function parseMandatory(text) {
    const items = [], problems = [], seen = {};
    parseCsvText(text).forEach((row, idx) => {
      const i = idx + 1;
      const cells = row.map((c) => (c || "").trim()).concat(["", "", ""]);
      const [raw, name, note] = cells;
      if (!cells.some(Boolean)) return;
      if (i === 1 && !/[0-9๐-๙]/.test(raw)) return; // หัวตาราง
      if (!raw) { problems.push({ row: i, value: "", problem: "ไม่มีเลข มอก." }); return; }
      const num = tisNumber(raw);
      if (num === null) { problems.push({ row: i, value: raw, problem: "รูปแบบเลข มอก. ไม่ถูกต้อง" }); return; }
      if (seen[num]) problems.push({ row: i, value: raw, problem: `เลข มอก. ${num} ซ้ำกับแถว ${seen[num]}` });
      else seen[num] = i;
      items.push({ row: i, raw, number: num, name, note });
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
  function finish(m) { m.numbers = new Set(m.items.map((x) => x.number)); return m; }

  // เลข มอก. ของ key มาตรฐาน เช่น "TIS 11-1" -> "11"
  const keyTisNumber = (key) => { const m = /^TIS (\d+)/.exec(key); return m ? String(parseInt(m[1], 10)) : null; };

  return { TYPE_TH, toArabic, esc, safeUrl, lower, hasRows, link, fmtDate, getJson, tisNumber, parseMandatory, loadMandatory, keyTisNumber };
})();
