/* Campus Rooms — Clean Enterprise UI (Zero prompt/alert, role-aware sidebar) */

const state = {
  token: localStorage.getItem("qt13_token") || "",
  user: null,
  activeView: "availability",
  rooms: [],
  notifications: [],
  pubCampus: "",
  availCampus: "",
  myReqFilter: "all",
  schedTab: "queue",
  handoverTab: "openings",
  reportsTab: "overview",
  pendingApprovalsCount: 0,
  pendingQueueCount: 0,
  modalSubmitHandler: null,
};

/* ---------- Human Label Maps ---------- */
const ROLE_LABELS = {
  LECTURER_STAFF: "Lecturer / Staff",
  STUDENT_CLUB: "Student / Club Rep",
  UNIT_LEADER: "Unit Leader",
  YOUTH_UNION: "Youth Union",
  KHDT_KT_OFFICER: "Scheduling Officer",
  CSVC_STAFF: "Facility Staff",
  SYSTEM_ADMIN: "System Administrator",
};

const CAMPUS_LABELS = {
  "CS-A": "Campus A",
  "CS-B": "Campus B",
  "CS-N": "Campus N",
};

function campusLabel(code) {
  return CAMPUS_LABELS[code] || code || "";
}

const CHANNEL_LABELS = {
  ONLINE_MAKEUP: "Make-up lecture",
  ONLINE_EVENT: "Department event",
  ANNUAL_PLAN_QT1301: "Annual plan",
  CLUB_YOUTH_UNION: "Club activity",
};

const ROOM_TYPE_LABELS = {
  LECTURE_HALL: "Lecture Hall",
  COMPUTER_LAB: "Computer Lab",
  SEMINAR_ROOM: "Seminar Room",
};

const SHIFT_LABELS = {
  SHIFT_1: "Morning 1 · 07:00–09:30",
  SHIFT_2: "Morning 2 · 09:40–12:10",
  SHIFT_3: "Afternoon 1 · 13:00–15:30",
  SHIFT_4: "Afternoon 2 · 15:40–18:10",
  SHIFT_5: "Evening · 18:20–20:50",
};

const SHIFT_SHORT = {
  SHIFT_1: "07:00–09:30",
  SHIFT_2: "09:40–12:10",
  SHIFT_3: "13:00–15:30",
  SHIFT_4: "15:40–18:10",
  SHIFT_5: "18:20–20:50",
};

const STATUS_META = {
  PENDING_UNIT_APPROVAL: { label: "Awaiting unit approval", cls: "status-amber" },
  PENDING_KHDT_INTAKE: { label: "Awaiting scheduling", cls: "status-amber" },
  REVISION_REQUESTED: { label: "Needs revision", cls: "status-amber" },
  UNIT_REJECTED: { label: "Declined by unit", cls: "status-red" },
  NOT_APPROVED: { label: "Declined", cls: "status-red" },
  ROOM_ALLOCATED: { label: "Confirmed", cls: "status-green" },
  CONFIRMED: { label: "Confirmed", cls: "status-green" },
  READY_FOR_HANDOVER: { label: "Ready for handover", cls: "status-blue" },
  IN_USE: { label: "In use", cls: "status-blue" },
  COMPLETED: { label: "Completed", cls: "status-green" },
  NO_SHOW: { label: "No-show", cls: "status-red" },
  NO_SHOW_RELEASED: { label: "No-show (released)", cls: "status-red" },
  CANCELLED_REVOKED: { label: "Cancelled", cls: "status-slate" },
  EXPIRED: { label: "Expired", cls: "status-slate" },
  ARCHIVED: { label: "Archived", cls: "status-slate" },
  ACTIVE: { label: "Active", cls: "status-green" },
  UNDER_MAINTENANCE: { label: "Maintenance", cls: "status-red" },
};

const RULE_META = {
  lead_time_working_days: {
    label: "Standard notice period (working days)",
    hint: "Requests submitted closer than this are flagged as urgent.",
    type: "number",
  },
  annual_plan_cutoff_month: {
    label: "Annual plan cutoff month (1–12)",
    hint: "Plans for the next year submitted in or after this month require a late note.",
    type: "number",
  },
  checkin_window_before_min: {
    label: "Early check-in limit (minutes before shift)",
    hint: "How early facility staff may check in a group.",
    type: "number",
  },
  checkin_window_after_min: {
    label: "No-show grace window (minutes after start)",
    hint: "After this limit, unclaimed rooms can be released.",
    type: "number",
  },
  archive_retention_days: {
    label: "Archive retention lock (days)",
    hint: "Minimum days sealed dossiers are protected from deletion.",
    type: "number",
  },
  urgent_officer_email: {
    label: "Urgent contact email",
    hint: "Shown to requesters submitting urgent bookings.",
    type: "email",
  },
  urgent_officer_phone: {
    label: "Urgent contact phone",
    hint: "Shown to requesters submitting urgent bookings.",
    type: "text",
  },
  public_holidays_json: {
    label: "Public holidays (JSON ISO dates)",
    hint: "Excluded when counting working days, e.g. [\"2026-01-01\"].",
    type: "text",
  },
};

/* ---------- Minimal Stroke Icons ---------- */
const ICONS = {
  calendar: `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round"><rect x="3" y="4" width="18" height="18" rx="2"/><path d="M16 2v4M8 2v4M3 10h18"/></svg>`,
  grid: `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round"><rect x="3" y="3" width="7" height="7" rx="1"/><rect x="14" y="3" width="7" height="7" rx="1"/><rect x="3" y="14" width="7" height="7" rx="1"/><rect x="14" y="14" width="7" height="7" rx="1"/></svg>`,
  plus: `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round"><path d="M12 5v14M5 12h14"/></svg>`,
  file: `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round"><path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"/><path d="M14 2v6h6M8 13h8M8 17h5"/></svg>`,
  check: `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="9"/><path d="m9 12 2 2 4-4"/></svg>`,
  layers: `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round"><path d="m12 2 10 5-10 5L2 7z"/><path d="m2 17 10 5 10-5M2 12l10 5 10-5"/></svg>`,
  key: `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round"><circle cx="7.5" cy="15.5" r="4.5"/><path d="m21 2-9.6 9.6M15.5 7.5l3 3"/></svg>`,
  chart: `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round"><path d="M3 3v18h18M7 16v-4M12 16V8M17 16v-6"/></svg>`,
  bell: `<svg width="17" height="17" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round"><path d="M18 8a6 6 0 0 0-12 0c0 7-3 9-3 9h18s-3-2-3-9"/><path d="M13.73 21a2 2 0 0 1-3.46 0"/></svg>`,
  inbox: `<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M22 12h-6l-2 3h-4l-2-3H2"/><path d="M5.45 5.11 2 12v6a2 2 0 0 0 2 2h16a2 2 0 0 0 2-2v-6l-3.45-6.89A2 2 0 0 0 16.76 4H7.24a2 2 0 0 0-1.79 1.11z"/></svg>`,
};

const NAV_CONFIG = [
  { id: "availability", group: "General", label: "Room Availability", title: "Room Availability", icon: "grid", roles: null },
  { id: "schedule", group: "General", label: "Public Schedule", title: "Public Schedule", icon: "calendar", roles: null },
  { id: "book", group: "Requests", label: "Book a Room", title: "Book a Room", icon: "plus", roles: ["LECTURER_STAFF", "STUDENT_CLUB", "UNIT_LEADER", "KHDT_KT_OFFICER", "SYSTEM_ADMIN"] },
  { id: "requests", group: "Requests", label: "My Requests", title: "My Requests", icon: "file", roles: ["LECTURER_STAFF", "STUDENT_CLUB", "UNIT_LEADER", "YOUTH_UNION", "KHDT_KT_OFFICER", "CSVC_STAFF", "SYSTEM_ADMIN"] },
  { id: "approvals", group: "Operations", label: "Approvals", title: "Pending Approvals", icon: "check", roles: ["UNIT_LEADER", "YOUTH_UNION", "SYSTEM_ADMIN"], badgeKey: "pendingApprovalsCount" },
  { id: "scheduling", group: "Operations", label: "Scheduling", title: "Scheduling Queue", icon: "layers", roles: ["KHDT_KT_OFFICER", "SYSTEM_ADMIN"], badgeKey: "pendingQueueCount" },
  { id: "handover", group: "Operations", label: "Facility Handover", title: "Facility Handover", icon: "key", roles: ["CSVC_STAFF", "KHDT_KT_OFFICER", "SYSTEM_ADMIN"] },
  { id: "reports", group: "Administration", label: "Reports & Settings", title: "Reports & Settings", icon: "chart", roles: ["KHDT_KT_OFFICER", "SYSTEM_ADMIN"] },
];

/* ---------- Utilities ---------- */
function esc(v) {
  return String(v ?? "").replace(/[&<>"']/g, (c) => (
    { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]
  ));
}

function isoOffset(daysAhead) {
  const d = new Date();
  d.setDate(d.getDate() + daysAhead);
  const y = d.getFullYear();
  const m = String(d.getMonth() + 1).padStart(2, "0");
  const day = String(d.getDate()).padStart(2, "0");
  return `${y}-${m}-${day}`;
}

function formatDate(iso) {
  if (!iso) return "—";
  const d = new Date(iso.length === 10 ? `${iso}T00:00:00` : iso);
  if (Number.isNaN(d.getTime())) return iso;
  return d.toLocaleDateString("en-US", { month: "short", day: "numeric", year: "numeric" });
}

