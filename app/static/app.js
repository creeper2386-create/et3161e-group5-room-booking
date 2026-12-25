let TOKEN = localStorage.getItem("qt13_token") || "";
let CURRENT_USER = null;
let ACTIVE_TAB = "public";
let ALL_ROOMS = [];

const TAB_DEFS = [
  { id: "public", label: "Public Schedule", roles: null },
  { id: "availability", label: "Availability Matrix", roles: null },
  { id: "new-request", label: "New Request / QT.13.01", roles: ["LECTURER_STAFF", "STUDENT_CLUB", "UNIT_LEADER", "KHDT_KT_OFFICER", "SYSTEM_ADMIN"] },
  { id: "my-requests", label: "My Requests & Inbox", roles: ["LECTURER_STAFF", "STUDENT_CLUB", "UNIT_LEADER", "YOUTH_UNION", "KHDT_KT_OFFICER", "CSVC_STAFF", "SYSTEM_ADMIN"] },
  { id: "approvals", label: "Unit / Youth Approval (B2)", roles: ["UNIT_LEADER", "YOUTH_UNION", "SYSTEM_ADMIN"] },
  { id: "scheduling", label: "P. KHĐT-KT Scheduling (B3)", roles: ["KHDT_KT_OFFICER", "SYSTEM_ADMIN"] },
  { id: "handover", label: "P. CSVC Handover (B4–B6)", roles: ["CSVC_STAFF", "KHDT_KT_OFFICER", "SYSTEM_ADMIN"] },
  { id: "admin", label: "Analytics, Archive & Admin", roles: ["KHDT_KT_OFFICER", "SYSTEM_ADMIN"] },
];

function futureDateISO(daysAhead) {
  const d = new Date();
  d.setDate(d.getDate() + daysAhead);
  return d.toISOString().slice(0, 10);
}

function showToast(msg, type = "") {
  const el = document.getElementById("toast");
  el.textContent = msg;
  el.className = `toast ${type}`;
  clearTimeout(el._timer);
  el._timer = setTimeout(() => el.classList.add("hidden"), 4500);
}

