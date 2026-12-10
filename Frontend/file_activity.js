// SecureXShare — File Activity dashboard
// This page reads authenticated transfer history from the Flask backend.
// It does not create sample/demo activity records.

const API_BASE = "http://127.0.0.1:5000";
const HISTORY_ENDPOINT = `${API_BASE}/api/transfers/history`;
const REFRESH_INTERVAL_MS = 30000;

const $ = (selector) => document.querySelector(selector);

const elements = {
  sidebar: $("#sidebar"),
  menuButton: $("#menuButton"),
  connectionPill: $("#connectionPill"),
  connectionText: $("#connectionText"),
  sidebarConnection: $("#sidebarConnection"),
  sidebarStatusOrb: $("#sidebarStatusOrb"),
  feedMessage: $("#feedMessage"),
  lastUpdated: $("#lastUpdated"),
  totalActivities: $("#totalActivities"),
  sentActivities: $("#sentActivities"),
  receivedActivities: $("#receivedActivities"),
  unsuccessfulActivities: $("#unsuccessfulActivities"),
  activityRows: $("#activityRows"),
  emptyState: $("#emptyState"),
  recordCount: $("#recordCount"),
  showingCount: $("#showingCount"),
  searchInput: $("#searchInput"),
  directionFilter: $("#directionFilter"),
  statusFilter: $("#statusFilter"),
  clearFilters: $("#clearFilters"),
  exportButton: $("#exportButton"),
  refreshButton: $("#refreshButton"),
  weekChart: $("#weekChart"),
  weeklyTotal: $("#weeklyTotal"),
  timeline: $("#timeline"),
  toast: $("#toast")
};

let transferRecords = [];
let loading = false;
let toastTimer;

function showToast(message) {
  elements.toast.textContent = message;
  elements.toast.classList.add("show");
  window.clearTimeout(toastTimer);
  toastTimer = window.setTimeout(() => elements.toast.classList.remove("show"), 2800);
}

function setConnectionState(state, message) {
  elements.connectionPill.classList.remove("online", "offline");
  elements.sidebarStatusOrb.classList.remove("online", "offline");

  if (state === "online") {
    elements.connectionPill.classList.add("online");
    elements.sidebarStatusOrb.classList.add("online");
    elements.connectionText.textContent = "CONNECTED";
    elements.sidebarConnection.textContent = "Backend connected";
  } else if (state === "offline") {
    elements.connectionPill.classList.add("offline");
    elements.sidebarStatusOrb.classList.add("offline");
    elements.connectionText.textContent = "OFFLINE";
    elements.sidebarConnection.textContent = "Backend offline";
  } else {
    elements.connectionText.textContent = "CONNECTING";
    elements.sidebarConnection.textContent = "Checking connection";
  }

  if (message) elements.feedMessage.textContent = message;
}

function firstDefined(...values) {
  return values.find((value) => value !== undefined && value !== null && value !== "");
}

function normalizeRecord(record, index) {
  const filename = String(firstDefined(record.filename, record.file_name, record.name, "Unknown file"));
  const rawDirection = String(firstDefined(record.direction, record.transfer_direction, "")).toLowerCase();
  const direction = rawDirection.includes("receiv") || rawDirection === "incoming" ? "received" : "sent";
  const rawStatus = String(firstDefined(record.status, record.transfer_status, "unknown")).toLowerCase();
  const timestamp = firstDefined(record.sent_at, record.created_at, record.timestamp, record.downloaded_at);
  const size = Number(firstDefined(record.file_size, record.size, 0)) || 0;
  const otherUser = String(firstDefined(record.other_user, record.username, record.recipient, record.sender, "—"));

  return {
    id: firstDefined(record.id, record.transfer_id, index),
    filename,
    direction,
    status: rawStatus,
    timestamp,
    size,
    otherUser
  };
}

function getHistoryArray(payload) {
  if (Array.isArray(payload)) return payload;
  if (payload && Array.isArray(payload.history)) return payload.history;
  if (payload && Array.isArray(payload.transfers)) return payload.transfers;
  if (payload && Array.isArray(payload.records)) return payload.records;
  return null;
}

async function loadTransferHistory({ silent = false } = {}) {
  if (loading) return;
  loading = true;
  if (!silent) setConnectionState("connecting", "Retrieving file transfer history from the backend…");

  try {
    const response = await fetch(HISTORY_ENDPOINT, {
      method: "GET",
      credentials: "include",
      headers: { Accept: "application/json" }
    });

    if (response.status === 401) {
      throw new Error("Your session is not authenticated. Please sign in, then refresh this page.");
    }
    if (response.status === 403) {
      throw new Error("Your account is not permitted to view this transfer history.");
    }
    if (!response.ok) {
      throw new Error(`The history API returned HTTP ${response.status}.`);
    }

    const payload = await response.json();
    const records = getHistoryArray(payload);
    if (!records) {
      throw new Error("The history API response did not contain a history list.");
    }

    transferRecords = records.map(normalizeRecord).sort((a, b) => {
      const dateA = a.timestamp ? new Date(a.timestamp).getTime() : 0;
      const dateB = b.timestamp ? new Date(b.timestamp).getTime() : 0;
      return dateB - dateA;
    });

    setConnectionState("online", transferRecords.length
      ? "Connected. Showing file transfer records returned by the backend."
      : "Connected. The backend has not recorded any file transfers yet.");

    renderDashboard();
    elements.lastUpdated.textContent = new Date().toLocaleTimeString();
  } catch (error) {
    console.error("Could not load SecureXShare transfer history:", error);
    const isNetworkError = error instanceof TypeError;
    setConnectionState("offline", isNetworkError
      ? "Could not reach the Flask backend. Check that the server is running."
      : error.message);

    transferRecords = [];
    renderDashboard();
    elements.activityRows.innerHTML = `<tr><td colspan="6" class="loading-cell">${escapeHtml(error.message)}</td></tr>`;
    elements.emptyState.hidden = true;
  } finally {
    loading = false;
  }
}