function formatDateTime(iso) {
  if (!iso) return "—";
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return iso;
  const datePart = d.toLocaleDateString("en-US", { month: "short", day: "numeric", year: "numeric" });
  const timePart = d.toLocaleTimeString("en-US", { hour: "2-digit", minute: "2-digit", hour12: false });
  return `${datePart} · ${timePart}`;
}

function initials(name) {
  if (!name) return "G";
  const clean = name.replace(/\(.*?\)/g, "").trim();
  const parts = clean.split(/\s+/).filter(Boolean);
  if (parts.length === 1) return parts[0].slice(0, 2).toUpperCase();
  return (parts[0][0] + parts[parts.length - 1][0]).toUpperCase();
}

function statusBadge(code) {
  const meta = STATUS_META[code] || { label: String(code || "").replace(/_/g, " "), cls: "status-slate" };
  return `<span class="status-pill ${meta.cls}">${esc(meta.label)}</span>`;
}

function emptyState(title, text, actionHtml = "") {
  return `
    <div class="empty-state">
      <div class="empty-icon">${ICONS.inbox}</div>
      <p class="empty-title">${esc(title)}</p>
      <p class="empty-text">${esc(text)}</p>
      ${actionHtml}
    </div>`;
}

function showToast(msg, type = "") {
  const stack = document.getElementById("toastStack");
  const el = document.createElement("div");
  el.className = `toast ${type}`;
  el.textContent = msg;
  stack.appendChild(el);
  setTimeout(() => {
    el.style.opacity = "0";
    el.style.transition = "opacity 0.2s ease";
    setTimeout(() => el.remove(), 220);
  }, 3800);
}

async function api(path, options = {}) {
  const headers = { "Content-Type": "application/json", ...(options.headers || {}) };
  if (state.token) headers.Authorization = `Bearer ${state.token}`;
  const res = await fetch(path, { ...options, headers });
  const data = await res.json().catch(() => ({}));
  if (!res.ok) {
    let msg = data.message || data.detail || `Request failed (HTTP ${res.status})`;
    if (data.details && typeof data.details === "object" && Object.keys(data.details).length) {
      const vals = Object.values(data.details).filter((v) => typeof v === "string");
      if (vals.length) msg = vals.join(" ");
    }
    const err = new Error(msg);
    err.status = res.status;
    err.payload = data;
    throw err;
  }
  return data;
}

/* ---------- Modal & Drawer ---------- */
function openModal({ title, bodyHtml, footHtml = "", large = false, onSubmit = null }) {
  const box = document.getElementById("modalBox");
  box.classList.toggle("modal-lg", large);
  document.getElementById("modalTitle").textContent = title;
  document.getElementById("modalBody").innerHTML = bodyHtml;
  document.getElementById("modalFoot").innerHTML = footHtml;
  state.modalSubmitHandler = onSubmit;
  document.getElementById("modalOverlay").classList.remove("hidden");
  const focusable = box.querySelector("input, select, textarea");
  if (focusable) setTimeout(() => focusable.focus(), 40);
}

function closeModal() {
  document.getElementById("modalOverlay").classList.add("hidden");
  state.modalSubmitHandler = null;
}

function toggleSidebar(open) {
  document.getElementById("sidebar").classList.toggle("open", open);
  document.getElementById("sidebarScrim").classList.toggle("open", open);
}

async function openDrawer() {
  document.getElementById("drawerOverlay").classList.remove("hidden");
  await loadNotifications();
  renderDrawerNotifications();
}

function closeDrawer() {
  document.getElementById("drawerOverlay").classList.add("hidden");
}

document.addEventListener("keydown", (e) => {
  if (e.key === "Escape") {
    closeModal();
    closeDrawer();
    toggleSidebar(false);
  }
});

/* ---------- Navigation & Shell Rendering ---------- */
function visibleNavItems() {
  return NAV_CONFIG.filter(
    (item) => !item.roles || (state.user && item.roles.includes(state.user.role))
  );
}

function renderSidebar() {
  const nav = document.getElementById("sidebarNav");
  const items = visibleNavItems();
  let html = "";
  let currentGroup = "";
  for (const item of items) {
    if (item.group !== currentGroup) {
      currentGroup = item.group;
      html += `<div class="nav-section-label">${esc(item.group)}</div>`;
    }
    const badgeCount = item.badgeKey ? state[item.badgeKey] || 0 : 0;
    const badgeHtml = badgeCount > 0 ? `<span class="nav-badge">${badgeCount}</span>` : "";
    html += `
      <button class="nav-item ${item.id === state.activeView ? "active" : ""}" onclick="navigate('${item.id}')">
        ${ICONS[item.icon]}
        <span>${esc(item.label)}</span>
        ${badgeHtml}
      </button>`;
  }
  nav.innerHTML = html;

  const userCard = document.getElementById("sidebarUserCard");
  const authBtn = document.getElementById("footerAuthBtn");
  const switcher = document.getElementById("demoSwitcher");
  if (state.user) {
    const friendlyName = state.user.full_name.replace(/\s*\(.*?\)\s*$/, "");
    userCard.innerHTML = `
      <div class="avatar accent">${esc(initials(friendlyName))}</div>
      <div class="user-meta">
        <div class="user-name">${esc(friendlyName)}</div>
        <div class="user-role">${esc(ROLE_LABELS[state.user.role] || state.user.role)}</div>
      </div>`;
    authBtn.textContent = "Sign out";
    switcher.value = state.user.username;
  } else {
    userCard.innerHTML = `
      <div class="avatar">G</div>
      <div class="user-meta">
        <div class="user-name">Guest Visitor</div>
        <div class="user-role">Public schedule access</div>
      </div>`;
    authBtn.textContent = "Sign in";
    switcher.value = "";
  }
}

function renderTopbar() {
  const item = NAV_CONFIG.find((n) => n.id === state.activeView) || NAV_CONFIG[0];
  document.getElementById("pageTitle").textContent = item.title;

  const right = document.getElementById("topbarRight");
  const unread = state.notifications.filter((n) => !n.is_read).length;
  const canBook =
    state.user &&
    ["LECTURER_STAFF", "STUDENT_CLUB", "UNIT_LEADER", "KHDT_KT_OFFICER", "SYSTEM_ADMIN"].includes(
      state.user.role
    );

  let html = "";
  if (canBook && state.activeView !== "book") {
    html += `<button class="btn btn-primary btn-sm" onclick="navigate('book')">+ Book a room</button>`;
  }
  if (state.user) {
    html += `
      <button class="icon-btn" onclick="openDrawer()" aria-label="Notifications" title="Notifications">
        ${ICONS.bell}
        ${unread > 0 ? `<span class="bell-dot">${unread > 9 ? "9+" : unread}</span>` : ""}
      </button>`;
  } else {
    html += `<button class="btn btn-primary btn-sm" onclick="openLoginModal()">Sign in</button>`;
  }
  right.innerHTML = html;
}

function navigate(viewId) {
  const allowed = visibleNavItems();
  if (!allowed.some((i) => i.id === viewId)) viewId = allowed[0].id;
  state.activeView = viewId;
  toggleSidebar(false);

  document.querySelectorAll(".view").forEach((el) => {
    el.classList.toggle("hidden", el.id !== `view-${viewId}`);
  });
  renderSidebar();
  renderTopbar();

  if (viewId === "schedule") loadPublicSchedule();
  if (viewId === "availability") loadAvailability();
  if (viewId === "book") {
    setupBookView();
    previewLeadTime();
  }
  if (viewId === "requests") loadMyRequests();
  if (viewId === "approvals") loadApprovals();
  if (viewId === "scheduling") loadScheduling();
  if (viewId === "handover") loadHandover();
  if (viewId === "reports") loadReports();
}

/* ---------- Auth ---------- */
function handleFooterAuth() {
  if (state.user) handleLogout();
  else openLoginModal();
}

function openLoginModal() {
  openModal({
    title: "Sign in to Campus Rooms",
    bodyHtml: `
      <form id="loginModalForm" onsubmit="submitLoginModal(event)">
        <div class="field">
          <label for="mLoginUser">Username</label>
          <input id="mLoginUser" type="text" required value="lecturer1" />
        </div>
        <div class="field">
          <label for="mLoginPass">Password</label>
          <input id="mLoginPass" type="password" required value="Demo@1234" />
        </div>
        <div id="loginModalErr" class="callout callout-danger hidden"></div>
        <p class="field-hint">Demo accounts all share password <code>Demo@1234</code>.</p>
      </form>`,
    footHtml: `
      <button class="btn btn-secondary" onclick="closeModal()">Cancel</button>
      <button class="btn btn-primary" onclick="document.getElementById('loginModalForm').requestSubmit()">Sign in</button>`,
  });
}

async function submitLoginModal(ev) {
  ev.preventDefault();
  const username = document.getElementById("mLoginUser").value.trim();
  const password = document.getElementById("mLoginPass").value;
  try {
    await performLogin(username, password);
    closeModal();
  } catch (err) {
    const box = document.getElementById("loginModalErr");
    box.textContent = err.message;
    box.classList.remove("hidden");
  }
}

async function handleDemoSwitch(username) {
  if (!username) return;
  try {
    await performLogin(username, "Demo@1234");
  } catch (err) {
    showToast(err.message, "error");
  }
}

