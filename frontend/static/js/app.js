// ── Logout ─────────────────────────────────────────────────────────────────
async function handleLogout() {
  await fetch('/auth/logout', { method: 'POST' });
  window.location.href = '/';
}

// ── Page-level tab switching ───────────────────────────────────────────────
function switchPageTab(key, el) {
  document.querySelectorAll('.page-tab').forEach(t => t.classList.remove('active'));
  el.classList.add('active');
}

// ── Member sub-tab switching ───────────────────────────────────────────────
function switchTab(key, el) {
  document.querySelectorAll('.member-tab').forEach(t => t.classList.remove('active'));
  el.classList.add('active');
}

function switchQueueTab(el) {
  document.querySelectorAll('#queue-member-tabs .member-tab').forEach(t => t.classList.remove('active'));
  el.classList.add('active');
}

function activateMemberTab(memberId) {
  const tab = document.querySelector(`.member-tab[hx-get="/members/${memberId}/documents"]`);
  if (tab) {
    document.querySelectorAll('.member-tab').forEach(t => t.classList.remove('active'));
    tab.classList.add('active');
  }
}

// Called from summary HTML member cards (rendered server-side)
function switchMemberTab(memberKey) {
  const map = { primary: 1, spouse: 2, child_1: 3, child_2: 4 };
  const idx = map[memberKey];
  const tabs = document.querySelectorAll('.member-tab');
  if (tabs[idx]) tabs[idx].click();
}

// ── Status picker ──────────────────────────────────────────────────────────
let _openPicker = null;

function editName(event, memberId) {
  event.stopPropagation();
  const container = document.getElementById(`name-${memberId}`);
  if (!container) return;

  const currentLabel = container.querySelector('.member-name-label');
  const current = currentLabel ? currentLabel.innerText.trim() : '';

  // Create input
  const input = document.createElement('input');
  input.type = 'text';
  input.value = current;
  input.className = 'name-input';
  input.maxLength = 40;
  input.dataset.original = current;

  // Replace container content with input
  container.innerHTML = '';
  container.appendChild(input);
  input.focus();
  input.select();

  let saved = false;

  async function saveName() {
    if (saved) return;
    saved = true;

    const newName = input.value.trim() || input.dataset.original;

    try {
      const response = await fetch(`/members/${memberId}/name`, {
        method: 'PUT',
        headers: { 'Content-Type': 'application/x-www-form-urlencoded' },
        body: `name=${encodeURIComponent(newName)}`
      });

      if (response.ok) {
        const html = await response.text();
        container.outerHTML = html;

        // Refresh dependent UI
        htmx.ajax('GET', '/summary', { target: '#doc-panel', swap: 'innerHTML' });
        htmx.ajax('GET', '/tabs', { target: '#family-tabs', swap: 'innerHTML' });
      } else {
        container.innerHTML = `<span class="member-name-label">${input.dataset.original}</span>
                               <button class="edit-name-btn" onclick="editName(event, '${memberId}')">✎</button>`;
      }
    } catch (error) {
      console.error('Name update failed:', error);
      container.innerHTML = `<span class="member-name-label">${input.dataset.original}</span>
                             <button class="edit-name-btn" onclick="editName(event, '${memberId}')">✎</button>`;
    }
  }

  input.addEventListener('blur', saveName);
  input.addEventListener('keydown', e => {
    if (e.key === 'Enter') {
      e.preventDefault();
      input.blur();
    }
    if (e.key === 'Escape') {
      saved = true;
      container.innerHTML = `<span class="member-name-label">${input.dataset.original}</span>
                             <button class="edit-name-btn" onclick="editName(event, '${memberId}')">✎</button>`;
    }
  });
}

function togglePicker(badgeEl) {
  const menu = badgeEl.closest('.status-picker').querySelector('.status-menu');
  const isOpen = menu.classList.contains('open');
  closeAllPickers();
  if (!isOpen) {
    // Position fixed relative to badge
    const rect = badgeEl.getBoundingClientRect();
    const menuH = 4 * 44; // approx height of 4 items
    const below = rect.bottom + 4 + menuH;
    if (below > window.innerHeight) {
      menu.style.top  = (rect.top - menuH - 4) + 'px';
    } else {
      menu.style.top  = (rect.bottom + 4) + 'px';
    }
    menu.style.right = (window.innerWidth - rect.right) + 'px';
    menu.classList.add('open');
    _openPicker = menu;
    document.getElementById('overlay').classList.remove('hidden');
  }
}

function closePicker(reload = false) {
  if (_openPicker) {
    _openPicker.classList.remove('open');
    _openPicker = null;
  }
  document.getElementById('overlay').classList.add('hidden');

  if (reload) {
    const activeTab = document.querySelector('.member-tab.active');
    if (activeTab) {
      const url = activeTab.textContent.trim() === 'All Members'
        ? '/summary'
        : activeTab.getAttribute('hx-get');
      if (url) htmx.ajax('GET', url, { target: '#doc-panel', swap: 'innerHTML' });
    }
  }
}

function showToast(msg) {
  const toast = document.getElementById('toast');
  toast.textContent = msg;
  toast.classList.add('show');
  clearTimeout(toast._timer);
  toast._timer = setTimeout(() => toast.classList.remove('show'), 3500);
}

function closeAllPickers() {
  document.querySelectorAll('.status-menu.open').forEach(m => m.classList.remove('open'));
  document.getElementById('overlay').classList.add('hidden');
  _openPicker = null;
}

// ── Header badge ───────────────────────────────────────────────────────────
function updateHeaderBadge(event) {
  // Placeholder — add header counter logic here if needed
}

document.body.addEventListener('htmx:afterSwap', function(evt) {
    if (evt.detail.target.id === 'main-content') {
        evt.detail.target.style.opacity = '0';
        requestAnimationFrame(() => {
            evt.detail.target.style.transition = 'opacity 0.2s ease';
            evt.detail.target.style.opacity = '1';
        });
    }
});

document.addEventListener('DOMContentLoaded', function () {
  document.body.addEventListener('htmx:afterRequest', function (evt) {
    const path = evt.detail.pathInfo?.requestPath || '';
    if (path.startsWith('/documents/') && path.endsWith('/status')) {
      closePicker(true);
    }
  });

  // ── HTMX error handling ────────────────────────────────────────────────
  document.body.addEventListener('htmx:responseError', function (evt) {
    const xhr = evt.detail.xhr;
    if (xhr.status === 409) {
      let msg = 'Complete all dependencies first';
      try {
        const body = JSON.parse(xhr.responseText);
        if (body.detail) msg = body.detail;
      } catch(e) {}
      closeAllPickers();
      showToast(msg);
      return;
    }
    if (xhr.status >= 400) {
      evt.detail.target.innerHTML = `<div class="error-banner">⚠ Something went wrong (${xhr.status}). Please try again.</div>`;
    }
  });
});
