"use strict";
// สถิติ มอก.บังคับ: แต่ละรายการใน Sheet มีห้องปฏิบัติการที่ได้รับการรับรองกี่แห่ง และแห่งใดบ้าง
// + ตัวเลขสรุป กราฟการกระจาย และกราฟแยกตามหมวด (คอลัมน์ "หมวด" ใน Sheet)
(async () => {
  const $ = (s) => document.querySelector(s);
  const { TYPE_TH, esc, lower, link, fmtDate } = C;
  let D, M;
  try {
    [D, M] = await Promise.all([C.getJson("data/search.json"), C.loadMandatory()]);
  } catch (e) {
    $("#tiles").innerHTML = `<p class="status err">โหลดข้อมูลไม่สำเร็จ (${esc(e.message)})</p>`;
    return;
  }
  if (!M.items.length) {
    $("#tiles").innerHTML = `<p class="status">${esc(M.error || "ยังไม่ได้ตั้งค่ารายการ มอก.บังคับ")}</p>`;
    return;
  }

  // key มาตรฐาน -> ห้องที่ใช้เป็นมาตรฐานหลัก / ที่อ้างถึง
  const keyTis = D.keys.map(([k]) => C.keyTis(k));
  const used = D.keys.map(() => ({ main: new Set(), ref: new Set() }));
  for (const [li, , , rows] of D.blocks) {
    for (const r of rows) for (const x of r[3]) {
      const i = x >= 0 ? x : ~x;
      if (keyTis[i]) used[i][x >= 0 ? "main" : "ref"].add(li);
    }
  }
  // มาตรฐานที่ตรงกับแต่ละรายการใน Sheet (กติกาเดียวกับหน้าค้นหา)
  const itemKeys = M.items.map((it) => keyTis.map((t, i) => (t && t.num === it.number && (it.part === null || it.part === undefined || t.part === it.part) ? i : -1)).filter((i) => i >= 0));
  const label = (it) => `มอก. ${it.number}${it.part ? " " + C.partLabel(it.part) : ""}`;
  const NO_CAT = "ไม่ระบุหมวด";
  const catOf = (it) => (it.category || "").trim() || NO_CAT;

  // ช่วงจำนวนห้อง (ใช้สีเดียวกันทั้งสองกราฟ)
  const BINS = [
    { id: "0", name: "0 ห้อง (ไม่พบ)", short: "0", has: (n) => n === 0 },
    { id: "1", name: "1 ห้อง", short: "1", has: (n) => n === 1 },
    { id: "2-4", name: "2–4 ห้อง", short: "2–4", has: (n) => n >= 2 && n <= 4 },
    { id: "5+", name: "5 ห้องขึ้นไป", short: "5+", has: (n) => n >= 5 },
  ];
  const binIdx = (n) => BINS.findIndex((b) => b.has(n));
  const pct = (a, b) => (b ? Math.round((a / b) * 100) : 0) + "%";
  const num = (n) => n.toLocaleString("th-TH");

  function compute() {
    const type = $("#type").value, withref = $("#withref").checked;
    return M.items.map((it, n) => {
      const labs = new Map(); // li -> Set(key ที่พบ)
      for (const i of itemKeys[n]) {
        for (const role of withref ? ["main", "ref"] : ["main"]) {
          for (const li of used[i][role]) {
            if (type && D.labs[li].type !== type) continue;
            if (!labs.has(li)) labs.set(li, new Set());
            labs.get(li).add(D.keys[i][0] + (role === "ref" ? " (อ้างถึง)" : ""));
          }
        }
      }
      const list = [...labs.keys()].sort((a, b) => {
        const A = D.labs[a], B = D.labs[b];
        return (A.type + (A.accreditation_no || "")).localeCompare(B.type + (B.accreditation_no || ""));
      });
      return { it, cat: catOf(it), list, found: labs };
    });
  }

  function labFlags(l) {
    return [...(l.flags || []), l.stale ? "ใช้ข้อมูลครั้งก่อน: " + (l.stale_reason || "") : "",
      l.same_accreditation_no ? "หมายเลขการรับรองซ้ำบนเว็บ สมอ." : ""].filter(Boolean);
  }

  // ------------------------------------------------------------------ สรุปตัวเลข
  function histogram(results) {
    const max = Math.max(1, ...results.map((r) => r.list.length));
    const freq = Array(max + 1).fill(0);
    for (const r of results) freq[r.list.length]++;
    return freq;
  }
  function byCategory(results) {
    const m = new Map();
    for (const r of results) {
      if (!m.has(r.cat)) m.set(r.cat, { name: r.cat, total: 0, bins: [0, 0, 0, 0] });
      const c = m.get(r.cat);
      c.total++; c.bins[binIdx(r.list.length)]++;
    }
    return [...m.values()].sort((a, b) => (a.name === NO_CAT) - (b.name === NO_CAT) || b.total - a.total || a.name.localeCompare(b.name, "th"));
  }

  function renderTiles(results) {
    const total = results.length, zero = results.filter((r) => !r.list.length).length;
    const labs = new Set(results.flatMap((r) => r.list)).size;
    const tile = (label, value, sub, cls = "") => `<div class="tile ${cls}"><div class="tlabel">${label}</div><div class="tvalue">${value}</div><div class="tsub">${sub}</div></div>`;
    $("#tiles").innerHTML =
      tile("มอก.บังคับทั้งหมด", num(total), "รายการใน Google Sheet") +
      tile("มีห้องปฏิบัติการได้รับการรับรอง", num(total - zero), `อย่างน้อย 1 แห่ง · ${pct(total - zero, total)} ของทั้งหมด`) +
      tile("⚠ ไม่พบห้องปฏิบัติการ", num(zero), `${pct(zero, total)} ของทั้งหมด`, zero ? "alert" : "") +
      tile("ห้องปฏิบัติการที่เกี่ยวข้องรวม", num(labs), "แห่ง (ไม่นับซ้ำข้าม มอก.)");
  }

  // ------------------------------------------------------------------ กราฟการกระจาย
  function niceTop(v) {
    const raw = Math.max(1, v) / 4, p = 10 ** Math.floor(Math.log10(raw));
    const step = [1, 2, 5, 10].map((k) => k * p).find((s) => s >= raw);
    return { top: Math.ceil(v / step) * step || step, step };
  }
  function renderHist(results) {
    const freq = histogram(results), total = results.length;
    const { top, step } = niceTop(Math.max(...freq));
    const ticks = []; for (let t = 0; t <= top; t += step) ticks.push(t);
    const sel = $("#bin").value.startsWith("=") ? Number($("#bin").value.slice(1)) : null;
    const grid = ticks.map((t) => `<div class="gl" style="bottom:${(t / top) * 100}%"><span>${t}</span></div>`).join("");
    const cols = freq.map((f, n) => {
      const tip = `มีห้องปฏิบัติการ ${n} แห่ง: ${num(f)} รายการ (${pct(f, total)})`;
      return `<button type="button" class="hcol${sel === n ? " sel" : ""}" data-n="${n}" data-tip="${esc(tip)}" aria-label="${esc(tip)}">` +
        `${f ? `<span class="hval">${f}</span>` : ""}<span class="hfill${n ? "" : " b0"}" style="height:${(f / top) * 100}%"></span></button>`;
    }).join("");
    const xl = freq.map((_, n) => `<span>${n}</span>`).join("");
    $("#hist").innerHTML = `<div class="hplot">${grid}<div class="hcols">${cols}</div></div><div class="hx">${xl}</div>
      <div class="haxis muted small">จำนวนห้องปฏิบัติการที่ได้รับการรับรอง (แห่ง)</div>`;

    // สรุปเป็นประโยค (คำนวณจากข้อมูลจริงทั้งหมด)
    const counts = results.map((r) => r.list.length).sort((a, b) => a - b);
    const mid = counts.length % 2 ? counts[(counts.length - 1) / 2] : (counts[counts.length / 2 - 1] + counts[counts.length / 2]) / 2;
    const low = counts.filter((n) => n <= 2).length, max = counts[counts.length - 1];
    const tops = results.filter((r) => r.list.length === max && max > 0).map((r) => label(r.it));
    $("#histNote").innerHTML = `<strong>${num(low)} จาก ${num(total)} รายการ (${pct(low, total)})</strong> มีห้องปฏิบัติการ 0–2 แห่ง · ` +
      `ค่ามัธยฐาน ${mid} แห่งต่อ มอก. (ครึ่งหนึ่งของรายการมีไม่เกินนี้)` +
      (tops.length ? ` · มากที่สุด ${max} แห่ง (${esc(tops.slice(0, 3).join(", "))}${tops.length > 3 ? " ฯลฯ" : ""})` : "");
    $("#histTable").innerHTML = `<table class="nums"><tr><th>จำนวนห้องปฏิบัติการ (แห่ง)</th><th>จำนวน มอก.บังคับ</th><th>ร้อยละ</th></tr>` +
      freq.map((f, n) => `<tr><td>${n}</td><td>${f}</td><td>${pct(f, total)}</td></tr>`).join("") +
      `<tr><th>รวม</th><th>${total}</th><th>100%</th></tr></table>`;
  }

  // ------------------------------------------------------------------ ตารางระบายสี หมวด × ช่วงจำนวนห้อง
  // ตัวเลขในช่อง = จำนวน มอก.บังคับ · สีเข้ม = จำนวน มอก. มาก (ไล่สีเดียว)
  const RAMP = ["#cce3fd", "#9dc8f7", "#6aabf1", "#338ced", "#2370cd", "#1757ac", "#0e3d7e"];
  const COLS = ["ไม่พบห้องปฏิบัติการ", "มี 1 ห้อง", "มี 2–4 ห้อง", "มี 5 ห้องขึ้นไป"];
  let cats = [];
  function renderCats(results) {
    cats = byCategory(results);
    const maxV = Math.max(1, ...cats.flatMap((c) => c.bins));
    const step = (v) => Math.min(RAMP.length - 1, Math.ceil((v / maxV) * RAMP.length) - 1);
    const selCat = $("#cat").value, selBin = $("#bin").value;
    const unit = `<span class="u">มอก.</span>`;
    const cell = (v, ci, bi, tip, extra = "") => {
      const on = selBin === (bi < 0 ? "" : BINS[bi].id) && selCat === (ci < 0 ? "" : cats[ci].name);
      const attrs = `data-ci="${ci}" data-bin="${bi < 0 ? "" : BINS[bi].id}" data-tip="${esc(tip)}" aria-label="${esc(tip)}"`;
      if (!v) return `<td class="hm zero${extra}"><button type="button" ${attrs}>–</button></td>`;
      const k = step(v);
      return `<td class="hm${extra}${on ? " sel" : ""}" style="background:${RAMP[k]};color:${k >= 4 ? "#fff" : "var(--ink)"}"><button type="button" ${attrs}>${v} ${unit}</button></td>`;
    };
    const head = `<tr><th rowspan="2" class="hcat">หมวด</th><th colspan="4" class="hgrp">จำนวน มอก.บังคับ แยกตามจำนวนห้องปฏิบัติการที่ได้รับการรับรองต่อ มอก. 1 รายการ</th>` +
      `<th rowspan="2" class="htot">รวม มอก.บังคับ<br>ในหมวด</th></tr><tr>${COLS.map((x) => `<th>${x}</th>`).join("")}</tr>`;
    const body = cats.map((c, ci) => `<tr class="${selCat === c.name && !selBin ? "selrow" : ""}"><th class="rcat"><button type="button" data-ci="${ci}" data-bin="" ` +
      `data-tip="${esc(`หมวด${c.name}: มอก.บังคับรวม ${c.total} รายการ`)}">${esc(c.name)}</button></th>` +
      c.bins.map((v, bi) => cell(v, ci, bi, `หมวด${c.name} · ${COLS[bi]}: มอก.บังคับ ${v} รายการ (${pct(v, c.total)} ของหมวด)`)).join("") +
      `<td class="tot"><button type="button" data-ci="${ci}" data-bin="">${c.total} ${unit}</button></td></tr>`).join("");
    const colTot = BINS.map((_, bi) => cats.reduce((a, c) => a + c.bins[bi], 0)), all = results.length;
    const foot = `<tr class="sum"><th class="rcat">รวมทุกหมวด</th>` +
      colTot.map((v, bi) => `<td class="tot"><button type="button" data-ci="-1" data-bin="${BINS[bi].id}" data-tip="${esc(`ทุกหมวด · ${COLS[bi]}: มอก.บังคับ ${v} รายการ (${pct(v, all)})`)}">${v} ${unit}</button></td>`).join("") +
      `<td class="tot"><button type="button" data-ci="-1" data-bin="">${all} ${unit}</button></td></tr>`;
    $("#cats").innerHTML = `<table class="heat">${head}${body}${foot}</table>`;

    // คำอธิบายสี: ช่วงค่าจริงของแต่ละระดับ
    const ranges = RAMP.map(() => []);
    for (let v = 1; v <= maxV; v++) ranges[step(v)].push(v);
    $("#legend").innerHTML = `<span class="lgtitle">สีของช่อง = จำนวน มอก. (ยิ่งเข้มยิ่งมาก):</span>` +
      `<span class="lg"><i class="sw zero"></i>0</span>` +
      ranges.map((r, k) => (r.length ? `<span class="lg"><i class="sw" style="background:${RAMP[k]}"></i>${r[0]}${r.length > 1 ? "–" + r[r.length - 1] : ""}</span>` : "")).join("");

    // วิธีอ่าน: ยกตัวอย่างจากช่องที่มากที่สุดของหมวดแรก (ตัวเลขจริง)
    const ex = cats[0];
    if (ex) {
      const bi = ex.bins.indexOf(Math.max(...ex.bins));
      $("#howto").innerHTML = `<strong>วิธีอ่าน</strong> — ตัวเลขทุกช่องคือ<strong>จำนวน มอก.บังคับ</strong> (ไม่ใช่จำนวนห้องปฏิบัติการ) · ` +
        `หัวคอลัมน์บอกว่า มอก. เหล่านั้นมีห้องปฏิบัติการได้รับการรับรองกี่แห่ง · ` +
        `เช่น ช่อง "${esc(ex.name)}" × "${COLS[bi]}" = <strong>${ex.bins[bi]}</strong> หมายถึง หมวด${esc(ex.name)}มี มอก.บังคับ <strong>${ex.bins[bi]} รายการ</strong>ที่${COLS[bi]}`;
    }
  }

  // ------------------------------------------------------------------ รายการ
  let results = [];
  function inBin(n, v) {
    if (!v) return true;
    if (v.startsWith("=")) return n === Number(v.slice(1));
    return BINS.find((b) => b.id === v).has(n);
  }
  function renderList() {
    const f = lower($("#filter").value.trim()), cat = $("#cat").value, bin = $("#bin").value;
    let view = results.filter((r) => (!cat || r.cat === cat) && inBin(r.list.length, bin) &&
      (!f || lower(`${r.it.raw} ${label(r.it)} ${r.it.name} ${r.it.note} ${r.cat}`).includes(f)));
    const sort = $("#sort").value;
    if (sort !== "sheet") view = [...view].sort((a, b) => (sort === "desc" ? b.list.length - a.list.length : a.list.length - b.list.length) || a.it.row - b.it.row);
    const filtered = f || cat || bin;
    $("#listInfo").innerHTML = `แสดง ${view.length} จาก ${results.length} รายการ` +
      (filtered ? ` <button type="button" id="clearf" class="ghost small">ล้างตัวกรองรายการ</button>` : "");
    const search = (it) => {
      const p = new URLSearchParams({ s: label(it) });
      if ($("#type").value) p.set("t", $("#type").value);
      if (!$("#withref").checked) p.set("r", "main");
      return "./#" + p.toString();
    };
    $("#list").innerHTML = view.map(({ it, cat: c, list, found }) => {
      const head = `<span class="count${list.length ? "" : " zero"}">${list.length}</span> <strong>${esc(label(it))}</strong>` +
        `${it.name ? " — " + esc(it.name) : ""} <span class="chip">${esc(c)}</span> <span class="muted">(แถว ${it.row} ใน Sheet: ${esc(it.raw)})</span>`;
      if (!list.length) return `<div class="stat-item">${head} <span class="muted">— ไม่พบห้องปฏิบัติการในข้อมูลที่อ่านได้</span></div>`;
      const rows = list.map((li) => {
        const l = D.labs[li];
        const fl = labFlags(l).map((x) => `<span class="badge warn">⚠ ${esc(x)}</span>`).join("");
        return `<tr><td>${esc(l.name)}${fl ? `<div>${fl}</div>` : ""}</td><td>${esc(TYPE_TH[l.type] || l.type)} ${esc(l.accreditation_no || "-")}</td>` +
          `<td>${esc(l.certificate_no || "-")}</td><td>${esc(l.province || "-")}</td><td>${[...found.get(li)].map(esc).join("<br>")}</td>` +
          `<td>${[link(l.scope_url, "ขอบข่าย (PDF)"), link(l.detail_url, "หน้า สมอ.")].filter(Boolean).join("<br>")}</td></tr>`;
      }).join("");
      return `<details class="stat-item"><summary>${head}</summary>
        <p><a href="${esc(search(it))}">ดูรายการทดสอบของทุกห้องในหน้าค้นหา</a></p>
        <table><tr><th>ห้องปฏิบัติการ</th><th>หมายเลขการรับรอง</th><th>เลขที่ใบรับรอง</th><th>จังหวัด</th><th>มาตรฐานที่พบในขอบข่าย</th><th>ลิงก์</th></tr>${rows}</table>
      </details>`;
    }).join("") || `<p class="muted">ไม่มีรายการที่ตรงกับตัวกรอง</p>`;
  }

  function setBinOptions() {
    const v = $("#bin").value;
    const freq = histogram(results);
    $("#bin").innerHTML = `<option value="">ทั้งหมด</option>` +
      BINS.map((b) => `<option value="${b.id}">${b.name}</option>`).join("") +
      `<optgroup label="จำนวนห้องพอดี">${freq.map((f, n) => (f ? `<option value="=${n}">${n} ห้องพอดี</option>` : "")).join("")}</optgroup>`;
    $("#bin").value = [...$("#bin").options].some((o) => o.value === v) ? v : "";
  }

  function renderAll() {
    results = compute();
    setBinOptions();
    renderTiles(results);
    renderCharts();
    renderList();
  }
  function renderCharts() { renderHist(results); renderCats(results); }
  function applyFilter(cat, bin) {
    $("#cat").value = cat; $("#bin").value = bin; $("#filter").value = "";
    renderCharts(); renderList();
    $("#listCard").scrollIntoView({ behavior: "smooth", block: "start" });
  }

  // ------------------------------------------------------------------ คำอธิบายเมื่อชี้ (tooltip)
  const tip = $("#tip");
  function showTip(el) {
    tip.textContent = el.dataset.tip; tip.hidden = false;
    const r = el.getBoundingClientRect(), w = tip.offsetWidth, h = tip.offsetHeight;
    tip.style.left = Math.max(6, Math.min(window.innerWidth - w - 6, r.left + r.width / 2 - w / 2)) + "px";
    tip.style.top = (r.top - h - 8 < 4 ? r.bottom + 8 : r.top - h - 8) + "px";
  }
  for (const ev of ["mouseover", "focusin"]) document.addEventListener(ev, (e) => { const el = e.target.closest("[data-tip]"); if (el) showTip(el); });
  for (const ev of ["mouseout", "focusout"]) document.addEventListener(ev, (e) => { if (e.target.closest("[data-tip]")) tip.hidden = true; });
  window.addEventListener("scroll", () => { tip.hidden = true; }, { passive: true });

  // ------------------------------------------------------------------ Excel
  function exportXlsx() {
    const rows = [["มอก.บังคับ", "ชื่อมาตรฐาน", "หมวด", "แถวใน Sheet", "จำนวนห้องปฏิบัติการ", "ห้องปฏิบัติการ", "ประเภท", "หมายเลขการรับรอง",
      "เลขที่ใบรับรอง", "จังหวัด", "มาตรฐานที่พบในขอบข่าย", "ข้อสังเกต", "ไฟล์ขอบข่าย (PDF)", "หน้ารายละเอียด สมอ."]];
    for (const { it, cat, list, found } of results) {
      const base = [label(it), it.name || "", cat, String(it.row), String(list.length)];
      if (!list.length) rows.push([...base, "", "", "", "", "", "", "", "", ""]);
      for (const li of list) {
        const l = D.labs[li];
        rows.push([...base, l.name, TYPE_TH[l.type] || l.type, l.accreditation_no || "", l.certificate_no || "", l.province || "",
          [...found.get(li)].join("\n"), labFlags(l).join("\n"), l.scope_url || "", l.detail_url || ""]);
      }
    }
    const catRows = [["หมวด", "จำนวน มอก.บังคับ", ...BINS.map((b) => b.name)], ...byCategory(results).map((c) => [c.name, String(c.total), ...c.bins.map(String)])];
    const histRows = [["จำนวนห้องปฏิบัติการ (แห่ง)", "จำนวน มอก.บังคับ"], ...histogram(results).map((f, n) => [String(n), String(f)])];
    const about = [["รายการ", "ค่า"],
      ["ประเภท", $("#type").value ? TYPE_TH[$("#type").value] : "ทั้งหมด"],
      ["นับห้องที่อ้างถึงในวิธีภายใน", $("#withref").checked ? "ใช่" : "ไม่ (เฉพาะมาตรฐานหลัก)"],
      ["หน่วยนับ", "ห้องปฏิบัติการตามหมายเลขการรับรอง (บริษัทเดียวกันหลายห้อง/หลายสาขานับแยก)"],
      ["การจับคู่", "แถวที่ระบุเล่มนับเฉพาะเล่มนั้น แถวที่ไม่ระบุเล่มนับทุกเล่ม ไม่สนปี"],
      ["หมวด", "จากคอลัมน์ \"หมวด\" ใน Google Sheet (ว่าง = " + NO_CAT + ")"],
      ["ข้อมูลขอบข่าย ณ", fmtDate(D.checked_at)],
      ["รายการ มอก.บังคับ", M.source === "live" ? "ดึงสดจาก Google Sheet" : "สำเนา ณ " + fmtDate(M.fetched_at)],
      ["ส่งออกเมื่อ", fmtDate(new Date().toISOString())],
      ["ข้อควรทราบ", "ข้อมูลอ่านอัตโนมัติจากไฟล์ขอบข่าย (PDF) บนเว็บไซต์ สมอ. อาจคลาดเคลื่อน ห้องที่อ่านขอบข่ายไม่ได้ไม่ถูกนับ ควรตรวจกับไฟล์ต้นฉบับก่อนใช้อ้างอิงทางราชการ"]];
    const d = new Date(), pad = (n) => String(n).padStart(2, "0");
    XLSX.download([
      { name: "สถิติ มอก.บังคับ", rows, widths: [24, 40, 18, 8, 10, 40, 9, 10, 12, 14, 26, 30, 40, 40] },
      { name: "สรุปตามหมวด", rows: catRows, widths: [26, 16, 16, 12, 12, 16] },
      { name: "การกระจาย", rows: histRows, widths: [26, 18] },
      { name: "เกี่ยวกับข้อมูล", rows: about, widths: [30, 90] },
    ], `mandatory-tis-stats-${d.getFullYear()}${pad(d.getMonth() + 1)}${pad(d.getDate())}.xlsx`);
  }

  // ------------------------------------------------------------------ เริ่ม
  $("#meta").textContent = `ข้อมูลขอบข่าย ณ ${fmtDate(D.checked_at)} · รายการ มอก.บังคับ: ` +
    (M.source === "live" ? "ดึงสดจาก Google Sheet" : `สำเนา ณ ${fmtDate(M.fetched_at)}${M.error ? " (" + M.error + ")" : ""}`);
  results = compute();
  $("#cat").insertAdjacentHTML("beforeend", byCategory(results).map((c) => `<option value="${esc(c.name)}">${esc(c.name)} (${c.total})</option>`).join(""));
  ["#type", "#withref"].forEach((s) => $(s).addEventListener("change", renderAll));
  ["#cat", "#bin"].forEach((s) => $(s).addEventListener("change", () => { renderCharts(); renderList(); }));
  $("#sort").addEventListener("change", renderList);
  $("#filter").addEventListener("input", renderList);
  $("#export").addEventListener("click", exportXlsx);
  $("#hist").addEventListener("click", (e) => { const b = e.target.closest(".hcol"); if (b) applyFilter("", "=" + b.dataset.n); });
  $("#cats").addEventListener("click", (e) => {
    const b = e.target.closest("[data-ci]"); if (!b) return;
    const ci = Number(b.dataset.ci);
    applyFilter(ci < 0 ? "" : cats[ci].name, b.dataset.bin || "");
  });
  $("#listInfo").addEventListener("click", (e) => { if (e.target.id === "clearf") applyFilter("", ""); });
  renderAll();
})();