function escapeHtml(value) {
  return String(value).replace(/[&<>"']/g, (character) => ({
    "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;"
  })[character]);
}

function formatSize(bytes) {
  if (!bytes || bytes < 0) return "—";
  if (bytes < 1024) return `${bytes} B`;
  const units = ["KB", "MB", "GB", "TB"];
  let size = bytes / 1024;
  let unit = 0;
  while (size >= 1024 && unit < units.length - 1) {
    size /= 1024;
    unit += 1;
  }
  return `${size.toFixed(size >= 10 ? 1 : 2)} ${units[unit]}`;
}

function formatDate(value) {
  if (!value) return "—";
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return "—";
  return date.toLocaleString([], {
    year: "numeric", month: "short", day: "2-digit",
    hour: "2-digit", minute: "2-digit"
  });
}

function getFileExtension(filename) {
  const extension = filename.includes(".") ? filename.split(".").pop().toLowerCase() : "file";
  if (extension === "jpeg") return "jpg";
  return extension.slice(0, 5);
}

function fileIconClass(extension) {
  if (extension === "pdf") return "pdf";
  if (["zip", "rar", "7z"].includes(extension)) return "zip";
  if (["png", "jpg", "gif", "webp", "svg"].includes(extension)) return "image";
  return "";
}

function statusClass(status) {
  if (["completed", "success", "successful", "downloaded"].includes(status)) return "completed";
  if (["pending", "processing", "in progress", "in-progress"].includes(status)) return "pending";
  if (["cancelled", "canceled"].includes(status)) return "cancelled";
  if (["failed", "rejected", "error"].includes(status)) return "failed";
  return "pending";
}

function filteredRecords() {
  const query = elements.searchInput.value.trim().toLowerCase();
  const direction = elements.directionFilter.value;
  const status = elements.statusFilter.value;

  return transferRecords.filter((record) => {
    const matchesQuery = !query || [
      record.filename, record.otherUser, record.direction, record.status
    ].some((value) => String(value).toLowerCase().includes(query));

    const matchesDirection = direction === "all" || record.direction === direction;
    const normalizedStatus = statusClass(record.status);
    const matchesStatus = status === "all" || normalizedStatus === status;
    return matchesQuery && matchesDirection && matchesStatus;
  });
}

function renderMetrics() {
  const sent = transferRecords.filter((record) => record.direction === "sent").length;
  const received = transferRecords.filter((record) => record.direction === "received").length;
  const unsuccessful = transferRecords.filter((record) =>
    ["failed", "cancelled", "canceled", "rejected", "error"].includes(record.status)
  ).length;

  elements.totalActivities.textContent = transferRecords.length.toLocaleString();
  elements.sentActivities.textContent = sent.toLocaleString();
  elements.receivedActivities.textContent = received.toLocaleString();
  elements.unsuccessfulActivities.textContent = unsuccessful.toLocaleString();
}

function renderTable() {
  const records = filteredRecords();
  elements.activityRows.replaceChildren();
  elements.recordCount.textContent = `${records.length} RECORD${records.length === 1 ? "" : "S"}`;
  elements.showingCount.textContent = `Showing ${records.length} of ${transferRecords.length} records`;
  elements.emptyState.hidden = records.length !== 0;

  if (!records.length) return;

  const fragment = document.createDocumentFragment();
  records.forEach((record) => {
    const extension = getFileExtension(record.filename);
    const row = document.createElement("tr");
    const fileCell = document.createElement("td");
    fileCell.innerHTML = `<div class="file-cell"><span class="file-type-icon ${fileIconClass(extension)}">${escapeHtml(extension.toUpperCase())}</span><span>${escapeHtml(record.filename)}</span></div>`;

    const userCell = document.createElement("td");
    userCell.textContent = record.otherUser;

    const directionCell = document.createElement("td");
    directionCell.innerHTML = `<span class="direction ${record.direction}">${record.direction === "sent" ? "↗ Sent" : "↙ Received"}</span>`;

    const dateCell = document.createElement("td");
    dateCell.textContent = formatDate(record.timestamp);

    const sizeCell = document.createElement("td");
    sizeCell.textContent = formatSize(record.size);

    const statusCell = document.createElement("td");
    const badge = document.createElement("span");
    badge.className = `status-badge ${statusClass(record.status)}`;
    badge.textContent = record.status.replace(/[_-]/g, " ");
    statusCell.append(badge);

    [fileCell, userCell, directionCell, dateCell, sizeCell, statusCell].forEach((cell) => row.append(cell));
    fragment.append(row);
  });
  elements.activityRows.append(fragment);
}

