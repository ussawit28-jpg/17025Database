"use strict";
// แลปมาตรา 5: ไฟล์ Excel ของ สมอ. (data/section5.json สร้างโดย scraper/section5.py) เทียบกับห้องปฏิบัติการ 17025 (data/search.json)
(async () => {
  const $ = (s) => document.querySelector(s);
  const { TYPE_TH, esc, lower, link, fmtDate, toArabic } = C;
  let ctx;
  try { ctx = await S5.load(); } catch (e) {
    $("#tiles").innerHTML = `<p class="status err">โหลดข้อมูลไม่สำเร็จ (${esc(e.message)}) — ผู้ดูแลอาจยังไม่ได้ตั้งค่าโฟลเดอร์ Google Drive (ดู README)</p>`;
    return;
  }
  const { D, S, cfg, MP, MAP, rows, labs, L17 } = ctx;
  const { stOf, expired, s5name, KINDS, KORDER, BLANK } = S5;
  const testingTotal = D.labs.filter((l) => l.type === "testing").length;
  const tisKey = (r) => r.num + "|" + (r.part || "");
  const tisLabel = (num, part) => `มอก. ${num}${part ? " " + C.partLabel(part) : ""}`;

  // มอก.บังคับ (Google Sheet เดียวกับหน้า รายการ มอก.บังคับ) — เลขตรงกัน และ (แถวใน Sheet ไม่ระบุเล่ม = ทุกเล่ม | เล่มตรงกันพอดี)
  const M = await C.loadMandatory().catch((e) => ({ items: [], rules: new Map(), error: e.message }));
  const mandOk = M.items.length > 0;
  const isMand = (num, part) => { const r = mandOk && M.rules.get(String(num)); return !!r && (r.all || (!!part && r.parts.has(part))); };
  for (const r of rows) r.mand = isMand(r.num, r.part);
  const MAND_CHIP = `<span class="chip mand" title="อยู่ในรายการ มอก.บังคับ (Google Sheet)">มอก.บังคับ</span>`;
  // ------------------------------------------------------------------ ตัวกรองสถานะ
  const statusOn = S5.statusFilter($("#stfilter"), rows);

  let V; // มุมมองปัจจุบัน
  function compute() {
    const on = statusOn();
    const noExp = $("#noexpired").checked, mOnly = $("#mandonly").checked && mandOk;
    const sel = rows.filter((r) => on.has(stOf(r)) && !(noExp && expired(r)) && (!mOnly || r.mand));
    const byLab = new Map(), byTis = new Map();
    for (const r of sel) {
      if (!byLab.has(r.lab)) byLab.set(r.lab, []);
      byLab.get(r.lab).push(r);
      const k = tisKey(r);
      if (!byTis.has(k)) byTis.set(k, { num: r.num, part: r.part, name: "", rows: [], labs: new Set() });
      const t = byTis.get(k);
      if (!t.name && r.tis_name) t.name = r.tis_name;
      t.rows.push(r); t.labs.add(r.lab);
    }
    const tis = [...byTis.values()].map((t) => ({ ...t, mand: isMand(t.num, t.part), n: t.labs.size, n17: [...t.labs].filter((li) => KINDS[labs[li].kind].counted).length }))
      .sort((a, b) => b.n - a.n || Number(a.num) - Number(b.num) || (a.part || "").localeCompare(b.part || ""));
    return { sel, byLab, tis, on, mOnly };
  }

  // ------------------------------------------------------------------ ตัวเลขสรุป
  const pct = (a, b) => (b ? Math.round((a / b) * 100) : 0) + "%";
  const num = (n) => n.toLocaleString("th-TH");
  function renderTiles() {
    const labIdx = [...V.byLab.keys()];
    const ids17 = new Set(labIdx.filter((li) => KINDS[labs[li].kind].counted).flatMap((li) => labs[li].ids));
    const t17 = [...ids17].filter((id) => L17(id) && L17(id).type === "testing").length;
    const tile = (label, value, sub, cls = "") => `<div class="tile ${cls}"><div class="tlabel">${label}</div><div class="tvalue">${value}</div><div class="tsub">${sub}</div></div>`;
    $("#tiles").innerHTML =
      tile("ห้องปฏิบัติการทดสอบ 17025 ทั้งหมด", num(testingTotal), "ห้อง (ตามหมายเลขการรับรอง)") +
      tile("ในจำนวนนี้ขึ้นทะเบียนมาตรา 5", num(t17), `ห้อง · ${pct(t17, testingTotal)} ของห้องทดสอบ 17025 (นับเฉพาะที่จับคู่ได้)`, "good") +
      tile("แลปมาตรา 5 ในไฟล์", num(labIdx.length), "แลป (ตามสถานะที่เลือก) — ดูผลจับคู่ด้านล่าง") +
      tile(V.mOnly ? "มอก.บังคับที่มีแลปมาตรา 5" : "มาตรฐานที่มีแลปมาตรา 5", num(V.tis.length),
        `มอก. (นับตามเลขและเล่ม) จาก ${num(V.sel.length)} แถว` + (mandOk && !V.mOnly ? ` · เป็น มอก.บังคับ ${num(V.tis.filter((t) => t.mand).length)}` : ""));
    $("#mandsrc").innerHTML = !mandOk ? `<span class="badge warn">โหลดรายการ มอก.บังคับ ไม่ได้${M.error ? " (" + esc(M.error) + ")" : ""} — ใช้ตัวกรองนี้ไม่ได้</span>` :
      `มอก.บังคับ จากรายการใน Google Sheet (${M.source === "live" ? "ดึงสด" : "สำเนาเมื่อ " + fmtDate(M.fetched_at)}${M.error ? ` <span class="badge warn">${esc(M.error)}</span>` : ""}) ` +
      `${num(M.items.length)} รายการ · จับคู่ตามเลข มอก.: แถวใน Sheet ที่ไม่ระบุเล่มนับทุกเล่ม แถวที่ระบุเล่มนับเฉพาะเล่มนั้น ไม่สนปี` +
      (V.mOnly ? ` · <strong>กำลังแสดงเฉพาะ มอก.บังคับ</strong>` : "");
  }

  // แถบแบ่งส่วน: แลปมาตรา 5 แยกตามผลการจับคู่
  function renderMatchBar() {
    const labIdx = [...V.byLab.keys()], total = labIdx.length;
    const cnt = Object.fromEntries(KORDER.map((k) => [k, 0]));
    for (const li of labIdx) cnt[labs[li].kind]++;
    const segs = KORDER.filter((k) => cnt[k]).map((k) => {
      const tip = `${KINDS[k].name}: ${cnt[k]} แลป (${pct(cnt[k], total)})`;
      return `<button type="button" class="mseg ${KINDS[k].cls}" style="flex-grow:${cnt[k]}" data-k="${k}" data-tip="${esc(tip)}" aria-label="${esc(tip)}">${cnt[k]}</button>`;
    }).join("");
    $("#matchbar").innerHTML = `<p class="lead"><strong>${num(cnt.exact + cnt.mapped)} จาก ${num(total)} แลปมาตรา 5 (${pct(cnt.exact + cnt.mapped, total)})</strong> จับคู่กับห้องปฏิบัติการ 17025 ได้ ·
      ตัวเลขในแถบ = จำนวนแลปมาตรา 5${V.mOnly ? " ที่ขึ้นทะเบียน มอก.บังคับ อย่างน้อย 1 รายการ" : ""}</p><div class="mbar">${segs}</div>
      <div class="legend">${KORDER.filter((k) => cnt[k]).map((k) => `<span class="lg"><i class="sw ${KINDS[k].cls}"></i>${KINDS[k].name} <strong>${cnt[k]}</strong> แลป</span>`).join("")}</div>
      <p class="muted small">แลปที่ "ไม่พบ" ส่วนหนึ่งเป็นหน่วยงานที่แต่งตั้งตามหลักเกณฑ์เก่า (ไม่ต้องมี 17025) หรือชื่อในสองฐานข้อมูลเขียนต่างกัน · คลิกแถบเพื่อดูรายชื่อ</p>`;
    for (const s of document.querySelectorAll("#matchbar .mseg")) if (s.scrollWidth > s.clientWidth) s.classList.add("nolbl");
  }

  // ------------------------------------------------------------------ ค้นจากมาตรฐาน + อันดับ มอก.
  function parseTisQuery(q) {
    const s = toArabic(q).trim().replace(/ล\.\s*/g, "เล่ม ").replace(/^tis\s*/i, "มอก. ");
    if (!s) return null;
    const n = C.tisNumber(s);
    return n === null ? { bad: true } : { num: n, part: C.tisPart(s) };
  }
  let tisShown = 30;
  function tisView() {
    const q = parseTisQuery($("#qs").value), t = lower($("#qt").value.trim());
    return V.tis.filter((x) => (!q || q.bad || (x.num === q.num && (!q.part || x.part === q.part || (x.part || "").startsWith(q.part + "."))))
      && (!t || lower(`${tisLabel(x.num, x.part)} ${x.name} ${[...x.labs].map((li) => s5name(labs[li])).join(" ")}`).includes(t)));
  }
  function renderTis() {
    const q = parseTisQuery($("#qs").value);
    const view = tisView(), maxN = Math.max(1, ...V.tis.map((x) => x.n));
    $("#tisInfo").innerHTML = q && q.bad ? `<span class="badge warn">อ่านเลข มอก. ในช่องค้นหาไม่ได้</span>` :
      `แสดง ${num(Math.min(view.length, tisShown))} จาก ${num(view.length)} มาตรฐาน${view.length < V.tis.length ? ` (ทั้งหมด ${num(V.tis.length)})` : ""} · ` +
      `ตัวเลข = จำนวนแลปมาตรา 5 ที่ขึ้นทะเบียนมาตรฐานนั้น (นับแลปไม่ซ้ำ) · คลิกเพื่อดูรายชื่อ` +
      (V.mOnly ? mandCoverage() : "") +
      `<span class="legend inline"><span class="lg"><i class="sw tall"></i>แลปมาตรา 5 ทั้งหมด</span><span class="lg"><i class="sw t17"></i>ในจำนวนนี้จับคู่กับ 17025 ได้</span></span>`;
    const one = view.length === 1;
    $("#tisList").innerHTML = `<div class="trank">` + view.slice(0, tisShown).map((x, i) => {
      const w = (x.n / maxN) * 100, w17 = (x.n17 / maxN) * 100;
      return `<details class="tis-item"${one ? " open" : ""} data-k="${esc(x.num + "|" + (x.part || ""))}"><summary>
        <span class="rk">${i + 1}</span><span class="tl"><strong>${esc(tisLabel(x.num, x.part))}</strong>${x.mand ? " " + MAND_CHIP : ""} <span class="muted">${esc(x.name)}</span></span>
        <span class="tbar" title="แลปมาตรา 5 ${x.n} แลป · จับคู่กับ 17025 ได้ ${x.n17} แลป"><i class="all" style="width:${w}%"></i><i class="m17" style="width:${w17}%"></i></span>
        <span class="tn"><strong>${x.n}</strong> แลป <span class="muted">(17025 ${x.n17})</span></span></summary>
        <div class="tis-body"></div></details>`;
    }).join("") + `</div>` + (view.length > tisShown ? `<p><button type="button" id="tisMore" class="ghost small">แสดงเพิ่ม (${num(view.length - tisShown)} มาตรฐาน)</button></p>` : "");
    if (one) fillTis(document.querySelector("#tisList details"));
  }
  // มอก.บังคับ แต่ละรายการใน Sheet มีแลปมาตรา 5 (ตามตัวกรองปัจจุบัน) หรือไม่
  function mandCoverage() {
    const have = (x) => V.tis.some((t) => t.num === x.number && (x.part == null || t.part === x.part));
    const none = M.items.filter((x) => !have(x));
    return ` · มอก.บังคับใน Sheet ${num(M.items.length)} รายการ: มีแลปมาตรา 5 ${num(M.items.length - none.length)} รายการ, ` +
      `<strong>ไม่มีแลปมาตรา 5 ${num(none.length)} รายการ</strong>` +
      (none.length ? `<details class="nomand"><summary>ดูรายการ มอก.บังคับ ที่ไม่มีแลปมาตรา 5 (ตามตัวกรอง)</summary><ul>${none.map((x) =>
        `<li>${esc(x.raw)} ${esc(x.name || "")}${x.category ? ` <span class="muted">(${esc(x.category)})</span>` : ""}</li>`).join("")}</ul></details>` : "");
  }
  const kindChip = S5.kindChip, statusBadge = S5.statusBadge, expiryHtml = S5.expiryHtml;
  const lab17Html = (l) => S5.lab17Html(ctx, l), nearHtml = (l) => S5.nearHtml(ctx, l);
  function fillTis(det) {
    const body = det.querySelector(".tis-body");
    if (body.dataset.done) return;
    const t = V.tis.find((x) => x.num + "|" + (x.part || "") === det.dataset.k);
    if (!t) return;
    body.dataset.done = "1";
    const byLab = new Map();
    for (const r of t.rows) { if (!byLab.has(r.lab)) byLab.set(r.lab, []); byLab.get(r.lab).push(r); }
    const order = [...byLab.keys()].sort((a, b) => KORDER.indexOf(labs[a].kind) - KORDER.indexOf(labs[b].kind) || s5name(labs[a]).localeCompare(s5name(labs[b]), "th"));
    body.innerHTML = `<table><tr><th>แลป (ชื่อในไฟล์มาตรา 5)</th><th>ห้องปฏิบัติการ 17025</th><th>สถานะการแต่งตั้ง</th><th>วันที่หมดอายุ (ภาคผนวก ก.)</th>` +
      `<th>รายการที่ทดสอบได้</th><th>ประกาศราชกิจจาฯ</th><th>จังหวัด</th><th>ที่มา</th></tr>` +
      order.map((li) => {
        const l = labs[li];
        return byLab.get(li).map((r, j) => `<tr>${j === 0 ? `<td rowspan="${byLab.get(li).length}">${esc(s5name(l))}<div>${kindChip(l)}</div></td>` +
          `<td rowspan="${byLab.get(li).length}">${lab17Html(l) || nearHtml(l) || '<span class="muted">-</span>'}</td>` : ""}` +
          `<td>${statusBadge(r)}</td><td>${expiryHtml(r)}</td><td class="items">${esc(r.items)}</td>` +
          `<td>${esc(r.gazette)}${r.gazette_date ? "<br>" + esc(r.gazette_date) : ""}</td><td>${esc(r.province || "-")}</td>` +
          `<td class="muted small">${esc(r.tis_raw)}<br>${esc((S.files[r.file] || {}).sheet || "")} แถว ${r.file_row}` +
          `${r.flags.length ? `<div>${r.flags.map((f) => `<span class="badge warn">⚠ ${esc(f)}</span>`).join("")}</div>` : ""}</td></tr>`).join("");
      }).join("") + `</table>`;
  }

  // ------------------------------------------------------------------ รายชื่อแลป
  let labShown = 50;
  function labView() {
    const k = $("#mk").value, q = lower($("#lq").value.trim());
    return [...V.byLab.keys()].filter((li) => (!k || labs[li].kind === k) && (!q || lower(s5name(labs[li])).includes(q)))
      .sort((a, b) => V.byLab.get(b).length - V.byLab.get(a).length || s5name(labs[a]).localeCompare(s5name(labs[b]), "th"));
  }
  function renderLabs() {
    const view = labView();
    $("#labInfo").textContent = `แสดง ${num(Math.min(view.length, labShown))} จาก ${num(view.length)} แลป · เรียงตามจำนวนมาตรฐานที่ขึ้นทะเบียน`;
    $("#labList").innerHTML = `<table><tr><th>แลป (ชื่อในไฟล์มาตรา 5)</th><th>ผลการจับคู่</th><th>ห้องปฏิบัติการ 17025 / ข้อเสนอ</th><th>จำนวน มอก.</th>${mandOk && !V.mOnly ? "<th>เป็น มอก.บังคับ</th>" : ""}<th>สถานะในไฟล์ (แถว)</th></tr>` +
      view.slice(0, labShown).map((li) => {
        const l = labs[li], rs = V.byLab.get(li);
        const nT = new Set(rs.map(tisKey)).size, nM = new Set(rs.filter((r) => r.mand).map(tisKey)).size, sc = {};
        for (const r of rs) sc[stOf(r)] = (sc[stOf(r)] || 0) + 1;
        return `<tr><td>${esc(s5name(l))}</td><td>${kindChip(l)}${l.calibOnly ? `<div class="muted small">ชื่อตรงกับห้องสอบเทียบเท่านั้น</div>` : ""}` +
          `${l.mapNote ? `<div class="muted small">${esc(l.mapNote)}</div>` : ""}</td>` +
          `<td>${lab17Html(l) || nearHtml(l) || '<span class="muted">-</span>'}</td><td class="num">${nT}</td>${mandOk && !V.mOnly ? `<td class="num">${nM || '<span class="muted">0</span>'}</td>` : ""}` +
          `<td>${Object.entries(sc).map(([s, n]) => `${esc(s)} ${n}`).join("<br>")}</td></tr>`;
      }).join("") + `</table>` + (view.length > labShown ? `<p><button type="button" id="labMore" class="ghost small">แสดงเพิ่ม (${num(view.length - labShown)} แลป)</button></p>` : "");
  }

  // ------------------------------------------------------------------ ที่มาของข้อมูล
  function renderSource() {
    if (S.error) $("#srcerr").innerHTML = `<div class="unread"><strong>⚠ อัปเดตข้อมูลมาตรา 5 ครั้งล่าสุดไม่สำเร็จ</strong> (${fmtDate(S.error.at)}): ${esc(S.error.message)} — หน้านี้ใช้ข้อมูลชุดก่อนหน้า</div>`;
    const latest = S.files.map((f) => f.first_seen).sort().pop();
    $("#src").innerHTML = `<p><strong>ข้อมูลมาตรา 5 อัปเดต (วางไฟล์ล่าสุด): ${fmtDate(latest)}</strong> · ระบบอ่านไฟล์ล่าสุดเมื่อ ${fmtDate(S.generated_at)}</p>
      <p class="muted small">"วันที่วางไฟล์" คือวันที่ระบบพบไฟล์นั้นในโฟลเดอร์ครั้งแรก (ระบบตรวจทุกคืนตี 2 หรือเมื่อผู้ดูแลกดอัปเดต) ช้ากว่าเวลาวางจริงได้ไม่เกิน 1 วัน
        · ไฟล์ที่ถูกแทนที่ด้วยเนื้อหาใหม่นับเป็นการวางใหม่</p>
      <table><tr><th>ไฟล์ใน Google Drive</th><th>ชีต</th><th>แถวข้อมูล</th><th>วันที่วางไฟล์</th><th>หมายเหตุ</th></tr>${S.files.map((f) =>
        `<tr><td>${esc(f.name)}</td><td>${esc(f.sheet)}</td><td class="num">${num(f.rows)}</td><td>${fmtDate(f.first_seen)}</td><td>${f.notes.map(esc).join("<br>")}</td></tr>`).join("")}</table>
      ${(S.skipped_files || []).length ? `<p class="muted">ไฟล์ที่ไม่ได้อ่าน (ไม่ใช่ .xlsx): ${S.skipped_files.map(esc).join(", ")}</p>` : ""}
      ${S.problems.length ? `<details><summary>แถวในไฟล์ที่อ่านไม่ได้ (${S.problems.length} แถว ไม่ถูกนับ)</summary><table><tr><th>ไฟล์</th><th>แถว</th><th>ค่าในคอลัมน์ มอก.</th><th>ปัญหา</th></tr>${S.problems.map((p) =>
        `<tr><td>${esc(p.file)}</td><td>${p.row}</td><td>${esc(p.value)}</td><td>${esc(p.problem)}</td></tr>`).join("")}</table></details>` : ""}
      <h2>ตารางจับคู่ชื่อ (ผู้ดูแลระบุเอง)</h2>
      ${cfg.section5_mapping_csv_url || MP.csv ? `<p>${MP.source === "live" ? "ดึงสดจาก Google Sheet" : MP.source === "snapshot" ? "ใช้สำเนาเมื่อ " + fmtDate(MP.at) : ""}${MP.error ? ` <span class="badge warn">${esc(MP.error)}</span>` : ""}
        · ระบุคู่แล้ว ${num(MAP.map.size)} แลป${cfg.section5_mapping_sheet_url ? ` · ${link(cfg.section5_mapping_sheet_url, "เปิด Google Sheet (สำหรับผู้แก้ไข)")}` : ""}</p>
        ${MAP.problems.length ? `<table><tr><th>แถวใน Sheet</th><th>ปัญหา</th></tr>${MAP.problems.map((p) => `<tr><td>${p.row}</td><td>${esc(p.problem)}</td></tr>`).join("")}</table>` : ""}`
      : `<p class="muted">ยังไม่ได้ตั้งค่า — ใช้ปุ่ม "ส่งออกรายชื่อที่ยังจับคู่ไม่ได้" แล้วนำไปวางใน Google Sheet และกรอกหมายเลขการรับรอง 17025 (ดู README ข้อ 4.3)</p>`}`;
  }

  // ------------------------------------------------------------------ Excel
  const ymd = () => { const d = new Date(), p = (n) => String(n).padStart(2, "0"); return `${d.getFullYear()}${p(d.getMonth() + 1)}${p(d.getDate())}`; };
  const aboutSheet = () => ({ name: "เกี่ยวกับข้อมูล", widths: [30, 90], rows: [["รายการ", "ค่า"],
    ["สถานะที่นับ", [...V.on].join(", ")],
    ["เฉพาะ มอก.บังคับ", V.mOnly ? "ใช่" : "ไม่ (ทุกมาตรฐาน; คอลัมน์ มอก.บังคับ บอกว่ารายการใดเป็น มอก.บังคับ)"],
    ["รายการ มอก.บังคับ", mandOk ? `Google Sheet (${M.source === "live" ? "ดึงสด" : "สำเนา"} ${fmtDate(M.fetched_at)}) ${M.items.length} รายการ; แถวที่ไม่ระบุเล่มนับทุกเล่ม ไม่สนปี` : "โหลดไม่ได้"],
    ["ไม่นับแถวที่เลยวันหมดอายุ", $("#noexpired").checked ? "ใช่" : "ไม่ (นับ แต่ติดป้าย)"],
    ["การจับคู่", "ชื่อตรงกันพอดีหลังตัดเว้นวรรค/บริษัท/จำกัด/มหาชน/โดย/เครื่องหมายวรรคตอน เฉพาะห้องทดสอบ + ตารางจับคู่ที่ผู้ดูแลระบุ; ชื่อใกล้เคียงไม่นับ"],
    ["ข้อมูลมาตรา 5 (วางไฟล์ล่าสุด)", fmtDate(S.files.map((f) => f.first_seen).sort().pop())],
    ["ข้อมูล 17025 ณ", fmtDate(D.checked_at)], ["ส่งออกเมื่อ", fmtDate(new Date().toISOString())],
    ["ข้อควรทราบ", "ข้อมูลมาตรา 5 จากไฟล์ Excel ของ สมอ. ข้อมูล 17025 อ่านอัตโนมัติ การจับคู่ใช้ชื่อเท่านั้น ควรตรวจกับต้นฉบับก่อนใช้อ้างอิงทางราชการ"]] });
  function exportTis() {
    const out = [["มอก.", "มอก.บังคับ", "ชื่อ มอก.", "จำนวนแลปมาตรา 5", "จับคู่กับ 17025 ได้", "แลป (ชื่อในไฟล์มาตรา 5)", "ผลการจับคู่", "ห้องปฏิบัติการ 17025",
      "หมายเลขการรับรอง", "สถานะการแต่งตั้ง", "วันที่หมดอายุ (ภาคผนวก ก.)", "เลยวันหมดอายุ", "รายการที่ทดสอบได้", "ประกาศราชกิจจาฯ", "วันที่ประกาศ", "จังหวัด", "ไฟล์/แถว"]];
    for (const t of tisView()) {
      for (const r of t.rows) {
        const l = labs[r.lab], xs = l.ids.map(L17).filter(Boolean);
        out.push([tisLabel(t.num, t.part), t.mand ? "ใช่" : "", t.name, String(t.n), String(t.n17), s5name(l), KINDS[l.kind].name, xs.map((x) => x.name).join("\n"),
          xs.map((x) => `${TYPE_TH[x.type]} ${x.accreditation_no}`).join("\n"), stOf(r), r.expiry_raw, expired(r) ? "ใช่" : "", r.items, r.gazette,
          r.gazette_date, r.province, `${(S.files[r.file] || {}).sheet || ""} แถว ${r.file_row}`]);
      }
    }
    XLSX.download([{ name: "แลปมาตรา 5 ตาม มอก.", rows: out, widths: [18, 10, 36, 10, 10, 40, 24, 40, 14, 14, 22, 8, 40, 18, 14, 14, 18] }, aboutSheet()],
      `section5-labs-${ymd()}.xlsx`);
  }
  function exportMap() {
    const out = [["หน่วยงาน", "ศูนย์/ห้องปฏิบัติการ", "หมายเลขการรับรอง 17025", "หมายเหตุ", "ผลการจับคู่อัตโนมัติ", "ข้อเสนอ (ใช้วิจารณญาณ)", "จำนวนแถวในไฟล์มาตรา 5"]];
    for (const li of V.byLab.keys()) {
      const l = labs[li];
      if (KINDS[l.kind].counted || l.kind === "mapped_none") continue;
      const sug = (l.kind === "ambiguous" ? l.ids.map((id) => ({ id })) : l.near).map((c) => L17(c.id)).filter(Boolean)
        .map((x) => `${x.name} (${TYPE_TH[x.type]} ${x.accreditation_no})`).join("\n");
      out.push([l.org, l.ctr, "", "", KINDS[l.kind].name, sug, String(V.byLab.get(li).length)]);
    }
    XLSX.download([{ name: "ตารางจับคู่", rows: out, widths: [40, 36, 22, 24, 30, 60, 12] },
      { name: "วิธีกรอก", widths: [100], rows: [["วิธีกรอก"], ["คัดลอก 4 คอลัมน์แรกไปวางใน Google Sheet ตารางจับคู่ (หัวตาราง: หน่วยงาน | ศูนย์/ห้องปฏิบัติการ | หมายเลขการรับรอง 17025 | หมายเหตุ)"],
        ["กรอกหมายเลขการรับรอง เช่น ทดสอบ 0063 (หลายหมายเลขคั่นด้วยจุลภาค) หรือพิมพ์ ไม่มี ถ้าตรวจแล้วว่าไม่มี 17025"],
        ["ห้ามแก้ชื่อในคอลัมน์หน่วยงาน/ศูนย์ ระบบใช้ชื่อนี้หาแลปในไฟล์มาตรา 5"], ["แถวที่ยังไม่กรอกหมายเลข ลบทิ้งได้"]] }],
      `section5-mapping-todo-${ymd()}.xlsx`);
  }

  // ------------------------------------------------------------------ คำอธิบายเมื่อชี้
  const tip = $("#tip");
  for (const ev of ["mouseover", "focusin"]) document.addEventListener(ev, (e) => {
    const el = e.target.closest("[data-tip]"); if (!el) return;
    tip.textContent = el.dataset.tip; tip.hidden = false;
    const r = el.getBoundingClientRect(), w = tip.offsetWidth, h = tip.offsetHeight;
    tip.style.left = Math.max(6, Math.min(window.innerWidth - w - 6, r.left + r.width / 2 - w / 2)) + "px";
    tip.style.top = (r.top - h - 8 < 4 ? r.bottom + 8 : r.top - h - 8) + "px";
  });
  for (const ev of ["mouseout", "focusout"]) document.addEventListener(ev, (e) => { if (e.target.closest("[data-tip]")) tip.hidden = true; });
  window.addEventListener("scroll", () => { tip.hidden = true; }, { passive: true });

  // ------------------------------------------------------------------ เริ่ม
  $("#mk").insertAdjacentHTML("beforeend", KORDER.map((k) => `<option value="${k}">${esc(KINDS[k].name)}</option>`).join(""));
  const hp = new URLSearchParams(location.hash.slice(1));
  function renderAll() { V = compute(); renderTiles(); renderMatchBar(); tisShown = 30; renderTis(); labShown = 50; renderLabs(); }
  $("#stfilter").addEventListener("change", renderAll);
  $("#noexpired").addEventListener("change", renderAll);
  $("#mandonly").addEventListener("change", renderAll);
  if (!mandOk) $("#mandonly").disabled = true;
  if (hp.get("m") === "1" && mandOk) $("#mandonly").checked = true;
  $("#tisSearch").addEventListener("submit", (e) => { e.preventDefault(); tisShown = 30; renderTis(); });
  $("#qt").addEventListener("input", () => { tisShown = 30; renderTis(); });
  $("#clearq").addEventListener("click", () => { $("#qs").value = ""; $("#qt").value = ""; tisShown = 30; renderTis(); });
  $("#tisList").addEventListener("toggle", (e) => { if (e.target.open) fillTis(e.target); }, true);
  $("#tisList").addEventListener("click", (e) => { if (e.target.id === "tisMore") { tisShown += 50; renderTis(); } });
  $("#labList").addEventListener("click", (e) => { if (e.target.id === "labMore") { labShown += 100; renderLabs(); } });
  $("#mk").addEventListener("change", () => { labShown = 50; renderLabs(); });
  $("#lq").addEventListener("input", () => { labShown = 50; renderLabs(); });
  $("#matchbar").addEventListener("click", (e) => {
    const b = e.target.closest("[data-k]"); if (!b) return;
    $("#mk").value = b.dataset.k; labShown = 50; renderLabs(); $("#labCard").scrollIntoView({ behavior: "smooth" });
  });
  $("#exportTis").addEventListener("click", exportTis);
  $("#exportMap").addEventListener("click", exportMap);
  $("#meta").textContent = `ข้อมูล 17025 ณ ${fmtDate(D.checked_at)} · ข้อมูลมาตรา 5 อ่านเมื่อ ${fmtDate(S.generated_at)}`;
  // ลิงก์จากหน้าอื่น: section5.html#s=มอก. 24 (เพิ่ม &m=1 = เฉพาะ มอก.บังคับ)
  if (hp.get("s")) $("#qs").value = hp.get("s");
  renderSource();
  renderAll();
})();
