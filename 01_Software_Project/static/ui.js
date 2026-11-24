/* Shared presentation only. Backend permissions and attendance decisions are unchanged. */
(() => {
  document.addEventListener('visibilitychange', () => document.documentElement.classList.toggle('is-page-hidden', document.hidden));
  const menu = document.querySelector('.menu-toggle');
  const sidebar = document.getElementById('mainSidebar');
  const backdrop = document.querySelector('.sidebar-backdrop');
  let previousFocus = null;
  function setMenu(open) {
    if (!menu || !sidebar) return;
    if (open) {previousFocus = document.activeElement;sidebar.inert=false;}
    sidebar.classList.toggle('is-open', open);
    backdrop.classList.toggle('is-open', open);
    menu.setAttribute('aria-expanded', String(open));
    document.body.style.overflow = open ? 'hidden' : '';
    if (open) sidebar.querySelector('.sidebar-close')?.focus();
    else previousFocus?.focus();
  }
  menu?.addEventListener('click', () => setMenu(!sidebar.classList.contains('is-open')));
  backdrop?.addEventListener('click', () => setMenu(false));
  document.querySelector('.sidebar-close')?.addEventListener('click', () => setMenu(false));
  document.addEventListener('keydown', e => {
    if (!sidebar?.classList.contains('is-open')) return;
    if (e.key === 'Escape') setMenu(false);
    if (e.key === 'Tab') {
      const elements = [...sidebar.querySelectorAll('a,button,input')].filter(el => el.offsetParent !== null);
      const first = elements[0], last = elements[elements.length - 1];
      if (e.shiftKey && document.activeElement === first) { e.preventDefault(); last.focus(); }
      else if (!e.shiftKey && document.activeElement === last) { e.preventDefault(); first.focus(); }
    }
  });
  window.matchMedia('(min-width: 761px)').addEventListener('change', e => { if (e.matches && sidebar?.classList.contains('is-open')) setMenu(false); });
  const date = document.getElementById('todayDate');
  if (date) date.textContent = new Date().toLocaleDateString('en-GB', {weekday:'short',day:'numeric',month:'short',year:'numeric'});
  const password = document.getElementById('loginPassword');
  const toggle = document.getElementById('passwordToggle');
  toggle?.addEventListener('click', () => {
    const show = password.type === 'password';
    password.type = show ? 'text' : 'password';
    toggle.setAttribute('aria-label', show ? 'Hide password' : 'Show password');
    toggle.setAttribute('aria-pressed', String(show));
  });
  document.querySelector('.auth-form')?.addEventListener('submit', () => {
    const button = document.getElementById('loginSubmit');
    button.disabled = true; button.textContent = 'Signing in…'; button.setAttribute('aria-busy','true');
  });
  window.attendToast = message => {
    const region = document.getElementById('toastRegion');
    if (!region) return;
    region.replaceChildren();
    const toast = document.createElement('div'); toast.className = 'toast'; toast.textContent = message;
    region.append(toast); setTimeout(() => toast.remove(), 5000);
  };
  async function cloudStatus() {
    const label = document.getElementById('cloudSyncStatus');
    if (!label || document.hidden) return;
    try {
      const response = await fetch('/api/sync/status', {cache:'no-store'});
      if (!response.ok) throw new Error('Status unavailable');
      const data = await response.json();
      label.textContent = data.mode === 'cloud' ? 'Firestore dashboard · station queue checked locally' : data.enabled ? `Cloud configured · ${data.pending} pending` : `Local storage · ${data.pending} queued for cloud`;
    } catch (_) { label.textContent = 'Cloud status unavailable · check connection'; }
  }
  cloudStatus(); setInterval(cloudStatus, 10000);
  document.addEventListener('visibilitychange', () => { if (!document.hidden) cloudStatus(); });
  // Prevent hidden navigation controls from receiving focus on small screens.
  function updateNavAccess() {
    if (!sidebar) return;
    sidebar.inert = window.innerWidth <= 760 && !sidebar.classList.contains('is-open');
  }
  if (sidebar) {
    new MutationObserver(updateNavAccess).observe(sidebar, {attributes:true,attributeFilter:['class']});
    window.addEventListener('resize', updateNavAccess); updateNavAccess();
  }
})();

// One-time scroll reveals; no extra work on the live camera card.
(() => {
 if (window.matchMedia('(prefers-reduced-motion: reduce)').matches || !('IntersectionObserver' in window)) return;
 const observer=new IntersectionObserver(entries=>{entries.forEach(entry=>{if(entry.isIntersecting){entry.target.classList.add('is-visible');observer.unobserve(entry.target);}});},{threshold:.06});
 document.querySelectorAll('.main > .card, .profile-panels > .card, #studentProfile > .card').forEach(element=>{element.classList.add('motion-reveal');observer.observe(element);});
})();