function esc(v) {
  return String(v ?? "").replace(/[&<>"']/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
}

async function api(path, options = {}) {
  const headers = { "Content-Type": "application/json", ...(options.headers || {}) };
  if (TOKEN) headers["Authorization"] = `Bearer ${TOKEN}`;
  const res = await fetch(path, { ...options, headers });
  const data = await res.json().catch(() => ({}));
  if (!res.ok) {
    const detail = data.details && Object.keys(data.details).length ? ` (${JSON.stringify(data.details)})` : "";
    throw new Error((data.message || data.detail || `HTTP ${res.status}`) + detail);
  }
  return data;
}

function renderTabs() {
  const nav = document.getElementById("navTabs");
  const visible = TAB_DEFS.filter(t => !t.roles || (CURRENT_USER && t.roles.includes(CURRENT_USER.role)));
  if (!visible.some(t => t.id === ACTIVE_TAB)) ACTIVE_TAB = visible[0].id;
  nav.innerHTML = visible.map(t =>
    `<button class="tab-btn ${t.id === ACTIVE_TAB ? "active" : ""}" onclick="switchTab('${t.id}')">${t.label}</button>`
  ).join("");
  TAB_DEFS.forEach(t => {
    document.getElementById(`tab-${t.id}`).classList.toggle("hidden", t.id !== ACTIVE_TAB);
  });
}

function switchTab(id) {
  ACTIVE_TAB = id;
  renderTabs();
  if (id === "public") loadPublicSchedule();
  if (id === "availability") loadAvailability();
  if (id === "new-request") previewLeadTime();
  if (id === "my-requests") loadMyRequests();
  if (id === "approvals") loadApprovals();
  if (id === "scheduling") loadScheduling();
  if (id === "handover") loadHandover();
  if (id === "admin") loadAdminAndAnalytics();
}

function updateAuthUI() {
  const outEl = document.getElementById("loggedOutControls");
  const inEl = document.getElementById("loggedInControls");
  if (CURRENT_USER) {
    outEl.classList.add("hidden");
    inEl.classList.remove("hidden");
    document.getElementById("userBadge").textContent = `${CURRENT_USER.full_name} · ${CURRENT_USER.role}`;
  } else {
    outEl.classList.remove("hidden");
    inEl.classList.add("hidden");
  }
  renderTabs();
}

async function handleLogin() {
  const username = document.getElementById("loginUser").value.trim();
  const password = document.getElementById("loginPass").value;
  try {
    const res = await api("/api/auth/login", { method: "POST", body: JSON.stringify({ username, password }) });
    TOKEN = res.access_token;
    CURRENT_USER = res.user;
    localStorage.setItem("qt13_token", TOKEN);
    ALL_ROOMS = await api("/api/admin/rooms");
    updateAuthUI();
    showToast(`Signed in as ${CURRENT_USER.username} (${CURRENT_USER.role})`, "ok");
    if (CURRENT_USER.role === "KHDT_KT_OFFICER") switchTab("scheduling");
    else if (CURRENT_USER.role === "CSVC_STAFF") switchTab("handover");
    else if (["UNIT_LEADER", "YOUTH_UNION"].includes(CURRENT_USER.role)) switchTab("approvals");
    else if (CURRENT_USER.role === "SYSTEM_ADMIN") switchTab("admin");
    else switchTab("availability");
  } catch (err) {
    showToast(err.message, "error");
  }
}

async function quickLogin(username) {
  document.getElementById("loginUser").value = username;
  document.getElementById("loginPass").value = "Demo@1234";
  await handleLogin();
}

function handleLogout() {
  TOKEN = "";
  CURRENT_USER = null;
  localStorage.removeItem("qt13_token");
  updateAuthUI();
  switchTab("public");
  showToast("Signed out.");
}

async function loadPublicSchedule() {
  try {
    const rows = await api("/api/public/schedule");
    const box = document.getElementById("publicScheduleBox");
    if (!rows.length) {
      box.innerHTML = `<p class="muted">No confirmed allocations published yet. Approve a request as P. KHĐT-KT Officer to publish live here.</p>`;
      return;
    }
    box.innerHTML = `<table><thead><tr><th>Date</th><th>Shift</th><th>Campus / Room</th><th>Request</th><th>Section / Event</th><th>Status</th></tr></thead><tbody>` +
      rows.map(r => `<tr><td>${esc(r.alloc_date)}</td><td>${esc(r.usage_shift)} (${esc(r.shift_label)})</td><td>${esc(r.campus)} · <b>${esc(r.room_name)}</b></td><td>${esc(r.request_code)}</td><td>${esc(r.course_section_id)}</td><td><span class="badge free">${esc(r.alloc_status)}</span></td></tr>`).join("") +
      `</tbody></table>`;
  } catch (e) { showToast(e.message, "error"); }
}

async function loadAvailability() {
  const dateVal = document.getElementById("availDate").value;
  const campus = document.getElementById("availCampus").value;
  const type = document.getElementById("availType").value;
  const qs = new URLSearchParams({ usage_date: dateVal });
  if (campus) qs.set("campus", campus);
  if (type) qs.set("room_type", type);
  try {
    const rooms = await api(`/api/availability?${qs}`);
    const shifts = rooms[0]?.slots.map(s => s.shift) || [];
    const html = `<table><thead><tr><th>Room</th><th>Type / Cap</th>${shifts.map(s => `<th>${s}</th>`).join("")}</tr></thead><tbody>` +
      rooms.map(r => `<tr><td><b>${esc(r.room_name)}</b> (${esc(r.campus)})<br><span class="muted">${esc(r.equipment.join(", "))}</span></td><td>${esc(r.room_type)}<br>${r.capacity} seats</td>` +
        r.slots.map(s => {
          const cls = s.status === "FREE" ? "free" : s.status === "BOOKED_UIS" ? "uis" : s.status === "UNDER_MAINTENANCE" ? "maint" : "booked";
          const click = s.status === "FREE" && CURRENT_USER ? `onclick="prefillBooking(${r.room_id}, '${r.campus}', '${r.room_type}', '${dateVal}', '${s.shift}')"` : "";
          return `<td><span class="badge ${cls}" ${click} title="${esc(s.detail)}">${esc(s.status)}</span><div class="muted">${esc(s.detail)}</div></td>`;
        }).join("") +
      `</tr>`).join("") + `</tbody></table>`;
    document.getElementById("availabilityBox").innerHTML = html;
  } catch (e) { showToast(e.message, "error"); }
}

function prefillBooking(roomId, campus, roomType, dateVal, shift) {
  document.getElementById("reqPrefRoom").value = roomId;
  document.getElementById("reqCampus").value = campus;
  document.getElementById("reqType").value = roomType;
  document.getElementById("reqDate").value = dateVal;
  document.getElementById("reqShift").value = shift;
  switchTab("new-request");
  showToast(`Prefilled Room #${roomId} (${dateVal} ${shift}).`, "ok");
}

function toggleMakeupFields() {
  const isMakeup = document.getElementById("reqChannel").value === "ONLINE_MAKEUP";
  document.getElementById("makeupFields").classList.toggle("hidden", !isMakeup);
}

async function previewLeadTime() {
  const d = document.getElementById("reqDate").value;
  if (!d) return;
  try {
    const res = await api(`/api/requests/lead-time-preview?usage_date=${d}`);
    const banner = document.getElementById("urgentBanner");
    if (res.is_urgent) {
      banner.classList.remove("hidden");
      banner.textContent = res.officer_contact;
    } else {
      banner.classList.add("hidden");
    }
  } catch (_) {}
}

async function submitRequest(ev) {
  ev.preventDefault();
  const channel = document.getElementById("reqChannel").value;
  const payload = {
    channel,
    course_section_id: document.getElementById("reqSection").value,
    usage_date: document.getElementById("reqDate").value,
    shift: document.getElementById("reqShift").value,
    num_days: Number(document.getElementById("reqDays").value),
    min_capacity: Number(document.getElementById("reqCapacity").value),
    campus: document.getElementById("reqCampus").value,
    room_type: document.getElementById("reqType").value,
    preferred_room_id: document.getElementById("reqPrefRoom").value ? Number(document.getElementById("reqPrefRoom").value) : null,
    reason: document.getElementById("reqReason").value,
  };
  if (channel === "ONLINE_MAKEUP") {
    payload.missed_date = document.getElementById("reqMissedDate").value || null;
    payload.missed_shift = document.getElementById("reqMissedShift").value || null;
    payload.missed_reason = document.getElementById("reqMissedReason").value || null;
  }
  try {
    const created = await api("/api/requests", { method: "POST", body: JSON.stringify(payload) });
    showToast(`Created ${created.request_code} (${created.status})${created.is_urgent ? " — URGENT!" : ""}`, "ok");
    document.getElementById("requestForm").reset();
    document.getElementById("reqDate").value = futureDateISO(5);
    toggleMakeupFields();
    switchTab("my-requests");
  } catch (e) { showToast(e.message, "error"); }
}

async function submitAnnualPlan(ev) {
  ev.preventDefault();
  const payload = {
    academic_year: Number(document.getElementById("planYear").value),
    title: document.getElementById("planTitle").value,
    overdue_justification: document.getElementById("planOverdueReason").value || null,
    items: [{
      course_section_id: document.getElementById("planSection").value,
      usage_date: document.getElementById("planDate").value,
      shift: document.getElementById("planShift").value,
      num_days: 1,
      room_type: "COMPUTER_LAB",
      min_capacity: 40,
      campus: "CS-B",
      reason: document.getElementById("planTitle").value,
    }],
  };
  try {
    const plan = await api("/api/annual-plans", { method: "POST", body: JSON.stringify(payload) });
    showToast(`Submitted ${plan.plan_code} (${plan.form_code_qt13})${plan.is_overdue_dec ? " – Overdue Dec Warning" : ""}`, "ok");
  } catch (e) { showToast(e.message, "error"); }
}

async function loadMyRequests() {
  try {
    const [reqs, notifs] = await Promise.all([api("/api/requests"), api("/api/notifications")]);
    document.getElementById("myRequestsBox").innerHTML = reqs.length
      ? `<table><thead><tr><th>Code</th><th>Channel</th><th>Section</th><th>Date / Shift</th><th>Urgent</th><th>Status</th><th>Actions</th></tr></thead><tbody>` +
        reqs.map(r => `<tr><td>${esc(r.request_code)}</td><td>${esc(r.channel)}</td><td>${esc(r.course_section_id)}</td><td>${esc(r.usage_date)} ${esc(r.shift)}</td><td>${r.is_urgent ? '<span class="badge urgent">URGENT</span>' : 'No'}</td><td><span class="badge info">${esc(r.status)}</span><div class="muted">${esc(r.decision_note || "")}</div></td><td><div class="actions-row"><button class="btn btn-danger btn-sm" onclick="cancelReq(${r.request_id})">Cancel</button></div></td></tr>`).join("") + `</tbody></table>`
      : `<p class="muted">No requests submitted yet.</p>`;

    document.getElementById("notificationsBox").innerHTML = notifs.length
      ? `<table><thead><tr><th>Channel</th><th>Subject</th><th>Message</th><th>Sent At</th></tr></thead><tbody>` +
        notifs.slice(0, 20).map(n => `<tr><td><span class="badge info">${esc(n.channel)}</span></td><td>${esc(n.subject)}</td><td>${esc(n.body)}</td><td>${esc(n.sent_at)}</td></tr>`).join("") + `</tbody></table>`
      : `<p class="muted">No notifications yet.</p>`;
  } catch (e) { showToast(e.message, "error"); }
}

async function cancelReq(id) {
  try {
    await api(`/api/requests/${id}/cancel`, { method: "POST", body: JSON.stringify({ reason: "Cancelled via UI" }) });
    showToast(`Request #${id} cancelled.`, "ok");
    loadMyRequests();
  } catch (e) { showToast(e.message, "error"); }
}

async function loadApprovals() {
  try {
    const data = await api("/api/approvals/pending");
    document.getElementById("pendingClubBox").innerHTML = data.requests.length
      ? `<table><thead><tr><th>Code</th><th>Section</th><th>Date / Shift</th><th>Actions</th></tr></thead><tbody>` +
        data.requests.map(r => `<tr><td>${esc(r.request_code)}</td><td>${esc(r.course_section_id)}</td><td>${esc(r.usage_date)} ${esc(r.shift)}</td><td class="actions-row"><button class="btn btn-primary btn-sm" onclick="decideClub(${r.request_id}, 'APPROVE')">Approve</button><button class="btn btn-danger btn-sm" onclick="decideClub(${r.request_id}, 'REJECT')">Reject</button></td></tr>`).join("") + `</tbody></table>`
      : `<p class="muted">No pending Club / Youth Union requests.</p>`;

    document.getElementById("pendingPlansBox").innerHTML = data.annual_plans.length
      ? `<table><thead><tr><th>Code</th><th>Year</th><th>Title</th><th>Overdue?</th><th>Actions</th></tr></thead><tbody>` +
        data.annual_plans.map(p => `<tr><td>${esc(p.plan_code)}</td><td>${p.academic_year}</td><td>${esc(p.title)}</td><td>${p.is_overdue_dec ? '<span class="badge urgent">Past Dec</span>' : 'On Time'}</td><td class="actions-row"><button class="btn btn-primary btn-sm" onclick="decidePlan(${p.plan_id}, 'APPROVE', ${p.is_overdue_dec})">Approve</button><button class="btn btn-danger btn-sm" onclick="decidePlan(${p.plan_id}, 'REJECT', false)">Reject</button></td></tr>`).join("") + `</tbody></table>`
      : `<p class="muted">No pending QT.13.01 annual plans.</p>`;
  } catch (e) { showToast(e.message, "error"); }
}

async function decideClub(id, decision) {
  const reason = decision === "REJECT" ? (prompt("Mandatory rejection reason (UC-09):") || "") : "Approved by Youth Union";
  try {
    await api(`/api/approvals/requests/${id}/decision`, { method: "POST", body: JSON.stringify({ decision, reason }) });
    showToast(`Decision '${decision}' saved.`, "ok");
    loadApprovals();
  } catch (e) { showToast(e.message, "error"); }
}

async function decidePlan(id, decision, overdue) {
  const reason = decision === "REJECT" ? (prompt("Mandatory rejection reason (BR-03):") || "") : "";
  const overdue_justification = (decision === "APPROVE" && overdue) ? (prompt("Plan is past December cutoff (BR-02). Enter exception justification:") || "") : null;
  try {
    await api(`/api/approvals/annual-plans/${id}/decision`, { method: "POST", body: JSON.stringify({ decision, reason, overdue_justification }) });
    showToast(`Annual plan ${decision} completed.`, "ok");
    loadApprovals();
  } catch (e) { showToast(e.message, "error"); }
}

async function loadScheduling() {
  try {
    const [queue, allocs, rooms] = await Promise.all([
      api("/api/scheduling/queue"),
      api("/api/scheduling/allocations"),
      api("/api/admin/rooms"),
    ]);
    ALL_ROOMS = rooms;
    const roomOpts = rooms.filter(r => r.room_status === "ACTIVE").map(r => `<option value="${r.room_id}">${r.room_name} (${r.campus}, ${r.capacity})</option>`).join("");
    document.getElementById("schedulingQueueBox").innerHTML = queue.length
      ? `<table><thead><tr><th>Code</th><th>Urgent</th><th>Section</th><th>Date / Shift</th><th>Room Pick</th><th>Actions</th></tr></thead><tbody>` +
        queue.map(r => `<tr><td>${esc(r.request_code)}<div class="muted">${esc(r.channel)}</div></td><td>${r.is_urgent ? '<span class="badge urgent">URGENT</span>' : 'Std'}</td><td>${esc(r.course_section_id)}<div class="muted">Min ${r.min_capacity} seats</div></td><td>${esc(r.usage_date)} ${esc(r.shift)} (${r.num_days}d)</td><td><select id="pickRoom-${r.request_id}">${roomOpts}</select></td><td class="actions-row"><button class="btn btn-secondary btn-sm" onclick="runConflictCheck(${r.request_id})">Check</button><button class="btn btn-primary btn-sm" onclick="allocateRoom(${r.request_id})">Allocate</button><button class="btn btn-warn btn-sm" onclick="returnRevision(${r.request_id})">Revise</button></td></tr>`).join("") + `</tbody></table>`
      : `<p class="muted">Scheduling queue is clear.</p>`;

    document.getElementById("activeAllocationsBox").innerHTML = allocs.length
      ? `<table><thead><tr><th>Alloc #</th><th>Req #</th><th>Room</th><th>Date / Shift</th><th>Status</th><th>Actions</th></tr></thead><tbody>` +
        allocs.map(a => `<tr><td>${a.allocation_id}</td><td>${a.request_id}</td><td>Room #${a.room_id}</td><td>${esc(a.alloc_date)} ${esc(a.usage_shift)}</td><td><span class="badge free">${esc(a.alloc_status)}</span></td><td class="actions-row"><button class="btn btn-warn btn-sm" onclick="swapAlloc(${a.allocation_id})">Swap</button><button class="btn btn-danger btn-sm" onclick="revokeAlloc(${a.allocation_id})">Revoke</button></td></tr>`).join("") + `</tbody></table>`
      : `<p class="muted">No active allocations yet.</p>`;
  } catch (e) { showToast(e.message, "error"); }
}

async function runConflictCheck(reqId) {
  const roomId = Number(document.getElementById(`pickRoom-${reqId}`).value);
  try {
    const res = await api(`/api/scheduling/requests/${reqId}/conflict-check`, { method: "POST", body: JSON.stringify({ room_id: roomId }) });
    const box = document.getElementById("conflictResultBox");
    if (!res.has_conflict) {
      box.innerHTML = `<div class="alert alert-ok">No conflicts detected for Req #${reqId} in Room #${roomId}. Ready to allocate atomically!</div>`;
    } else {
      box.innerHTML = `<div class="alert alert-danger"><b>Conflict Detected (UC-11):</b> ${esc(res.conflict_reasons.join(" | "))}<br><b>Suggested alternatives:</b> ${res.suggested_alternatives.map(a => `${a.room_name} (${a.usage_shift})`).join(", ")}</div>`;
    }
  } catch (e) { showToast(e.message, "error"); }
}

async function allocateRoom(reqId) {
  const roomId = Number(document.getElementById(`pickRoom-${reqId}`).value);
  try {
    await api(`/api/scheduling/requests/${reqId}/allocate`, { method: "POST", body: JSON.stringify({ room_id: roomId }) });
    showToast(`Req #${reqId} allocated atomically to Room #${roomId} & published!`, "ok");
    document.getElementById("conflictResultBox").innerHTML = "";
    loadScheduling();
  } catch (e) { showToast(e.message, "error"); }
}

async function returnRevision(reqId) {
  const note = prompt("Revision instructions (BR-05):");
  if (!note) return;
  try {
    await api(`/api/scheduling/requests/${reqId}/revision`, { method: "POST", body: JSON.stringify({ note }) });
    showToast(`Req #${reqId} returned for revision.`, "ok");
    loadScheduling();
  } catch (e) { showToast(e.message, "error"); }
}

async function swapAlloc(allocId) {
  const newRoomId = Number(prompt("Enter replacement Room ID (active):"));
  if (!newRoomId) return;
  const reason = prompt("Reason for swap (UC-13):", "Equipment fault swap") || "Swap";
  try {
    await api(`/api/scheduling/allocations/${allocId}/swap`, { method: "POST", body: JSON.stringify({ new_room_id: newRoomId, reason }) });
    showToast(`Allocation #${allocId} swapped to Room #${newRoomId}.`, "ok");
    loadScheduling();
  } catch (e) { showToast(e.message, "error"); }
}

async function revokeAlloc(allocId) {
  const reason = prompt("Reason for revocation:", "Urgent institutional event") || "Revoked";
  try {
    await api(`/api/scheduling/allocations/${allocId}/revoke`, { method: "POST", body: JSON.stringify({ reason }) });
    showToast(`Allocation #${allocId} revoked and slot released.`, "ok");
    loadScheduling();
  } catch (e) { showToast(e.message, "error"); }
}

async function loadHandover() {
  try {
    const [rows, rooms] = await Promise.all([api("/api/handover/schedule"), api("/api/admin/rooms")]);
    document.getElementById("handoverBox").innerHTML = rows.length
      ? `<table><thead><tr><th>Alloc #</th><th>Room</th><th>Date / Shift</th><th>Equipment</th><th>Status</th><th>Actions</th></tr></thead><tbody>` +
        rows.map(r => `<tr><td>${r.allocation_id}</td><td><b>${esc(r.room_name)}</b> (${esc(r.campus)})</td><td>${esc(r.alloc_date)} ${esc(r.shift_label)}</td><td>${esc(r.equipment.join(", "))}</td><td><span class="badge info">${esc(r.alloc_status)}</span></td><td class="actions-row"><button class="btn btn-secondary btn-sm" onclick="handoverAction(${r.allocation_id}, 'ready')">Ready</button><button class="btn btn-primary btn-sm" onclick="handoverAction(${r.allocation_id}, 'checkin')">Check-in</button><button class="btn btn-warn btn-sm" onclick="handoverAction(${r.allocation_id}, 'complete')">Return</button><button class="btn btn-danger btn-sm" onclick="handoverAction(${r.allocation_id}, 'noshow')">No-Show</button></td></tr>`).join("") + `</tbody></table>`
      : `<p class="muted">No active room openings scheduled.</p>`;

    document.getElementById("maintenanceRoomsBox").innerHTML = `<table><thead><tr><th>Room</th><th>Campus</th><th>Status</th><th>Action</th></tr></thead><tbody>` +
      rooms.map(r => `<tr><td>${esc(r.room_name)}</td><td>${esc(r.campus)}</td><td><span class="badge ${r.room_status === 'ACTIVE' ? 'free' : 'maint'}">${esc(r.room_status)}</span></td><td><button class="btn btn-sm ${r.room_status === 'ACTIVE' ? 'btn-danger' : 'btn-primary'}" onclick="toggleMaint(${r.room_id}, '${r.room_status === 'ACTIVE' ? 'UNDER_MAINTENANCE' : 'ACTIVE'}')">${r.room_status === 'ACTIVE' ? 'Lock Maintenance' : 'Restore Active'}</button></td></tr>`).join("") + `</tbody></table>`;
  } catch (e) { showToast(e.message, "error"); }
}

async function handoverAction(id, action) {
  try {
    const body = action === "ready" ? undefined : JSON.stringify({});
    await api(`/api/handover/allocations/${id}/${action}`, { method: "POST", body });
    showToast(`Action '${action}' applied to Allocation #${id}.`, "ok");
    loadHandover();
  } catch (e) { showToast(e.message, "error"); }
}

async function toggleMaint(roomId, room_status) {
  try {
    const res = await api(`/api/handover/rooms/${roomId}/maintenance`, { method: "POST", body: JSON.stringify({ room_status, reason: "Updated by P. CSVC" }) });
    showToast(`Room ${res.room_name} set to ${res.room_status}. Impacted: ${res.impacted_allocation_ids.length}`, "ok");
    loadHandover();
  } catch (e) { showToast(e.message, "error"); }
}

async function loadAdminAndAnalytics() {
  try {
    const [kpi, archives, rules, logs] = await Promise.all([
      api("/api/analytics/kpi"),
      api("/api/archives"),
      api("/api/admin/rules"),
      api("/api/audit-logs?limit=30"),
    ]);
    document.getElementById("kpiBox").innerHTML = [
      ["Total Requests", kpi.total_requests],
      ["Urgent (<3d)", `${kpi.urgent_requests} (${kpi.urgent_rate_pct}%)`],
      ["Allocated / Done", kpi.approved_or_completed_requests],
      ["Completed Shifts", kpi.completed_shifts],
      ["No-Shows", `${kpi.noshow_shifts} (${kpi.noshow_rate_pct}%)`],
      ["Sealed Archives", kpi.archive_count],
    ].map(([l, v]) => `<div class="kpi-card"><div class="num">${v}</div><div class="lbl">${l}</div></div>`).join("");

    document.getElementById("archivesBox").innerHTML = archives.length
      ? `<table><thead><tr><th>Archive Code</th><th>Retain Until</th><th>Location</th><th>Action</th></tr></thead><tbody>` +
        archives.map(a => `<tr><td>${esc(a.archive_code)}</td><td>${esc(a.retain_until.slice(0, 10))}</td><td>${esc(a.storage_location)}</td><td><button class="btn btn-danger btn-sm" onclick="tryDeleteArchive(${a.archive_id})">Test Delete (BR-08)</button></td></tr>`).join("") + `</tbody></table>`
      : `<p class="muted">No sealed archives yet. Complete or cancel requests, then click Seal Closed Requests.</p>`;

    document.getElementById("rulesBox").innerHTML = `<table><thead><tr><th>Config Key</th><th>Value</th></tr></thead><tbody>` +
      Object.entries(rules).map(([k, v]) => `<tr><td><code>${esc(k)}</code></td><td>${esc(v)}</td></tr>`).join("") + `</tbody></table>`;

    document.getElementById("auditBox").innerHTML = `<table><thead><tr><th>Time</th><th>Action</th><th>Transition</th><th>Details</th></tr></thead><tbody>` +
      logs.map(l => `<tr><td>${esc(l.timestamp)}</td><td><b>${esc(l.action)}</b></td><td>${esc(l.old_status || "-")} → ${esc(l.new_status || "-")}</td><td>${esc(l.details)}</td></tr>`).join("") + `</tbody></table>`;
  } catch (e) { showToast(e.message, "error"); }
}

async function sealClosedArchive() {
  try {
    const res = await api("/api/archives/seal", { method: "POST", body: JSON.stringify({}) });
    showToast(`Sealed archive ${res.archive_code} until ${res.retain_until.slice(0, 10)}!`, "ok");
    loadAdminAndAnalytics();
  } catch (e) { showToast(e.message, "error"); }
}

async function tryDeleteArchive(id) {
  try {
    await api(`/api/archives/${id}`, { method: "DELETE" });
    showToast("Archive deleted.", "ok");
    loadAdminAndAnalytics();
  } catch (e) { showToast(e.message, "error"); }
}

async function bootstrap() {
  document.getElementById("availDate").value = futureDateISO(5);
  document.getElementById("reqDate").value = futureDateISO(5);
  document.getElementById("planDate").value = futureDateISO(30);
  toggleMakeupFields();
  if (TOKEN) {
    try {
      CURRENT_USER = await api("/api/auth/me");
      ALL_ROOMS = await api("/api/admin/rooms");
    } catch (_) {
      TOKEN = "";
      localStorage.removeItem("qt13_token");
    }
  }
  updateAuthUI();
  loadPublicSchedule();
}

bootstrap();