async function performLogin(username, password) {
  const res = await api("/api/auth/login", {
    method: "POST",
    body: JSON.stringify({ username, password }),
  });
  state.token = res.access_token;
  state.user = res.user;
  localStorage.setItem("qt13_token", state.token);
  await hydrateUserData();
  showToast(`Signed in as ${ROLE_LABELS[state.user.role] || state.user.role}`, "ok");

  const landing = {
    KHDT_KT_OFFICER: "scheduling",
    CSVC_STAFF: "handover",
    UNIT_LEADER: "approvals",
    YOUTH_UNION: "approvals",
    SYSTEM_ADMIN: "reports",
  }[state.user.role] || "availability";
  navigate(landing);
}

function handleLogout() {
  state.token = "";
  state.user = null;
  state.notifications = [];
  state.pendingApprovalsCount = 0;
  state.pendingQueueCount = 0;
  localStorage.removeItem("qt13_token");
  navigate("schedule");
  showToast("Signed out.");
}

async function hydrateUserData() {
  if (!state.user) return;
  const tasks = [
    api("/api/admin/rooms").then((r) => { state.rooms = r; }).catch(() => {}),
    loadNotifications(),
  ];
  if (["UNIT_LEADER", "YOUTH_UNION", "SYSTEM_ADMIN"].includes(state.user.role)) {
    tasks.push(
      api("/api/approvals/pending")
        .then((d) => { state.pendingApprovalsCount = d.requests.length + d.annual_plans.length; })
        .catch(() => {})
    );
  }
  if (["KHDT_KT_OFFICER", "SYSTEM_ADMIN"].includes(state.user.role)) {
    tasks.push(
      api("/api/scheduling/queue")
        .then((q) => { state.pendingQueueCount = q.length; })
        .catch(() => {})
    );
  }
  await Promise.all(tasks);
}

async function loadNotifications() {
  if (!state.user) return;
  try {
    state.notifications = await api("/api/notifications");
    renderTopbar();
  } catch (_) {}
}

function renderDrawerNotifications() {
  const body = document.getElementById("drawerBody");
  if (!state.notifications.length) {
    body.innerHTML = emptyState("All caught up", "You have no notifications yet.");
    return;
  }
  body.innerHTML = state.notifications
    .map(
      (n) => `
      <div class="notif-item ${n.is_read ? "" : "unread"}">
        <div class="notif-head">
          <div class="notif-subject">${esc(n.subject)}</div>
          <span class="chip">${n.channel === "UEH_EMAIL" ? "Email" : "Portal"}</span>
        </div>
        <div class="notif-body">${esc(n.body)}</div>
        <div class="notif-meta">
          <span>${esc(formatDateTime(n.sent_at))}</span>
          <span>${n.is_read ? "Read" : "New"}</span>
        </div>
      </div>`
    )
    .join("");
}

async function markAllRead() {
  if (!state.user) return;
  try {
    await api("/api/notifications/read-all", { method: "POST" });
    state.notifications.forEach((n) => { n.is_read = true; });
    renderDrawerNotifications();
    renderTopbar();
    showToast("All notifications marked as read.", "ok");
  } catch (err) {
    showToast(err.message, "error");
  }
}

/* ---------- Campus Pill Helper ---------- */
function renderCampusPills(containerId, activeCampus, onSelectFnName) {
  const campuses = [
    ["", "All campuses"],
    ["CS-A", "Campus A"],
    ["CS-B", "Campus B"],
    ["CS-N", "Campus N"],
  ];
  document.getElementById(containerId).innerHTML = campuses
    .map(
      ([val, label]) =>
        `<button class="pill-btn ${activeCampus === val ? "active" : ""}" onclick="${onSelectFnName}('${val}')">${label}</button>`
    )
    .join("");
}

/* ---------- 1. Public Schedule ---------- */
function setPubCampus(val) {
  state.pubCampus = val;
  renderCampusPills("pubCampusPills", state.pubCampus, "setPubCampus");
  loadPublicSchedule();
}

function clearPublicDate() {
  document.getElementById("pubDate").value = "";
  loadPublicSchedule();
}

async function loadPublicSchedule() {
  renderCampusPills("pubCampusPills", state.pubCampus, "setPubCampus");
  const dateVal = document.getElementById("pubDate").value;
  const qs = new URLSearchParams();
  if (dateVal) qs.set("target_date", dateVal);
  if (state.pubCampus) qs.set("campus", state.pubCampus);
  try {
    const rows = await api(`/api/public/schedule${qs.toString() ? `?${qs}` : ""}`);
    const box = document.getElementById("publicScheduleContent");
    if (!rows.length) {
      box.innerHTML = emptyState(
        "No published bookings",
        "Confirmed classroom and lab allocations will appear here once approved."
      );
      return;
    }
    box.innerHTML = `
      <div class="table-wrap">
        <table>
          <thead><tr><th>Date</th><th>Shift</th><th>Room</th><th>Class / Event</th><th>Status</th></tr></thead>
          <tbody>
            ${rows
              .map(
                (r) => `
              <tr>
                <td><div class="cell-primary">${esc(formatDate(r.alloc_date))}</div></td>
                <td><div>${esc(r.shift_label)}</div><div class="cell-sub">${esc(ROOM_TYPE_LABELS[r.room_type] || r.room_type)}</div></td>
                <td><div class="cell-primary">${esc(r.room_name)}</div><div class="cell-sub">${esc(campusLabel(r.campus))}</div></td>
                <td><div class="cell-primary">${esc(r.course_section_id)}</div><div class="cell-sub">${esc(r.request_code)}</div></td>
                <td>${statusBadge(r.alloc_status)}</td>
              </tr>`
              )
              .join("")}
          </tbody>
        </table>
      </div>`;
  } catch (err) {
    showToast(err.message, "error");
  }
}

/* ---------- 2. Room Availability ---------- */
function setAvailCampus(val) {
  state.availCampus = val;
  renderCampusPills("availCampusPills", state.availCampus, "setAvailCampus");
  loadAvailability();
}

function shiftAvailDate(delta) {
  const input = document.getElementById("availDate");
  const d = input.value ? new Date(`${input.value}T00:00:00`) : new Date();
  d.setDate(d.getDate() + delta);
  input.value = `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`;
  loadAvailability();
}

function setAvailToday() {
  document.getElementById("availDate").value = isoOffset(0);
  loadAvailability();
}

async function loadAvailability() {
  renderCampusPills("availCampusPills", state.availCampus, "setAvailCampus");
  const dateVal = document.getElementById("availDate").value || isoOffset(5);
  document.getElementById("availDate").value = dateVal;
  const type = document.getElementById("availType").value;
  const qs = new URLSearchParams({ usage_date: dateVal });
  if (state.availCampus) qs.set("campus", state.availCampus);
  if (type) qs.set("room_type", type);

  try {
    const rooms = await api(`/api/availability?${qs}`);
    const box = document.getElementById("availabilityContent");
    if (!rooms.length) {
      box.innerHTML = emptyState("No rooms match", "Try clearing your campus or room type filter.");
      return;
    }
    const shifts = rooms[0].slots.map((s) => s.shift);
    box.innerHTML = `
      <table>
        <thead>
          <tr>
            <th>Room</th>
            ${shifts.map((s) => `<th style="text-align:center;">${esc(SHIFT_SHORT[s] || s)}</th>`).join("")}
          </tr>
        </thead>
        <tbody>
          ${rooms
            .map(
              (r) => `
            <tr>
              <td style="min-width:190px;">
                <div class="cell-primary">${esc(r.room_name)} <span class="cell-sub" style="font-weight:400;">· ${esc(campusLabel(r.campus))}</span></div>
                <div class="cell-sub">${esc(ROOM_TYPE_LABELS[r.room_type] || r.room_type)} · ${r.capacity} seats</div>
              </td>
              ${r.slots
                .map((s) => {
                  if (s.status === "FREE") {
                    const click = `onclick="clickFreeSlot(${r.room_id}, '${esc(r.campus)}', '${esc(r.room_type)}', '${dateVal}', '${s.shift}')"`;
                    return `<td class="matrix-cell"><button class="slot-tile free" ${click}><span>Available</span><span class="slot-meta">Book slot</span></button></td>`;
                  }
                  if (s.status === "BOOKED_UIS") {
                    const code = s.detail.replace("UIS Core: ", "");
                    return `<td class="matrix-cell"><div class="slot-tile uis"><span>Class</span><span class="slot-meta" title="${esc(code)}">${esc(code)}</span></div></td>`;
                  }
                  if (s.status === "UNDER_MAINTENANCE") {
                    return `<td class="matrix-cell"><div class="slot-tile maint"><span>Maintenance</span><span class="slot-meta">Unavailable</span></div></td>`;
                  }
                  return `<td class="matrix-cell"><div class="slot-tile booked"><span>Booked</span><span class="slot-meta">Reserved</span></div></td>`;
                })
                .join("")}
            </tr>`
            )
            .join("")}
        </tbody>
      </table>`;
  } catch (err) {
    showToast(err.message, "error");
  }
}

function clickFreeSlot(roomId, campus, roomType, dateVal, shift) {
  if (!state.user) {
    showToast("Please sign in to book a room.", "");
    openLoginModal();
    return;
  }
  if (!["LECTURER_STAFF", "STUDENT_CLUB", "UNIT_LEADER", "KHDT_KT_OFFICER", "SYSTEM_ADMIN"].includes(state.user.role)) {
    showToast("Your role does not submit new room requests.", "error");
    return;
  }
  document.getElementById("reqCampus").value = campus;
  document.getElementById("reqType").value = roomType;
  document.getElementById("reqDate").value = dateVal;
  document.getElementById("reqShift").value = shift;
  refreshPreferredRoomOptions(roomId);
  navigate("book");
  switchBookMode("single");
  showToast(`Selected ${dateVal} · ${SHIFT_SHORT[shift] || shift}`, "ok");
}

