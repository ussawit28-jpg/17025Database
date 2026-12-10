"use strict";
// สถิติ มอก.บังคับ x มาตรา 5: มอก.บังคับแต่ละรายการ (Google Sheet) มีแลปมาตรา 5 กี่แลป แยกที่ได้/ยังระบุไม่ได้/ไม่พบ 17025
// และมีห้อง 17025 ที่มี มอก. นั้นในขอบข่ายกี่ห้อง (ตัวเลขเดียวกับหน้าสถิติ มอก.บังคับ: ทุกประเภท เฉพาะมาตรฐานหลัก)
(async () => {
  const $ = (s) => document.querySelector(s);
  const { TYPE_TH, esc, lower, link, fmtDate } = C;
  let ctx, M;
  try {
    [ctx, M] = await Promise.all([S5.load(), C.loadMandatory()]);
  } catch (e) {
    $("#tiles").innerHTML = `<p class="status err">โหลดข้อมูลไม่สำเร็จ (${esc(e.message)})</p>`;
    return;
  }
  if (!M.items.length) {
    $("#tiles").innerHTML = `<p class="status">${esc(M.error || "ยังไม่ได้ตั้งค่ารายการ มอก.บังคับ")}</p>`;
    return;
  }
  const { D, S, rows, labs, L17 } = ctx;
  const { stOf, expired, s5name, KINDS, GROUPS, groupOf } = S5;
  const num = (n) => n.toLocaleString("th-TH");
  const pct = (a, b) => (b ? Math.round((a / b) * 100) : 0) + "%";
  const label = (it) => `มอก. ${it.number}${it.part ? " " + C.partLabel(it.part) : ""}`;
  const NO_CAT = "ไม่ระบุหมวด";
  const catOf = (it) => (it.category || "").trim() || NO_CAT;
  const gname = Object.fromEntries(GROUPS.map((g) => [g.id, g]));

  // ห้อง 17025 ที่มี มอก. นั้นเป็นมาตรฐานหลักในขอบข่าย (กติกาเดียวกับหน้าสถิติ มอก.บังคับ)
  const keyTis = D.keys.map(([k]) => C.keyTis(k));
  const usedMain = D.keys.map(() => new Set());
  for (const [li, , , brows] of D.blocks) for (const r of brows) for (const x of r[3]) if (x >= 0 && keyTis[x]) usedMain[x].add(li);
  const matchTis = (it, num, part) => num === it.number && (it.part === null || it.part === undefined || part === it.part);
  const items = M.items.map((it) => {
    const l17 = new Set();
    keyTis.forEach((t, i) => { if (t && matchTis(it, t.num, t.part)) for (const li of usedMain[i]) l17.add(li); });
    const srows = rows.filter((r) => matchTis(it, r.num, r.part));
    return { it, cat: catOf(it), l17: [...l17], srows };
  });

  const statusOn = S5.statusFilter($("#stfilter"), rows);
  $("#how").innerHTML = `แลปมาตรา 5 = หน่วยงาน (+ ศูนย์/ห้องปฏิบัติการ) ในไฟล์ Excel ของ สมอ. · จับคู่กับ มอก.บังคับ ตามเลข มอก.: แถวใน Sheet ที่ไม่ระบุเล่มนับทุกเล่ม ระบุเล่มนับเฉพาะเล่มนั้น ไม่สนปี ·
    ไฟล์มาตรา 5 ไม่มีหมายเลขการรับรอง 17025 จึงแยก "ได้/ไม่ได้ 17025" ด้วยการจับคู่ชื่อ (เหมือนหน้า <a href="section5.html">สถิติแลปมาตรา 5</a>) ·
    "ห้อง 17025" = ห้องที่มี มอก. นั้นเป็นมาตรฐานหลักในขอบข่าย ทุกประเภท (ตัวเลขเดียวกับหน้า <a href="mandatory-stats.html">สถิติ มอก.บังคับ</a>; ห้องที่อ่านขอบข่ายไม่ได้ไม่ถูกนับ)`;

  let V;
  function compute() {
    const on = statusOn(), noExp = $("#noexpired").checked;
    const res = items.map((x) => {
      const rs = x.srows.filter((r) => on.has(stOf(r)) && !(noExp && expired(r)));
      const byLab = new Map();
      for (const r of rs) { if (!byLab.has(r.lab)) byLab.set(r.lab, []); byLab.get(r.lab).push(r); }
      const g = { yes: [], unsure: [], no: [] };
      for (const li of byLab.keys()) g[groupOf(labs[li].kind)].push(li);
      // ห้อง 17025 ที่ขึ้นมาตรา 5 สำหรับ มอก. นี้แล้ว (จากแลปที่จับคู่ได้)
      const s5ids = new Set(g.yes.flatMap((li) => labs[li].ids));
      return { ...x, byLab, g, n5: byLab.size, n17: x.l17.length, s5ids };
    });
    return res;
  }

  // ------------------------------------------------------------------ ตัวเลขสรุป
  const tile = (lab, value, sub, cls = "") => `<div class="tile ${cls}"><div class="tlabel">${lab}</div><div class="tvalue">${value}</div><div class="tsub">${sub}</div></div>`;
  function renderTiles() {
    const total = V.length, has = V.filter((r) => r.n5).length, gap = V.filter((r) => r.n17 && !r.n5).length;
    const both0 = V.filter((r) => !r.n17 && !r.n5).length;
    $("#tiles").innerHTML =
      tile("มอก.บังคับทั้งหมด", num(total), "รายการใน Google Sheet") +
      tile("มีแลปมาตรา 5", num(has), `อย่างน้อย 1 แลป · ${pct(has, total)} ของทั้งหมด`, "good") +
      tile("⚠ ไม่มีแลปมาตรา 5", num(total - has), `${pct(total - has, total)} ของทั้งหมด${both0 ? ` · ในจำนวนนี้ ${num(both0)} รายการไม่มีห้อง 17025 ด้วย` : ""}`, total - has ? "alert" : "") +
      tile("มีห้อง 17025 แต่ไม่มีแลปมาตรา 5", num(gap), "รายการ (มีห้องที่ได้รับการรับรองแต่ยังไม่มีแลปขึ้นทะเบียน)");
  }

  // แถบภาพรวม: แลปมาตรา 5 ไม่ซ้ำ ที่ขึ้นทะเบียน มอก.บังคับ อย่างน้อย 1 รายการ แยก 3 ส่วน
  function renderOverview() {
    const all = new Set(V.flatMap((r) => [...r.byLab.keys()]));
    const cnt = { yes: 0, unsure: 0, no: 0 };
    for (const li of all) cnt[groupOf(labs[li].kind)]++;
    const total = all.size;
    const segs = GROUPS.filter((g) => cnt[g.id]).map((g) => {
      const tip = `${g.long}: ${cnt[g.id]} แลป (${pct(cnt[g.id], total)}) — คลิกเพื่อดู มอก.บังคับ ที่มีแลปกลุ่มนี้`;
      return `<button type="button" class="mseg ${g.cls}" style="flex-grow:${cnt[g.id]}" data-cond="${g.id}" data-tip="${esc(tip)}" aria-label="${esc(tip)}">${cnt[g.id]}</button>`;
    }).join("");
    $("#overview").innerHTML = `<p class="lead"><strong>แลปมาตรา 5 ที่ขึ้นทะเบียน มอก.บังคับ ${num(total)} แลป</strong> (นับแลปไม่ซ้ำ):
      ได้ 17025 <strong>${num(cnt.yes)}</strong> แลป (${pct(cnt.yes, total)}) · ยังระบุไม่ได้ <strong>${num(cnt.unsure)}</strong> แลป · ไม่พบ 17025 <strong>${num(cnt.no)}</strong> แลป</p>
      <div class="mbar">${segs}</div>
      <div class="legend">${GROUPS.map((g) => `<span class="lg"><i class="sw ${g.cls}"></i>${esc(g.long)}</span>`).join("")}</div>
      <p class="muted small">"ไม่พบ 17025" ส่วนใหญ่เป็นหน่วยงานที่เกี่ยวข้องกับราชการซึ่งไม่ต้องมี 17025 แต่บางแลปอาจมี 17025 จริงโดยชื่อในสองฐานข้อมูลเขียนต่างกัน ·
        "ยังระบุไม่ได้" ระบุได้ในตารางจับคู่ (ดูหน้า <a href="section5.html">สถิติแลปมาตรา 5</a>) · ตัวเลขในแถบ = จำนวนแลป · คลิกแถบเพื่อกรองรายการด้านล่าง</p>`;
    for (const s of document.querySelectorAll("#overview .mseg")) if (s.scrollWidth > s.clientWidth) s.classList.add("nolbl");
  }

  // ------------------------------------------------------------------ รายการ
  const CONDS = [
    ["", "ทั้งหมด", () => true],
    ["nos5", "ไม่มีแลปมาตรา 5", (r) => !r.n5],
    ["gap", "มีห้อง 17025 แต่ไม่มีแลปมาตรา 5", (r) => r.n17 && !r.n5],
    ["both0", "ไม่มีทั้งห้อง 17025 และแลปมาตรา 5", (r) => !r.n17 && !r.n5],
    ["yes", "มีแลปมาตรา 5 ที่ได้ 17025", (r) => r.g.yes.length],
    ["unsure", "มีแลปมาตรา 5 ที่ยังระบุไม่ได้", (r) => r.g.unsure.length],
    ["no", "มีแลปมาตรา 5 ที่ไม่พบ 17025", (r) => r.g.no.length],
  ];
  $("#cond").innerHTML = CONDS.map(([v, t]) => `<option value="${v}">${esc(t)}</option>`).join("");
  const cats = [...new Set(items.map((x) => x.cat))].sort((a, b) => (a === NO_CAT) - (b === NO_CAT) || a.localeCompare(b, "th"));
  $("#cat").insertAdjacentHTML("beforeend", cats.map((c) => `<option>${esc(c)}</option>`).join(""));
  $("#legend2").innerHTML = `<span class="lg"><strong>ห้อง 17025</strong> = ห้องที่มี มอก. นั้นในขอบข่าย</span>` +
    GROUPS.map((g) => `<span class="lg"><i class="sw ${g.cls}"></i>แลปมาตรา 5: ${esc(g.name)}</span>`).join("");

  function view() {
    const cat = $("#cat").value, cond = CONDS.find((c) => c[0] === $("#cond").value)[2], q = lower($("#filter").value.trim());
    let v = V.filter((r) => (!cat || r.cat === cat) && cond(r) &&
      (!q || lower(`${label(r.it)} ${r.it.raw} ${r.it.name} ${r.cat} ${[...r.byLab.keys()].map((li) => s5name(labs[li])).join(" ")}`).includes(q)));
    const s = $("#sort").value;
    if (s === "desc") v = [...v].sort((a, b) => b.n5 - a.n5 || b.n17 - a.n17);
    else if (s === "asc") v = [...v].sort((a, b) => a.n5 - b.n5 || b.n17 - a.n17);
    else if (s === "gap") v = [...v].sort((a, b) => (b.n17 - b.n5) - (a.n17 - a.n5) || b.n17 - a.n17);
    return v;
  }
  let shown = 50;
  function renderList() {
    const v = view(), max = Math.max(1, ...V.map((r) => r.n5));
    $("#listInfo").textContent = `แสดง ${num(Math.min(v.length, shown))} จาก ${num(v.length)} รายการ${v.length < V.length ? ` (ทั้งหมด ${num(V.length)})` : ""} · คลิกรายการเพื่อดูรายชื่อแลปมาตรา 5 และห้อง 17025`;
    $("#list").innerHTML = `<div class="ms-head"><span>มอก.บังคับ</span><span class="r">ห้อง 17025</span><span>แลปมาตรา 5 (ได้ 17025 / ยังระบุไม่ได้ / ไม่พบ 17025)</span><span class="r">รวม</span></div>` +
      v.slice(0, shown).map((r) => {
        const segs = GROUPS.filter((g) => r.g[g.id].length).map((g) => {
          const n = r.g[g.id].length, tip = `${label(r.it)} — แลปมาตรา 5 ${g.name}: ${n} แลป`;
          return `<i class="${g.cls}" style="width:${(n / max) * 100}%" data-tip="${esc(tip)}">${n}</i>`;
        }).join("");
        const alert = !r.n5 ? (r.n17 ? `<span class="badge warn">มีห้อง 17025 แต่ไม่มีแลปมาตรา 5</span>` : `<span class="badge bad">ไม่มีทั้งห้อง 17025 และแลปมาตรา 5</span>`) : "";
        return `<details class="ms-item" data-i="${V.indexOf(r)}"><summary>
          <span class="tl"><strong>${esc(label(r.it))}</strong> ${esc(r.it.name || "")} <span class="muted small">· ${esc(r.cat)}</span> ${alert}</span>
          <span class="n17 r"><strong>${r.n17}</strong> ห้อง</span>
          <span class="sbar">${segs || '<span class="muted small">ไม่มี</span>'}</span>
          <span class="r"><strong>${r.n5}</strong> แลป</span></summary><div class="ms-body"></div></details>`;
      }).join("") + (v.length > shown ? `<p><button type="button" id="more" class="ghost small">แสดงเพิ่ม (${num(v.length - shown)} รายการ)</button></p>` : "");
  }
  function fill(det) {
    const body = det.querySelector(".ms-body");
    if (body.dataset.done) return;
    body.dataset.done = "1";
    const r = V[Number(det.dataset.i)];
    const secs = GROUPS.map((g) => {
      const list = r.g[g.id].sort((a, b) => s5name(labs[a]).localeCompare(s5name(labs[b]), "th"));
      if (!list.length) return "";
      return `<h3><i class="sw ${g.cls}"></i> แลปมาตรา 5: ${esc(g.long)} — ${list.length} แลป</h3>
        <table><tr><th>แลป (ชื่อในไฟล์มาตรา 5)</th><th>ผลการจับคู่ / ห้อง 17025</th><th>มอก. ในไฟล์</th><th>สถานะการแต่งตั้ง</th><th>วันที่หมดอายุ (ภาคผนวก ก.)</th><th>จังหวัด</th></tr>` +
        list.map((li) => {
          const l = labs[li], rs = r.byLab.get(li);
          return rs.map((x, j) => `<tr>${j === 0 ? `<td rowspan="${rs.length}">${esc(s5name(l))}</td><td rowspan="${rs.length}">${S5.kindChip(l)}${S5.lab17Html(ctx, l) || S5.nearHtml(ctx, l)}</td>` : ""}` +
            `<td class="muted small">${esc(x.tis_raw)}${x.flags.length ? x.flags.map((f) => ` <span class="badge warn">⚠ ${esc(f)}</span>`).join("") : ""}</td>` +
            `<td>${S5.statusBadge(x)}</td><td>${S5.expiryHtml(x)}</td><td>${esc(x.province || "-")}</td></tr>`).join("");
        }).join("") + `</table>`;
    }).join("");
    const l17 = [...r.l17].sort((a, b) => (D.labs[a].type + D.labs[a].accreditation_no).localeCompare(D.labs[b].type + D.labs[b].accreditation_no));
    const s17 = l17.length ? `<h3>ห้องปฏิบัติการ 17025 ที่มี ${esc(label(r.it))} ในขอบข่าย — ${l17.length} ห้อง</h3><ul class="l17">` +
      l17.map((li) => {
        const x = D.labs[li];
        return `<li>${esc(x.name)} · ${esc(TYPE_TH[x.type] || x.type)} ${esc(x.accreditation_no || "-")} · ${esc(x.province || "-")} ${link(x.detail_url, "หน้า สมอ.")}` +
          (r.s5ids.has(x.id) ? ` <span class="badge good">ขึ้นมาตรา 5 สำหรับ มอก. นี้แล้ว</span>` : "") + `</li>`;
      }).join("") + `</ul><p class="muted small">ป้าย "ขึ้นมาตรา 5 แล้ว" ติดเฉพาะห้องที่จับคู่ชื่อกับแลปมาตรา 5 ได้ ห้องที่ไม่มีป้ายอาจขึ้นมาตรา 5 ในชื่อที่เขียนต่างกัน</p>`
      : `<p class="muted">ไม่พบห้อง 17025 ที่มี ${esc(label(r.it))} เป็นมาตรฐานหลักในขอบข่าย</p>`;
    body.innerHTML = (secs || `<p class="muted">ไม่มีแลปมาตรา 5 ที่ขึ้นทะเบียน ${esc(label(r.it))} (ตามสถานะที่เลือก)</p>`) + s17 +
      `<p><a href="section5.html#s=${encodeURIComponent(label(r.it))}">ดู ${esc(label(r.it))} ในหน้าสถิติแลปมาตรา 5</a> · <a href="./#s=${encodeURIComponent(label(r.it))}">ค้นในหน้าค้นหา</a></p>`;
  }

  // ------------------------------------------------------------------ Excel
  const ymd = () => { const d = new Date(), p = (n) => String(n).padStart(2, "0"); return `${d.getFullYear()}${p(d.getMonth() + 1)}${p(d.getDate())}`; };
  function exportXlsx() {
    const v = view();
    const sum = [["มอก.บังคับ", "ค่าใน Sheet", "ชื่อ", "หมวด", "ห้อง 17025 ที่มีในขอบข่าย", "แลปมาตรา 5 รวม", "ได้ 17025", "ยังระบุไม่ได้", "ไม่พบ 17025"]];
    const det = [["มอก.บังคับ", "แลป (ชื่อในไฟล์มาตรา 5)", "กลุ่ม", "ผลการจับคู่", "ห้อง 17025 ที่จับคู่", "หมายเลขการรับรอง", "มอก. ในไฟล์", "สถานะการแต่งตั้ง",
      "วันที่หมดอายุ (ภาคผนวก ก.)", "เลยวันหมดอายุ", "จังหวัด", "ไฟล์/แถว"]];
    for (const r of v) {
      sum.push([label(r.it), r.it.raw, r.it.name || "", r.cat, r.n17, r.n5, r.g.yes.length, r.g.unsure.length, r.g.no.length]);
      for (const g of GROUPS) for (const li of r.g[g.id]) {
        const l = labs[li], xs = l.ids.map(L17).filter(Boolean);
        for (const x of r.byLab.get(li)) det.push([label(r.it), s5name(l), g.name, KINDS[l.kind].name, xs.map((y) => y.name).join("\n"),
          xs.map((y) => `${TYPE_TH[y.type]} ${y.accreditation_no}`).join("\n"), x.tis_raw, stOf(x), x.expiry_raw, expired(x) ? "ใช่" : "", x.province,
          `${(S.files[x.file] || {}).sheet || ""} แถว ${x.file_row}`]);
      }
    }
    const about = [["รายการ", "ค่า"], ["สถานะที่นับ", [...statusOn()].join(", ")],
      ["ไม่นับแถวที่เลยวันหมดอายุ", $("#noexpired").checked ? "ใช่" : "ไม่ (นับ แต่ติดป้าย)"],
      ["ตัวกรอง", `หมวด: ${$("#cat").value || "ทุกหมวด"}; เงื่อนไข: ${$("#cond").selectedOptions[0].text}; ข้อความ: ${$("#filter").value || "-"}`],
      ["ได้ / ไม่ได้ 17025", "จับคู่ชื่อแลปมาตรา 5 กับห้องทดสอบ 17025 (ชื่อตรงพอดี + ตารางจับคู่) — ยังระบุไม่ได้ = ชื่อใกล้เคียงหรือชื่อตรงหลายห้อง; ไม่พบ = ชื่อไม่ตรงหรือยืนยันว่าไม่มี"],
      ["ห้อง 17025", "ห้องที่มี มอก. นั้นเป็นมาตรฐานหลักในขอบข่าย ทุกประเภท (เหมือนหน้าสถิติ มอก.บังคับ)"],
      ["รายการ มอก.บังคับ", `Google Sheet (${M.source === "live" ? "ดึงสด" : "สำเนา"} ${fmtDate(M.fetched_at)}) ${M.items.length} รายการ; แถวที่ไม่ระบุเล่มนับทุกเล่ม ไม่สนปี`],
      ["ข้อมูลมาตรา 5 (วางไฟล์ล่าสุด)", fmtDate(S5.latestFile(S))], ["ข้อมูล 17025 ณ", fmtDate(D.checked_at)], ["ส่งออกเมื่อ", fmtDate(new Date().toISOString())],
      ["ข้อควรทราบ", "ข้อมูลอ่านอัตโนมัติ การจับคู่ใช้ชื่อเท่านั้น ควรตรวจกับต้นฉบับก่อนใช้อ้างอิงทางราชการ"]];
    XLSX.download([{ name: "สรุปตาม มอก.บังคับ", rows: sum, widths: [18, 18, 40, 18, 12, 12, 10, 12, 12] },
      { name: "รายชื่อแลปมาตรา 5", rows: det, widths: [18, 40, 14, 26, 40, 16, 16, 14, 22, 8, 14, 18] },
      { name: "เกี่ยวกับข้อมูล", rows: about, widths: [30, 90] }], `mandatory-section5-${ymd()}.xlsx`);
  }

  // ------------------------------------------------------------------ คำอธิบายเมื่อชี้
  const tip = $("#tip");
  for (const ev of ["mouseover", "focusin"]) document.addEventListener(ev, (e) => {
    const el = e.target.closest("[data-tip]"); if (!el) return;
    tip.textContent = el.dataset.tip; tip.hidden = false;
    const b = el.getBoundingClientRect(), w = tip.offsetWidth, h = tip.offsetHeight;
    tip.style.left = Math.max(6, Math.min(window.innerWidth - w - 6, b.left + b.width / 2 - w / 2)) + "px";
    tip.style.top = (b.top - h - 8 < 4 ? b.bottom + 8 : b.top - h - 8) + "px";
  });
  for (const ev of ["mouseout", "focusout"]) document.addEventListener(ev, (e) => { if (e.target.closest("[data-tip]")) tip.hidden = true; });
  window.addEventListener("scroll", () => { tip.hidden = true; }, { passive: true });

  // ------------------------------------------------------------------ เริ่ม
  function renderAll() { V = compute(); renderTiles(); renderOverview(); shown = 50; renderList(); }
  const relist = () => { shown = 50; renderList(); };
  $("#stfilter").addEventListener("change", renderAll);
  $("#noexpired").addEventListener("change", renderAll);
  for (const s of ["#cat", "#cond", "#sort"]) $(s).addEventListener("change", relist);
  $("#filter").addEventListener("input", relist);
  $("#list").addEventListener("toggle", (e) => { if (e.target.open) fill(e.target); }, true);
  $("#list").addEventListener("click", (e) => { if (e.target.id === "more") { shown += 100; renderList(); } });
  $("#overview").addEventListener("click", (e) => {
    const b = e.target.closest("[data-cond]"); if (!b) return;
    $("#cond").value = b.dataset.cond; relist(); $("#listCard").scrollIntoView({ behavior: "smooth" });
  });
  $("#export").addEventListener("click", exportXlsx);
  if (S.error) $("#srcerr").innerHTML = `<div class="unread"><strong>⚠ อัปเดตข้อมูลมาตรา 5 ครั้งล่าสุดไม่สำเร็จ</strong> (${fmtDate(S.error.at)}): ${esc(S.error.message)} — หน้านี้ใช้ข้อมูลชุดก่อนหน้า</div>`;
  $("#meta").innerHTML = `ข้อมูล 17025 ณ ${fmtDate(D.checked_at)} · ข้อมูลมาตรา 5 (วางไฟล์ล่าสุด) ${fmtDate(S5.latestFile(S))} · ` +
    `รายการ มอก.บังคับ ${M.source === "live" ? "ดึงสดจาก Google Sheet" : "สำเนาเมื่อ " + fmtDate(M.fetched_at)}${M.error ? " (" + esc(M.error) + ")" : ""}`;
  renderAll();
})();
