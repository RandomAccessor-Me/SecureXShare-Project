// SecureXShare File Transfers dashboard
// API base must match the address/port used by your Flask backend.
const API_BASE = "http://127.0.0.1:5000";
const $ = (selector) => document.querySelector(selector);

const state = { sent: [], received: [], all: [], filtered: [] };
const rows = $("#transferRows");
const toast = $("#toast");

function showToast(message, isError = false) {
  toast.textContent = message;
  toast.classList.toggle("error", isError);
  toast.classList.add("show");
  window.clearTimeout(showToast.timer);
  showToast.timer = window.setTimeout(() => toast.classList.remove("show"), 3400);
}

function unwrapList(payload, preferredKeys = []) {
  if (Array.isArray(payload)) return payload;
  if (!payload || typeof payload !== "object") return [];
  for (const key of [...preferredKeys, "transfers", "history", "records", "files", "data"]) {
    if (Array.isArray(payload[key])) return payload[key];
  }
  return [];
}

function firstValue(record, keys, fallback = "") {
  for (const key of keys) {
    const value = record?.[key];
    if (value !== undefined && value !== null && value !== "") return value;
  }
  return fallback;
}

function normalizeTransfer(record, direction) {
  const id = firstValue(record, ["transfer_id", "id", "file_id"], null);
  const filename = firstValue(record, ["filename", "file_name", "name"], "Unnamed file");
  const contact = direction === "sent"
    ? firstValue(record, ["receiver", "receiver_username", "recipient", "recipient_username", "other_user", "receiver_id"], "Recipient")
    : firstValue(record, ["sender", "sender_username", "from_user", "other_user", "sender_id"], "Sender");
  const status = String(firstValue(record, ["status", "transfer_status"], "unknown")).toLowerCase();
  const date = firstValue(record, ["sent_at", "created_at", "timestamp", "uploaded_at", "received_at", "downloaded_at"], "");
  const size = Number(firstValue(record, ["file_size", "size", "filesize"], 0)) || 0;
  return { ...record, id, filename, contact, status, date, size, direction };
}

function formatSize(bytes) {
  if (!bytes) return "—";
  const units = ["B", "KB", "MB", "GB", "TB"];
  let value = bytes, index = 0;
  while (value >= 1024 && index < units.length - 1) { value /= 1024; index++; }
  return `${value.toFixed(index === 0 ? 0 : 1)} ${units[index]}`;
}

function formatDate(value) {
  if (!value) return "—";
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return String(value);
  return date.toLocaleString([], { month: "short", day: "numeric", year: "numeric", hour: "2-digit", minute: "2-digit" });
}

function statusLabel(status) {
  if (["complete", "completed", "success", "successful", "downloaded"].includes(status)) return "completed";
  if (["pending", "waiting", "processing", "in_progress"].includes(status)) return "pending";
  if (["failed", "error", "rejected"].includes(status)) return status === "rejected" ? "rejected" : "failed";
  if (["cancelled", "canceled"].includes(status)) return "cancelled";
  return "unknown";
}

function escapeHTML(value) {
  return String(value ?? "").replace(/[&<>"']/g, (char) => ({
    "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;"
  })[char]);
}

function renderStats() {
  const total = state.all.length;
  const attention = state.all.filter(item => ["pending", "failed", "cancelled", "canceled", "rejected", "error"].includes(item.status)).length;
  $("#totalTransfers").textContent = total;
  $("#sentTransfers").textContent = state.sent.length;
  $("#receivedTransfers").textContent = state.received.length;
  $("#attentionTransfers").textContent = attention;
  $("#directionTotal").textContent = total;
  $("#sentLegend").textContent = state.sent.length;
  $("#receivedLegend").textContent = state.received.length;

  const sentPercent = total ? state.sent.length / total * 100 : 50;
  const receivedPercent = total ? state.received.length / total * 100 : 50;
  $("#directionDonut").style.background = total
    ? `conic-gradient(var(--blue) 0 ${sentPercent}%, var(--green) ${sentPercent}% 100%)`
    : "conic-gradient(#20364c 0 100%)";
}

