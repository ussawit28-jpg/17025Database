"use strict";
(async () => {
  const { TYPE_TH, esc, hasRows, link, fmtDate } = C;
  const main = document.getElementById("main");
  let D, meta, M;
  try {
    [D, meta, M] = await Promise.all([C.getJson("data/search.json"), C.getJson("data/meta.json"), C.loadMandatory()]);
  } catch (e) {
    main.innerHTML = `<p class="status err">โหลดข้อมูลไม่สำเร็จ (${esc(e.message)})</p>`;
    return;
  }
  const labs = D.labs;
  const types = ["testing", "calibration"];
  const cat = (l) => !hasRows(l) ? "unread" : (l.read_status !== "อ่านสำเร็จ" || (l.flags || []).length || l.stale) ? "flag" : "ok";
  const count = (t, c) => labs.filter((l) => (!t || l.type === t) && (!c || cat(l) === c)).length;

  const rowsTable = (t) => `<tr><th>${t ? TYPE_TH[t] : "รวม"}</th><td>${count(t)}</td><td>${count(t, "ok")}</td><td>${count(t, "flag")}</td><td>${count(t, "unread")}</td></tr>`;
  const failures = (meta.failures || []);

  const unread = labs.filter((l) => cat(l) === "unread");
  const flagged = labs.filter((l) => cat(l) === "flag");
  const labLine = (l) => `<tr><td>${esc(l.name)}</td><td>${esc(TYPE_TH[l.type] || l.type)} ${esc(l.accreditation_no || "-")}</td>` +
    `<td>${esc([l.read_status !== "อ่านสำเร็จ" ? l.read_status : "", ...(l.flags || []).filter((x) => hasRows(l) || !x.startsWith("ไฟล์ภาพ")), l.stale ? "ใช้ข้อมูลครั้งก่อน: " + (l.stale_reason || "") : ""].filter(Boolean).join(" · "))}</td>` +
    `<td>${[link(l.scope_url, "ไฟล์ขอบข่าย"), link(l.detail_url, "หน้า สมอ.")].filter(Boolean).join(" · ")}</td></tr>`;
  const dupGroups = {};
  labs.forEach((l) => { if (l.same_accreditation_no) (dupGroups[l.type + l.accreditation_no] ||= []).push(l); });

  let mandHtml;
  if (!M.configured && !M.items.length) mandHtml = `<p>ยังไม่ได้ตั้งค่า (ดูวิธีตั้งค่าใน README ของ repo)</p>`;
  else {
    const src = M.source === "live" ? "ดึงสดจาก Google Sheet เมื่อเปิดหน้านี้"
      : M.source === "snapshot" ? `ใช้สำเนาใน repo เมื่อ ${fmtDate(M.fetched_at)}${M.error ? ` เพราะ${esc(M.error)}` : ""}` : esc(M.error || "ไม่มีข้อมูล");
    mandHtml = `<p>${src} — ${M.items.length} รายการ, แถวที่มีปัญหา ${M.problems.length} แถว · <a href="mandatory.html">ดูรายการ</a>` +
      `${M.sheet_url ? ` · ${link(M.sheet_url, "เปิด Google Sheet (ผู้แก้ไข)")}` : ""}</p>` +
      (M.problems.length ? `<table><tr><th>แถวใน Sheet</th><th>ค่าที่กรอก</th><th>ปัญหา</th></tr>${M.problems.map((p) =>
        `<tr><td>${p.row}</td><td>${esc(p.value)}</td><td>${esc(p.problem)}</td></tr>`).join("")}</table>` : "");
  }

  main.innerHTML = `
  <section class="card">
    <h2>การอัปเดตล่าสุด</h2>
    <p>ตรวจข้อมูลจากเว็บไซต์ สมอ. เมื่อ <strong>${fmtDate(meta.checked_at)}</strong> (ระบบอัปเดตอัตโนมัติทุกคืนเวลาประมาณ 02:00 น.)</p>
    ${meta.note ? `<p class="muted">${esc(meta.note)}</p>` : ""}
    <p>ห้องปฏิบัติการเพิ่มใหม่ ${(meta.added || []).length} · ถูกนำออกจากเว็บ ${(meta.removed || []).length} · อ่านไฟล์ขอบข่ายใหม่ ${(meta.scopes_reparsed || []).length} ไฟล์
      ${failures.length ? ` · <span class="badge warn">ดึงข้อมูลไม่สำเร็จ ${failures.length} รายการ (ใช้ข้อมูลครั้งก่อนแทน)</span>` : ""}</p>
  </section>
  <section class="card">
    <h2>จำนวนห้องปฏิบัติการ</h2>
    <table class="nums"><tr><th></th><th>ทั้งหมด</th><th>อ่านสำเร็จ</th><th>อ่านได้แต่ติดธง</th><th>อ่านไม่ได้</th></tr>
      ${types.map(rowsTable).join("")}${rowsTable("")}</table>
    <p class="muted">"ติดธง" = อ่านได้แต่มีข้อสังเกต เช่น เลขในหัวกระดาษไฟล์ไม่ตรงกับเว็บ หรือบางหน้าไม่พบหัวตาราง ·
      "อ่านไม่ได้" = ไม่มีลิงก์ขอบข่าย ไฟล์ภาพ (ไม่ทำ OCR) หรือดาวน์โหลด/อ่านไม่ได้ — ห้องเหล่านี้ค้นด้วยมาตรฐานไม่ได้</p>
  </section>
  <section class="card">
    <h2>ห้องปฏิบัติการที่อ่านขอบข่ายไม่ได้ (${unread.length})</h2>
    ${unread.length ? `<table><tr><th>ห้องปฏิบัติการ</th><th>หมายเลขการรับรอง</th><th>สถานะ</th><th>ลิงก์</th></tr>${unread.map(labLine).join("")}</table>` : "<p>ไม่มี</p>"}
  </section>
  <section class="card">
    <h2>ห้องปฏิบัติการที่ติดธง (${flagged.length})</h2>
    <details><summary>แสดงรายการ</summary>
    <table><tr><th>ห้องปฏิบัติการ</th><th>หมายเลขการรับรอง</th><th>ข้อสังเกต</th><th>ลิงก์</th></tr>${flagged.map(labLine).join("")}</table></details>
  </section>
  <section class="card">
    <h2>หมายเลขการรับรองที่ปรากฏซ้ำบนเว็บ สมอ. (${Object.keys(dupGroups).length} หมายเลข)</h2>
    <p class="muted">แสดงทุกรายการตามเว็บ สมอ. ระบบไม่ตัดหรือรวมเอง</p>
    <details><summary>แสดงรายการ</summary>
    <table><tr><th>ห้องปฏิบัติการ</th><th>หมายเลขการรับรอง</th><th>ข้อสังเกต</th><th>ลิงก์</th></tr>${Object.values(dupGroups).flat().map(labLine).join("")}</table></details>
  </section>
  <section class="card">
    <h2>รายการ มอก.บังคับ</h2>
    ${mandHtml}
  </section>
  ${failures.length ? `<section class="card"><h2>รายการที่ดึงข้อมูลไม่สำเร็จในรอบล่าสุด</h2><ul>${failures.map((f) =>
    `<li>id ${esc(f.id)} (${esc(f.stage)}): ${esc(String(f.error).slice(0, 200))}</li>`).join("")}</ul></section>` : ""}
  `;
})();