/* ---------- 3. Book a Room ---------- */
function setupBookView() {
  const canAnnual =
    state.user &&
    ["LECTURER_STAFF", "UNIT_LEADER", "KHDT_KT_OFFICER", "SYSTEM_ADMIN"].includes(state.user.role);
  document.getElementById("annualPlanTabBtn").classList.toggle("hidden", !canAnnual);
  if (!canAnnual) switchBookMode("single");

  const channelSel = document.getElementById("reqChannel");
  if (state.user && state.user.role === "STUDENT_CLUB") {
    channelSel.value = "CLUB_YOUTH_UNION";
  }
  toggleMakeupFields();
  refreshPreferredRoomOptions();
}

function switchBookMode(mode) {
  const btns = document.querySelectorAll("#bookTypeSwitch .seg-btn");
  btns[0].classList.toggle("active", mode === "single");
  btns[1].classList.toggle("active", mode === "annual");
  document.getElementById("bookSinglePane").classList.toggle("hidden", mode !== "single");
  document.getElementById("bookAnnualPane").classList.toggle("hidden", mode !== "annual");
}

function refreshPreferredRoomOptions(preselectId = null) {
  const sel = document.getElementById("reqPrefRoom");
  const current = preselectId !== null ? String(preselectId) : sel.value;
  const campus = document.getElementById("reqCampus").value;
  const options = state.rooms.filter((r) => r.room_status === "ACTIVE" && (!campus || r.campus === campus));
  sel.innerHTML =
    `<option value="">No preference — let scheduling office assign</option>` +
    options
      .map(
        (r) =>
          `<option value="${r.room_id}">${esc(r.room_name)} · ${esc(ROOM_TYPE_LABELS[r.room_type] || r.room_type)} (${r.capacity} seats)</option>`
      )
      .join("");
  if (current) sel.value = current;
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
      banner.innerHTML = `<strong>Urgent request (${res.working_days} working day${res.working_days === 1 ? "" : "s"} notice)</strong><span>${esc(res.officer_contact)}</span>`;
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
    course_section_id: document.getElementById("reqSection").value.trim(),
    usage_date: document.getElementById("reqDate").value,
    shift: document.getElementById("reqShift").value,
    num_days: Number(document.getElementById("reqDays").value),
    min_capacity: Number(document.getElementById("reqCapacity").value),
    campus: document.getElementById("reqCampus").value,
    room_type: document.getElementById("reqType").value,
    preferred_room_id: document.getElementById("reqPrefRoom").value
      ? Number(document.getElementById("reqPrefRoom").value)
      : null,
    reason: document.getElementById("reqReason").value.trim(),
  };
  if (channel === "ONLINE_MAKEUP") {
    payload.missed_date = document.getElementById("reqMissedDate").value || null;
    payload.missed_shift = document.getElementById("reqMissedShift").value || null;
    payload.missed_reason = document.getElementById("reqMissedReason").value.trim() || null;
  }
  try {
    const created = await api("/api/requests", { method: "POST", body: JSON.stringify(payload) });
    showToast(`Submitted ${created.request_code}`, "ok");
    document.getElementById("singleRequestForm").reset();
    document.getElementById("reqDate").value = isoOffset(5);
    await hydrateUserData();
    navigate("requests");
  } catch (err) {
    showToast(err.message, "error");
  }
}

async function submitAnnualPlan(ev) {
  ev.preventDefault();
  const payload = {
    academic_year: Number(document.getElementById("planYear").value),
    title: document.getElementById("planTitle").value.trim(),
    overdue_justification: document.getElementById("planOverdueReason").value.trim() || null,
    items: [
      {
        course_section_id: document.getElementById("planSection").value.trim(),
        usage_date: document.getElementById("planDate").value,
        shift: document.getElementById("planShift").value,
        num_days: 1,
        room_type: "COMPUTER_LAB",
        min_capacity: 40,
        campus: "CS-B",
        reason: document.getElementById("planTitle").value.trim(),
      },
    ],
  };
  try {
    const plan = await api("/api/annual-plans", { method: "POST", body: JSON.stringify(payload) });
    showToast(
      `Submitted ${plan.plan_code}${plan.is_overdue_dec ? " (late note flagged)" : ""}`,
      "ok"
    );
    document.getElementById("annualPlanForm").reset();
    document.getElementById("planYear").value = "2027";
    document.getElementById("planDate").value = isoOffset(30);
    await hydrateUserData();
    renderSidebar();
  } catch (err) {
    showToast(err.message, "error");
  }
}

/* ---------- 4. My Requests ---------- */
function setMyReqFilter(val) {
  state.myReqFilter = val;
  loadMyRequests();
}

async function loadMyRequests() {
  const filters = [
    ["all", "All"],
    ["pending", "Pending"],
    ["confirmed", "Confirmed"],
    ["revision", "Needs revision"],
    ["closed", "Closed"],
  ];
  document.getElementById("myReqFilters").innerHTML = filters
    .map(
      ([val, label]) =>
        `<button class="pill-btn ${state.myReqFilter === val ? "active" : ""}" onclick="setMyReqFilter('${val}')">${label}</button>`
    )
    .join("");

  try {
    const all = await api("/api/requests");
    const rows = all.filter((r) => {
      if (state.myReqFilter === "all") return true;
      if (state.myReqFilter === "pending")
        return ["PENDING_UNIT_APPROVAL", "PENDING_KHDT_INTAKE"].includes(r.status);
      if (state.myReqFilter === "confirmed") return r.status === "ROOM_ALLOCATED";
      if (state.myReqFilter === "revision") return r.status === "REVISION_REQUESTED";
      return ["COMPLETED", "CANCELLED_REVOKED", "NOT_APPROVED", "UNIT_REJECTED", "NO_SHOW", "EXPIRED", "ARCHIVED"].includes(r.status);
    });

    const box = document.getElementById("myRequestsContent");
    if (!rows.length) {
      box.innerHTML = emptyState(
        "No requests found",
        "Submit a classroom or lab reservation to track its progress here.",
        `<button class="btn btn-primary btn-sm" onclick="navigate('book')">+ Book a room</button>`
      );
      return;
    }

    box.innerHTML = `
      <table>
        <thead><tr><th>Request</th><th>Date &amp; Shift</th><th>Type</th><th>Status</th><th></th></tr></thead>
        <tbody>
          ${rows
            .map((r) => {
              const canEdit = ["REVISION_REQUESTED", "PENDING_UNIT_APPROVAL", "PENDING_KHDT_INTAKE"].includes(r.status);
              const canCancel = !["COMPLETED", "ARCHIVED", "CANCELLED_REVOKED", "NO_SHOW"].includes(r.status);
              return `
              <tr>
                <td>
                  <div class="cell-primary">${esc(r.course_section_id)} ${r.is_urgent ? '<span class="status-pill status-red" style="margin-left:6px;">Urgent</span>' : ""}</div>
                  <div class="cell-sub">${esc(r.request_code)} · ${esc(campusLabel(r.campus))}</div>
                </td>
                <td>
                  <div class="cell-primary">${esc(formatDate(r.usage_date))}</div>
                  <div class="cell-sub">${esc(SHIFT_SHORT[r.shift] || r.shift)} · ${r.num_days}d</div>
                </td>
                <td>${esc(CHANNEL_LABELS[r.channel] || r.channel)}</td>
                <td>
                  ${statusBadge(r.status)}
                  ${r.decision_note ? `<div class="cell-sub">${esc(r.decision_note)}</div>` : ""}
                </td>
                <td style="text-align:right;">
                  <div class="btn-row" style="justify-content:flex-end;">
                    ${canEdit ? `<button class="btn btn-secondary btn-sm" onclick='openEditRequestModal(${JSON.stringify(r).replace(/'/g, "&#39;")})'>Edit</button>` : ""}
                    <button class="btn btn-ghost btn-sm" onclick="openCloneModal(${r.request_id}, '${esc(r.shift)}')">Duplicate</button>
                    ${canCancel ? `<button class="btn btn-danger-outline btn-sm" onclick="openCancelModal(${r.request_id}, '${esc(r.request_code)}')">Cancel</button>` : ""}
                  </div>
                </td>
              </tr>`;
            })
            .join("")}
        </tbody>
      </table>`;
  } catch (err) {
    showToast(err.message, "error");
  }
}

function openEditRequestModal(r) {
  openModal({
    title: `Edit request ${r.request_code}`,
    bodyHtml: `
      <form id="editReqForm" onsubmit="submitEditRequest(event, ${r.request_id})">
        <div class="field">
          <label for="edDate">Usage date</label>
          <input id="edDate" type="date" required value="${esc(r.usage_date)}" />
        </div>
        <div class="field">
          <label for="edShift">Shift</label>
          <select id="edShift">
            ${Object.entries(SHIFT_LABELS)
              .map(([k, v]) => `<option value="${k}" ${r.shift === k ? "selected" : ""}>${esc(v)}</option>`)
              .join("")}
          </select>
        </div>
        <div class="field">
          <label for="edReason">Purpose / notes</label>
          <textarea id="edReason" rows="3" required>${esc(r.reason)}</textarea>
        </div>
      </form>`,
    footHtml: `
      <button class="btn btn-secondary" onclick="closeModal()">Cancel</button>
      <button class="btn btn-primary" onclick="document.getElementById('editReqForm').requestSubmit()">Save changes</button>`,
  });
}