function renderTable() {
  const search = $("#searchInput").value.trim().toLowerCase();
  const direction = $("#directionFilter").value;
  const status = $("#statusFilter").value;
  state.filtered = state.all.filter(item => {
    const matchesSearch = !search || `${item.filename} ${item.contact}`.toLowerCase().includes(search);
    const matchesDirection = direction === "all" || item.direction === direction;
    const matchesStatus = status === "all" || statusLabel(item.status) === status;
    return matchesSearch && matchesDirection && matchesStatus;
  });

  $("#recordCount").textContent = `${state.filtered.length} record${state.filtered.length === 1 ? "" : "s"}`;
  $("#emptyState").hidden = state.filtered.length !== 0;
  rows.innerHTML = "";

  if (!state.filtered.length) {
    rows.innerHTML = `<tr><td colspan="7"><div class="loading-state">No matching transfer records.</div></td></tr>`;
    return;
  }

  rows.innerHTML = state.filtered.map(item => {
    const directionIcon = item.direction === "sent" ? "↗" : "↙";
    const label = statusLabel(item.status);
    const action = item.direction === "received"
      ? `<button class="row-action" data-action="download" data-id="${escapeHTML(item.id ?? "")}" ${item.id == null ? "disabled" : ""}>Download</button>`
      : `<button class="row-action danger" data-action="cancel" data-id="${escapeHTML(item.id ?? "")}" ${item.id == null || !["pending", "processing", "in_progress"].includes(item.status) ? "disabled" : ""}>Cancel</button>`;
    return `<tr>
      <td><div class="file-cell"><span class="file-icon">▤</span><div><div class="file-name" title="${escapeHTML(item.filename)}">${escapeHTML(item.filename)}</div><span class="file-sub">${escapeHTML(item.id == null ? "Transfer ID unavailable" : `ID: ${item.id}`)}</span></div></div></td>
      <td>${escapeHTML(item.contact)}</td>
      <td><span class="direction ${item.direction}">${directionIcon} ${item.direction === "sent" ? "Outgoing" : "Incoming"}</span></td>
      <td>${escapeHTML(formatDate(item.date))}</td>
      <td>${escapeHTML(formatSize(item.size))}</td>
      <td><span class="status-badge ${label}">${label}</span></td>
      <td>${action}</td>
    </tr>`;
  }).join("");
}

function renderRecent() {
  const recent = [...state.all].sort((a, b) => new Date(b.date || 0) - new Date(a.date || 0)).slice(0, 5);
  const target = $("#recentList");
  if (!recent.length) {
    target.innerHTML = `<div class="recent-empty">No transfer events have been returned by the backend yet.</div>`;
    return;
  }
  target.innerHTML = recent.map(item => `
    <div class="recent-item">
      <span class="recent-symbol">${item.direction === "sent" ? "↗" : "↙"}</span>
      <div><strong title="${escapeHTML(item.filename)}">${escapeHTML(item.filename)}</strong>
      <small>${item.direction === "sent" ? "Sent to" : "Received from"} ${escapeHTML(item.contact)} · ${escapeHTML(formatDate(item.date))}</small></div>
    </div>`).join("");
}

async function fetchJSON(path, options = {}) {
  const response = await fetch(`${API_BASE}${path}`, {
    credentials: "include",
    ...options,
    headers: { ...(options.headers || {}) }
  });
  const payload = await response.json().catch(() => ({}));
  if (!response.ok) {
    const error = new Error(payload.message || payload.error || `Request failed (${response.status})`);
    error.status = response.status;
    throw error;
  }
  return payload;
}

function setConnection(connected, message) {
  const pill = $("#connectionPill");
  pill.classList.toggle("connected", connected);
  pill.classList.toggle("disconnected", !connected);
  $("#connectionText").textContent = message;
}

async function loadTransfers() {
  rows.innerHTML = `<tr><td colspan="7"><div class="loading-state"><span class="loader"></span> Syncing transfer records...</div></td></tr>`;
  try {
    const [sentPayload, receivedPayload] = await Promise.all([
      fetchJSON("/api/transfers/sent"),
      fetchJSON("/api/transfers/received")
    ]);
    state.sent = unwrapList(sentPayload, ["sent", "sent_transfers"]).map(item => normalizeTransfer(item, "sent"));
    state.received = unwrapList(receivedPayload, ["received", "received_transfers"]).map(item => normalizeTransfer(item, "received"));
    state.all = [...state.sent, ...state.received];
    renderStats();
    renderTable();
    renderRecent();
    setConnection(true, "Backend connected");
    $("#lastUpdated").textContent = `Last synced ${new Date().toLocaleTimeString([], { hour: "2-digit", minute: "2-digit", second: "2-digit" })}`;
  } catch (error) {
    setConnection(false, error.status === 401 ? "Login required" : "Backend unavailable");
    rows.innerHTML = `<tr><td colspan="7"><div class="loading-state">${escapeHTML(error.message)}. Check Flask and your login session.</div></td></tr>`;
    $("#lastUpdated").textContent = "Unable to sync transfer records";
    if (error.status === 401) showToast("Please log in to SecureXShare before viewing transfers.", true);
    else if (error.status === 403) showToast("Your account does not have permission to view these transfers.", true);
    else showToast("Could not load transfers. Check that Flask is running.", true);
    state.sent = []; state.received = []; state.all = [];
    renderStats(); renderRecent();
  }
}