function renderWeekChart() {
  const now = new Date();
  const days = [];
  for (let offset = 6; offset >= 0; offset -= 1) {
    const date = new Date(now);
    date.setHours(0, 0, 0, 0);
    date.setDate(date.getDate() - offset);
    const nextDay = new Date(date);
    nextDay.setDate(nextDay.getDate() + 1);
    const count = transferRecords.filter((record) => {
      if (!record.timestamp) return false;
      const timestamp = new Date(record.timestamp);
      return timestamp >= date && timestamp < nextDay;
    }).length;
    days.push({ label: date.toLocaleDateString([], { weekday: "short" }), count });
  }

  elements.weekChart.replaceChildren();
  const max = Math.max(1, ...days.map((day) => day.count));
  const total = days.reduce((sum, day) => sum + day.count, 0);
  elements.weeklyTotal.textContent = total.toLocaleString();

  if (!transferRecords.length) {
    const empty = document.createElement("div");
    empty.className = "chart-empty";
    empty.textContent = "No transfer history available";
    elements.weekChart.append(empty);
    return;
  }

  days.forEach((day) => {
    const column = document.createElement("div");
    column.className = "day-column";
    const track = document.createElement("div");
    track.className = "bar-track";
    const bar = document.createElement("div");
    bar.className = "day-bar";
    bar.style.height = `${Math.max(3, (day.count / max) * 100)}%`;
    bar.title = `${day.count} transfer${day.count === 1 ? "" : "s"}`;
    const label = document.createElement("span");
    label.className = "day-label";
    label.textContent = day.label;
    track.append(bar);
    column.append(track, label);
    elements.weekChart.append(column);
  });
}

function renderTimeline() {
  elements.timeline.replaceChildren();
  const latest = transferRecords.slice(0, 5);
  if (!latest.length) {
    const empty = document.createElement("div");
    empty.className = "timeline-empty";
    empty.textContent = "No recent transfer records.";
    elements.timeline.append(empty);
    return;
  }

  latest.forEach((record) => {
    const item = document.createElement("div");
    item.className = "timeline-item";
    const dot = document.createElement("span");
    dot.className = "timeline-dot";
    const copy = document.createElement("div");
    copy.className = "timeline-copy";
    const title = document.createElement("strong");
    title.textContent = record.filename;
    const description = document.createElement("p");
    description.textContent = `${record.direction === "sent" ? "Sent to" : "Received from"} ${record.otherUser} · ${record.status}`;
    const time = document.createElement("time");
    time.textContent = formatDate(record.timestamp);
    copy.append(title, description, time);
    item.append(dot, copy);
    elements.timeline.append(item);
  });
}

function renderDashboard() {
  renderMetrics();
  renderTable();
  renderWeekChart();
  renderTimeline();
}

function exportCsv() {
  const records = filteredRecords();
  if (!records.length) {
    showToast("There are no records to export.");
    return;
  }

  const headers = ["File name", "Other user", "Direction", "Date and time", "File size (bytes)", "Status"];
  const rows = records.map((record) => [
    record.filename, record.otherUser, record.direction,
    record.timestamp || "", record.size, record.status
  ]);
  const csv = [headers, ...rows]
    .map((row) => row.map((value) => `"${String(value).replace(/"/g, '""')}"`).join(","))
    .join("\r\n");

  const blob = new Blob(["\uFEFF", csv], { type: "text/csv;charset=utf-8;" });
  const url = URL.createObjectURL(blob);
  const link = document.createElement("a");
  link.href = url;
  link.download = `securexshare-file-activity-${new Date().toISOString().slice(0, 10)}.csv`;
  document.body.append(link);
  link.click();
  link.remove();
  URL.revokeObjectURL(url);
  showToast("Activity report exported.");
}

elements.menuButton.addEventListener("click", () => elements.sidebar.classList.toggle("open"));
elements.refreshButton.addEventListener("click", () => loadTransferHistory());
elements.exportButton.addEventListener("click", exportCsv);
elements.searchInput.addEventListener("input", renderTable);
elements.directionFilter.addEventListener("change", renderTable);
elements.statusFilter.addEventListener("change", renderTable);
elements.clearFilters.addEventListener("click", () => {
  elements.searchInput.value = "";
  elements.directionFilter.value = "all";
  elements.statusFilter.value = "all";
  renderTable();
});

document.addEventListener("click", (event) => {
  if (window.innerWidth <= 900 &&
      elements.sidebar.classList.contains("open") &&
      !elements.sidebar.contains(event.target) &&
      !elements.menuButton.contains(event.target)) {
    elements.sidebar.classList.remove("open");
  }
});

loadTransferHistory();
window.setInterval(() => loadTransferHistory({ silent: true }), REFRESH_INTERVAL_MS);
