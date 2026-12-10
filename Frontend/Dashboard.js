// ==========================================
// SECUREXSHARE - REAL BACKEND ACTIVITY FEED
// ==========================================

const $ = (selector) => document.querySelector(selector);

const rows = $("#activityRows");
const emptyState = $("#emptyState");
const searchInput = $("#searchInput");
const statusFilter = $("#statusFilter");

let activityEvents = [];
let activityLoading = false;

function formatEventDate(timestamp) {
  const date = new Date(timestamp);

  if (Number.isNaN(date.getTime())) {
    return "Invalid timestamp";
  }

  return date.toLocaleString();
}

function renderRows() {
  const query = searchInput.value.trim().toLowerCase();
  const selectedType = statusFilter.value;

  const filtered = activityEvents.filter((event) => {
    const action = String(event.action || "");
    const details = String(event.details || "");

    const matchesSearch = `${action} ${details}`.toLowerCase().includes(query);

    const matchesType =
      selectedType === "all" || action.toLowerCase() === selectedType;

    return matchesSearch && matchesType;
  });

  rows.replaceChildren();

  filtered.forEach((event) => {
    const tr = document.createElement("tr");

    const actionCell = document.createElement("td");
    actionCell.textContent = event.action || "UNKNOWN";

    const detailsCell = document.createElement("td");
    detailsCell.textContent = event.details || "No details available";

    const dateCell = document.createElement("td");
    dateCell.textContent = formatEventDate(event.timestamp);

    tr.append(actionCell, detailsCell, dateCell);
    rows.appendChild(tr);
  });

  if (emptyState) {
    emptyState.hidden = filtered.length > 0;
    if (filtered.length === 0) {
      emptyState.textContent = activityLoading
        ? "Loading activity..."
        : activityEvents.length === 0
          ? "No activity recorded yet."
          : "No matching activities found.";
    }
  }
}

function updateEventFilters() {
  const currentValue = statusFilter.value;

  const eventTypes = [
    ...new Set(
      activityEvents
        .map((event) => String(event.action || "").toLowerCase())
        .filter(Boolean),
    ),
  ].sort();

  statusFilter.replaceChildren();

  const allOption = document.createElement("option");
  allOption.value = "all";
  allOption.textContent = "All event types";
  statusFilter.appendChild(allOption);

  eventTypes.forEach((type) => {
    const option = document.createElement("option");
    option.value = type;
    option.textContent = type.replaceAll("_", " ");
    statusFilter.appendChild(option);
  });

  statusFilter.value = eventTypes.includes(currentValue) ? currentValue : "all";
}

async function loadActivityEvents() {
  activityLoading = true;
  renderRows();

  try {
    const response = await fetch("http://127.0.0.1:5000/api/events", {
      method: "GET",
      credentials: "include",
    });

    if (response.status === 401) {
      throw new Error("Please log in to view activity.");
    }

    if (!response.ok) {
      throw new Error(`Server error: ${response.status}`);
    }

    const data = await response.json();

    if (!Array.isArray(data)) {
      throw new Error("Invalid activity response.");
    }

    activityEvents = data;

    updateEventFilters();
    renderRows();
  } catch (error) {
    console.error("Activity loading failed:", error);

    if (emptyState) {
      emptyState.hidden = false;
      emptyState.textContent = error.message;
    }
  } finally {
    activityLoading = false;
  }
}

searchInput.addEventListener("input", renderRows);
statusFilter.addEventListener("change", renderRows);

// Load actual activity immediately.
loadActivityEvents();

// Refresh activity every 15 seconds.
setInterval(loadActivityEvents, 15000);

$("#searchInput").addEventListener("input", renderRows);
$("#statusFilter").addEventListener("change", renderRows);
renderRows();

let toastTimer;
function showToast(message) {
  const toast = $("#toast");
  toast.textContent = message;
  toast.classList.add("show");
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => toast.classList.remove("show"), 2600);
}

document.querySelectorAll(".review-button").forEach((button) => {
  button.addEventListener("click", () => {
    const item = button.closest(".alert-item");
    if (item.classList.contains("reviewed")) return;
    item.classList.add("reviewed");
    button.textContent = "Reviewed";
    const remaining = document.querySelectorAll(
      ".alert-item:not(.reviewed)",
    ).length;
    $(".alert-count").textContent = remaining;
    $("#alertMetric").textContent = String(remaining).padStart(2, "0");
    if (remaining === 0) $("#allClear").hidden = false;
    showToast("Demo alert marked as reviewed.");
  });
});
const chartColors = {
  cyan: "#36d5df",
  blue: "#598bff",
  grid: "rgba(132,151,176,.12)",
  text: "#8190a5",
};