async function submitEditRequest(ev, id) {
  ev.preventDefault();
  try {
    await api(`/api/requests/${id}`, {
      method: "PUT",
      body: JSON.stringify({
        usage_date: document.getElementById("edDate").value,
        shift: document.getElementById("edShift").value,
        reason: document.getElementById("edReason").value.trim(),
      }),
    });
    closeModal();
    showToast("Request updated.", "ok");
    loadMyRequests();
  } catch (err) {
    showToast(err.message, "error");
  }
}

function openCloneModal(id, shift) {
  openModal({
    title: "Duplicate request to a new date",
    bodyHtml: `
      <form id="cloneReqForm" onsubmit="submitCloneRequest(event, ${id})">
        <div class="field">
          <label for="clDate">New usage date</label>
          <input id="clDate" type="date" required value="${isoOffset(7)}" />
        </div>
        <div class="field">
          <label for="clShift">Shift</label>
          <select id="clShift">
            ${Object.entries(SHIFT_LABELS)
              .map(([k, v]) => `<option value="${k}" ${shift === k ? "selected" : ""}>${esc(v)}</option>`)
              .join("")}
          </select>
        </div>
      </form>`,
    footHtml: `
      <button class="btn btn-secondary" onclick="closeModal()">Cancel</button>
      <button class="btn btn-primary" onclick="document.getElementById('cloneReqForm').requestSubmit()">Create copy</button>`,
  });
}

async function submitCloneRequest(ev, id) {
  ev.preventDefault();
  try {
    const res = await api(`/api/requests/${id}/clone`, {
      method: "POST",
      body: JSON.stringify({
        new_usage_date: document.getElementById("clDate").value,
        new_shift: document.getElementById("clShift").value,
      }),
    });
    closeModal();
    showToast(`Created duplicate ${res.request_code}.`, "ok");
    loadMyRequests();
  } catch (err) {
    showToast(err.message, "error");
  }
}

function openCancelModal(id, code) {
  openModal({
    title: `Cancel ${code}?`,
    bodyHtml: `
      <p style="margin-top:0;color:var(--text-secondary);">Any reserved room slot will be released immediately back to the available pool.</p>
      <div class="field">
        <label for="cancelReason">Reason (optional)</label>
        <input id="cancelReason" type="text" value="No longer needed" />
      </div>`,
    footHtml: `
      <button class="btn btn-secondary" onclick="closeModal()">Keep booking</button>
      <button class="btn btn-danger" onclick="confirmCancelRequest(${id})">Cancel booking</button>`,
  });
}

async function confirmCancelRequest(id) {
  const reason = document.getElementById("cancelReason").value.trim() || "Cancelled by requester";
  try {
    await api(`/api/requests/${id}/cancel`, {
      method: "POST",
      body: JSON.stringify({ reason }),
    });
    closeModal();
    showToast("Booking cancelled.", "ok");
    loadMyRequests();
  } catch (err) {
    showToast(err.message, "error");
  }
}

/* ---------- 5. Approvals (Unit Leader / Youth Union) ---------- */
async function loadApprovals() {
  try {
    const data = await api("/api/approvals/pending");
    state.pendingApprovalsCount = data.requests.length + data.annual_plans.length;
    renderSidebar();

    const box = document.getElementById("approvalsContent");
    if (!data.requests.length && !data.annual_plans.length) {
      box.innerHTML = `<div class="card">${emptyState("All approvals complete", "There are no pending plans or club requests waiting for your review.")}</div>`;
      return;
    }

    let html = `<div class="approval-list">`;
    for (const r of data.requests) {
      html += `
        <div class="approval-card">
          <div>
            <div class="cell-primary" style="font-size:15px;">${esc(r.course_section_id)} <span class="chip" style="margin-left:6px;">Club activity</span></div>
            <div class="cell-sub" style="margin-top:4px;">${esc(formatDate(r.usage_date))} · ${esc(SHIFT_LABELS[r.shift] || r.shift)} · ${esc(campusLabel(r.campus))} · Min ${r.min_capacity} seats</div>
            <div class="cell-sub" style="margin-top:4px;">${esc(r.reason)}</div>
          </div>
          <div class="btn-row">
            <button class="btn btn-danger-outline btn-sm" onclick="openDecisionModal('request', ${r.request_id}, 'REJECT', false)">Decline</button>
            <button class="btn btn-primary btn-sm" onclick="submitDecision('request', ${r.request_id}, 'APPROVE', '', '')">Approve</button>
          </div>
        </div>`;
    }
    for (const p of data.annual_plans) {
      html += `
        <div class="approval-card">
          <div>
            <div class="cell-primary" style="font-size:15px;">${esc(p.title)} <span class="chip" style="margin-left:6px;">Annual plan ${p.academic_year}</span> ${p.is_overdue_dec ? '<span class="status-pill status-red">Late submission</span>' : ""}</div>
            <div class="cell-sub" style="margin-top:4px;">${esc(p.plan_code)} · Submitted ${esc(formatDate(p.submitted_at))}</div>
          </div>
          <div class="btn-row">
            <button class="btn btn-danger-outline btn-sm" onclick="openDecisionModal('plan', ${p.plan_id}, 'REJECT', ${p.is_overdue_dec})">Decline</button>
            <button class="btn btn-primary btn-sm" onclick="${p.is_overdue_dec ? `openDecisionModal('plan', ${p.plan_id}, 'APPROVE', true)` : `submitDecision('plan', ${p.plan_id}, 'APPROVE', '', '')`}">Approve</button>
          </div>
        </div>`;
    }
    html += `</div>`;
    box.innerHTML = html;
  } catch (err) {
    showToast(err.message, "error");
  }
}

function openDecisionModal(kind, id, decision, isOverdue) {
  const isReject = decision === "REJECT";
  openModal({
    title: isReject ? "Decline request" : "Approve late annual plan",
    bodyHtml: `
      <form id="decisionForm" onsubmit="handleDecisionForm(event, '${kind}', ${id}, '${decision}', ${isOverdue})">
        <div class="field">
          <label for="decReason">${isReject ? "Reason for declining (required)" : "Justification for late submission (required)"}</label>
          <textarea id="decReason" rows="3" required placeholder="${isReject ? "Explain what needs to change..." : "Explain why this plan was submitted after November..."}"></textarea>
        </div>
      </form>`,
    footHtml: `
      <button class="btn btn-secondary" onclick="closeModal()">Cancel</button>
      <button class="btn ${isReject ? "btn-danger" : "btn-primary"}" onclick="document.getElementById('decisionForm').requestSubmit()">${isReject ? "Confirm decline" : "Confirm approval"}</button>`,
  });
}

async function handleDecisionForm(ev, kind, id, decision, isOverdue) {
  ev.preventDefault();
  const txt = document.getElementById("decReason").value.trim();
  if (decision === "REJECT") {
    await submitDecision(kind, id, decision, txt, "");
  } else {
    await submitDecision(kind, id, decision, "", isOverdue ? txt : "");
  }
  closeModal();
}

async function submitDecision(kind, id, decision, reason, overdueJust) {
  const url =
    kind === "plan"
      ? `/api/approvals/annual-plans/${id}/decision`
      : `/api/approvals/requests/${id}/decision`;
  try {
    await api(url, {
      method: "POST",
      body: JSON.stringify({
        decision,
        reason,
        overdue_justification: overdueJust || null,
      }),
    });
    showToast(decision === "APPROVE" ? "Approved and forwarded to scheduling." : "Request declined.", "ok");
    loadApprovals();
  } catch (err) {
    showToast(err.message, "error");
  }
}

/* ---------- 6. Scheduling ---------- */
function switchSchedTab(tab) {
  state.schedTab = tab;
  const btns = document.querySelectorAll("#schedTabs .seg-btn");
  btns[0].classList.toggle("active", tab === "queue");
  btns[1].classList.toggle("active", tab === "allocations");
  document.getElementById("urgentOnlyWrap").classList.toggle("hidden", tab !== "queue");
  document.getElementById("schedConflictPanel").innerHTML = "";
  loadScheduling();
}

