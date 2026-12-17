/* Status is display-only. Saving attendance is exclusively a backend operation. */
(() => {
  const camera = document.getElementById('attendanceCamera');
  const panel = document.getElementById('verificationPanel');
  const title = document.getElementById('verificationTitle');
  const message = document.getElementById('verificationMessage');
  const feed = document.getElementById('feedStatus');
  const resultBox = document.getElementById('lastResult');
  const resultText = document.getElementById('lastResultText');
  const resultAge = document.getElementById('lastResultAge');
  const viewfinder = document.getElementById('attendanceViewfinder');
  const symbol = document.getElementById('verificationSymbol');
  const initialSymbol = symbol.innerHTML;
  let timer, stopped = false, inFlight = false, previousSuccess = '', lastAnnouncement = '';
  const setText = (element, text) => { if (element.textContent !== text) element.textContent = text; };
  camera.addEventListener('load', () => setText(feed, 'Preview connected'));
  camera.addEventListener('error', () => { setText(feed, 'Preview unavailable'); });
  document.getElementById('retryCamera').addEventListener('click', () => {
    const url = new URL(camera.src, location.href); url.searchParams.set('_refresh', Date.now());
    camera.src = url.href; setText(feed,'Reconnecting…');
  });
  async function poll() {
    if (stopped || document.hidden || inFlight) return;
    inFlight = true;
    try {
      const res = await fetch('/api/verification/status', {cache:'no-store'});
      if (!res.ok) throw new Error(`HTTP ${res.status}`);
      const data = await res.json();
      const current = String(data.message || 'Waiting for camera analysis');
      const stale = Number(data.age_seconds) > 10;
      const freshResult = data.last_result && data.result_age_seconds !== null && Number(data.result_age_seconds) <= 15;
      const saved = freshResult && /: (Attendance saved|Already recorded today)$/.test(data.last_result);
      let label = 'Face the camera', state = 'waiting';
      if (/unavailable|error|failed|only one|no registered match/i.test(current)) { label = /no registered match/i.test(current) ? 'No registered match' : 'Let’s check the camera'; state = 'error'; }
      else if (/recognising/i.test(current)) { label = 'Recognising your face'; state = 'scanning'; }
      else if (/^challenge/i.test(current)) { label = 'Follow the on-screen instruction'; state = 'scanning'; }
      else if (/blink|turn naturally/i.test(current)) { label = 'Now blink or turn naturally'; state = 'scanning'; }
      // A historical success never overrides the current person's wait/error state.
      else if (saved && current === 'Face check completed' && !stale) { label = /Already recorded today$/.test(data.last_result) ? 'Already checked in today' : 'Attendance recorded'; state = 'success'; }
      if (stale) { label = 'Waiting for a fresh update'; state = 'waiting'; }
      panel.dataset.state = state;
      setText(title,label);
      setText(message,stale ? `${current} · last update ${Math.round(data.age_seconds)}s ago` : current);
      viewfinder.classList.toggle('is-scanning', state === 'scanning');
      if (state === 'success') symbol.textContent = '✓'; else if (symbol.innerHTML !== initialSymbol) symbol.innerHTML = initialSymbol;
      resultBox.hidden = !freshResult;
      if (freshResult) { setText(resultText,String(data.last_result)); setText(resultAge,`${Math.round(data.result_age_seconds)} seconds ago`); }
      if (saved && state === 'success' && previousSuccess !== data.last_result) {
        previousSuccess = data.last_result;
        if (lastAnnouncement !== data.last_result) { window.attendToast?.(data.last_result); lastAnnouncement = data.last_result; }
      }
      if (!freshResult) { previousSuccess = ''; lastAnnouncement = ''; }
    } catch (_) {
      panel.dataset.state = 'error';setText(title,'Connection interrupted');
      setText(message,'Check that the server is running. We’ll reconnect automatically.');
      resultBox.hidden = true;viewfinder.classList.remove('is-scanning');symbol.innerHTML = initialSymbol;
    } finally { inFlight=false; if (!stopped) timer = setTimeout(poll, 250); }
  }
  document.addEventListener('visibilitychange', () => { clearTimeout(timer); if (!document.hidden) poll(); });
  window.addEventListener('pagehide', () => { stopped=true;clearTimeout(timer);camera.removeAttribute('src'); });
  poll();
})();