let activityChart;
function buildActivityChart(days = 30) {
  const labels = Array.from({ length: days }, (_, index) => {
    const day = Math.max(1, 29 - Math.round((index * 29) / (days - 1 || 1)));
    return index % Math.max(1, Math.ceil(days / 6)) === 0 || index === days - 1
      ? `Oct ${day}`
      : "";
  });
  const uploads = Array.from({ length: days }, (_, index) =>
    Math.round(
      13 +
        9 * Math.sin(index * 0.58) +
        (index % 7) * 1.5 +
        (index % 5 === 0 ? 5 : 0),
    ),
  );
  const downloads = Array.from({ length: days }, (_, index) =>
    Math.round(9 + 6 * Math.cos(index * 0.49) + (index % 6) * 1.25),
  );
  const config = {
    type: "line",
    data: {
      labels,
      datasets: [
        {
          label: "Uploads",
          data: uploads,
          borderColor: chartColors.cyan,
          backgroundColor: "rgba(54,213,223,.11)",
          fill: true,
          tension: 0.4,
          borderWidth: 2,
          pointRadius: 0,
          pointHoverRadius: 4,
        },
        {
          label: "Downloads",
          data: downloads,
          borderColor: chartColors.blue,
          backgroundColor: "transparent",
          fill: false,
          tension: 0.4,
          borderWidth: 2,
          pointRadius: 0,
          pointHoverRadius: 4,
        },
      ],
    },
    options: {
      responsive: true,
      maintainAspectRatio: false,
      interaction: { intersect: false, mode: "index" },
      plugins: {
        legend: { display: false },
        tooltip: {
          backgroundColor: "#0a1422",
          borderColor: "#2a3c52",
          borderWidth: 1,
          titleColor: "#e8f1fa",
          bodyColor: "#a5b3c5",
          padding: 10,
          displayColors: true,
        },
      },
      scales: {
        x: {
          grid: { display: false },
          border: { display: false },
          ticks: {
            color: chartColors.text,
            font: { size: 9 },
            maxRotation: 0,
            autoSkip: false,
          },
        },
        y: {
          min: 0,
          max: 40,
          ticks: {
            stepSize: 10,
            color: chartColors.text,
            font: { size: 9 },
            padding: 8,
          },
          grid: { color: chartColors.grid, drawTicks: false },
          border: { display: false },
        },
      },
    },
  };
  if (activityChart) activityChart.destroy();
  activityChart = new Chart($("#activityChart"), config);
}

function buildStatusChart() {
  new Chart($("#statusChart"), {
    type: "doughnut",
    data: {
      labels: ["Completed", "Pending", "Failed"],
      datasets: [
        {
          data: [1166, 78, 40],
          backgroundColor: [chartColors.cyan, "#ffb65e", "#ff6d7d"],
          borderWidth: 0,
          hoverOffset: 4,
        },
      ],
    },
    options: {
      responsive: true,
      maintainAspectRatio: false,
      cutout: "76%",
      plugins: {
        legend: { display: false },
        tooltip: {
          backgroundColor: "#0a1422",
          borderColor: "#2a3c52",
          borderWidth: 1,
          titleColor: "#e8f1fa",
          bodyColor: "#a5b3c5",
          padding: 9,
        },
      },
    },
  });
}

function initCharts() {
  if (!window.Chart) {
    $("#activityChart").parentElement.innerHTML =
      '<p class="empty-state">Charts need an internet connection to load Chart.js.</p>';
    $("#statusChart").parentElement.innerHTML =
      '<p class="empty-state">Chart.js is unavailable offline.</p>';
    return;
  }
  buildActivityChart(30);
  buildStatusChart();
  $("#rangeSelect").addEventListener("change", (event) =>
    buildActivityChart(Number(event.target.value)),
  );
}
if (window.Chart) initCharts();
else window.addEventListener("load", initCharts, { once: true });

$("#exportButton").addEventListener("click", () => {
  const csvRows = [
    ["Event Type", "Details", "Timestamp"],
    ...activityEvents.map((event) => [
      event.action || "",
      event.details || "",
      event.timestamp || "",
    ]),
  ];

  const csv = csvRows
    .map((row) =>
      row.map((value) => `"${String(value).replaceAll('"', '""')}"`).join(","),
    )
    .join("\n");

  const link = document.createElement("a");

  link.href = URL.createObjectURL(
    new Blob([csv], { type: "text/csv;charset=utf-8" }),
  );

  link.download = "securexshare-activity.csv";
  link.click();

  URL.revokeObjectURL(link.href);
  showToast("Actual activity report downloaded.");
});


$("#menuButton").addEventListener("click", () =>
  $("#sidebar").classList.toggle("open"),
);
document
  .querySelectorAll(".side-nav a")
  .forEach((link) =>
    link.addEventListener("click", () =>
      $("#sidebar").classList.remove("open"),
    ),
  );

// ==========================================
// SECUREXSHARE BACKEND CONNECTION MONITOR
// ==========================================