async function loadScheduling() {
  try {
    const [queue, allocs, rooms] = await Promise.all([
      api(`/api/scheduling/queue${document.getElementById("urgentOnlyChk").checked ? "?urgent_only=true" : ""}`),
      api("/api/scheduling/allocations"),
      api("/api/admin/rooms"),
    ]);
    state.rooms = rooms;
    state.pendingQueueCount = queue.length;
    renderSidebar();

    const box = document.getElementById("schedulingContent");
    if (state.schedTab === "queue") {
      if (!queue.length) {
        box.innerHTML = emptyState("Queue is clear", "All approved requests have been scheduled.");
        return;
      }
      const activeRooms = rooms.filter((r) => r.room_status === "ACTIVE");
      box.innerHTML = `
        <div class="table-wrap">
          <table>
            <thead><tr><th>Request</th><th>Date &amp; Shift</th><th>Assign room</th><th>Actions</th></tr></thead>
            <tbody>
              ${queue
                .map((r) => {
                  const defaultRoom = r.preferred_room_id || (activeRooms[0] ? activeRooms[0].room_id : "");
                  const opts = activeRooms
                    .map(
                      (rm) =>
                        `<option value="${rm.room_id}" ${Number(defaultRoom) === rm.room_id ? "selected" : ""}>${esc(rm.room_name)} · ${esc(campusLabel(rm.campus))} (${rm.capacity})</option>`
                    )
                    .join("");
                  return `
                  <tr>
                    <td>
                      <div class="cell-primary">${esc(r.course_section_id)} ${r.is_urgent ? '<span class="status-pill status-red" style="margin-left:6px;">Urgent</span>' : ""}</div>
                      <div class="cell-sub">${esc(CHANNEL_LABELS[r.channel] || r.channel)} · Min ${r.min_capacity} seats</div>
                    </td>
                    <td>
                      <div class="cell-primary">${esc(formatDate(r.usage_date))}</div>
                      <div class="cell-sub">${esc(SHIFT_SHORT[r.shift] || r.shift)} (${r.num_days}d)</div>
                    </td>
                    <td><select id="pickRoom-${r.request_id}" style="min-width:170px;">${opts}</select></td>
                    <td>
                      <div class="btn-row">
                        <button class="btn btn-secondary btn-sm" onclick="checkConflict(${r.request_id})">Check</button>
                        <button class="btn btn-primary btn-sm" onclick="confirmAllocate(${r.request_id})">Confirm</button>
                        <button class="btn btn-ghost btn-sm" onclick="openOfficerNoteModal(${r.request_id}, 'revision')">Revise</button>
                        <button class="btn btn-danger-outline btn-sm" onclick="openOfficerNoteModal(${r.request_id}, 'reject')">Decline</button>
                      </div>
                    </td>
                  </tr>`;
                })
                .join("")}
            </tbody>
          </table>
        </div>`;
    } else {
      if (!allocs.length) {
        box.innerHTML = emptyState("No confirmed allocations", "Confirm a request from the pending queue to publish it.");
        return;
      }
      box.innerHTML = `
        <div class="table-wrap">
          <table>
            <thead><tr><th>Room</th><th>Date &amp; Shift</th><th>Class / Event</th><th>Status</th><th></th></tr></thead>
            <tbody>
              ${allocs
                .map(
                  (a) => `
                <tr>
                  <td>
                    <div class="cell-primary">${esc(a.room_name || `Room #${a.room_id}`)}</div>
                    <div class="cell-sub">${esc(campusLabel(a.campus))}</div>
                  </td>
                  <td>
                    <div class="cell-primary">${esc(formatDate(a.alloc_date))}</div>
                    <div class="cell-sub">${esc(a.shift_label || SHIFT_SHORT[a.usage_shift] || a.usage_shift)}</div>
                  </td>
                  <td>
                    <div class="cell-primary">${esc(a.course_section_id || `Request #${a.request_id}`)}</div>
                    <div class="cell-sub">${esc(a.request_code || "")}</div>
                  </td>
                  <td>${statusBadge(a.alloc_status)}</td>
                  <td style="text-align:right;">
                    <div class="btn-row" style="justify-content:flex-end;">
                      <button class="btn btn-secondary btn-sm" onclick="openSwapModal(${a.allocation_id}, ${a.room_id})">Swap room</button>
                      <button class="btn btn-danger-outline btn-sm" onclick="openRevokeModal(${a.allocation_id})">Revoke</button>
                    </div>
                  </td>
                </tr>`
                )
                .join("")}
            </tbody>
          </table>
        </div>`;
    }
  } catch (err) {
    showToast(err.message, "error");
  }
}

async function checkConflict(reqId) {
  const roomId = Number(document.getElementById(`pickRoom-${reqId}`).value);
  try {
    const res = await api(`/api/scheduling/requests/${reqId}/conflict-check`, {
      method: "POST",
      body: JSON.stringify({ room_id: roomId }),
    });
    const panel = document.getElementById("schedConflictPanel");
    if (!res.has_conflict) {
      panel.innerHTML = `<div class="callout callout-success"><strong>No schedule conflicts found</strong><span>The selected room and shift are free and ready to confirm.</span></div>`;
    } else {
      const chips = (res.suggested_alternatives || [])
        .map(
          (alt) =>
            `<button class="alt-chip" onclick="applyAlternative(${reqId}, ${alt.room_id})">${esc(alt.room_name)} · ${esc(SHIFT_SHORT[alt.usage_shift] || alt.usage_shift)}</button>`
        )
        .join(" ");
      panel.innerHTML = `
        <div class="callout callout-danger">
          <strong>Schedule conflict detected</strong>
          <span>${esc(res.conflict_reasons.join(" · "))}</span>
          ${chips ? `<div style="margin-top:6px;">Suggested free alternatives: ${chips}</div>` : ""}
        </div>`;
    }
  } catch (err) {
    showToast(err.message, "error");
  }
}

function applyAlternative(reqId, roomId) {
  const sel = document.getElementById(`pickRoom-${reqId}`);
  if (sel) {
    sel.value = String(roomId);
    showToast("Alternative room selected. Click Confirm to allocate.", "ok");
  }
}

async function confirmAllocate(reqId) {
  const roomId = Number(document.getElementById(`pickRoom-${reqId}`).value);
  try {
    await api(`/api/scheduling/requests/${reqId}/allocate`, {
      method: "POST",
      body: JSON.stringify({ room_id: roomId }),
    });
    document.getElementById("schedConflictPanel").innerHTML = "";
    showToast("Room confirmed and published to public schedule.", "ok");
    loadScheduling();
  } catch (err) {
    showToast(err.message, "error");
  }
}

function openOfficerNoteModal(reqId, action) {
  const isRev = action === "revision";
  openModal({
    title: isRev ? "Request revision from requester" : "Decline request",
    bodyHtml: `
      <form id="offNoteForm" onsubmit="submitOfficerNote(event, ${reqId}, '${action}')">
        <div class="field">
          <label for="offNoteTxt">${isRev ? "What should be updated?" : "Reason for declining"}</label>
          <textarea id="offNoteTxt" rows="3" required placeholder="${isRev ? "Suggest a different date, shift, or room..." : "No matching rooms available..."}"></textarea>
        </div>
      </form>`,
    footHtml: `
      <button class="btn btn-secondary" onclick="closeModal()">Cancel</button>
      <button class="btn ${isRev ? "btn-primary" : "btn-danger"}" onclick="document.getElementById('offNoteForm').requestSubmit()">${isRev ? "Send revision request" : "Decline request"}</button>`,
  });
}

async function submitOfficerNote(ev, reqId, action) {
  ev.preventDefault();
  try {
    await api(`/api/scheduling/requests/${reqId}/${action}`, {
      method: "POST",
      body: JSON.stringify({ note: document.getElementById("offNoteTxt").value.trim() }),
    });
    closeModal();
    showToast(action === "revision" ? "Returned for revision." : "Request declined.", "ok");
    loadScheduling();
  } catch (err) {
    showToast(err.message, "error");
  }
}

function openSwapModal(allocId, currentRoomId) {
  const options = state.rooms
    .filter((r) => r.room_status === "ACTIVE" && r.room_id !== currentRoomId)
    .map((r) => `<option value="${r.room_id}">${esc(r.room_name)} · ${esc(campusLabel(r.campus))} (${r.capacity} seats)</option>`)
    .join("");
  openModal({
    title: "Swap room allocation",
    bodyHtml: `
      <form id="swapForm" onsubmit="submitSwap(event, ${allocId})">
        <div class="field">
          <label for="swRoom">Replacement room</label>
          <select id="swRoom" required>${options}</select>
        </div>
        <div class="field">
          <label for="swReason">Reason for swap</label>
          <input id="swReason" type="text" required value="Equipment maintenance swap" />
        </div>
      </form>`,
    footHtml: `
      <button class="btn btn-secondary" onclick="closeModal()">Cancel</button>
      <button class="btn btn-primary" onclick="document.getElementById('swapForm').requestSubmit()">Confirm swap</button>`,
  });
}

async function submitSwap(ev, allocId) {
  ev.preventDefault();
  try {
    await api(`/api/scheduling/allocations/${allocId}/swap`, {
      method: "POST",
      body: JSON.stringify({
        new_room_id: Number(document.getElementById("swRoom").value),
        reason: document.getElementById("swReason").value.trim(),
      }),
    });
    closeModal();
    showToast("Room swapped and notifications sent.", "ok");
    loadScheduling();
  } catch (err) {
    showToast(err.message, "error");
  }
}

function openRevokeModal(allocId) {
  openModal({
    title: "Revoke confirmed allocation",
    bodyHtml: `
      <p style="margin-top:0;color:var(--text-secondary);">The room will immediately return to the available pool and the requester will be notified.</p>
      <div class="field">
        <label for="rvReason">Reason</label>
        <input id="rvReason" type="text" required value="Urgent institutional schedule change" />
      </div>`,
    footHtml: `
      <button class="btn btn-secondary" onclick="closeModal()">Cancel</button>
      <button class="btn btn-danger" onclick="submitRevoke(${allocId})">Revoke allocation</button>`,
  });
}

async function submitRevoke(allocId) {
  try {
    await api(`/api/scheduling/allocations/${allocId}/revoke`, {
      method: "POST",
      body: JSON.stringify({ reason: document.getElementById("rvReason").value.trim() || "Revoked" }),
    });
    closeModal();
    showToast("Allocation revoked.", "ok");
    loadScheduling();
  } catch (err) {
    showToast(err.message, "error");
  }
}

