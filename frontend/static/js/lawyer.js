// ── Lawyer Portal — JS ───────────────────────────────────────────────────────

// ── Sidebar ───────────────────────────────────────────────────────────────────
function toggleSidebar() {
  document.querySelector('.app').classList.toggle('sb-open');
}

function closeSidebar() {
  document.querySelector('.app').classList.remove('sb-open');
}

function _isMobile() {
  return window.innerWidth <= 768;
}

// ── Page navigation ───────────────────────────────────────────────────────────
function go(id) {
  document.querySelectorAll('.pg').forEach(p => p.classList.remove('on'));
  const pg = document.getElementById('pg-' + id);
  if (pg) pg.classList.add('on');

  document.querySelectorAll('.ni').forEach(n => n.classList.remove('on'));
  document.querySelectorAll('.ci').forEach(c => c.classList.remove('on'));

  const niMap = { home: 0, clients: 1, messages: 2, rules: 3 };
  if (niMap[id] !== undefined) {
    const navItems = document.querySelectorAll('.ni');
    if (navItems[niMap[id]]) navItems[niMap[id]].classList.add('on');
  }

  if (typeof renderRules === 'function' && id === 'rules') renderRules();

  if (_isMobile()) closeSidebar();
}

// Called after HTMX loads a case panel into #pg-case
function lpSetCaseActive(el) {
  document.querySelectorAll('.pg').forEach(p => p.classList.remove('on'));
  const pg = document.getElementById('pg-case');
  if (pg) pg.classList.add('on');

  document.querySelectorAll('.ni').forEach(n => n.classList.remove('on'));
  document.querySelectorAll('.ci').forEach(c => c.classList.remove('on'));
  if (el) el.classList.add('on');

  if (_isMobile()) closeSidebar();
}

// ── Textarea auto-grow ────────────────────────────────────────────────────────
function lpAutoGrow(el) {
  el.style.height = 'auto';
  el.style.height = Math.min(el.scrollHeight, 140) + 'px';
}

// ── Logout ─────────────────────────────────────────────────────────────────────
async function handleLogout() {
  await fetch('/auth/logout', { method: 'POST' });
  window.location.href = '/';
}
