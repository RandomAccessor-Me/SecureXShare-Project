const records = [
  {
    name: "Q4_Financial_Report.pdf",
    user: "Alex Morgan",
    initials: "AM",
    type: "PDF",
    date: "Oct 28, 10:42 AM",
    size: "24.8 MB",
    status: "Completed",
  },
  {
    name: "Product_Roadmap_2026.xlsx",
    user: "Sarah Chen",
    initials: "SC",
    type: "XLSX",
    date: "Oct 28, 10:18 AM",
    size: "8.2 MB",
    status: "Completed",
  },
  {
    name: "Design_Assets_Final.zip",
    user: "Jordan Lee",
    initials: "JL",
    type: "ZIP",
    date: "Oct 28, 9:56 AM",
    size: "156.4 MB",
    status: "Pending",
  },
  {
    name: "Client_Onboarding_Guide.pdf",
    user: "Priya Patel",
    initials: "PP",
    type: "PDF",
    date: "Oct 28, 9:34 AM",
    size: "12.1 MB",
    status: "Completed",
  },
  {
    name: "Team_Photos_Oct.zip",
    user: "Alex Morgan",
    initials: "AM",
    type: "ZIP",
    date: "Oct 28, 9:18 AM",
    size: "84.6 MB",
    status: "Failed",
  },
  {
    name: "Brand_Refresh_Preview.png",
    user: "Sarah Chen",
    initials: "SC",
    type: "PNG",
    date: "Oct 27, 4:52 PM",
    size: "6.8 MB",
    status: "Completed",
  },
];

const $ = (selector) => document.querySelector(selector);
const rows = $("#activityRows");
const emptyState = $("#emptyState");
const iconClass = (type) =>
  ({ PDF: "pdf", ZIP: "zip", PNG: "img" })[type] || "";

function renderRows() {
  const query = $("#searchInput").value.trim().toLowerCase();
  const status = $("#statusFilter").value;
  const filtered = records.filter((item) => {
    const matchesQuery = `${item.name} ${item.user} ${item.type}`
      .toLowerCase()
      .includes(query);
    return (
      matchesQuery && (status === "all" || item.status.toLowerCase() === status)
    );
  });
  rows.innerHTML = filtered
    .map(
      (item) => `<tr>
    <td><span class="file-name"><span class="file-icon ${iconClass(item.type)}">${item.type === "PDF" ? "▤" : item.type === "ZIP" ? "▣" : "▧"}</span>${item.name}</span></td>
    <td><span class="user-cell"><span class="user-dot">${item.initials}</span>${item.user}</span></td>
    <td>${item.type}</td><td>${item.date}</td><td>${item.size}</td>
    <td><span class="status-badge ${item.status.toLowerCase()}">${item.status}</span></td>
  </tr>`,
    )
    .join("");
  emptyState.hidden = filtered.length > 0;
}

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

@app.route("/api/health", methods=["GET"])
def health_check():
    return jsonify({
        "status": "ok",
        "message": "SecureXShare backend is running"
    }), 200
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
  const csv = [
    "File name,User,Type,Date,Size,Status",
    ...records.map((item) =>
      [item.name, item.user, item.type, item.date, item.size, item.status]
        .map((value) => `"${value.replaceAll('"', '""')}"`)
        .join(","),
    ),
  ].join("\n");
  const link = document.createElement("a");
  link.href = URL.createObjectURL(
    new Blob([csv], { type: "text/csv;charset=utf-8" }),
  );
  link.download = "securexshare-demo-activity.csv";
  link.click();
  URL.revokeObjectURL(link.href);
  showToast("Demo activity report downloaded.");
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
