"use strict";
// หน้าค้นหาขอบข่ายห้องปฏิบัติการ: โหลด data/search.json ครั้งเดียว แล้วค้นในเบราว์เซอร์ทั้งหมด
(() => {
  const $ = (s) => document.querySelector(s);
  const TYPE_TH = { testing: "ทดสอบ", calibration: "สอบเทียบ" };
  const OK = "อ่านสำเร็จ";
  const PAGE = 30;          // ห้องปฏิบัติการต่อหน้า
  const BLOCKS_SHOWN = 15;  // กลุ่มที่แสดงก่อนกด "แสดงเพิ่ม" ต่อห้อง
  const HINTS = {
    std: "พิมพ์รหัสมาตรฐานโดยไม่ต้องใส่ปี เช่น ISO 6892-1, มอก. 11 เล่ม 1, IEC 60335 (ค้นทุกเล่ม/ทุกส่วน) — มอก. กับ TIS เลขเดียวกันถือเป็นมาตรฐานเดียวกัน และค้นมาตรฐานสากลจะพบฉบับที่ประเทศต่าง ๆ นำไปใช้ด้วย เช่น ISO 6892-1 พบ MS ISO 6892-1",
    text: "พิมพ์คำในชื่อผลิตภัณฑ์ รายการทดสอบ หรือวิธี เช่น หมวกนิรภัย, แรงดึง, tensile (หลายคำ = ต้องมีครบทุกคำในกลุ่มเดียวกัน)",
    lab: "พิมพ์ชื่อห้องปฏิบัติการ หรือหมายเลขการรับรอง 4 หลัก (เลขไทยหรืออารบิกก็ได้) หรือเลขที่ใบรับรอง เช่น 0063, ๐๐๖๓, 21-LB0016",
  };

  let D = null;          // ข้อมูลทั้งหมด
  let keyTok = [];       // keyTok[i] = [[tokens ของ key], [tokens ของ alias]...]
  let blockText = [];    // ข้อความรวมของแต่ละกลุ่ม (ตัวพิมพ์เล็ก) สำหรับค้นข้อความ
  let current = null;    // ผลค้นล่าสุด
  let shown = 0;

  // ---------------------------------------------------------------- ข้อความ
  const THAI_DIGIT = /[๐-๙]/g;
  const toArabic = (s) => s.replace(THAI_DIGIT, (d) => String(d.charCodeAt(0) - 0x0e50));
  const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
  const safeUrl = (u) => (typeof u === "string" && /^https:\/\//i.test(u) ? u : null);
  const lower = (s) => toArabic(String(s || "")).toLowerCase();

  // แยกรหัสมาตรฐานเป็นชิ้น: ตัวอักษร/ตัวเลขแยกกัน ไม่สนเครื่องหมายคั่น -> เทียบแบบไม่ขึ้นกับการเว้นวรรค
  function stdTokens(s, isQuery) {
    s = toArabic(String(s)).toUpperCase();
    s = s.replace(/มอก\.?/g, " TIS ").replace(/เล่ม|PART/g, " ");
    if (isQuery) {
      s = s.replace(/\(\s*(19|20)\d\d\s*\)/g, " ")          // (2010)
           .replace(/:\s*(19|20)\d\d\b.*$/, "")              // :2019
           .replace(/^(\s*TIS\b.*?)-\s*25\d\d\b.*$/, "$1");  // มอก. ...-2553
    }
    return s.match(/[A-Z]+|\d+|[ก-ฮะ-์]+/g) || [];
  }
  const hasRows = (lab) => !!(lab.counts && lab.counts.rows);
  const startsWith = (arr, pre) => pre.length <= arr.length && pre.every((t, i) => t === arr[i]);

  // ---------------------------------------------------------------- โหลดข้อมูล
  async function load() {
    try {
      const r = await fetch("data/search.json", { cache: "no-cache" });
      if (!r.ok) throw new Error("HTTP " + r.status);
      D = await r.json();
    } catch (e) {
      $("#status").className = "status err";
      $("#status").textContent = "โหลดข้อมูลไม่สำเร็จ (" + e.message + ") โปรดลองใหม่ภายหลัง";
      return;
    }
    keyTok = D.keys.map(([k, , aliases]) => [stdTokens(k), ...aliases.map((a) => stdTokens(a))]);
    blockText = D.blocks.map(([, field, product, rows]) =>
      lower([field, product, ...rows.map((r) => r[0] + "\n" + r[1] + "\n" + r[2])].join("\n")));
    const provinces = [...new Set(D.labs.map((l) => l.province).filter(Boolean))].sort((a, b) => a.localeCompare(b, "th"));
    $("#province").insertAdjacentHTML("beforeend", provinces.map((p) => `<option>${esc(p)}</option>`).join(""));
    const n = D.labs.length;
    const nt = D.labs.filter((l) => l.type === "testing").length;
    $("#meta").textContent = `ข้อมูล ณ ${fmtDate(D.checked_at)} — ห้องปฏิบัติการ ${n.toLocaleString("th")} รายการ (ทดสอบ ${nt}, สอบเทียบ ${n - nt}) ` +
      `ที่มา: เว็บไซต์ สมอ. center.tisi.go.th (ปรับปรุงอัตโนมัติทุกคืน)`;
    $("#status").textContent = "พร้อมค้นหา";
    readHash();
  }
  function fmtDate(iso) {
    if (!iso) return "-";
    const d = new Date(iso);
    return d.toLocaleString("th-TH", { dateStyle: "long", timeStyle: "short", timeZone: "Asia/Bangkok" }) + " น.";
  }

  // ---------------------------------------------------------------- ค้นหา
  function labPass(lab, f) {
    return (!f.type || lab.type === f.type) && (!f.province || lab.province === f.province);
  }

  function searchStd(q, f) {
    const qt = stdTokens(q, true);
    if (!qt.length || !qt.some((t) => /\d/.test(t))) return { error: "โปรดใส่รหัสมาตรฐานที่มีตัวเลข เช่น ISO 6892-1" };
    const keys = new Set();
    keyTok.forEach((toks, i) => { if (toks.some((t) => startsWith(t, qt))) keys.add(i); });
    const hits = new Map(); // block index -> Set(row index)
    D.blocks.forEach(([li, , , rows], bi) => {
      if (!labPass(D.labs[li], f)) return;
      rows.forEach((r, ri) => {
        if (r[3].some((x) => (x >= 0 ? keys.has(x) : f.withref && keys.has(~x)))) {
          if (!hits.has(bi)) hits.set(bi, new Set());
          hits.get(bi).add(ri);
        }
      });
    });
    return { hits, keys, words: [] };
  }

  function searchText(q, f) {
    const words = lower(q).split(/\s+/).filter(Boolean);
    if (!words.length) return { error: "โปรดพิมพ์คำค้น" };
    const hits = new Map();
    D.blocks.forEach(([li, , , rows], bi) => {
      if (!labPass(D.labs[li], f)) return;
      if (!words.every((w) => blockText[bi].includes(w))) return;
      const set = new Set();
      rows.forEach((r, ri) => { const t = lower(r[0] + "\n" + r[1] + "\n" + r[2]); if (words.some((w) => t.includes(w))) set.add(ri); });
      hits.set(bi, set);
    });
    return { hits, keys: new Set(), words };
  }

  function searchLab(q, f) {
    const s = toArabic(q).trim();
    const num = s.replace(/^(ทดสอบ|สอบเทียบ)\s*/, "");
    const labs = [];
    D.labs.forEach((lab, li) => {
      if (!labPass(lab, f)) return;
      let ok = false;
      if (/^\d{1,4}$/.test(num)) ok = lab.accreditation_no === num.padStart(4, "0");
      else if (/LB/i.test(s)) ok = (lab.certificate_no || "").toUpperCase().replace(/\s/g, "") === s.toUpperCase().replace(/\s/g, "");
      else ok = lower(lab.name).includes(lower(s));
      if (ok) labs.push(li);
    });
    return { labs, words: [], keys: new Set() };
  }

  function run(e) {
    if (e) e.preventDefault();
    if (!D) return;
    const mode = document.querySelector("input[name=mode]:checked").value;
    const q = $("#q").value.trim();
    const f = { type: $("#type").value, province: $("#province").value, withref: $("#withref").checked };
    writeHash(mode, q, f);
    if (!q) { $("#results").innerHTML = ""; $("#more").innerHTML = ""; $("#status").textContent = "พร้อมค้นหา"; return; }
    const res = mode === "std" ? searchStd(q, f) : mode === "text" ? searchText(q, f) : searchLab(q, f);
    if (res.error) { $("#status").textContent = res.error; $("#results").innerHTML = ""; $("#more").innerHTML = ""; return; }
    res.mode = mode;
    // จัดกลุ่มตามห้องปฏิบัติการ
    if (mode !== "lab") {
      const byLab = new Map();
      for (const [bi, rows] of res.hits) {
        const li = D.blocks[bi][0];
        if (!byLab.has(li)) byLab.set(li, []);
        byLab.get(li).push([bi, rows]);
      }
      res.labs = [...byLab.keys()];
      res.byLab = byLab;
      // ห้องที่อ่านขอบข่ายอัตโนมัติไม่ได้ อาจมีรายการที่ค้นหาอยู่ แต่ระบบไม่รู้
      res.unread = D.labs.map((l, i) => i).filter((i) => !hasRows(D.labs[i]) && labPass(D.labs[i], f));
    }
    current = res;
    shown = 0;
    $("#results").innerHTML = "";
    const nb = mode === "lab" ? 0 : res.hits.size;
    $("#status").textContent = res.labs.length
      ? `พบ ${res.labs.length.toLocaleString("th")} ห้องปฏิบัติการ` + (nb ? ` (${nb.toLocaleString("th")} กลุ่มรายการ)` : "")
      : "ไม่พบรายการที่ตรงกับคำค้น";
    if (mode !== "lab" && res.unread.length) $("#results").insertAdjacentHTML("beforeend", unreadNote(res.unread));
    more();
  }

  function more() {
    const res = current;
    const end = Math.min(shown + PAGE, res.labs.length);
    const html = [];
    for (let i = shown; i < end; i++) html.push(labCard(res.labs[i], res));
    $("#results").insertAdjacentHTML("beforeend", html.join(""));
    shown = end;
    $("#more").innerHTML = shown < res.labs.length
      ? `<button type="button" id="morebtn">แสดงเพิ่ม (เหลือ ${res.labs.length - shown} ห้อง)</button>` : "";
    const b = $("#morebtn"); if (b) b.onclick = more;
  }

  // ---------------------------------------------------------------- แสดงผล
  function hl(text, words) {
    let s = esc(text);
    for (const w of words) {
      if (!w) continue;
      const re = new RegExp(esc(w).replace(/[.*+?^${}()|[\]\\]/g, "\\$&"), "gi");
      s = s.replace(re, (m) => `<mark>${m}</mark>`);
    }
    return s;
  }

  function labHead(lab) {
    const acc = lab.accreditation_no ? `${TYPE_TH[lab.type] || lab.type} ${esc(lab.accreditation_no)}` : "ไม่พบหมายเลขการรับรอง";
    const badges = [];
    if (lab.read_status && lab.read_status !== OK) badges.push(`<span class="badge ${hasRows(lab) ? "warn" : "bad"}">${esc(lab.read_status)}</span>`);
    for (const fl of lab.flags || []) {
      if (!hasRows(lab) && fl.startsWith("ไฟล์ภาพ")) continue;   // ซ้ำกับสถานะการอ่าน
      badges.push(`<span class="badge warn">⚠ ${esc(fl)}</span>`);
    }
    if (lab.stale) badges.push(`<span class="badge warn">ใช้ข้อมูลครั้งก่อน: ${esc(lab.stale_reason || "")}</span>`);
    if (lab.same_accreditation_no) {
      const others = lab.same_accreditation_no.map((id) => D.labs.find((l) => l.id === id)).filter(Boolean);
      badges.push(`<span class="badge note">หมายเลขการรับรองนี้มีบนเว็บ สมอ. ${others.length + 1} รายการ (แสดงทุกรายการ ไม่รวมกัน)</span>`);
    }
    const links = [];
    const su = safeUrl(lab.scope_url); if (su) links.push(`<a href="${esc(su)}" target="_blank" rel="noopener">ไฟล์ขอบข่ายต้นฉบับ (PDF)</a>`);
    (lab.extra_scope_urls || []).forEach((u, i) => { const x = safeUrl(u); if (x) links.push(`<a href="${esc(x)}" target="_blank" rel="noopener">ไฟล์ขอบข่ายเพิ่มเติม ${i + 1}</a>`); });
    const du = safeUrl(lab.detail_url); if (du) links.push(`<a href="${esc(du)}" target="_blank" rel="noopener">หน้ารายละเอียดบนเว็บ สมอ.</a>`);
    const period = lab.scope_from || lab.scope_to ? ` · ขอบข่ายมีผล ${esc(lab.scope_from || "-")} ถึง ${esc(lab.scope_to || "-")}` : "";
    return `<div class="head">
      <div class="name">${esc(lab.name)}</div>
      <div class="ids">หมายเลขการรับรอง ${acc} · ใบรับรองเลขที่ ${esc(lab.certificate_no || "-")} · ${esc(lab.province || "-")}${period}</div>
      ${badges.length ? `<div class="notes">${badges.join("")}</div>` : ""}
      <div class="links">${links.join("")}</div>
    </div>`;
  }

  function blockHtml(bi, rowsHit, res) {
    const [li, field, product, rows] = D.blocks[bi];
    const cal = D.labs[li].type === "calibration";
    const words = res.words;
    const head = `<div class="bh">${hl(field, words)}</div>` + (product ? `<div class="prod">${hl(product, words)}</div>` : "");
    const th = cal ? "<tr><th>รายการสอบเทียบ / ช่วงการวัด</th><th>ขีดความสามารถ (CMC)</th><th>วิธีสอบเทียบ</th></tr>"
                   : "<tr><th>รายการทดสอบ</th><th>วิธีทดสอบ</th></tr>";
    const trs = rows.map((r, ri) => {
      const [param, cmc, method, refs, flags] = r;
      const chips = refs.map((x) => {
        const i = x >= 0 ? x : ~x;
        const on = res.keys.has(i) ? " on" : "";
        return x >= 0 ? `<span class="chip${on}">${esc(D.keys[i][0])}</span>`
                      : `<span class="chip ref${on}" title="อ้างถึงในวิธีภายในของห้องปฏิบัติการ">${esc(D.keys[i][0])} (อ้างถึง)</span>`;
      }).join("");
      const fl = (flags || []).map((x) => `<span class="badge warn">${esc(x)}</span>`).join("");
      const mcell = `${hl(method, words)}${chips || fl ? `<div class="chips">${chips}${fl}</div>` : ""}`;
      const cls = rowsHit && rowsHit.has(ri) ? ' class="hit"' : "";
      return cal ? `<tr${cls}><td>${hl(param, words)}</td><td>${hl(cmc, words)}</td><td>${mcell}</td></tr>`
                 : `<tr${cls}><td>${hl(param, words)}</td><td>${mcell}</td></tr>`;
    }).join("");
    return `<div class="block">${head}<table>${th}${trs}</table></div>`;
  }

  function labCard(li, res) {
    const lab = D.labs[li];
    let body = "";
    let list;
    if (res.mode === "lab") {
      list = D.blocks.map((b, bi) => [bi, null]).filter(([bi]) => D.blocks[bi][0] === li);
    } else {
      list = res.byLab.get(li);
    }
    const first = list.slice(0, BLOCKS_SHOWN).map(([bi, rows]) => blockHtml(bi, rows, res)).join("");
    const rest = list.length - BLOCKS_SHOWN;
    const id = "lab" + li;
    if (res.mode === "lab") {
      body = list.length
        ? `<div class="toggle"><button type="button" data-open="${id}">แสดงขอบข่าย (${list.length} กลุ่ม)</button></div><div id="${id}" hidden>${first}${rest > 0 ? moreBtn(id, li, rest) : ""}</div>`
        : "";
    } else {
      body = first + (rest > 0 ? moreBtn(id, li, rest) : "");
    }
    return `<section class="lab" data-li="${li}">${labHead(lab)}${body}</section>`;
  }
  const moreBtn = (id, li, rest) => `<div class="toggle"><button type="button" data-rest="${li}">แสดงอีก ${rest} กลุ่ม</button></div>`;

  function unreadNote(list) {
    const items = list.map((li) => {
      const l = D.labs[li];
      const u = safeUrl(l.scope_url);
      return `<li>${esc(l.name)} (${esc(TYPE_TH[l.type] || l.type)} ${esc(l.accreditation_no || "-")}) — ${esc(l.read_status || "")}` +
        (u ? ` <a href="${esc(u)}" target="_blank" rel="noopener">ไฟล์ขอบข่าย</a>` : "") + "</li>";
    }).join("");
    return `<details class="unread"><summary>มีห้องปฏิบัติการ ${list.length} รายการที่ระบบอ่านขอบข่ายอัตโนมัติไม่ได้ จึงค้นไม่ได้ — อาจมีรายการที่ต้องการ โปรดตรวจจากไฟล์ต้นฉบับ</summary><ul>${items}</ul></details>`;
  }

  document.addEventListener("click", (e) => {
    const t = e.target;
    if (t.dataset.open) { const el = document.getElementById(t.dataset.open); el.hidden = !el.hidden; t.textContent = el.hidden ? t.textContent.replace("ซ่อน", "แสดง") : t.textContent.replace("แสดง", "ซ่อน"); }
    if (t.dataset.rest !== undefined) {
      const li = +t.dataset.rest;
      const res = current;
      const list = res.mode === "lab" ? D.blocks.map((b, bi) => [bi, null]).filter(([bi]) => D.blocks[bi][0] === li) : res.byLab.get(li);
      t.parentElement.outerHTML = list.slice(BLOCKS_SHOWN).map(([bi, rows]) => blockHtml(bi, rows, res)).join("");
    }
  });

  // ---------------------------------------------------------------- สถานะใน URL (แชร์ลิงก์ผลค้นได้)
  function writeHash(mode, q, f) {
    const p = new URLSearchParams({ m: mode, q });
    if (f.type) p.set("t", f.type);
    if (f.province) p.set("p", f.province);
    if (!f.withref) p.set("r", "0");
    history.replaceState(null, "", "#" + p.toString());
  }
  function readHash() {
    const p = new URLSearchParams(location.hash.slice(1));
    const m = p.get("m");
    if (m && HINTS[m]) document.querySelector(`input[name=mode][value=${m}]`).checked = true;
    if (p.get("t")) $("#type").value = p.get("t");
    if (p.get("p")) $("#province").value = p.get("p");
    if (p.get("r") === "0") $("#withref").checked = false;
    modeChanged();
    if (p.get("q")) { $("#q").value = p.get("q"); run(); }
  }
  function modeChanged() {
    const m = document.querySelector("input[name=mode]:checked").value;
    $("#hint").textContent = HINTS[m];
    $("#refwrap").hidden = m !== "std";
    $("#q").placeholder = { std: "เช่น ISO 6892-1, มอก. 11, ASTM D638", text: "เช่น หมวกนิรภัย, แรงดึง", lab: "เช่น 0063 หรือชื่อห้องปฏิบัติการ" }[m];
  }

  $("#search").addEventListener("submit", run);
  document.querySelectorAll("input[name=mode]").forEach((r) => r.addEventListener("change", () => { modeChanged(); run(); }));
  ["#type", "#province", "#withref"].forEach((s) => $(s).addEventListener("change", () => run()));
  modeChanged();
  load();
})();