async function checkBackendStatus() {
  const backendStatus = document.getElementById("backendStatus");
  const networkStatus = document.getElementById("networkStatus");
  const lastSystemCheck = document.getElementById("lastSystemCheck");

  try {
    const response = await fetch("http://127.0.0.1:5000/api/health", {
      method: "GET",
      credentials: "include",
    });

    if (!response.ok) {
      throw new Error(`HTTP error: ${response.status}`);
    }

    const data = await response.json();

    if (data.status === "ok") {
      if (backendStatus) backendStatus.textContent = "Connected";
      if (networkStatus) networkStatus.textContent = "Online";
    } else {
      throw new Error("Unexpected health response");
    }
  } catch (error) {
    console.error("Backend connection failed:", error);

    if (backendStatus) backendStatus.textContent = "Disconnected";
    if (networkStatus) networkStatus.textContent = "Offline";
  } finally {
    if (lastSystemCheck) {
      lastSystemCheck.textContent = new Date().toLocaleTimeString();
    }
  }
}

// Check immediately and repeat every 15 seconds
checkBackendStatus();
setInterval(checkBackendStatus, 15000);

// ==========================================
// SECUREXSHARE - LIVE NETWORK ANIMATION
// ==========================================

(function () {
  const canvas = document.getElementById("networkCanvas");
  if (!canvas) return;

  const ctx = canvas.getContext("2d");
  if (!ctx) return;

  let width = 0;
  let height = 0;
  let animationFrame;

  const packets = [];

  const connections = [
    { x: 0.25, y: 0.25 },
    { x: 0.75, y: 0.25 },
    { x: 0.25, y: 0.75 },
    { x: 0.75, y: 0.75 },
  ];

  function resizeCanvas() {
    const rect = canvas.getBoundingClientRect();
    const dpr = window.devicePixelRatio || 1;

    width = rect.width;
    height = rect.height;

    canvas.width = width * dpr;
    canvas.height = height * dpr;

    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
  }

  function createPacket() {
    packets.push({
      connection: Math.floor(Math.random() * connections.length),
      progress: 0,
      speed: 0.002 + Math.random() * 0.003,
      size: 2 + Math.random() * 2,
    });
  }

  function drawConnections() {
    const centerX = width / 2;
    const centerY = height / 2;

    connections.forEach((node, index) => {
      const targetX = width * node.x;
      const targetY = height * node.y;

      const gradient = ctx.createLinearGradient(
        centerX,
        centerY,
        targetX,
        targetY,
      );

      gradient.addColorStop(0, "rgba(0,230,255,0.8)");
      gradient.addColorStop(1, "rgba(0,130,255,0.15)");

      ctx.beginPath();
      ctx.moveTo(centerX, centerY);
      ctx.lineTo(targetX, targetY);

      ctx.strokeStyle = gradient;
      ctx.lineWidth = 1.5;
      ctx.shadowBlur = 12;
      ctx.shadowColor = "#00dfff";
      ctx.stroke();
      ctx.shadowBlur = 0;

      // Small glowing connection point
      ctx.beginPath();
      ctx.arc(targetX, targetY, 3, 0, Math.PI * 2);
      ctx.fillStyle = "#00eaff";
      ctx.shadowBlur = 12;
      ctx.shadowColor = "#00eaff";
      ctx.fill();
      ctx.shadowBlur = 0;
    });
  }

  function drawPackets() {
    packets.forEach((packet) => {
      const node = connections[packet.connection];

      const startX = width / 2;
      const startY = height / 2;

      const endX = width * node.x;
      const endY = height * node.y;

      const x = startX + (endX - startX) * packet.progress;
      const y = startY + (endY - startY) * packet.progress;

      ctx.beginPath();
      ctx.arc(x, y, packet.size, 0, Math.PI * 2);
      ctx.fillStyle = "#ffffff";
      ctx.shadowBlur = 18;
      ctx.shadowColor = "#00eaff";
      ctx.fill();
      ctx.shadowBlur = 0;

      packet.progress += packet.speed;
    });

    // Remove completed packets
    for (let i = packets.length - 1; i >= 0; i--) {
      if (packets[i].progress >= 1) {
        packets.splice(i, 1);
      }
    }

    if (packets.length < 12 && Math.random() < 0.08) {
      createPacket();
    }
  }

  function animateNetwork() {
    ctx.clearRect(0, 0, width, height);

    drawConnections();
    drawPackets();

    animationFrame = requestAnimationFrame(animateNetwork);
  }

  resizeCanvas();
  window.addEventListener("resize", resizeCanvas);

  if (width > 0 && height > 0) {
    animateNetwork();
  }

  document.addEventListener("visibilitychange", () => {
    if (document.hidden) {
      cancelAnimationFrame(animationFrame);
    } else {
      animateNetwork();
    }
  });
})();