function openUisSyncModal() {
  const opts = state.rooms
    .map((r) => `<option value="${r.room_id}">${esc(r.room_name)} · ${esc(campusLabel(r.campus))}</option>`)
    .join("");
  openModal({
    title: "Sync timetable entry",
    bodyHtml: `
      <form id="uisForm" onsubmit="submitUisSync(event)">
        <div class="form-grid-2">
          <div class="field">
            <label for="uisRoom">Room</label>
            <select id="uisRoom" required>${opts}</select>
          </div>
          <div class="field">
            <label for="uisDate">Date</label>
            <input id="uisDate" type="date" required value="${isoOffset(7)}" />
          </div>
        </div>
        <div class="form-grid-2">
          <div class="field">
            <label for="uisShift">Shift</label>
            <select id="uisShift">
              ${Object.entries(SHIFT_LABELS)
                .map(([k, v]) => `<option value="${k}">${esc(v)}</option>`)
                .join("")}
            </select>
          </div>
          <div class="field">
            <label for="uisType">Entry type</label>
            <select id="uisType">
              <option value="LECTURE">Lecture</option>
              <option value="EXAM">Exam</option>
            </select>
          </div>
        </div>
        <div class="field">
          <label for="uisCode">Course or class name</label>
          <input id="uisCode" type="text" required placeholder="e.g. Software Systems Exam" />
        </div>
      </form>`,
    footHtml: `
      <button class="btn btn-secondary" onclick="closeModal()">Cancel</button>
      <button class="btn btn-primary" onclick="document.getElementById('uisForm').requestSubmit()">Sync entry</button>`,
  });
}

async function submitUisSync(ev) {
  ev.preventDefault();
  try {
    const res = await api("/api/uis/sync", {
      method: "POST",
      body: JSON.stringify({
        items: [
          {
            room_id: Number(document.getElementById("uisRoom").value),
            schedule_date: document.getElementById("uisDate").value,
            usage_shift: document.getElementById("uisShift").value,
            course_code: document.getElementById("uisCode").value.trim(),
            schedule_type: document.getElementById("uisType").value,
          },
        ],
      }),
    });
    closeModal();
    showToast(`Synced UIS (${res.inserted} added, ${res.updated} updated).`, "ok");
    loadScheduling();
  } catch (err) {
    showToast(err.message, "error");
  }
}

/* ---------- 7. Facility Handover ---------- */
function switchHandoverTab(tab) {
  state.handoverTab = tab;
  const btns = document.querySelectorAll("#handoverTabs .seg-btn");
  btns[0].classList.toggle("active", tab === "openings");
  btns[1].classList.toggle("active", tab === "rooms");
  loadHandover();
}

async function loadHandover() {
  const box = document.getElementById("handoverContent");
  const canEdit = state.user && ["CSVC_STAFF", "SYSTEM_ADMIN"].includes(state.user.role);
  try {
    if (state.handoverTab === "openings") {
      const rows = await api("/api/handover/schedule");
      if (!rows.length) {
        box.innerHTML = `<div class="card">${emptyState("No upcoming openings", "Confirmed room bookings will appear here for preparation and check-in.")}</div>`;
        return;
      }
      box.innerHTML = `
        <div class="card">
          <div class="table-wrap">
            <table>
              <thead><tr><th>Room &amp; Equipment</th><th>Date &amp; Shift</th><th>Booking</th><th>Status</th><th></th></tr></thead>
              <tbody>
                ${rows
                  .map((r) => {
                    let actions = "";
                    if (canEdit) {
                      if (r.alloc_status === "CONFIRMED") {
                        actions = `
                          <button class="btn btn-secondary btn-sm" onclick="doHandoverStep(${r.allocation_id}, 'ready')">Mark ready</button>
                          <button class="btn btn-primary btn-sm" onclick="doHandoverStep(${r.allocation_id}, 'checkin')">Check in</button>
                          <button class="btn btn-danger-outline btn-sm" onclick="openNoShowModal(${r.allocation_id}, '${esc(r.room_name)}')">No-show</button>`;
                      } else if (r.alloc_status === "READY_FOR_HANDOVER") {
                        actions = `
                          <button class="btn btn-primary btn-sm" onclick="doHandoverStep(${r.allocation_id}, 'checkin')">Check in</button>
                          <button class="btn btn-danger-outline btn-sm" onclick="openNoShowModal(${r.allocation_id}, '${esc(r.room_name)}')">No-show</button>`;
                      } else if (r.alloc_status === "IN_USE") {
                        actions = `<button class="btn btn-primary btn-sm" onclick="openCompleteModal(${r.allocation_id}, '${esc(r.room_name)}')">Complete handover</button>`;
                      }
                    }
                    return `
                    <tr>
                      <td>
                        <div class="cell-primary">${esc(r.room_name)} · ${esc(campusLabel(r.campus))}</div>
                        <div style="margin-top:3px;">${r.equipment.map((eq) => `<span class="chip">${esc(eq)}</span>`).join("")}</div>
                      </td>
                      <td>
                        <div class="cell-primary">${esc(formatDate(r.alloc_date))}</div>
                        <div class="cell-sub">${esc(r.shift_label)}</div>
                      </td>
                      <td>
                        <div class="cell-primary">${esc(r.course_section_id)}</div>
                        <div class="cell-sub">${esc(r.request_code)}</div>
                      </td>
                      <td>${statusBadge(r.alloc_status)}</td>
                      <td style="text-align:right;"><div class="btn-row" style="justify-content:flex-end;">${actions}</div></td>
                    </tr>`;
                  })
                  .join("")}
              </tbody>
            </table>
          </div>
        </div>`;
    } else {
      const rooms = await api("/api/admin/rooms");
      state.rooms = rooms;
      box.innerHTML = `
        <div class="room-grid">
          ${rooms
            .map(
              (r) => `
            <div class="room-card">
              <div class="room-card-top">
                <div>
                  <div class="room-card-name">${esc(r.room_name)}</div>
                  <div class="room-card-meta">${esc(campusLabel(r.campus))} · ${esc(ROOM_TYPE_LABELS[r.room_type] || r.room_type)} · ${r.capacity} seats</div>
                </div>
                ${statusBadge(r.room_status)}
              </div>
              <div>${r.equipment.map((eq) => `<span class="chip">${esc(eq)}</span>`).join("")}</div>
              ${
                canEdit
                  ? `<div style="margin-top:auto;">
                      <button class="btn ${r.room_status === "ACTIVE" ? "btn-danger-outline" : "btn-secondary"} btn-sm" style="width:100%;" onclick="openMaintModal(${r.room_id}, '${esc(r.room_name)}', '${r.room_status === "ACTIVE" ? "UNDER_MAINTENANCE" : "ACTIVE"}')">
                        ${r.room_status === "ACTIVE" ? "Mark under maintenance" : "Restore to active"}
                      </button>
                    </div>`
                  : ""
              }
            </div>`
            )
            .join("")}
        </div>`;
    }
  } catch (err) {
    showToast(err.message, "error");
  }
}

async function doHandoverStep(id, action) {
  try {
    await api(`/api/handover/allocations/${id}/${action}`, {
      method: "POST",
      body: action === "ready" ? undefined : JSON.stringify({}),
    });
    showToast(action === "ready" ? "Marked ready for handover." : "Check-in confirmed.", "ok");
    loadHandover();
  } catch (err) {
    showToast(err.message, "error");
  }
}

function openNoShowModal(id, roomName) {
  openModal({
    title: `Mark No-Show for ${roomName}?`,
    bodyHtml: `<p style="margin:0;color:var(--text-secondary);">The reservation will be closed as No-Show, the requester will be notified, and <strong>${esc(roomName)}</strong> will immediately return to the available pool.</p>`,
    footHtml: `
      <button class="btn btn-secondary" onclick="closeModal()">Cancel</button>
      <button class="btn btn-danger" onclick="confirmNoShow(${id})">Release room</button>`,
  });
}

async function confirmNoShow(id) {
  try {
    await api(`/api/handover/allocations/${id}/noshow`, { method: "POST", body: JSON.stringify({}) });
    closeModal();
    showToast("Marked No-Show and released room.", "ok");
    loadHandover();
  } catch (err) {
    showToast(err.message, "error");
  }
}

function openCompleteModal(id, roomName) {
  openModal({
    title: `Complete handover — ${roomName}`,
    bodyHtml: `
      <form id="compForm" onsubmit="submitCompleteHandover(event, ${id})">
        <div class="field">
          <label for="compNotes">Inspection notes</label>
          <textarea id="compNotes" rows="3" required>Room and equipment returned in good condition.</textarea>
        </div>
        <label class="legend-item" style="cursor:pointer;color:var(--text-secondary);">
          <input id="compFault" type="checkbox" /> Report equipment fault and lock room for maintenance
        </label>
      </form>`,
    footHtml: `
      <button class="btn btn-secondary" onclick="closeModal()">Cancel</button>
      <button class="btn btn-primary" onclick="document.getElementById('compForm').requestSubmit()">Complete handover</button>`,
  });
}

async function submitCompleteHandover(ev, id) {
  ev.preventDefault();
  try {
    await api(`/api/handover/allocations/${id}/complete`, {
      method: "POST",
      body: JSON.stringify({
        notes: document.getElementById("compNotes").value.trim(),
        report_fault: document.getElementById("compFault").checked,
      }),
    });
    closeModal();
    showToast("Handover completed.", "ok");
    loadHandover();
  } catch (err) {
    showToast(err.message, "error");
  }
}

function openMaintModal(roomId, roomName, targetStatus) {
  const locking = targetStatus === "UNDER_MAINTENANCE";
  openModal({
    title: locking ? `Lock ${roomName} for maintenance?` : `Restore ${roomName} to active?`,
    bodyHtml: `
      <p style="margin-top:0;color:var(--text-secondary);">${locking ? "Upcoming bookings in this room will trigger swap alerts for the scheduling office." : "The room will reappear immediately in the availability matrix."}</p>
      <div class="field">
        <label for="maintReason">Note</label>
        <input id="maintReason" type="text" value="${locking ? "Scheduled repair / hardware fault" : "Maintenance completed"}" />
      </div>`,
    footHtml: `
      <button class="btn btn-secondary" onclick="closeModal()">Cancel</button>
      <button class="btn ${locking ? "btn-danger" : "btn-primary"}" onclick="confirmMaint(${roomId}, '${targetStatus}')">${locking ? "Lock room" : "Restore room"}</button>`,
  });
}

