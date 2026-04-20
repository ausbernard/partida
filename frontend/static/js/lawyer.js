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

  // Refresh home page data every time it's navigated to
  if (id === 'home' && pg) htmx.trigger(pg, 'refresh');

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

// ── Case panel tabs ───────────────────────────────────────────────────────────
function caseTab(btn, panelId) {
  btn.closest('.case-tab-bar').querySelectorAll('.case-tab-btn').forEach(b => b.classList.remove('on'));
  btn.classList.add('on');
  document.querySelectorAll('.case-tab-panel').forEach(p => p.classList.remove('on'));
  const panel = document.getElementById(panelId);
  panel.classList.add('on');
  // Timeline always re-fetches so it reflects latest published docs
  if (panelId === 'ctab-timeline') {
    const el = panel.querySelector('[hx-get]');
    if (el) htmx.trigger(el, 'refresh');
  }
}

// ── Preserve <details> open state across HTMX outerHTML re-renders ───────────
// outerHTML swaps detach the old element so HTMX events don't bubble reliably.
// MutationObserver watches for the new panel being inserted instead.
var _openDocDetails = new Set();

function _attachDocDetailTracking(panel) {
  panel.querySelectorAll('details[data-doc-id]').forEach(function (d) {
    d.addEventListener('toggle', function () {
      if (d.open) _openDocDetails.add(d.dataset.docId);
      else _openDocDetails.delete(d.dataset.docId);
    });
  });
}

(new MutationObserver(function (mutations) {
  mutations.forEach(function (m) {
    m.addedNodes.forEach(function (node) {
      if (node.nodeType !== 1) return;
      // Direct replacement of #case-docs-panel
      if (node.id === 'case-docs-panel') {
        _openDocDetails.forEach(function (id) {
          var d = node.querySelector('details[data-doc-id="' + id + '"]');
          if (d) d.open = true;
        });
        _attachDocDetailTracking(node);
      }
    });
  });
})).observe(document.body, { childList: true, subtree: true });

// ── Textarea auto-grow ────────────────────────────────────────────────────────
function lpAutoGrow(el) {
  el.style.height = 'auto';
  el.style.height = Math.min(el.scrollHeight, 140) + 'px';
}

// ── Doc delete confirm modal ──────────────────────────────────────────────────
let _pendingDocDelete = null;

function openDocDeleteModal(docId, householdId) {
  _pendingDocDelete = { docId, householdId };
  document.getElementById('doc-delete-modal').classList.add('on');
}

function cancelDocDelete() {
  _pendingDocDelete = null;
  document.getElementById('doc-delete-modal').classList.remove('on');
}

function confirmDocDelete() {
  if (!_pendingDocDelete) return;
  const { docId, householdId } = _pendingDocDelete;
  _pendingDocDelete = null;
  document.getElementById('doc-delete-modal').classList.remove('on');
  htmx.ajax('DELETE', `/lawyer/cases/${householdId}/docs/${docId}`, {
    target: '#case-docs-panel',
    swap: 'outerHTML',
  });
}

document.addEventListener('DOMContentLoaded', function () {
  const overlay = document.getElementById('doc-delete-modal');
  if (overlay) overlay.addEventListener('click', function (e) {
    if (e.target === this) cancelDocDelete();
  });
});

// ── New client modal ──────────────────────────────────────────────────────────
var _newClientFormHTML = null;

document.addEventListener('DOMContentLoaded', function () {
  const body = document.getElementById('new-client-modal-body');
  if (body) _newClientFormHTML = body.innerHTML;

  const overlay = document.getElementById('new-client-modal');
  if (overlay) {
    overlay.addEventListener('click', function (e) {
      if (e.target === this) closeNewClientModal();
    });
  }
});

function openNewClientModal() {
  const body = document.getElementById('new-client-modal-body');
  // Restore form if it was replaced by a success state
  if (body && _newClientFormHTML && !body.querySelector('form')) {
    body.innerHTML = _newClientFormHTML;
    htmx.process(body); // re-attach HTMX bindings
  }
  document.getElementById('new-client-modal').classList.add('on');
}

function closeNewClientModal() {
  document.getElementById('new-client-modal').classList.remove('on');
}

// ── Logout ─────────────────────────────────────────────────────────────────────
async function handleLogout() {
  await fetch('/auth/logout', { method: 'POST' });
  window.location.href = '/';
}