async function handleRowAction(event) {
  const button = event.target.closest("button[data-action]");
  if (!button || button.disabled) return;
  const id = button.dataset.id;
  const action = button.dataset.action;

  if (action === "download") {
    // Uses the existing transfer download route.
    window.location.href = `${API_BASE}/api/transfers/${encodeURIComponent(id)}/download`;
    return;
  }

  if (action === "cancel") {
    if (!window.confirm("Cancel this outgoing transfer?")) return;
    try {
      await fetchJSON(`/api/transfers/${encodeURIComponent(id)}/cancel`, { method: "POST" });
      showToast("Transfer cancellation request submitted.");
      await loadTransfers();
    } catch (error) {
      showToast(error.message || "Unable to cancel this transfer.", true);
    }
  }
}

async function sendFile(event) {
  event.preventDefault();
  const file = $("#fileInput").files[0];
  const recipientId = $("#recipientId").value.trim();
  if (!file || !recipientId) {
    showToast("Choose a file and enter a recipient user ID.", true);
    return;
  }

  const button = $("#sendButton");
  button.disabled = true;
  button.textContent = "Uploading file...";
  try {
    const uploadData = new FormData();
    uploadData.append("file", file); // Change this key only if your /api/files/upload route expects another name.
    const uploaded = await fetchJSON("/api/files/upload", { method: "POST", body: uploadData });
    const fileId = firstValue(uploaded, ["file_id", "id"], null);
    if (fileId == null) throw new Error("Upload succeeded but the API response did not include file_id.");

    button.textContent = "Creating transfer...";
    // Expected send payload: { file_id, receiver_id }. Adjust these two keys to match your Flask route if needed.
    await fetchJSON("/api/transfers/send", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ file_id: fileId, receiver_id: recipientId })
    });

    $("#sendForm").reset();
    $("#selectedFile").textContent = "No file selected";
    showToast("File uploaded and transfer request submitted.");
    await loadTransfers();
  } catch (error) {
    showToast(error.message || "The file transfer could not be created.", true);
  } finally {
    button.disabled = false;
    button.innerHTML = "↗ Upload &amp; send file";
  }
}

function exportCSV() {
  if (!state.filtered.length) {
    showToast("There are no transfer records to export.", true);
    return;
  }
  const columns = ["filename", "contact", "direction", "date", "size", "status", "id"];
  const lines = [columns.join(","), ...state.filtered.map(item =>
    columns.map(key => `"${String(key === "size" ? formatSize(item[key]) : item[key] ?? "").replace(/"/g, '""')}"`).join(",")
  )];
  const blob = new Blob([lines.join("\n")], { type: "text/csv;charset=utf-8" });
  const url = URL.createObjectURL(blob);
  const link = document.createElement("a");
  link.href = url; link.download = "securexshare-transfers.csv"; link.click();
  URL.revokeObjectURL(url);
}

$("#searchInput").addEventListener("input", renderTable);
$("#directionFilter").addEventListener("change", renderTable);
$("#statusFilter").addEventListener("change", renderTable);
$("#transferRows").addEventListener("click", handleRowAction);
$("#refreshButton").addEventListener("click", loadTransfers);
$("#exportButton").addEventListener("click", exportCSV);
$("#sendForm").addEventListener("submit", sendFile);
$("#fileInput").addEventListener("change", () => {
  $("#selectedFile").textContent = $("#fileInput").files[0]?.name || "No file selected";
});
$("#newTransferButton").addEventListener("click", () => $("#sendPanel").scrollIntoView({ behavior: "smooth", block: "center" }));
$("#menuButton").addEventListener("click", () => $("#sidebar").classList.toggle("open"));

loadTransfers();
window.setInterval(loadTransfers, 30000);
