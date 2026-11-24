let currentRange = "today";
let statsRequest = 0;

const statsStatus = document.getElementById("statsStatus");
const camera = document.getElementById("overviewCamera");
const cameraStatus = document.getElementById("cameraStatus");

const RANGE_LABELS = {
  today: { present: "Present Today", absent: "Absent Today" },
  week:  { present: "Checked in · 7 days", absent: "No check-in · 7 days" },
  month: { present: "Checked in · 30 days", absent: "No check-in · 30 days" },
};

async function refreshStats() {
  if (document.hidden) return;
  const request = ++statsRequest;
  try {
    const res = await fetch(`/api/attendance/stats?range=${currentRange}`);
    if (!res.ok) throw new Error(`HTTP ${res.status}`);
    const s = await res.json();
    if (request !== statsRequest) return;
    document.getElementById("kpiTotal").textContent = s.total_registered;
    document.getElementById("kpiPresent").textContent = s.present_today;
    document.getElementById("kpiAbsent").textContent = s.absent_today;
    document.getElementById("kpiPercent").textContent = s.attendance_percentage + "%";

    statsStatus.textContent = "Attendance totals up to date";
  } catch (err) {
    if (request !== statsRequest) return;
    statsStatus.textContent = "Attendance totals could not refresh";
    console.error("Failed to refresh stats:", err);
  }
}

async function refreshLatestLog() {
  if (document.hidden) return;
  const body = document.getElementById("logBody");
  try {
    const res = await fetch("/api/attendance");
    if (!res.ok) throw new Error(`HTTP ${res.status}`);
    const rows = await res.json();

    if (rows.length === 0) {
      body.innerHTML = '<tr><td colspan="3" class="log-empty">No check-ins yet today.</td></tr>';
      return;
    }

    body.innerHTML = rows.slice(0, 8).map(r => `
      <tr>
        <td><a class="student-inline-link" href="/students/lookup?name=${encodeURIComponent(r.name)}">${escapeHtml(r.name)}</a></td>
        <td>${escapeHtml(r.time)}</td>
        <td><span class="status-chip">Verified</span></td>
      </tr>
    `).join("");
  } catch (err) {
    body.innerHTML = '<tr><td colspan="3" class="log-empty">Check-ins could not load.</td></tr>';
    console.error("Failed to refresh latest log:", err);
  }
}

const rangeButtons = document.querySelectorAll(".overview-controls .pill");
rangeButtons.forEach(btn => {
  btn.addEventListener("click", () => {
    rangeButtons.forEach(button => {
      button.classList.toggle("pill--active", button === btn);
      button.setAttribute("aria-pressed", String(button === btn));
    });
    currentRange = btn.dataset.range;
    const labels = RANGE_LABELS[currentRange];
    document.getElementById("kpiPresentLabel").textContent = labels.present;
    document.getElementById("kpiAbsentLabel").textContent = labels.absent;
    for (const id of ["kpiPresent", "kpiAbsent", "kpiPercent"]) {
      document.getElementById(id).textContent = "—";
    }
    statsStatus.textContent = "Loading attendance totals…";
    refreshStats();
  });
});

if (camera && cameraStatus) {
const cameraWait = setTimeout(() => {
  cameraStatus.textContent = "Waiting for camera";
}, 6000);
camera.addEventListener("load", () => {
  clearTimeout(cameraWait);
  camera.classList.add("is-connected");
  cameraStatus.textContent = "Preview connected";
});
camera.addEventListener("error", () => {
  clearTimeout(cameraWait);
  camera.classList.remove("is-connected");
  cameraStatus.textContent = "Preview unavailable";
});
camera.src = camera.dataset.src;
}

refreshStats();
refreshLatestLog();
setInterval(refreshStats, 5000);
setInterval(refreshLatestLog, 4000);
