// ============================================================
// Loaded on every page via base.html — clock + sidebar student list.
// Page-specific logic (charts, tables, KPI cards) lives in its own
// file (overview.js, log.js, analytics.js, eligibility.js) and is
// only loaded on the page that needs it.
// ============================================================

function escapeHtml(str) {
  const div = document.createElement("div");
  div.textContent = str;
  return div.innerHTML;
}

function updateClock() {
  const el = document.getElementById("clock");
  if (el) el.textContent = new Date().toLocaleTimeString([], { hour12: false });
}
updateClock();
setInterval(updateClock, 1000);

