"use strict";
// ข้อมูลแลปมาตรา 5 ที่ใช้ร่วมกันระหว่าง section5.html และ mandatory-section5.html
// (data/section5.json + data/search.json + ตารางจับคู่ใน Google Sheet) — ทั้งสองหน้าต้องนับแบบเดียวกัน
const S5 = (() => {
  const { TYPE_TH, esc, link, toArabic } = C;
  const BLANK = "ถูกเว้นว่างไว้";
  const todayIso = new Date().toISOString().slice(0, 10);
  const stOf = (r) => r.status || BLANK;
  const expired = (r) => r.expiry_kind === "date" && r.expiry_date && r.expiry_date < todayIso;
  const s5name = (l) => (l.org + (l.ctr ? " " + l.ctr : "")).trim();
  // ชื่อสำหรับเทียบ (ต้องตรงกับ scraper/section5.py: norm_name)
  const normName = (s) => toArabic(s || "").toLowerCase().replace(/ํา/g, "ำ").replace(/\s+/g, "")
    .replace(/^(?:บจก\.|บ\.)/, "").replace(/บริษัท|จำกัด|\(มหาชน\)|มหาชน|โดย|[.,()"'“”‘’\-–]/g, "");

  // ผลการจับคู่สุดท้ายของแต่ละแลป (ตารางจับคู่ชนะการจับคู่อัตโนมัติ)
  const KINDS = {
    exact: { name: "จับคู่ได้ (ชื่อตรงกัน)", cls: "k-ok", counted: true },
    mapped: { name: "จับคู่ได้ (ตารางจับคู่)", cls: "k-map", counted: true },
    ambiguous: { name: "ระบุห้องไม่ได้ (ชื่อตรงหลายห้อง/หน่วยงานใหญ่)", cls: "k-amb", counted: false },
    near: { name: "ชื่อใกล้เคียง — ตรวจสอบเอง", cls: "k-near", counted: false },
    none: { name: "ไม่พบในห้องปฏิบัติการทดสอบ 17025", cls: "k-none", counted: false },
    mapped_none: { name: "ยืนยันว่าไม่มี 17025 (ตารางจับคู่)", cls: "k-conf", counted: false },
  };
  const KORDER = ["exact", "mapped", "ambiguous", "near", "none", "mapped_none"];
  // 3 ส่วนตามสถานะ 17025 (หน้า มอก.บังคับ x มาตรา 5)
  const GROUPS = [
    { id: "yes", name: "ได้ 17025", long: "ได้ 17025 (จับคู่ชื่อได้ / ระบุในตารางจับคู่)", cls: "g-yes", kinds: ["exact", "mapped"] },
    { id: "unsure", name: "ยังระบุไม่ได้", long: "ยังระบุไม่ได้ (ชื่อใกล้เคียง หรือชื่อตรงหลายห้อง/หน่วยงานใหญ่)", cls: "g-unsure", kinds: ["ambiguous", "near"] },
    { id: "no", name: "ไม่พบ 17025", long: "ไม่พบ 17025 (ชื่อไม่ตรงห้องทดสอบ 17025 ใดเลย หรือยืนยันในตารางจับคู่ว่าไม่มี)", cls: "g-no", kinds: ["none", "mapped_none"] },
  ];
  const groupOf = (kind) => GROUPS.find((g) => g.kinds.includes(kind)).id;

  function parseCsv(text) {
    const rows = []; let row = [], cell = "", q = false;
    text = (text || "").replace(/^﻿/, "");
    for (let i = 0; i < text.length; i++) {
      const ch = text[i];
      if (q) { if (ch === '"') { if (text[i + 1] === '"') { cell += '"'; i++; } else q = false; } else cell += ch; }
      else if (ch === '"') q = true;
      else if (ch === ",") { row.push(cell); cell = ""; }
      else if (ch === "\n" || ch === "\r") { if (ch === "\r" && text[i + 1] === "\n") i++; row.push(cell); rows.push(row); row = []; cell = ""; }
      else cell += ch;
    }
    if (cell !== "" || row.length) { row.push(cell); rows.push(row); }
    return rows;
  }
  async function loadMapping(cfg, S) {
    const out = { source: null, at: null, error: null, csv: null };
    if (cfg.section5_mapping_csv_url) {
      try {
        const ctl = new AbortController(); const t = setTimeout(() => ctl.abort(), 10000);
        const r = await fetch(cfg.section5_mapping_csv_url, { signal: ctl.signal, cache: "no-cache" });
        clearTimeout(t);
        if (!r.ok) throw new Error("HTTP " + r.status);
        if (/html/i.test(r.headers.get("content-type") || "")) throw new Error("ได้หน้าเว็บแทน CSV");
        return Object.assign(out, { source: "live", at: new Date().toISOString(), csv: await r.text() });
      } catch (e) { out.error = "ดึงตารางจับคู่จาก Google Sheet ไม่ได้ (" + (e.name === "AbortError" ? "หมดเวลา" : e.message) + ")"; }
    }
    if (S.mapping && S.mapping.csv) Object.assign(out, { source: "snapshot", at: S.mapping.fetched_at, csv: S.mapping.csv });
    return out;
  }
  // คอลัมน์: หน่วยงาน | ศูนย์/ห้องปฏิบัติการ | หมายเลขการรับรอง 17025 | หมายเหตุ  (อ่านตามชื่อหัวตาราง)
  function parseMapping(csv, D) {
    const map = new Map(), problems = [];
    const rs = parseCsv(csv);
    if (!rs.length) return { map, problems };
    const h = rs[0].map((x) => x.trim());
    const col = (rx, d) => { const j = h.findIndex((x) => rx.test(x)); return j >= 0 ? j : d; };
    const cOrg = col(/หน่วยงาน/, 0), cCtr = col(/ศูนย์|ห้องปฏิบัติการ/, 1), cNo = col(/หมายเลข|17025/, 2), cNote = col(/หมายเหตุ/, 3);
    rs.slice(1).forEach((r, k) => {
      const row = k + 2, g = (j) => (r[j] || "").trim();
      const org = g(cOrg), ctr = g(cCtr), no = g(cNo);
      if (!org && !no) return;
      if (!org) { problems.push({ row, problem: "ไม่มีชื่อหน่วยงาน" }); return; }
      const key = normName(org) + "|" + normName(ctr);
      if (!no) { problems.push({ row, problem: "ยังไม่ได้กรอกหมายเลขการรับรอง" }); return; }
      if (/ไม่มี/.test(no)) { map.set(key, { ids: [], none: true, note: g(cNote), row }); return; }
      const ids = [], bad = [];
      for (const m of toArabic(no).matchAll(/(สอบเทียบ|ทดสอบ)?\s*(\d{1,4})/g)) {
        const type = m[1] === "สอบเทียบ" ? "calibration" : "testing", acc = m[2].padStart(4, "0");
        const hit = D.labs.filter((l) => l.type === type && l.accreditation_no === acc);
        if (hit.length) hit.forEach((l) => ids.push(l.id)); else bad.push(`${TYPE_TH[type]} ${acc}`);
      }
      if (bad.length) problems.push({ row, problem: "ไม่พบหมายเลขการรับรองในข้อมูล 17025: " + bad.join(", ") });
      if (ids.length) map.set(key, { ids, none: false, note: g(cNote), row });
    });
    return { map, problems };
  }

  // โหลดทุกอย่าง: คืน { D, S, cfg, MP, MAP, rows, labs, L17 }
  async function load() {
    const [D, S] = await Promise.all([C.getJson("data/search.json"), C.getJson("data/section5.json")]);
    let cfg = {};
    try { cfg = await C.getJson("config.json"); } catch (e) { /* ไม่มีไฟล์ตั้งค่า */ }
    const MP = await loadMapping(cfg, S);
    const MAP = MP.csv ? parseMapping(MP.csv, D) : { map: new Map(), problems: [] };
    const rows = S.rows.map((r) => Object.fromEntries(S.row_fields.map((k, i) => [k, r[i]])));
    const labs = S.labs.map((l) => {
      const m = MAP.map.get(l.key);
      let kind, ids = [];
      const near = l.match.near || [];
      if (m) { kind = m.none ? "mapped_none" : "mapped"; ids = m.ids; }
      else if (l.match.kind === "exact") { kind = "exact"; ids = l.match.ids; }
      else if (l.match.kind === "ambiguous") { kind = "ambiguous"; ids = l.match.ids; }
      else kind = near.length ? "near" : "none";
      return { ...l, kind, ids: [...new Set(ids)], near, calibOnly: l.match.kind === "calib_only", mapNote: m ? m.note : "" };
    });
    const labById = new Map(D.labs.map((l, i) => [l.id, i]));
    const L17 = (id) => D.labs[labById.get(id)];
    return { D, S, cfg, MP, MAP, rows, labs, L17 };
  }

  // ช่องติ๊กสถานะการแต่งตั้ง (ค่าเริ่มต้นเหมือนกันทุกหน้า)
  const ST_ORDER = ["ปกติ", BLANK, "ยังไม่รู้", "ลดขอบข่าย", "พักใช้", "ยกเลิก"];
  const ST_DEFAULT = new Set(["ปกติ", BLANK, "ยังไม่รู้", "ลดขอบข่าย"]);
  function statusFilter(el, rows) {
    const cnt = {};
    for (const r of rows) cnt[stOf(r)] = (cnt[stOf(r)] || 0) + 1;
    const list = [...ST_ORDER.filter((s) => cnt[s]), ...Object.keys(cnt).filter((s) => !ST_ORDER.includes(s))];
    el.innerHTML = list.map((s) => `<label class="chk"><input type="checkbox" data-st="${esc(s)}"${ST_DEFAULT.has(s) ? " checked" : ""}> ` +
      `${esc(s)}${s === BLANK ? " ⚠" : ""} <span class="muted">(${cnt[s].toLocaleString("th-TH")} แถว)</span></label>`).join("");
    return () => new Set([...el.querySelectorAll("input:checked")].map((x) => x.dataset.st));
  }

  // ชิ้นส่วนหน้าเว็บ
  const kindChip = (l) => `<span class="kchip ${KINDS[l.kind].cls}">${esc(KINDS[l.kind].name)}</span>`;
  const lab17Line = (x) => `<div>${esc(x.name)} · ${esc(TYPE_TH[x.type] || x.type)} ${esc(x.accreditation_no || "-")} · ${esc(x.certificate_no || "-")} ${link(x.detail_url, "หน้า สมอ.")}</div>`;
  function lab17Html(ctx, l) {
    return l.ids.map(ctx.L17).filter(Boolean).map(lab17Line).join("");
  }
  function nearHtml(ctx, l) {
    if (l.kind !== "near" || !l.near.length) return "";
    return `<div class="near"><span class="badge warn">⚠ ชื่อใกล้เคียง — อาจเป็นห้องเดียวกันที่พิมพ์ต่างกัน หรือคนละห้อง โปรดใช้วิจารณญาณ</span>` +
      l.near.map((c) => { const x = ctx.L17(c.id); return x ? `<div>${esc(x.name)} · ${esc(TYPE_TH[x.type])} ${esc(x.accreditation_no || "-")} · ${esc(x.certificate_no || "-")} ${link(x.detail_url, "หน้า สมอ.")} <span class="muted">(${c.score >= 0.85 ? "ชื่อคล้าย " + Math.round(c.score * 100) + "%" : "ชื่อหนึ่งอยู่ในอีกชื่อ"})</span></div>` : ""; }).join("") + `</div>`;
  }
  function statusBadge(r) {
    const st = stOf(r);
    const cls = st === "ปกติ" ? "good" : st === BLANK ? "warn" : st === "ยกเลิก" || st === "พักใช้" ? "bad" : "note";
    return `<span class="badge ${cls}">${esc(st)}${st === BLANK ? " — ให้ตรวจสอบเอง" : ""}</span>`;
  }
  function expiryHtml(r) {
    if (r.expiry_kind === "nocol") return `<span class="muted">ไฟล์ไม่มีคอลัมน์นี้</span>`;
    if (!r.expiry_raw) return "-";
    return esc(r.expiry_raw) + (expired(r) ? ` <span class="badge bad">⚠ เลยวันหมดอายุตามไฟล์</span>` : "");
  }
  const latestFile = (S) => S.files.map((f) => f.first_seen).sort().pop();

  return { BLANK, stOf, expired, s5name, normName, KINDS, KORDER, GROUPS, groupOf, load, statusFilter,
    kindChip, lab17Html, nearHtml, statusBadge, expiryHtml, latestFile };
})();
