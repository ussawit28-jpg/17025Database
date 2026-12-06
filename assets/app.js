"use strict";
// หน้าค้นหา: โหลด data/search.json ครั้งเดียว แล้วค้นในเบราว์เซอร์ทั้งหมด
(() => {
  const $ = (s) => document.querySelector(s);
  const { TYPE_TH, toArabic, esc, lower, hasRows, link, fmtDate } = C;
  const PAGE = 30;          // ห้องปฏิบัติการต่อหน้า
  const BLOCKS_SHOWN = 15;  // กลุ่มที่แสดงก่อนกด "แสดงเพิ่ม" ต่อห้อง

  let D = null;            // ข้อมูลทั้งหมด
  let M = null;            // รายการ มอก.บังคับ
  let keyTok = [];         // tokens ของ key และ alias
  let keyMand = [];        // keyMand[i] = key นี้เป็น มอก.บังคับหรือไม่
  let blockText = [];      // ข้อความรวมของกลุ่ม (ตัวพิมพ์เล็ก)
  let labText = [];        // ชื่อห้องปฏิบัติการ (ตัวพิมพ์เล็ก)
  let current = null, shown = 0;

  // ---------------------------------------------------------------- รหัสมาตรฐาน
  // แยกเป็นชิ้นตัวอักษร/ตัวเลข ไม่สนเว้นวรรคและเครื่องหมายคั่น: "IEC60076-1" = "IEC 60076-1" = ["IEC","60076","1"]
  function stdTokens(s, isQuery) {
    s = toArabic(s).toUpperCase();
    s = s.replace(/มอก\.?/g, " TIS ").replace(/เล่ม|PART/g, " ");
    if (isQuery) {
      s = s.replace(/\(\s*(19|20)\d\d\s*\)/g, " ")          // (2010)
           .replace(/:\s*(19|20)\d\d\b.*$/, "")              // :2019
           .replace(/^(\s*TIS\b.*?)-\s*25\d\d\b.*$/, "$1");  // มอก. ...-2553
    }
    return s.match(/[A-Z]+|\d+|[ก-ฮะ-์]+/g) || [];
  }
  // ---------------------------------------------------------------- กลุ่มรับรองห้องปฏิบัติการ (ชื่อสาขาตามที่ปรากฏในข้อมูล)
  const FIELD_GROUPS = [
    { name: "กลุ่มรับรองห้องปฏิบัติการ 1", cls: "g1", fields: ["โยธา", "ไฟฟ้า", "โทรคมนาคม", "เทคโนโลยีสารสนเทศ", "วัสดุและอุปกรณ์ทางการแพทย์",
      "อุตสาหกรรมป้องกันประเทศ", "เครื่องกล", "ยานยนต์", "ชิ้นส่วนยานยนต์", "ยานยนต์ไฟฟ้า", "ระบบและชิ้นส่วนยานยนต์ไฟฟ้า"] },
    { name: "กลุ่มรับรองห้องปฏิบัติการ 2", cls: "g2", fields: ["เคมี", "ปิโตรเลียม", "ปิโตรเคมี", "พอลิเมอร์", "โภคภัณฑ์", "ยางและผลิตภัณฑ์ยาง",
      "อัญมณีและเครื่องประดับ", "สิ่งทอ", "อาหารและผลิตภัณฑ์อาหาร", "เกษตรและผลิตภัณฑ์เกษตร", "สิ่งแวดล้อม"] },
  ];
  const startsWith = (arr, pre) => pre.length <= arr.length && pre.every((t, i) => t === arr[i]);

  // ---------------------------------------------------------------- โหลด
  async function load() {
    try {
      [D, M] = await Promise.all([C.getJson("data/search.json"), C.loadMandatory()]);
    } catch (e) {
      $("#status").className = "status err";
      $("#status").textContent = "โหลดข้อมูลไม่สำเร็จ (" + e.message + ") โปรดลองใหม่ภายหลัง";
      return;
    }
    keyTok = D.keys.map(([k, , aliases]) => [stdTokens(k), ...aliases.map((a) => stdTokens(a))]);
    keyMand = D.keys.map(([k]) => C.isMandatoryKey(M, k));
    blockText = D.blocks.map(([, field, product, rows]) =>
      lower([field, product, ...rows.map((r) => r[0] + "\n" + r[1] + "\n" + r[2])].join("\n")));
    labText = D.labs.map((l) => lower(l.name));
    const provinces = [...new Set(D.labs.map((l) => l.province).filter(Boolean))].sort((a, b) => a.localeCompare(b, "th"));
    $("#province").insertAdjacentHTML("beforeend", provinces.map((p) => `<option>${esc(p)}</option>`).join(""));
    fillFields();
    mandInfo();
    const n = D.labs.length, nt = D.labs.filter((l) => l.type === "testing").length;
    $("#meta").innerHTML = `ข้อมูลขอบข่าย ณ ${fmtDate(D.checked_at)} — ห้องปฏิบัติการ ${n.toLocaleString("th")} รายการ ` +
      `(ทดสอบ ${nt}, สอบเทียบ ${n - nt}) · ที่มา: เว็บไซต์ สมอ. (ปรับปรุงอัตโนมัติทุกคืน) · <a href="status.html">สถานะข้อมูล</a>`;
    $("#status").textContent = "พร้อมค้นหา";
    renderFieldViz();
    readHash();
  }

  function fillFields() {
    const t = $("#type").value, keep = $("#field").value;
    const groups = [...new Set(D.blocks.filter((b) => !t || D.labs[b[0]].type === t).map((b) => b[4]))]
      .sort((a, b) => a.localeCompare(b, "th"));
    $("#field").innerHTML = `<option value="">ทุกสาขา</option>` + groups.map((g) => `<option>${esc(g)}</option>`).join("");
    if (groups.includes(keep)) $("#field").value = keep;
  }

  function mandInfo() {
    let s;
    if (!M.configured && !M.items.length) s = "(ยังไม่ได้ตั้งค่ารายการ มอก.บังคับ)";
    else if (M.source === "live") s = `(รายการ มอก.บังคับ ${M.items.length} รายการ จาก Google Sheet)`;
    else if (M.source === "snapshot") s = `(${M.error ? M.error + " — " : ""}ใช้สำเนาเมื่อ ${fmtDate(M.fetched_at)}: ${M.items.length} รายการ)`;
    else s = `(${M.error || "ไม่มีรายการ มอก.บังคับ"})`;
    $("#mandinfo").textContent = s;
    $("#mand").disabled = !M.items.length;
    $("#mandref").disabled = !M.items.length;
  }

  // ---------------------------------------------------------------- ภาพรวมตามกลุ่มรับรอง
  // นับ "ห้องปฏิบัติการ" ตามหมายเลขการรับรอง: ห้องที่มีขอบข่ายในสาขานั้นอย่างน้อย 1 กลุ่ม (ห้องเดียวมีได้หลายสาขา)
  function renderFieldViz() {
    const num = (n) => n.toLocaleString("th-TH");
    const labsOf = new Map();   // สาขา (ทดสอบ) -> Set(ห้อง)
    D.blocks.forEach(([li, , , , fg]) => {
      if (D.labs[li].type !== "testing") return;
      if (!labsOf.has(fg)) labsOf.set(fg, new Set());
      labsOf.get(fg).add(li);
    });
    const nTest = D.labs.filter((l) => l.type === "testing").length;
    const cal = D.labs.map((l, i) => i).filter((i) => D.labs[i].type === "calibration");
    const calRead = cal.filter((i) => hasRows(D.labs[i])).length;
    const testRead = new Set([...labsOf.values()].flatMap((s) => [...s])).size;
    const grouped = new Set(FIELD_GROUPS.flatMap((g) => g.fields));
    const max = Math.max(1, ...[...labsOf.values()].map((s) => s.size));
    const row = (f, n, cls) => {
      const tip = `สาขา${f}: ห้องปฏิบัติการทดสอบ ${n} แห่ง — คลิกเพื่อดูรายชื่อ`;
      return `<button type="button" class="frow" data-field="${esc(f)}" data-tip="${esc(tip)}" aria-label="${esc(tip)}"${n ? "" : " disabled"}>
        <span class="fname">${esc(f)}</span><span class="fbar"><i class="${cls}" style="width:${(n / max) * 100}%"></i></span><span class="fn">${n ? num(n) : "–"}</span></button>`;
    };
    const groups = FIELD_GROUPS.map((g) => {
      const list = g.fields.map((f) => [f, labsOf.has(f) ? labsOf.get(f).size : 0]).sort((a, b) => b[1] - a[1]);
      const uniq = new Set(g.fields.flatMap((f) => [...(labsOf.get(f) || [])])).size;
      return `<div class="fgroup"><h3>${esc(g.name)}</h3>
        <p class="ftotal"><strong>${num(uniq)}</strong> ห้องปฏิบัติการทดสอบ <span class="muted">(นับห้องไม่ซ้ำ)</span></p>
        <div class="flist">${list.map(([f, n]) => row(f, n, g.cls)).join("")}</div></div>`;
    }).join("");
    const calHtml = `<div class="fgroup"><h3>กลุ่มรับรองห้องปฏิบัติการ 3</h3>
      <button type="button" class="tile fcal" data-type="calibration" data-tip="คลิกเพื่อดูรายชื่อห้องปฏิบัติการสอบเทียบทั้งหมด">
        <div class="tlabel">ห้องปฏิบัติการสอบเทียบ</div><div class="tvalue">${num(cal.length)}</div><div class="tsub">แห่ง (ตามหมายเลขการรับรอง)${calRead < cal.length ? ` · อ่านขอบข่ายได้ ${num(calRead)} แห่ง` : ""}</div></button></div>`;
    const other = [...labsOf.keys()].filter((f) => !grouped.has(f)).sort((a, b) => labsOf.get(b).size - labsOf.get(a).size);
    const otherHtml = other.length ? `<div class="fother"><span class="badge warn">⚠ ไม่ได้จัดเข้ากลุ่ม (ชื่อสาขาในไฟล์ขอบข่ายไม่ตรงรายการ หรือไม่ระบุสาขา) — ระบบไม่รวมให้เอง โปรดตรวจจากไฟล์ต้นฉบับ</span>
      ${other.map((f) => `<button type="button" class="ghost small" data-field="${esc(f)}">${esc(f)} <strong>${num(labsOf.get(f).size)}</strong> ห้อง</button>`).join("")}</div>` : "";
    $("#fv").innerHTML = `<div class="fgrid">${groups}${calHtml}</div>${otherHtml}
      <p class="muted small">นับเป็นห้องปฏิบัติการตามหมายเลขการรับรอง จากสาขาที่ระบุในไฟล์ขอบข่าย · ห้องเดียวมีได้หลายสาขา จึงนับซ้ำข้ามสาขา/กลุ่มได้ (ยอดรวมกลุ่มนับห้องไม่ซ้ำ) ·
        ห้องทดสอบทั้งหมด ${num(nTest)} แห่ง อ่านขอบข่ายได้ ${num(testRead)} แห่ง (ห้องที่อ่านไม่ได้ไม่ถูกนับ ดู <a href="status.html">สถานะข้อมูล</a>) ·
        ตัวเลขเป็นภาพรวมทั้งหมด ไม่ขึ้นกับการค้นหา · คลิกสาขาเพื่อดูรายชื่อห้องด้านล่าง</p>`;
  }
  function showField(field, type) {
    $("#search").reset();
    $("#type").value = type; fillFields();
    $("#field").value = field || "";
    run();
    $("#fieldViz").open = false;
    $(".resbar").scrollIntoView({ behavior: "smooth" });
  }

  // ---------------------------------------------------------------- ค้นหา
  function parseText(q) {
    q = toArabic(q).trim();
    const out = { words: [], acc: null, accType: null, cert: null };
    const m = q.match(/(ทดสอบ|สอบเทียบ)\s*(\d{1,4})(?!\d)/);
    if (m) { out.acc = m[2].padStart(4, "0"); out.accType = m[1] === "ทดสอบ" ? "testing" : "calibration"; q = q.replace(m[0], " "); }
    for (const w of q.split(/\s+/).filter(Boolean)) {
      if (/^\d{1,4}$/.test(w) && !out.acc) out.acc = w.padStart(4, "0");
      else if (/^\d{2}-?LB\d{4}$/i.test(w)) out.cert = w.toUpperCase().replace(/^(\d{2})-?/, "$1-");
      else out.words.push(w.toLowerCase());
    }
    return out;
  }

  function run(e) {
    if (e) e.preventDefault();
    if (!D) return;
    const qs = $("#qs").value.trim(), qt = $("#qt").value.trim();
    const f = { type: $("#type").value, field: $("#field").value, province: $("#province").value,
                role: $("#role").value, mand: $("#mand").checked && !$("#mand").disabled, mandref: $("#mandref").checked };
    writeHash(qs, qt, f);
    $("#export").hidden = true;
    const empty = (msg) => { $("#results").innerHTML = ""; $("#more").innerHTML = ""; $("#status").textContent = msg; };
    const listOnly = !qs && !qt && !f.mand;   // เลือกแค่ประเภท/สาขา/จังหวัด = แสดงรายชื่อห้องทั้งหมดตามตัวกรอง
    if (listOnly && !f.type && !f.field && !f.province) return empty("พิมพ์มาตรฐาน หรือข้อความ หรือเลือก \"เฉพาะ มอก.บังคับ\" ประเภท สาขา หรือจังหวัด");
    // มาตรฐานที่ตรง
    let keys = null;
    if (qs) {
      const qtok = stdTokens(qs, true);
      if (!qtok.some((t) => /\d/.test(t))) return empty("โปรดใส่รหัสมาตรฐานที่มีตัวเลข เช่น ISO 6892-1");
      keys = new Set();
      keyTok.forEach((toks, i) => { if (toks.some((t) => startsWith(t, qtok))) keys.add(i); });
    }
    const T = qt ? parseText(qt) : null;
    const roleOk = (x) => f.role === "all" || (f.role === "main" ? x >= 0 : x < 0);
    const rowStd = (refs) => refs.some((x) => roleOk(x) && keys.has(x >= 0 ? x : ~x));
    const rowMand = (refs) => refs.some((x) => (x >= 0 || f.mandref) && keyMand[x >= 0 ? x : ~x]);
    const rowFilter = !!(keys || f.mand);

    const labOk = D.labs.map((lab) => {
      if (f.type && lab.type !== f.type) return false;
      if (f.province && lab.province !== f.province) return false;
      if (T) {
        if (T.acc && (lab.accreditation_no !== T.acc || (T.accType && lab.type !== T.accType))) return false;
        if (T.cert && (lab.certificate_no || "").toUpperCase() !== T.cert) return false;
      }
      return true;
    });

    const hits = new Map();   // block -> Set(row) ที่ตรง
    D.blocks.forEach(([li, , , rows, fg], bi) => {
      if (!labOk[li] || (f.field && fg !== f.field)) return;
      if (T && T.words.length && !T.words.every((w) => blockText[bi].includes(w) || labText[li].includes(w))) return;
      const set = new Set();
      rows.forEach((r, ri) => {
        if (rowFilter) { if ((!keys || rowStd(r[3])) && (!f.mand || rowMand(r[3]))) set.add(ri); }
        else if (T && T.words.length) { const t = lower(r[0] + "\n" + r[1] + "\n" + r[2]); if (T.words.some((w) => t.includes(w))) set.add(ri); }
      });
      if (rowFilter && !set.size) return;
      hits.set(bi, set);
    });

    const byLab = new Map();
    for (const [bi, rows] of hits) {
      const li = D.blocks[bi][0];
      if (!byLab.has(li)) byLab.set(li, []);
      byLab.get(li).push([bi, rows]);
    }
    // ห้องที่ไม่มีข้อมูลขอบข่าย (อ่านไม่ได้) แต่ตรงด้วยชื่อ/หมายเลข -> ยังต้องแสดง
    if ((T || listOnly) && !rowFilter && !f.field) {
      D.labs.forEach((lab, li) => {
        if (!labOk[li] || hasRows(lab) || byLab.has(li)) return;
        if (!T || T.words.every((w) => labText[li].includes(w))) byLab.set(li, []);
      });
    }
    const labs = [...byLab.keys()].sort((a, b) => {
      const A = D.labs[a], B = D.labs[b];
      return (A.type + (A.accreditation_no || "")).localeCompare(B.type + (B.accreditation_no || ""));
    });
    let nrows = 0;
    for (const [bi, rows] of hits) nrows += rows.size || D.blocks[bi][3].length;
    const unread = (keys || f.mand || (T && T.words.length) || f.field)
      ? D.labs.map((l, i) => i).filter((i) => !hasRows(D.labs[i]) && labOk[i] && !byLab.has(i)) : [];

    current = { labs, byLab, keys: keys || new Set(), words: T ? T.words : [], f, qs, qt, nrows, unread };
    shown = 0;
    $("#results").innerHTML = "";
    $("#status").textContent = labs.length
      ? `พบ ${labs.length.toLocaleString("th")} ห้องปฏิบัติการ · ${nrows.toLocaleString("th")} แถว`
      : "ไม่พบรายการที่ตรงกับเงื่อนไข";
    $("#export").hidden = !labs.length;
    if (unread.length) $("#results").insertAdjacentHTML("beforeend", unreadNote(unread));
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
      ? `<button type="button" id="morebtn" class="ghost">แสดงเพิ่ม (เหลือ ${res.labs.length - shown} ห้อง)</button>` : "";
    const b = $("#morebtn"); if (b) b.onclick = more;
  }

  // ---------------------------------------------------------------- แสดงผล
  function hl(text, words) {
    let s = esc(text);
    for (const w of words) {
      const re = new RegExp(esc(w).replace(/[.*+?^${}()|[\]\\]/g, "\\$&"), "gi");
      s = s.replace(re, (m) => `<mark>${m}</mark>`);
    }
    return s;
  }

  function labHead(lab) {
    const acc = lab.accreditation_no ? `${TYPE_TH[lab.type] || lab.type} ${esc(lab.accreditation_no)}` : "ไม่พบหมายเลขการรับรอง";
    const badges = [];
    if (lab.read_status && lab.read_status !== "อ่านสำเร็จ") badges.push(`<span class="badge ${hasRows(lab) ? "warn" : "bad"}">${esc(lab.read_status)}</span>`);
    for (const fl of lab.flags || []) {
      if (!hasRows(lab) && fl.startsWith("ไฟล์ภาพ")) continue; // ซ้ำกับสถานะการอ่าน
      badges.push(`<span class="badge warn">⚠ ${esc(fl)}</span>`);
    }
    if (lab.stale) badges.push(`<span class="badge warn">ใช้ข้อมูลครั้งก่อน: ${esc(lab.stale_reason || "")}</span>`);
    if (lab.same_accreditation_no) badges.push(`<span class="badge note">หมายเลขการรับรองนี้มีบนเว็บ สมอ. ${lab.same_accreditation_no.length + 1} รายการ (แสดงทุกรายการ ไม่รวมกัน)</span>`);
    const links = [link(lab.scope_url, "ไฟล์ขอบข่ายต้นฉบับ (PDF)"),
      ...(lab.extra_scope_urls || []).map((u, i) => link(u, `ไฟล์ขอบข่ายเพิ่มเติม ${i + 1}`)),
      link(lab.detail_url, "หน้ารายละเอียดบนเว็บ สมอ.")].filter(Boolean);
    const period = lab.scope_from || lab.scope_to ? ` · ขอบข่ายใช้งาน ${esc(lab.scope_from || "-")} ถึง ${esc(lab.scope_to || "-")}` : "";
    return `<div class="head">
      <div class="name">${esc(lab.name)}</div>
      <div class="ids">หมายเลขการรับรอง ${acc} · ใบรับรองเลขที่ ${esc(lab.certificate_no || "-")} · ${esc(lab.province || "-")}${period}</div>
      ${badges.length ? `<div class="notes">${badges.join("")}</div>` : ""}
      <div class="links">${links.join("")}</div>
    </div>`;
  }

  function chip(x, res) {
    const i = x >= 0 ? x : ~x;
    const on = res.keys.has(i) ? " on" : "";
    const k = esc(D.keys[i][0]);
    const mand = keyMand[i] ? `<span class="chip mand" title="อยู่ในรายการ มอก.บังคับ">มอก.บังคับ</span>` : "";
    return (x >= 0 ? `<span class="chip main${on}" title="มาตรฐานหลัก">${k}</span>`
                   : `<span class="chip ref${on}" title="ถูกอ้างถึง (ในวิธีภายในหรือเป็นเอกสารอ้างอิง)">${k} · อ้างถึง</span>`) + mand;
  }

  function blockHtml(bi, rowsHit, res) {
    const [li, field, product, rows] = D.blocks[bi];
    const cal = D.labs[li].type === "calibration";
    const w = res.words;
    const head = `<div class="bh">${hl(field || "(ไม่ระบุสาขา)", w)}</div>` + (product ? `<div class="prod">${hl(product, w)}</div>` : "");
    const th = cal ? "<tr><th>รายการสอบเทียบ / ช่วงการวัด</th><th>ขีดความสามารถ (CMC)</th><th>วิธีสอบเทียบ</th></tr>"
                   : "<tr><th>รายการทดสอบ</th><th>วิธีทดสอบ</th></tr>";
    const partial = !!(rowsHit && rowsHit.size && rowsHit.size < rows.length);
    const trs = rows.map((r, ri) => {
      const [param, cmc, method, refs, flags] = r;
      const chips = refs.map((x) => chip(x, res)).join("");
      const fl = (flags || []).map((x) => `<span class="badge warn">${esc(x)}</span>`).join("");
      const mcell = `${hl(method, w)}${chips || fl ? `<div class="chips">${chips}${fl}</div>` : ""}`;
      // แสดงเฉพาะแถวที่ตรง แถวอื่นในกลุ่มซ่อนไว้ (กดดูได้)
      const hit = rowsHit && rowsHit.has(ri);
      const cls = hit ? ' class="hit"' : partial ? ' class="extra" hidden' : "";
      return cal ? `<tr${cls}><td>${hl(param, w)}</td><td>${hl(cmc, w)}</td><td>${mcell}</td></tr>`
                 : `<tr${cls}><td>${hl(param, w)}</td><td>${mcell}</td></tr>`;
    }).join("");
    const nHidden = partial ? rows.length - rowsHit.size : 0;
    const more = nHidden ? `<button type="button" class="ghost small" data-extra="1">แสดงรายการอื่นในกลุ่มนี้ (${nHidden} แถว)</button>` : "";
    return `<div class="block">${head}<table>${th}${trs}</table>${more}</div>`;
  }

  function labCard(li, res) {
    const list = res.byLab.get(li);
    const first = list.slice(0, BLOCKS_SHOWN).map(([bi, rows]) => blockHtml(bi, rows, res)).join("");
    const rest = list.length - BLOCKS_SHOWN;
    const body = list.length ? first + (rest > 0 ? `<div class="toggle"><button type="button" class="ghost" data-rest="${li}">แสดงอีก ${rest} กลุ่ม</button></div>` : "")
      : `<div class="block muted">ไม่มีข้อมูลขอบข่ายที่อ่านได้ โปรดดูไฟล์ต้นฉบับ</div>`;
    return `<section class="lab">${labHead(D.labs[li])}${body}</section>`;
  }

  function unreadNote(list) {
    const items = list.map((li) => {
      const l = D.labs[li];
      return `<li>${esc(l.name)} (${esc(TYPE_TH[l.type] || l.type)} ${esc(l.accreditation_no || "-")}) — ${esc(l.read_status || "")} ${link(l.scope_url, "ไฟล์ขอบข่าย")}</li>`;
    }).join("");
    return `<details class="unread"><summary>ห้องปฏิบัติการ ${list.length} รายการที่ระบบอ่านขอบข่ายอัตโนมัติไม่ได้ จึงค้นไม่ได้ — อาจมีรายการที่ต้องการ โปรดตรวจจากไฟล์ต้นฉบับ</summary><ul>${items}</ul></details>`;
  }

  document.addEventListener("click", (e) => {
    const t = e.target;
    if (t.dataset && t.dataset.extra) {
      const rows = t.closest(".block").querySelectorAll("tr.extra");
      const show = rows[0] && rows[0].hidden;
      rows.forEach((r) => { r.hidden = !show; });
      t.textContent = show ? "ซ่อนรายการอื่นในกลุ่มนี้" : `แสดงรายการอื่นในกลุ่มนี้ (${rows.length} แถว)`;
    }
    if (t.dataset && t.dataset.rest !== undefined) {
      const list = current.byLab.get(+t.dataset.rest);
      t.parentElement.outerHTML = list.slice(BLOCKS_SHOWN).map(([bi, rows]) => blockHtml(bi, rows, current)).join("");
    }
  });

  // ---------------------------------------------------------------- ส่งออก Excel
  function exportXlsx() {
    const res = current;
    const head = ["ห้องปฏิบัติการ", "ประเภท", "หมายเลขการรับรอง", "เลขที่ใบรับรอง", "จังหวัด", "ขอบข่ายใช้งานตั้งแต่", "ถึง",
      "สาขา", "ผลิตภัณฑ์", "รายการทดสอบ/สอบเทียบ", "CMC", "วิธี", "มาตรฐานหลัก", "มาตรฐานที่ถูกอ้างถึง", "มอก.บังคับ",
      "ข้อสังเกต", "ไฟล์ขอบข่าย (PDF)", "หน้ารายละเอียด สมอ."];
    const rows = [head];
    for (const li of res.labs) {
      const lab = D.labs[li];
      const base = [lab.name, TYPE_TH[lab.type] || lab.type, lab.accreditation_no || "", lab.certificate_no || "", lab.province || "",
        lab.scope_from || "", lab.scope_to || ""];
      const labNotes = [lab.read_status !== "อ่านสำเร็จ" ? lab.read_status : "", ...(lab.flags || []),
        lab.stale ? "ใช้ข้อมูลครั้งก่อน: " + (lab.stale_reason || "") : "",
        lab.same_accreditation_no ? "หมายเลขการรับรองซ้ำบนเว็บ สมอ." : ""].filter(Boolean);
      const list = res.byLab.get(li);
      if (!list.length) rows.push([...base, "", "", "", "", "", "", "", "", labNotes.join("\n"), lab.scope_url || "", lab.detail_url || ""]);
      for (const [bi, hit] of list) {
        const [, field, product, brows] = D.blocks[bi];
        brows.forEach((r, ri) => {
          if (hit.size && !hit.has(ri)) return;
          const [param, cmc, method, refs, flags] = r;
          const main = refs.filter((x) => x >= 0).map((x) => D.keys[x][0]);
          const ref = refs.filter((x) => x < 0).map((x) => D.keys[~x][0]);
          const mand = refs.filter((x) => keyMand[x >= 0 ? x : ~x]).map((x) => D.keys[x >= 0 ? x : ~x][0]);
          rows.push([...base, field, product, param, cmc, method, main.join("\n"), ref.join("\n"), [...new Set(mand)].join("\n"),
            [...labNotes, ...(flags || [])].join("\n"), lab.scope_url || "", lab.detail_url || ""]);
        });
      }
    }
    const f = res.f;
    const about = [["รายการ", "ค่า"],
      ["มาตรฐานที่ค้น", res.qs || "-"], ["ข้อความที่ค้น", res.qt || "-"],
      ["ประเภท", f.type ? TYPE_TH[f.type] : "ทั้งหมด"], ["สาขา", f.field || "ทุกสาขา"], ["จังหวัด", f.province || "ทุกจังหวัด"],
      ["บทบาทมาตรฐาน", { all: "ทั้งหมด", main: "หลัก", ref: "ถูกอ้างถึง" }[f.role]],
      ["เฉพาะ มอก.บังคับ", f.mand ? (f.mandref ? "ใช่ (รวมที่ถูกอ้างถึง)" : "ใช่ (เฉพาะมาตรฐานหลัก)") : "ไม่"],
      ["ผลค้น", `${res.labs.length} ห้องปฏิบัติการ, ${res.nrows} แถว`],
      ["ข้อมูลขอบข่าย ณ", fmtDate(D.checked_at)],
      ["รายการ มอก.บังคับ", M.source === "live" ? "ดึงสดจาก Google Sheet" : M.source === "snapshot" ? "สำเนา ณ " + fmtDate(M.fetched_at) : "ไม่มี"],
      ["ส่งออกเมื่อ", fmtDate(new Date().toISOString())],
      ["ข้อควรทราบ", "ข้อมูลอ่านอัตโนมัติจากไฟล์ขอบข่าย (PDF) บนเว็บไซต์ สมอ. อาจคลาดเคลื่อน ควรตรวจกับไฟล์ต้นฉบับก่อนใช้อ้างอิงทางราชการ"]];
    if (res.unread.length) about.push(["ห้องที่อ่านขอบข่ายไม่ได้ (ค้นไม่ได้)", res.unread.map((li) => `${D.labs[li].name} (${D.labs[li].accreditation_no || "-"})`).join("\n")]);
    const d = new Date(), pad = (n) => String(n).padStart(2, "0");
    XLSX.download([
      { name: "ผลค้นหา", rows, widths: [36, 9, 10, 12, 14, 16, 16, 24, 30, 36, 20, 40, 24, 24, 14, 30, 40, 40] },
      { name: "เกี่ยวกับข้อมูล", rows: about, widths: [30, 90] },
    ], `scope-search-${d.getFullYear()}${pad(d.getMonth() + 1)}${pad(d.getDate())}.xlsx`);
  }

  // ---------------------------------------------------------------- สถานะใน URL (แชร์ลิงก์ผลค้นได้)
  function writeHash(qs, qt, f) {
    const p = new URLSearchParams();
    if (qs) p.set("s", qs);
    if (qt) p.set("q", qt);
    for (const [k, v] of [["t", f.type], ["f", f.field], ["p", f.province]]) if (v) p.set(k, v);
    if (f.role !== "all") p.set("r", f.role);
    if (f.mand) p.set("m", f.mandref ? "2" : "1");
    history.replaceState(null, "", p.toString() ? "#" + p.toString() : location.pathname);
  }
  function readHash() {
    const p = new URLSearchParams(location.hash.slice(1));
    if (p.get("t")) { $("#type").value = p.get("t"); fillFields(); }
    if (p.get("f")) $("#field").value = p.get("f");
    if (p.get("p")) $("#province").value = p.get("p");
    if (p.get("r")) $("#role").value = p.get("r");
    if (p.get("m") && !$("#mand").disabled) { $("#mand").checked = true; $("#mandref").checked = p.get("m") === "2"; }
    $("#qs").value = p.get("s") || "";
    $("#qt").value = p.get("q") || "";
    if ([...p.keys()].length) run();
  }

  $("#search").addEventListener("submit", run);
  $("#clear").addEventListener("click", () => { $("#search").reset(); fillFields(); run(); });
  $("#type").addEventListener("change", () => { fillFields(); run(); });
  ["#field", "#province", "#role", "#mand", "#mandref"].forEach((s) => $(s).addEventListener("change", () => run()));
  $("#export").addEventListener("click", exportXlsx);
  $("#fv").addEventListener("click", (e) => {
    const b = e.target.closest("[data-field],[data-type]"); if (!b || b.disabled) return;
    if (b.dataset.type) showField("", b.dataset.type);
    else showField(b.dataset.field, "testing");
  });
  // tooltip
  const tip = document.createElement("div"); tip.className = "tip"; tip.hidden = true; tip.setAttribute("role", "tooltip"); document.body.appendChild(tip);
  for (const ev of ["mouseover", "focusin"]) $("#fv").addEventListener(ev, (e) => {
    const el = e.target.closest("[data-tip]"); if (!el) return;
    tip.textContent = el.dataset.tip; tip.hidden = false;
    const r = el.getBoundingClientRect(), w = tip.offsetWidth, h = tip.offsetHeight;
    tip.style.left = Math.max(6, Math.min(window.innerWidth - w - 6, r.left + r.width / 2 - w / 2)) + "px";
    tip.style.top = (r.top - h - 8 < 4 ? r.bottom + 8 : r.top - h - 8) + "px";
  });
  for (const ev of ["mouseout", "focusout"]) $("#fv").addEventListener(ev, () => { tip.hidden = true; });
  window.addEventListener("scroll", () => { tip.hidden = true; }, { passive: true });
  load();
})();