async function confirmMaint(roomId, targetStatus) {
  try {
    const res = await api(`/api/handover/rooms/${roomId}/maintenance`, {
      method: "POST",
      body: JSON.stringify({
        room_status: targetStatus,
        reason: document.getElementById("maintReason").value.trim(),
      }),
    });
    closeModal();
    showToast(
      `${res.room_name} updated.${res.impacted_allocation_ids.length ? ` ${res.impacted_allocation_ids.length} booking(s) flagged for swap.` : ""}`,
      "ok"
    );
    loadHandover();
  } catch (err) {
    showToast(err.message, "error");
  }
}

/* ---------- 8. Reports & Settings ---------- */
function switchReportsTab(tab) {
  state.reportsTab = tab;
  const order = ["overview", "archives", "audit", "rules"];
  document.querySelectorAll("#reportsTabs .seg-btn").forEach((b, i) => {
    b.classList.toggle("active", order[i] === tab);
  });
  document.getElementById("sealBtn").classList.toggle("hidden", tab !== "archives");
  loadReports();
}

async function loadReports() {
  const box = document.getElementById("reportsContent");
  document.getElementById("sealBtn").classList.toggle("hidden", state.reportsTab !== "archives");
  try {
    if (state.reportsTab === "overview") {
      const kpi = await api("/api/analytics/kpi");
      const units = Object.entries(kpi.by_unit || {});
      box.innerHTML = `
        <div class="kpi-grid">
          <div class="kpi-card">
            <div class="kpi-label">Total requests</div>
            <div class="kpi-value">${kpi.total_requests}</div>
            <div class="kpi-foot">${kpi.approved_or_completed_requests} confirmed or completed</div>
          </div>
          <div class="kpi-card">
            <div class="kpi-label">Urgent bookings</div>
            <div class="kpi-value">${kpi.urgent_requests}</div>
            <div class="kpi-foot">${kpi.urgent_rate_pct}% of all requests</div>
          </div>
          <div class="kpi-card">
            <div class="kpi-label">No-show rate</div>
            <div class="kpi-value">${kpi.noshow_rate_pct}%</div>
            <div class="kpi-foot">${kpi.noshow_shifts} of ${kpi.total_allocations} shifts</div>
          </div>
          <div class="kpi-card">
            <div class="kpi-label">Sealed archives</div>
            <div class="kpi-value">${kpi.archive_count}</div>
            <div class="kpi-foot">Protected for 1+ year</div>
          </div>
        </div>
        <div class="card">
          <div class="card-header"><h3 class="card-title">Requests by department</h3></div>
          ${
            units.length
              ? `<div class="table-wrap"><table><thead><tr><th>Department / Unit</th><th>Total</th><th>Urgent</th><th>No-shows</th></tr></thead><tbody>` +
                units
                  .map(
                    ([name, stats]) =>
                      `<tr><td class="cell-primary">${esc(name)}</td><td>${stats.total}</td><td>${stats.urgent}</td><td>${stats.noshow}</td></tr>`
                  )
                  .join("") +
                `</tbody></table></div>`
              : emptyState("No data yet", "Department metrics will appear as requests are submitted.")
          }
        </div>`;
    } else if (state.reportsTab === "archives") {
      const rows = await api("/api/archives");
      if (!rows.length) {
        box.innerHTML = `<div class="card">${emptyState("No sealed archives", "Complete or cancel requests, then click Seal closed requests.")}</div>`;
        return;
      }
      box.innerHTML = `
        <div class="card">
          <div class="table-wrap">
            <table>
              <thead><tr><th>Archive code</th><th>Closed</th><th>Protected until</th><th>Storage</th><th></th></tr></thead>
              <tbody>
                ${rows
                  .map(
                    (a) => `
                  <tr>
                    <td class="cell-primary">${esc(a.archive_code)}</td>
                    <td>${esc(formatDate(a.closed_at))}</td>
                    <td>${esc(formatDate(a.retain_until))}</td>
                    <td><span class="chip">${esc(a.storage_location)}</span></td>
                    <td style="text-align:right;">
                      <div class="btn-row" style="justify-content:flex-end;">
                        <button class="btn btn-secondary btn-sm" onclick="viewArchive(${a.archive_id})">View dossier</button>
                        <button class="btn btn-danger-outline btn-sm" onclick="attemptDeleteArchive(${a.archive_id})">Delete</button>
                      </div>
                    </td>
                  </tr>`
                  )
                  .join("")}
              </tbody>
            </table>
          </div>
        </div>`;
    } else if (state.reportsTab === "audit") {
      const logs = await api("/api/audit-logs?limit=50");
      box.innerHTML = `
        <div class="card">
          <div class="table-wrap">
            <table>
              <thead><tr><th>Timestamp</th><th>Action</th><th>Transition</th><th>Details</th></tr></thead>
              <tbody>
                ${logs
                  .map(
                    (l) => `
                  <tr>
                    <td style="white-space:nowrap;">${esc(formatDateTime(l.timestamp))}</td>
                    <td><span class="cell-primary">${esc(l.action.replace(/_/g, " "))}</span></td>
                    <td>${l.old_status || l.new_status ? `${esc(l.old_status || "—")} &rarr; ${esc(l.new_status || "—")}` : "—"}</td>
                    <td>${esc(l.details)}</td>
                  </tr>`
                  )
                  .join("")}
              </tbody>
            </table>
          </div>
        </div>`;
    } else if (state.reportsTab === "rules") {
      const rules = await api("/api/admin/rules");
      const isAdmin = state.user && state.user.role === "SYSTEM_ADMIN";
      box.innerHTML = `
        <div class="card card-pad" style="max-width:720px;">
          <h3 class="card-title" style="margin-bottom:4px;">Policy &amp; threshold settings</h3>
          <p class="card-subtitle" style="margin-bottom:18px;">${isAdmin ? "Changes take effect immediately without restarting the server." : "Read-only view. Sign in as System Administrator to edit rules."}</p>
          <form id="rulesForm" onsubmit="saveSystemRules(event)">
            ${Object.entries(rules)
              .map(([k, v]) => {
                const meta = RULE_META[k] || { label: k.replace(/_/g, " "), hint: "", type: "text" };
                return `
                <div class="field">
                  <label for="rule-${esc(k)}">${esc(meta.label)}</label>
                  <input id="rule-${esc(k)}" data-rule-key="${esc(k)}" type="${meta.type}" value="${esc(v)}" ${isAdmin ? "" : "disabled"} />
                  ${meta.hint ? `<span class="field-hint">${esc(meta.hint)}</span>` : ""}
                </div>`;
              })
              .join("")}
            ${isAdmin ? `<div class="form-actions"><button type="submit" class="btn btn-primary">Save settings</button></div>` : ""}
          </form>
        </div>`;
    }
  } catch (err) {
    showToast(err.message, "error");
  }
}

async function sealClosedArchive() {
  try {
    const rec = await api("/api/archives/seal", { method: "POST", body: JSON.stringify({}) });
    showToast(`Sealed ${rec.archive_code} until ${formatDate(rec.retain_until)}.`, "ok");
    loadReports();
  } catch (err) {
    showToast(err.message, "error");
  }
}

async function viewArchive(id) {
  try {
    const rec = await api(`/api/archives/${id}`);
    let formatted = rec.dossier_snapshot_json;
    try {
      formatted = JSON.stringify(JSON.parse(rec.dossier_snapshot_json), null, 2);
    } catch (_) {}
    openModal({
      title: `Dossier — ${rec.archive_code}`,
      large: true,
      bodyHtml: `
        <p class="cell-sub" style="margin-top:0;margin-bottom:10px;">Protected until ${esc(formatDate(rec.retain_until))} · ${esc(rec.storage_location)}</p>
        <div class="code-block">${esc(formatted)}</div>`,
      footHtml: `<button class="btn btn-primary" onclick="closeModal()">Close</button>`,
    });
  } catch (err) {
    showToast(err.message, "error");
  }
}

async function attemptDeleteArchive(id) {
  try {
    await api(`/api/archives/${id}`, { method: "DELETE" });
    showToast("Archive deleted.", "ok");
    loadReports();
  } catch (err) {
    showToast(err.message, "error");
  }
}

async function saveSystemRules(ev) {
  ev.preventDefault();
  const updates = {};
  document.querySelectorAll("#rulesForm [data-rule-key]").forEach((input) => {
    updates[input.dataset.ruleKey] = input.value;
  });
  try {
    await api("/api/admin/rules", { method: "PUT", body: JSON.stringify({ updates }) });
    showToast("System rules updated.", "ok");
    loadReports();
  } catch (err) {
    showToast(err.message, "error");
  }
}

/* ---------- Bootstrap ---------- */
async function bootstrap() {
  document.getElementById("availDate").value = isoOffset(5);
  document.getElementById("reqDate").value = isoOffset(5);
  document.getElementById("planDate").value = isoOffset(30);

  if (state.token) {
    try {
      state.user = await api("/api/auth/me");
      await hydrateUserData();
    } catch (_) {
      state.token = "";
      state.user = null;
      localStorage.removeItem("qt13_token");
    }
  }
  navigate(state.user ? "availability" : "schedule");
}

bootstrap();
