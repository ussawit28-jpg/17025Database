"use strict";
// สถิติ มอก.บังคับ: แต่ละรายการใน Sheet มีห้องปฏิบัติการที่ได้รับการรับรองกี่แห่ง และแห่งใดบ้าง
(async () => {
  const $ = (s) => document.querySelector(s);
  const { TYPE_TH, esc, lower, link, fmtDate } = C;
  let D, M;
  try {
    [D, M] = await Promise.all([C.getJson("data/search.json"), C.loadMandatory()]);
  } catch (e) {
    $("#summary").className = "status err";
    $("#summary").textContent = "โหลดข้อมูลไม่สำเร็จ (" + e.message + ")";
    return;
  }
  if (!M.items.length) {
    $("#summary").textContent = M.error || "ยังไม่ได้ตั้งค่ารายการ มอก.บังคับ";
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
      return { it, list, found: labs };
    });
  }

  function labFlags(l) {
    return [...(l.flags || []), l.stale ? "ใช้ข้อมูลครั้งก่อน: " + (l.stale_reason || "") : "",
      l.same_accreditation_no ? "หมายเลขการรับรองซ้ำบนเว็บ สมอ." : ""].filter(Boolean);
  }

  let results = [];
  function render() {
    results = compute();
    const f = lower($("#filter").value.trim());
    let view = results.filter((r) => !f || lower(`${r.it.raw} ${label(r.it)} ${r.it.name} ${r.it.note}`).includes(f));
    const sort = $("#sort").value;
    if (sort !== "sheet") view = [...view].sort((a, b) => (sort === "desc" ? b.list.length - a.list.length : a.list.length - b.list.length) || a.it.row - b.it.row);
    const zero = results.filter((r) => !r.list.length).length;
    const all = new Set(results.flatMap((r) => r.list));
    $("#summary").textContent = `มอก.บังคับ ${results.length} รายการ · มีห้องปฏิบัติการได้รับการรับรองอย่างน้อย 1 แห่ง ${results.length - zero} รายการ · ` +
      `ไม่พบห้องปฏิบัติการ ${zero} รายการ · ห้องปฏิบัติการที่เกี่ยวข้องรวม ${all.size} แห่ง`;
    const search = (it) => {
      const p = new URLSearchParams({ s: label(it) });
      if ($("#type").value) p.set("t", $("#type").value);
      if (!$("#withref").checked) p.set("r", "main");
      return "./#" + p.toString();
    };
    $("#list").innerHTML = view.map(({ it, list, found }) => {
      const head = `<span class="count${list.length ? "" : " zero"}">${list.length}</span> <strong>${esc(label(it))}</strong>` +
        `${it.name ? " — " + esc(it.name) : ""} <span class="muted">(แถว ${it.row} ใน Sheet: ${esc(it.raw)})</span>`;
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

  function exportXlsx() {
    const rows = [["มอก.บังคับ", "ชื่อมาตรฐาน", "แถวใน Sheet", "จำนวนห้องปฏิบัติการ", "ห้องปฏิบัติการ", "ประเภท", "หมายเลขการรับรอง",
      "เลขที่ใบรับรอง", "จังหวัด", "มาตรฐานที่พบในขอบข่าย", "ข้อสังเกต", "ไฟล์ขอบข่าย (PDF)", "หน้ารายละเอียด สมอ."]];
    for (const { it, list, found } of results) {
      const base = [label(it), it.name || "", String(it.row), String(list.length)];
      if (!list.length) rows.push([...base, "", "", "", "", "", "", "", "", ""]);
      for (const li of list) {
        const l = D.labs[li];
        rows.push([...base, l.name, TYPE_TH[l.type] || l.type, l.accreditation_no || "", l.certificate_no || "", l.province || "",
          [...found.get(li)].join("\n"), labFlags(l).join("\n"), l.scope_url || "", l.detail_url || ""]);
      }
    }
    const about = [["รายการ", "ค่า"],
      ["ประเภท", $("#type").value ? TYPE_TH[$("#type").value] : "ทั้งหมด"],
      ["นับห้องที่อ้างถึงในวิธีภายใน", $("#withref").checked ? "ใช่" : "ไม่ (เฉพาะมาตรฐานหลัก)"],
      ["หน่วยนับ", "ห้องปฏิบัติการตามหมายเลขการรับรอง (บริษัทเดียวกันหลายห้อง/หลายสาขานับแยก)"],
      ["การจับคู่", "แถวที่ระบุเล่มนับเฉพาะเล่มนั้น แถวที่ไม่ระบุเล่มนับทุกเล่ม ไม่สนปี"],
      ["ข้อมูลขอบข่าย ณ", fmtDate(D.checked_at)],
      ["รายการ มอก.บังคับ", M.source === "live" ? "ดึงสดจาก Google Sheet" : "สำเนา ณ " + fmtDate(M.fetched_at)],
      ["ส่งออกเมื่อ", fmtDate(new Date().toISOString())],
      ["ข้อควรทราบ", "ข้อมูลอ่านอัตโนมัติจากไฟล์ขอบข่าย (PDF) บนเว็บไซต์ สมอ. อาจคลาดเคลื่อน ห้องที่อ่านขอบข่ายไม่ได้ไม่ถูกนับ ควรตรวจกับไฟล์ต้นฉบับก่อนใช้อ้างอิงทางราชการ"]];
    const d = new Date(), pad = (n) => String(n).padStart(2, "0");
    XLSX.download([
      { name: "สถิติ มอก.บังคับ", rows, widths: [24, 40, 8, 10, 40, 9, 10, 12, 14, 26, 30, 40, 40] },
      { name: "เกี่ยวกับข้อมูล", rows: about, widths: [30, 90] },
    ], `mandatory-tis-stats-${d.getFullYear()}${pad(d.getMonth() + 1)}${pad(d.getDate())}.xlsx`);
  }

  $("#meta").textContent = `ข้อมูลขอบข่าย ณ ${fmtDate(D.checked_at)} · รายการ มอก.บังคับ: ` +
    (M.source === "live" ? "ดึงสดจาก Google Sheet" : `สำเนา ณ ${fmtDate(M.fetched_at)}${M.error ? " (" + M.error + ")" : ""}`);
  ["#type", "#withref", "#sort"].forEach((s) => $(s).addEventListener("change", render));
  $("#filter").addEventListener("input", render);
  $("#export").addEventListener("click", exportXlsx);
  render();
})();
