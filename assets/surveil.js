"use strict";
// กำหนดตรวจติดตาม: เลือกกลุ่มรับรอง 1/2/3 -> จำนวนการตรวจติดตามรายปี (พ.ศ.) -> รายชื่อห้อง
// รอบการรับรอง 5 ปี นับถอยจากวันหมดอายุในใบขอบข่าย (วันในไฟล์ PDF ก่อน ถ้าไม่มีใช้วันบนเว็บ):
//   ตรวจติดตามครั้งที่ 1 ไม่เกิน วันหมดอายุ − 3 ปี + 1 วัน, ครั้งที่ 2 ไม่เกิน วันหมดอายุ − 1 ปี + 1 วัน
//   (เช่น หมดอายุ 2 มี.ค. 2575 -> ครั้งที่ 1 ไม่เกิน 3 มี.ค. 2572, ครั้งที่ 2 ไม่เกิน 3 มี.ค. 2574)
// ต่ออายุ: ยื่นได้ตั้งแต่ 180 วันก่อนหมดอายุ และต้องยื่นไม่น้อยกว่า 120 วันก่อนหมดอายุ (คำนวณกับวันนี้ เวลาไทย ทุกครั้งที่เปิดหน้า)
(async () => {
  const $ = (s) => document.querySelector(s);
  const { TYPE_TH, FIELD_GROUPS, esc, lower, link, fmtDate, toArabic } = C;
  let D;
  try {
    D = await C.getJson("data/search.json");
  } catch (e) {
    $("#grpsel").innerHTML = `<p class="status err">โหลดข้อมูลไม่สำเร็จ (${esc(e.message)}) โปรดลองใหม่ภายหลัง</p>`;
    return;
  }
  const num = (n) => n.toLocaleString("th-TH");

  // ------------------------------------------------------------------ วันที่ (เลขวัน UTC ไม่มีเรื่องเขตเวลา)
  const MONTHS = ["มกราคม", "กุมภาพันธ์", "มีนาคม", "เมษายน", "พฤษภาคม", "มิถุนายน", "กรกฎาคม", "สิงหาคม", "กันยายน", "ตุลาคม", "พฤศจิกายน", "ธันวาคม"];
  const MSHORT = ["ม.ค.", "ก.พ.", "มี.ค.", "เม.ย.", "พ.ค.", "มิ.ย.", "ก.ค.", "ส.ค.", "ก.ย.", "ต.ค.", "พ.ย.", "ธ.ค."];
  const MIDX = new Map([...MONTHS.map((m, i) => [m, i]), ...MSHORT.map((m, i) => [m.replace(/\./g, ""), i])]);
  const DAY = 864e5;
  const dn = (y, m, d) => Date.UTC(y, m, d) / DAY;
  const ymdOf = (n) => { const d = new Date(n * DAY); return [d.getUTCFullYear(), d.getUTCMonth(), d.getUTCDate()]; };
  function parseTh(s) {
    // ข้อความจาก PDF อาจมี "เดือน" นำหน้า หรือตัวอังกฤษ (5th) แทรกปนในชื่อเดือน เช่น "5tกุhมภาพันธ์"
    const t = toArabic(s || "").replace(/[A-Za-z]/g, "").replace(/เดือน/g, " ");
    const m = /(\d{1,2})\s*([ก-๙.]+?)\s*(?:พ\.ศ\.?)?\s*(\d{4})/.exec(t);
    if (!m) return null;
    const mi = MIDX.get(m[2].replace(/[.\s]/g, ""));
    let y = +m[3], d = +m[1];
    if (mi === undefined) return null;
    if (y > 2400) y -= 543;
    const n = dn(y, mi, d), [yy, mm, dd] = ymdOf(n);
    return yy === y && mm === mi && dd === d ? n : null;   // วันที่ไม่มีจริง (เช่น 31 เม.ย.) -> อ่านไม่ได้
  }
  const isLeap = (y) => (y % 4 === 0 && y % 100 !== 0) || y % 400 === 0;
  function addYears(n, k) {
    let [y, m, d] = ymdOf(n); y += k;
    if (m === 1 && d === 29 && !isLeap(y)) d = 28;
    return dn(y, m, d);
  }
  const be = (n) => ymdOf(n)[0] + 543;
  const fmt = (n) => { const [y, m, d] = ymdOf(n); return `${d} ${MSHORT[m]} ${y + 543}`; };
  const fmtLong = (n) => { const [y, m, d] = ymdOf(n); return `${d} ${MONTHS[m]} ${y + 543}`; };
  const TODAY = (() => {
    const [y, m, d] = new Intl.DateTimeFormat("en-CA", { timeZone: "Asia/Bangkok" }).format(new Date()).split("-").map(Number);
    return dn(y, m - 1, d);
  })();
  const THIS_YEAR = be(TODAY);

  // ------------------------------------------------------------------ กลุ่ม
  const GROUPS = [
    { id: "g1", name: FIELD_GROUPS[0].name, short: "กลุ่ม 1", sub: "ห้องปฏิบัติการทดสอบ" },
    { id: "g2", name: FIELD_GROUPS[1].name, short: "กลุ่ม 2", sub: "ห้องปฏิบัติการทดสอบ" },
    { id: "g3", name: "กลุ่มรับรองห้องปฏิบัติการ 3", short: "กลุ่ม 3", sub: "ห้องปฏิบัติการสอบเทียบ" },
    { id: "g0", name: "ยังจัดกลุ่มไม่ได้", short: "ยังจัดกลุ่มไม่ได้", sub: "ห้องทดสอบที่ไม่มีสาขาในกลุ่ม 1/2" },
  ];
  const FG = { g1: new Set(FIELD_GROUPS[0].fields), g2: new Set(FIELD_GROUPS[1].fields) };
  const fieldsOf = D.labs.map(() => new Set());
  for (const [li, , , , fg] of D.blocks) if (fg) fieldsOf[li].add(fg);

  // ------------------------------------------------------------------ ข้อมูลรายห้อง
  const RENEW_OPEN = 180, RENEW_LAST = 120;
  const NAME_FLAG = "ชื่อห้องปฏิบัติการในไฟล์ขอบข่าย";
  const L = D.labs.map((lab, li) => {
    const hc = lab.header_check || {};
    const fields = [...fieldsOf[li]];
    const groups = new Set();
    if (lab.type === "calibration") groups.add("g3");
    else for (const g of ["g1", "g2"]) if (fields.some((f) => FG[g].has(f))) groups.add(g);
    if (!groups.size) groups.add("g0");
    const P = [];   // ข้อสังเกต: {code, sev: bad|warn|note, text}
    const add = (code, sev, text) => P.push({ code, sev, text });

    const ePdf = parseTh(hc.pdf_valid_to), eWeb = parseTh(lab.scope_to);
    let exp = null, src = "";
    if (ePdf !== null) { exp = ePdf; src = "ไฟล์ขอบข่าย"; } else if (eWeb !== null) { exp = eWeb; src = "เว็บ สมอ."; }
    if (hc.pdf_valid_to && ePdf === null) add("date_bad", "warn", `อ่านวันหมดอายุในไฟล์ขอบข่ายไม่ได้ ("${hc.pdf_valid_to}")` + (eWeb !== null ? " — ใช้วันบนเว็บแทน" : ""));
    if (ePdf !== null && eWeb !== null && ePdf !== eWeb)
      add("date_diff", "warn", `วันหมดอายุในไฟล์ขอบข่าย (${fmtLong(ePdf)}) ไม่ตรงกับเว็บ (${fmtLong(eWeb)}) — คำนวณจากวันในไฟล์`);
    if (exp === null) add("no_date", "bad", "ไม่พบวันหมดอายุทั้งในไฟล์ขอบข่ายและบนเว็บ — คำนวณกำหนดตรวจติดตามไม่ได้");

    let start = null, s1 = null, s2 = null, rOpen = null, rLast = null;
    if (exp !== null) {
      start = addYears(exp, -5) + 1; s1 = addYears(exp, -3) + 1; s2 = addYears(exp, -1) + 1;
      rOpen = exp - RENEW_OPEN; rLast = exp - RENEW_LAST;
      const from = parseTh(hc.pdf_valid_from) ?? parseTh(lab.scope_from);
      if (from !== null && from < start)
        add("span", "warn", `ช่วงในใบ (${fmtLong(from)} – ${fmtLong(exp)}) ยาวเกิน 5 ปี — ตรวจกำหนดตรวจติดตามกับต้นฉบับ`);
      if (from !== null && from > exp) add("span", "bad", `วันเริ่มในใบ (${fmtLong(from)}) อยู่หลังวันหมดอายุ — ตรวจกับต้นฉบับ`);
      if (exp < TODAY) add("expired", "bad", `ใบรับรองหมดอายุแล้วเมื่อ ${fmtLong(exp)} (ตามวันใน${src})`);
    }

    const nm = hc.name_match;
    if (nm === "diff") add("name_diff", "bad", `ชื่อในไฟล์ขอบข่ายไม่ตรงกับเว็บ: "${hc.pdf_lab_name}" — อาจเป็นไฟล์ของห้องอื่น`);
    else if (nm === "minor") add("name_minor", "warn", `ชื่อในไฟล์ขอบข่ายต่างจากเว็บเล็กน้อย: "${hc.pdf_lab_name}"`);
    else if (nm === "unread") add("name_unread", "warn", "อ่านชื่อห้องปฏิบัติการในไฟล์ขอบข่ายไม่ได้ — ตรวจกับต้นฉบับ");
    for (const f of lab.flags || []) if (!f.startsWith(NAME_FLAG))
      add("flag", /อาจเป็นไฟล์ของห้องปฏิบัติการอื่น|ไม่ตรงกับเว็บ/.test(f) ? "bad" : "warn", f);
    if (lab.read_status && lab.read_status !== "อ่านสำเร็จ") add("read", "warn", `ไฟล์ขอบข่าย: ${lab.read_status}`);
    if (lab.same_accreditation_no) add("dup", "warn", `หมายเลขการรับรองซ้ำกับรายการอื่นบนเว็บ (${lab.same_accreditation_no.length} รายการ) — แสดงทุกรายการ`);
    if (lab.stale) add("stale", "note", `ข้อมูลรอบก่อน: ${lab.stale_reason || "อ่านจากเว็บรอบนี้ไม่ได้"}`);
    if (groups.has("g0")) add("nogroup", "warn", fields.length ? `จัดกลุ่มไม่ได้: สาขา ${fields.join(", ")} ไม่อยู่ในรายการกลุ่ม 1/2` : "จัดกลุ่มไม่ได้: ไม่มีข้อมูลสาขา (อ่านขอบข่ายไม่ได้)");
    return { li, lab, fields, groups, exp, src, start, s1, s2, rOpen, rLast, P, nm,
      hay: lower([lab.name, hc.pdf_lab_name, lab.accreditation_no, lab.certificate_no, lab.province, TYPE_TH[lab.type], ...fields].join(" ")) };
  });
  const hasProb = (x) => x.P.some((p) => p.sev !== "note");
  const pendingName = L.filter((x) => x.lab.read_status === "อ่านสำเร็จ" && !x.nm).length;

  // สถานะต่ออายุ (เทียบกับวันนี้)
  function renewOf(x) {
    if (x.exp === null) return null;
    const left = x.exp - TODAY;
    if (left < 0) return { id: "expired", cls: "bad", label: "หมดอายุแล้ว", left };
    if (left < RENEW_LAST) return { id: "late", cls: "bad", label: "เลยวันสุดท้ายที่ยื่นต่ออายุ", left };
    if (left <= RENEW_OPEN) return { id: "window", cls: "warn", label: "ถึงช่วงยื่นต่ออายุ", left };
    return { id: "later", cls: "note", label: `ยื่นได้ตั้งแต่ ${fmt(x.rOpen)}`, left };
  }

  // ------------------------------------------------------------------ สถานะหน้า
  const st = { g: "g1", y: null };
  (() => {
    const h = new URLSearchParams(location.hash.slice(1));
    if (GROUPS.some((g) => g.id === "g" + h.get("g"))) st.g = "g" + h.get("g");
    if (/^\d{4}$/.test(h.get("y") || "")) st.y = +h.get("y");
  })();
  const saveHash = () => history.replaceState(null, "", `#g=${st.g.slice(1)}${st.y ? "&y=" + st.y : ""}`);
  const inGroup = () => L.filter((x) => x.groups.has(st.g));
  const gname = (id) => GROUPS.find((g) => g.id === id);
  const events = (xs) => xs.filter((x) => x.exp !== null).flatMap((x) => [{ x, r: 1, d: x.s1 }, { x, r: 2, d: x.s2 }]);

  // ------------------------------------------------------------------ แสดงผล
  function renderGroups() {
    $("#grpsel").innerHTML = GROUPS.map((g) => {
      const n = L.filter((x) => x.groups.has(g.id)).length;
      if (g.id === "g0" && !n) return "";
      return `<button type="button" role="radio" aria-checked="${st.g === g.id}" class="gbtn${g.id === "g0" ? " g0" : ""}${st.g === g.id ? " on" : ""}" data-g="${g.id}">
        <span class="gname">${esc(g.id === "g0" ? g.name : g.name.replace("กลุ่มรับรองห้องปฏิบัติการ", "กลุ่มรับรองฯ"))}</span>
        <span class="gsub">${esc(g.sub)} · ${num(n)} ห้อง</span></button>`;
    }).join("");
    const both = L.filter((x) => x.groups.has("g1") && x.groups.has("g2")).length;
    $("#grpnote").textContent = `กลุ่ม 1/2 แบ่งตามสาขาในขอบข่าย (เหมือนหน้าค้นหา) · ห้องทดสอบที่มีสาขาทั้งสองกลุ่ม (${num(both)} ห้อง) อยู่ในทั้งสองกลุ่ม · กลุ่ม 3 = ห้องสอบเทียบทั้งหมด · นับห้องตามหมายเลขการรับรอง`;
  }

  function renderTiles() {
    const xs = inGroup(), ok = xs.filter((x) => x.exp !== null);
    const ev = events(xs), yr = (y) => ev.filter((e) => be(e.d) === y);
    const rn = xs.map(renewOf).filter(Boolean), win = rn.filter((r) => r.id === "window").length, late = rn.filter((r) => r.id === "late").length;
    const prob = xs.filter(hasProb).length;
    const tile = (label, value, sub, cls = "", attr = "") => `<div class="tile ${cls}" ${attr}><div class="tlabel">${label}</div><div class="tvalue">${value}</div><div class="tsub">${sub}</div></div>`;
    const ty = yr(THIS_YEAR), ny = yr(THIS_YEAR + 1);
    $("#tiles").innerHTML =
      tile(`ห้องปฏิบัติการใน${esc(gname(st.g).short)}`, num(xs.length), `คำนวณกำหนดได้ ${num(ok.length)} ห้อง`) +
      tile(`ตรวจติดตามปี ${THIS_YEAR} (ปีนี้)`, num(ty.length), `ครั้ง · เลยกำหนดแล้ว ${num(ty.filter((e) => e.d < TODAY).length)}`) +
      tile(`ตรวจติดตามปี ${THIS_YEAR + 1}`, num(ny.length), `ครั้ง · ห้อง ${num(new Set(ny.map((e) => e.x.li)).size)} แห่ง`) +
      tile("ถึงช่วงยื่นต่ออายุ", num(win), `ห้อง (180–120 วันก่อนหมดอายุ) · เลยวันยื่นแล้ว ${num(late)}`, win + late ? "warnt" : "") +
      tile("มีข้อสังเกต/ปัญหา", num(prob), "ห้อง — ดูรายละเอียดท้ายหน้า", prob ? "alert" : "");
    $("#how").innerHTML = `<ul>
      <li>รอบการรับรอง 5 ปี นับถอยหลังจาก<strong>วันหมดอายุ</strong>ในใบขอบข่าย (วันเริ่มในใบอาจเป็นวันที่ออกฉบับขยายขอบข่าย จึงไม่ใช้เป็นตัวตั้ง)</li>
      <li>ตรวจติดตามครั้งที่ 1 ไม่เกิน วันหมดอายุ − 3 ปี + 1 วัน · ครั้งที่ 2 ไม่เกิน วันหมดอายุ − 1 ปี + 1 วัน — เช่น หมดอายุ 2 มี.ค. 2575 → ครั้งที่ 1 ไม่เกิน 3 มี.ค. 2572, ครั้งที่ 2 ไม่เกิน 3 มี.ค. 2574</li>
      <li>ใช้วันหมดอายุในไฟล์ขอบข่าย (PDF) ถ้าไม่มีจึงใช้วันบนเว็บ สมอ. ถ้าสองแหล่งไม่ตรงกันจะติดป้ายเตือน</li>
      <li>ต่ออายุ: ยื่นได้ตั้งแต่ 180 วันก่อนหมดอายุ และต้องยื่นไม่น้อยกว่า 120 วันก่อนหมดอายุ — เทียบกับวันนี้ (${fmtLong(TODAY)}) ทุกครั้งที่เปิดหน้า ข้อมูลใบรับรองอัปเดตทุกคืน</li>
      <li>แบ่งปีตามปีปฏิทิน พ.ศ. (ม.ค.–ธ.ค.) · ครั้งที่เลยกำหนดแล้วยังแสดงอยู่ ระบบไม่ทราบว่าตรวจแล้วหรือยัง</li>
      ${pendingName ? `<li>การเทียบชื่อในไฟล์ขอบข่ายกับเว็บ: ยังไม่ได้เทียบ ${num(pendingName)} ห้อง (จะเทียบในรอบอ่านไฟล์ถัดไป)</li>` : ""}</ul>`;
  }

  const labCell = (x) => {
    const l = x.lab;
    return `<div class="lname">${esc(l.name)}</div>
      <div class="ids">${esc(TYPE_TH[l.type] || l.type)} ${esc(l.accreditation_no || "-")} · ใบรับรอง ${esc(l.certificate_no || "-")} · ${esc(l.province || "-")}</div>
      <div class="links">${link(l.scope_url, "ขอบข่าย (PDF)")} ${link(l.detail_url, "หน้า สมอ.")}</div>`;
  };
  const probBadges = (x) => x.P.map((p) => `<span class="badge ${p.sev}">${esc(p.text)}</span>`).join("");
  const daysTxt = (n) => (n < 0 ? `เลยมา ${num(-n)} วัน` : n === 0 ? "วันนี้" : `อีก ${num(n)} วัน`);

  function renderRenew() {
    const xs = inGroup().map((x) => ({ x, r: renewOf(x) })).filter((o) => o.r && o.r.id !== "later");
    const cnt = (id) => xs.filter((o) => o.r.id === id).length;
    const order = { late: 0, window: 1, expired: 2 };
    xs.sort((a, b) => order[a.r.id] - order[b.r.id] || a.x.exp - b.x.exp);
    const head = `<div class="legend">
      <span><span class="badge warn">ถึงช่วงยื่นต่ออายุ</span> ${num(cnt("window"))} ห้อง (เหลือ 180–120 วัน)</span>
      <span><span class="badge bad">เลยวันสุดท้ายที่ยื่น</span> ${num(cnt("late"))} ห้อง (เหลือน้อยกว่า 120 วัน)</span>
      <span><span class="badge bad">หมดอายุแล้ว</span> ${num(cnt("expired"))} ห้อง</span></div>`;
    if (!xs.length) { $("#renew").innerHTML = head + `<p class="muted">ไม่มีห้องใน${esc(gname(st.g).short)}ที่ถึงช่วงยื่นต่ออายุ ณ วันนี้</p>`; return; }
    $("#renew").innerHTML = head + `<details class="rdet" open><summary>รายชื่อ ${num(xs.length)} ห้อง</summary><div class="tscroll"><table class="stable">
      <thead><tr><th>ห้องปฏิบัติการ</th><th>ใบรับรองหมดอายุ</th><th>ช่วงยื่นต่ออายุ</th><th>สถานะ</th></tr></thead><tbody>` +
      xs.map(({ x, r }) => `<tr><td>${labCell(x)}${probBadges(x)}</td><td class="nowrap">${fmt(x.exp)}<div class="muted small">${daysTxt(x.exp - TODAY)}</div></td>
        <td class="nowrap">${fmt(x.rOpen)} – ${fmt(x.rLast)}<div class="muted small">ยื่นได้ถึง ${fmt(x.rLast)} (${daysTxt(x.rLast - TODAY)})</div></td>
        <td><span class="badge ${r.cls}">${esc(r.label)}</span>${r.id === "expired" ? "" : `<div class="muted small">ไม่มีข้อมูลว่ายื่นแล้วหรือยัง</div>`}</td></tr>`).join("") +
      `</tbody></table></div></details>`;
  }

  function renderYears() {
    const ev = events(inGroup());
    const by = new Map();
    for (const e of ev) { const y = be(e.d); if (!by.has(y)) by.set(y, [0, 0]); by.get(y)[e.r - 1]++; }
    const ys = [...by.keys()].sort((a, b) => a - b);
    if (!ys.length) { $("#years").innerHTML = `<p class="muted">ไม่มีข้อมูล</p>`; $("#legend").innerHTML = ""; return; }
    const full = []; for (let y = ys[0]; y <= ys[ys.length - 1]; y++) full.push(y);
    if (!st.y || !by.has(st.y)) st.y = by.has(THIS_YEAR) ? THIS_YEAR : (ys.find((y) => y > THIS_YEAR) || ys[ys.length - 1]);
    const max = Math.max(...[...by.values()].map(([a, b]) => a + b));
    $("#legend").innerHTML = `<span><i class="sw r1"></i>ตรวจติดตามครั้งที่ 1</span><span><i class="sw r2"></i>ตรวจติดตามครั้งที่ 2</span>`;
    $("#years").innerHTML = full.map((y) => {
      const [a, b] = by.get(y) || [0, 0], t = a + b;
      const tag = y === THIS_YEAR ? `<span class="ytag">ปีนี้</span>` : y < THIS_YEAR ? `<span class="ytag past">ผ่านมาแล้ว</span>` : "";
      const tip = `ปี ${y}: ตรวจติดตาม ${t} ครั้ง (ครั้งที่ 1: ${a}, ครั้งที่ 2: ${b}) — คลิกเพื่อดูรายชื่อ`;
      return `<button type="button" class="yrow${st.y === y ? " sel" : ""}${y < THIS_YEAR ? " past" : ""}" data-y="${y}" data-tip="${esc(tip)}" aria-label="${esc(tip)}" aria-pressed="${st.y === y}"${t ? "" : " disabled"}>
        <span class="yname">${y} ${tag}</span>
        <span class="ybar">${a ? `<i class="r1" style="width:${(a / max) * 100}%">${a}</i>` : ""}${b ? `<i class="r2" style="width:${(b / max) * 100}%">${b}</i>` : ""}</span>
        <span class="fn">${t ? num(t) : "–"}</span></button>`;
    }).join("");
  }

  function yearView() {
    const q = lower($("#filter").value.trim()), rd = $("#round").value, po = $("#probOnly").checked;
    return events(inGroup()).filter((e) => be(e.d) === st.y && (!rd || String(e.r) === rd) && (!po || hasProb(e.x)) && (!q || e.x.hay.includes(q)))
      .sort((a, b) => a.d - b.d || a.r - b.r || a.x.lab.name.localeCompare(b.x.lab.name, "th"));
  }

  function renderYear() {
    const v = yearView();
    $("#yearTitle").textContent = `ปี ${st.y}: ห้องปฏิบัติการที่ครบกำหนดตรวจติดตาม — ${gname(st.g).name}`;
    $("#yearInfo").textContent = `${num(v.length)} ครั้ง · ${num(new Set(v.map((e) => e.x.li)).size)} ห้อง` +
      (st.y < THIS_YEAR ? " · ปีที่ผ่านมาแล้ว: ระบบไม่ทราบว่าตรวจแล้วหรือยัง" : "");
    if (!v.length) { $("#yearList").innerHTML = `<p class="muted">ไม่มีรายการตามเงื่อนไขที่เลือก</p>`; return; }
    let lastM = -1, html = "";
    for (const e of v) {
      const m = ymdOf(e.d)[1];
      if (m !== lastM) { html += `<tr class="mrow"><th colspan="5">${MONTHS[m]} ${st.y}</th></tr>`; lastM = m; }
      const left = e.d - TODAY, r = renewOf(e.x);
      const stx = left < 0 ? `<span class="badge warn">เลยกำหนดแล้ว</span><div class="muted small">ไม่มีข้อมูลว่าตรวจแล้วหรือยัง</div>`
        : left <= 90 ? `<span class="badge warn">ใกล้ถึงกำหนด</span><div class="muted small">${daysTxt(left)}</div>` : `<span class="muted">${daysTxt(left)}</span>`;
      const fl = e.x.lab.type === "calibration" ? "สอบเทียบ" : e.x.fields.filter((f) => st.g === "g0" || FG[st.g]?.has(f)).join(", ") || "-";
      html += `<tr><td class="nowrap"><strong>${fmt(e.d)}</strong><div class="muted small">ครั้งที่ ${e.r}</div></td><td>${labCell(e.x)}${probBadges(e.x)}
        ${r && r.id !== "later" ? `<span class="badge ${r.cls}">${esc(r.label)}</span>` : ""}</td><td>${esc(fl)}</td>
        <td class="nowrap">${fmt(e.x.exp)}<div class="muted small">จาก${esc(e.x.src)}</div></td><td>${stx}</td></tr>`;
    }
    $("#yearList").innerHTML = `<div class="tscroll"><table class="stable"><thead><tr><th>กำหนด (ไม่เกิน)</th><th>ห้องปฏิบัติการ</th><th>สาขา</th><th>ใบรับรองหมดอายุ</th><th>สถานะ</th></tr></thead><tbody>${html}</tbody></table></div>`;
  }

  const PCAT = [
    ["name_diff", "ชื่อในไฟล์ขอบข่ายไม่ตรงกับเว็บ"], ["name_minor", "ชื่อต่างกันเล็กน้อย"], ["name_unread", "อ่านชื่อในไฟล์ไม่ได้"],
    ["flag", "เลขในไฟล์ไม่ตรง/ข้อสังเกตการอ่าน"], ["date_diff", "วันหมดอายุไฟล์ไม่ตรงเว็บ"], ["date_bad", "อ่านวันในไฟล์ไม่ได้"],
    ["no_date", "ไม่มีวันหมดอายุ"], ["span", "ช่วงในใบผิดปกติ"], ["expired", "หมดอายุแล้ว"], ["read", "ไฟล์ขอบข่ายอ่านไม่ได้/ไม่มีลิงก์"],
    ["dup", "หมายเลขการรับรองซ้ำ"], ["nogroup", "จัดกลุ่มไม่ได้"], ["stale", "ข้อมูลรอบก่อน"],
  ];
  let pcat = "";
  function renderProbs() {
    const xs = inGroup().filter((x) => x.P.length);
    const cnt = Object.fromEntries(PCAT.map(([c]) => [c, xs.filter((x) => x.P.some((p) => p.code === c)).length]));
    if (pcat && !cnt[pcat]) pcat = "";
    const chips = `<div class="pchips"><button type="button" class="pchip${pcat ? "" : " on"}" data-pc="">ทั้งหมด ${num(xs.length)} ห้อง</button>` +
      PCAT.filter(([c]) => cnt[c]).map(([c, t]) => `<button type="button" class="pchip${pcat === c ? " on" : ""}" data-pc="${c}">${esc(t)} ${num(cnt[c])}</button>`).join("") + `</div>`;
    const list = xs.filter((x) => !pcat || x.P.some((p) => p.code === pcat))
      .sort((a, b) => (b.P.some((p) => p.sev === "bad") - a.P.some((p) => p.sev === "bad")) || (a.lab.type + a.lab.accreditation_no).localeCompare(b.lab.type + b.lab.accreditation_no));
    $("#probs").innerHTML = (xs.length ? chips : `<p class="muted">ไม่พบข้อสังเกตในกลุ่มนี้</p>`) +
      (list.length ? `<details class="rdet" open><summary>รายชื่อ ${num(list.length)} ห้อง</summary><div class="tscroll"><table class="stable"><thead><tr><th>ห้องปฏิบัติการ (ชื่อบนเว็บ)</th><th>ข้อสังเกต</th></tr></thead><tbody>` +
        list.map((x) => `<tr><td>${labCell(x)}</td><td><ul class="plist">${x.P.map((p) => `<li class="p-${p.sev}">${esc(p.text)}</li>`).join("")}</ul></td></tr>`).join("") +
        `</tbody></table></div></details>` : "") +
      `<p class="muted small">ไม่ตัดหรือรวมรายการเอง: ห้องที่มีข้อสังเกตยังแสดงในรายชื่อตรวจติดตามพร้อมป้าย (ยกเว้นห้องที่ไม่มีวันหมดอายุ) · การเทียบชื่อไม่สนเว้นวรรค จุด วงเล็บ และเลขไทย/อารบิก</p>`;
  }

  function renderAll() { saveHash(); renderGroups(); renderTiles(); renderRenew(); renderYears(); renderYear(); renderProbs(); }

  // ------------------------------------------------------------------ Excel
  const ymd = () => { const d = new Date(), p = (n) => String(n).padStart(2, "0"); return `${d.getFullYear()}${p(d.getMonth() + 1)}${p(d.getDate())}`; };
  function exportXlsx() {
    const xs = inGroup(), g = gname(st.g);
    const idc = (x) => [x.lab.name, `${TYPE_TH[x.lab.type] || x.lab.type} ${x.lab.accreditation_no || ""}`, x.lab.certificate_no || "", x.lab.province || ""];
    const ev = [["ปี (พ.ศ.)", "กำหนดตรวจติดตาม (ไม่เกิน)", "ครั้งที่", "ห้องปฏิบัติการ", "หมายเลขการรับรอง", "เลขที่ใบรับรอง", "จังหวัด", "สาขา", "ใบรับรองหมดอายุ", "วันหมดอายุจาก", "สถานะ", "ข้อสังเกต"]];
    for (const e of events(xs).sort((a, b) => a.d - b.d)) ev.push([be(e.d), fmtLong(e.d), e.r, ...idc(e.x), e.x.fields.join(", "), fmtLong(e.x.exp), e.x.src,
      e.d < TODAY ? "เลยกำหนดแล้ว (ไม่ทราบว่าตรวจแล้วหรือยัง)" : daysTxt(e.d - TODAY), e.x.P.map((p) => p.text).join("\n")]);
    const lab = [["ห้องปฏิบัติการ", "หมายเลขการรับรอง", "เลขที่ใบรับรอง", "จังหวัด", "ชื่อในไฟล์ขอบข่าย", "เริ่มรอบ 5 ปี (คำนวณ)", "ตรวจติดตามครั้งที่ 1", "ตรวจติดตามครั้งที่ 2",
      "ใบรับรองหมดอายุ", "ยื่นต่ออายุได้ตั้งแต่", "ยื่นต่ออายุได้ถึง", "สถานะต่ออายุ", "ข้อสังเกต"]];
    for (const x of xs) {
      const r = renewOf(x), f = (n) => (n === null ? "" : fmtLong(n));
      lab.push([...idc(x), (x.lab.header_check || {}).pdf_lab_name || "", f(x.start), f(x.s1), f(x.s2), f(x.exp), f(x.rOpen), f(x.rLast), r ? r.label : "", x.P.map((p) => p.text).join("\n")]);
    }
    const about = [["รายการ", "ค่า"], ["กลุ่ม", g.name], ["รอบการรับรอง", "5 ปี นับถอยหลังจากวันหมดอายุในใบขอบข่าย (ใช้วันในไฟล์ PDF ก่อน ถ้าไม่มีใช้วันบนเว็บ)"],
      ["ตรวจติดตาม", "ครั้งที่ 1 ไม่เกิน วันหมดอายุ − 3 ปี + 1 วัน; ครั้งที่ 2 ไม่เกิน วันหมดอายุ − 1 ปี + 1 วัน"],
      ["ต่ออายุ", "ยื่นได้ตั้งแต่ 180 วันก่อนหมดอายุ และต้องยื่นไม่น้อยกว่า 120 วันก่อนหมดอายุ"],
      ["คำนวณเทียบกับวันที่", fmtLong(TODAY)], ["ข้อมูล 17025 ณ", fmtDate(D.checked_at)], ["ส่งออกเมื่อ", fmtDate(new Date().toISOString())],
      ["ข้อควรทราบ", "ข้อมูลอ่านอัตโนมัติ ระบบไม่ทราบว่าตรวจติดตาม/ยื่นต่ออายุแล้วหรือยัง ควรตรวจกับต้นฉบับก่อนใช้อ้างอิงทางราชการ"]];
    XLSX.download([{ name: "กำหนดตรวจติดตาม", rows: ev, widths: [9, 18, 7, 40, 16, 14, 14, 28, 18, 12, 26, 60] },
      { name: "รายห้องและต่ออายุ", rows: lab, widths: [40, 16, 14, 14, 40, 18, 18, 18, 18, 18, 18, 22, 60] },
      { name: "เกี่ยวกับข้อมูล", rows: about, widths: [24, 90] }], `surveillance-${st.g}-${ymd()}.xlsx`);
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
  $("#grpsel").addEventListener("click", (e) => {
    const b = e.target.closest("[data-g]"); if (!b || b.dataset.g === st.g) return;
    st.g = b.dataset.g; st.y = null; pcat = ""; renderAll();
  });
  $("#years").addEventListener("click", (e) => {
    const b = e.target.closest("[data-y]"); if (!b) return;
    st.y = +b.dataset.y; saveHash(); renderYears(); renderYear();
    $("#yearCard").scrollIntoView({ behavior: "smooth", block: "start" });
  });
  $("#probs").addEventListener("click", (e) => { const b = e.target.closest("[data-pc]"); if (b) { pcat = b.dataset.pc; renderProbs(); } });
  for (const s of ["#round", "#probOnly"]) $(s).addEventListener("change", renderYear);
  $("#filter").addEventListener("input", renderYear);
  $("#export").addEventListener("click", exportXlsx);
  $("#meta").textContent = `ข้อมูล 17025 ณ ${fmtDate(D.checked_at)} · คำนวณเทียบกับวันที่ ${fmtLong(TODAY)} (เวลาไทย)`;
  renderAll();
})();
