const thresholdInput = document.getElementById("eligibilityThreshold");
const eligibilityExportBtn = document.getElementById("eligibilityExportBtn");
const eligibilityBody = document.getElementById("eligibilityBody");
const eligibilitySessionCount = document.getElementById("eligibilitySessionCount");

async function refreshEligibility() {
  if (document.hidden) return;
  if (!thresholdInput.checkValidity()) {document.getElementById("eligibilityStatus").textContent="Enter a percentage between 0 and 100.";eligibilityExportBtn.setAttribute("aria-disabled","true");return;}
  eligibilityExportBtn.setAttribute("aria-disabled","false");
  document.getElementById("eligibilityStatus").textContent="";
  const threshold = parseFloat(thresholdInput.value) || 0;
  eligibilityExportBtn.href = `/api/attendance/eligibility/export?threshold=${threshold}`;

  try {
    const res = await fetch(`/api/attendance/eligibility?threshold=${threshold}`);
    if (!res.ok) throw new Error("Threshold data unavailable");
    const data = await res.json();

    eligibilitySessionCount.textContent = `${data.total_days} recorded date${data.total_days === 1 ? "" : "s"}`;

    if (data.students.length === 0) {
      eligibilityBody.innerHTML = '<tr><td colspan="4" class="log-empty">No registered students yet.</td></tr>';
      return;
    }

    eligibilityBody.innerHTML = data.students.map(s => `
      <tr>
        <td><a class="student-inline-link" href="/students/lookup?name=${encodeURIComponent(s.name)}">${escapeHtml(s.name)}</a></td>
        <td>${s.present_days} / ${s.total_days}</td>
        <td>${s.percentage}%</td>
        <td>
          <span class="status-chip ${s.eligible ? "status-chip--eligible" : "status-chip--not-eligible"}">
            ${s.eligible ? "Meets threshold" : "Below threshold"}
          </span>
        </td>
      </tr>
    `).join("");
  } catch (err) {
    eligibilityBody.innerHTML='<tr><td colspan="4" class="log-empty">Threshold data could not load. Please try again.</td></tr>';
  }
}

thresholdInput.addEventListener("input", () => {
  clearTimeout(thresholdInput._debounce);
  thresholdInput._debounce = setTimeout(refreshEligibility, 400);
});

refreshEligibility();
setInterval(refreshEligibility, 30000);

eligibilityExportBtn.addEventListener("click",e=>{if(eligibilityExportBtn.getAttribute("aria-disabled")==="true"){e.preventDefault();thresholdInput.reportValidity();}});
