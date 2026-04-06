// ── Lawyer Portal — JS ───────────────────────────────────────────────────────
// All data rendering is handled server-side via HTMX.
// This file owns: sidebar toggle, active case highlight, textarea auto-grow.

// ── State ─────────────────────────────────────────────────────────────────────
let lp = {
  sidebarOpen: window.innerWidth > 768,
};

// ── Bootstrap ─────────────────────────────────────────────────────────────────
document.addEventListener('DOMContentLoaded', () => {
  applySidebarState();
});

// ── Sidebar toggle (Slack-style) ──────────────────────────────────────────────
function lpToggleSidebar() {
  lp.sidebarOpen = !lp.sidebarOpen;
  applySidebarState();
}

function applySidebarState() {
  const root   = document.querySelector('.lp-root');
  if (!root) return;
  const mobile = window.innerWidth <= 768;
  if (mobile) {
    root.classList.toggle('lp-sidebar-open', lp.sidebarOpen);
    root.classList.remove('lp-sidebar-collapsed');
  } else {
    root.classList.toggle('lp-sidebar-collapsed', !lp.sidebarOpen);
    root.classList.remove('lp-sidebar-open');
  }
}

// ── Active case highlight in sidebar ─────────────────────────────────────────
function lpSetActive(el) {
  document.querySelectorAll('.lp-case-item').forEach(i => i.classList.remove('active'));
  el.classList.add('active');
  if (window.innerWidth <= 768) {
    lp.sidebarOpen = false;
    applySidebarState();
  }
}

// ── Textarea auto-grow ────────────────────────────────────────────────────────
function lpAutoGrow(el) {
  el.style.height = 'auto';
  el.style.height = Math.min(el.scrollHeight, 140) + 'px';
}

// ── Logout ────────────────────────────────────────────────────────────────
async function handleLogout() {
  await fetch('/auth/logout', { method: 'POST' });
  window.location.href = '/';
}
