// ── Settings helpers ────────────────────────────────────────────────────────
function settingsToggle(hideId, showId) {
  document.getElementById(hideId).style.display = 'none';
  document.getElementById(showId).style.display = '';
}
function settingsHideBtn(btn) { btn.style.display = 'none'; }
function settingsShowBtn(btnId) {
  const btn = document.getElementById(btnId);
  if (btn) btn.style.display = '';
}

async function saveMemberName(memberId) {
  const input = document.getElementById(`settings-name-input-${memberId}`);
  const newName = input.value.trim();
  if (!newName) return;

  const res = await fetch(`/members/${memberId}/name`, {
    method: 'PUT',
    headers: { 'Content-Type': 'application/x-www-form-urlencoded' },
    body: `name=${encodeURIComponent(newName)}`,
  });

  if (res.ok) {
    document.getElementById(`settings-member-name-${memberId}`)?.remove();
    settingsToggle(`settings-member-edit-${memberId}`, `settings-member-view-${memberId}`);
    document.querySelector(`#settings-member-view-${memberId} .settings-member-name`).textContent = newName;
    settingsShowBtn(`settings-member-btn-${memberId}`);
    showToast('Name updated');
  } else {
    showToast('Failed to update name');
  }
}

// ── Logout ─────────────────────────────────────────────────────────────────
async function handleLogout() {
  await fetch('/auth/logout', { method: 'POST' });
  await firebase.auth().signOut();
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

let _activeMemberId = null;

function activateMemberCard(memberId) {
  _activeMemberId = memberId;
  document.querySelectorAll('#member-cards .mc').forEach(c => c.classList.remove('mc-active'));
  const card = document.getElementById('mc-' + memberId);
  if (card) card.classList.add('mc-active');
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
    const rightVal = window.innerWidth - rect.right;
    menu.style.left = '';
    menu.style.right = '';
    if (window.innerWidth - rightVal - 148 < 8) {
      menu.style.left = Math.max(8, rect.left) + 'px';
    } else {
      menu.style.right = rightVal + 'px';
    }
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

// ── Document detail ────────────────────────────────────────────────────────

function selectDetailStatus(btn, docId, statusKey) {
  const grid = btn.closest('.detail-status-grid');
  grid.querySelectorAll('.detail-status-btn').forEach(b => b.classList.remove('selected'));
  btn.classList.add('selected');
  const hidden = document.getElementById('selected-status-' + docId);
  if (hidden) hidden.value = statusKey;
}

function updateExpiryBadge(input, docId) {
  const badge = document.getElementById('expiry-badge-' + docId);
  if (!badge) return;
  const val = input.value;
  if (!val) { badge.textContent = ''; badge.className = 'detail-validity-badge'; return; }
  const expiry = new Date(val);
  const today = new Date();
  const months = (expiry.getFullYear() - today.getFullYear()) * 12 + (expiry.getMonth() - today.getMonth());
  if (months > 0) {
    badge.textContent = '\u2713 ' + months + ' months remaining';
    badge.className = 'detail-validity-badge valid';
  } else {
    badge.textContent = '\u26a0 Expired';
    badge.className = 'detail-validity-badge expired';
  }
}

async function saveDocDetail(docId, memberId, memberName) {
  const fieldsEl = document.getElementById('detail-fields-' + docId);
  const docType = fieldsEl ? fieldsEl.dataset.docType : null;
  const metadata = {};

  if (fieldsEl) {
    fieldsEl.querySelectorAll('[data-meta]').forEach(el => {
      metadata[el.dataset.meta] = el.value.trim() || null;
    });
  }

  // Reconstruct PROCESS steps array (step dates are inside the steps list, not [data-meta])
  if (docType === 'PROCESS') {
    const stepRows = document.querySelectorAll('#process-steps-' + docId + ' .detail-step-row');
    metadata.steps = Array.from(stepRows).map(row => ({
      label: row.dataset.stepLabel,
      completed_date: row.querySelector('input[type="date"]').value || null,
    }));
  }

  const selectedStatus = document.getElementById('selected-status-' + docId);
  const statusVal = selectedStatus ? selectedStatus.value : null;

  const saveBtn = document.querySelector('.detail-save-btn');
  if (saveBtn) { saveBtn.disabled = true; saveBtn.textContent = 'Saving\u2026'; }

  try {
    if (statusVal) {
      const res = await fetch('/documents/' + docId + '/status', {
        method: 'PATCH',
        headers: { 'Content-Type': 'application/x-www-form-urlencoded' },
        body: 'status=' + encodeURIComponent(statusVal) + '&family_member_id=' + memberId,
      });
      if (!res.ok) {
        const body = await res.json().catch(() => ({}));
        showToast(body.detail || 'Status update failed');
        return;
      }
    }

    if (fieldsEl) {
      const res = await fetch('/documents/' + docId + '/metadata', {
        method: 'PATCH',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ family_member_id: memberId, metadata }),
      });
      if (!res.ok) {
        const body = await res.json().catch(() => ({}));
        showToast(body.detail || 'Save failed');
        return;
      }
    }

    // Update the "\u2197 Open link" anchor immediately without a reload
    if (fieldsEl) {
      const linkInput = fieldsEl.querySelector('[data-meta="link_url"]');
      if (linkInput) {
        const linkVal = linkInput.value.trim();
        let anchor = linkInput.nextElementSibling;
        if (linkVal) {
          if (anchor && anchor.tagName === 'A') {
            anchor.href = linkVal;
          } else {
            anchor = document.createElement('a');
            anchor.href = linkVal;
            anchor.target = '_blank';
            anchor.rel = 'noopener';
            anchor.style.cssText = 'display:inline-block;margin-top:6px;font-size:.8rem;color:var(--green);text-decoration:none';
            anchor.textContent = '\u2197 Open link';
            linkInput.insertAdjacentElement('afterend', anchor);
          }
        } else if (anchor && anchor.tagName === 'A') {
          anchor.remove();
        }
      }
    }

    showToast('Saved ' + (memberName ? memberName + '\u2019s entry' : 'entry'));
  } catch (e) {
    showToast('Save failed. Please try again.');
  } finally {
    if (saveBtn) {
      saveBtn.disabled = false;
      saveBtn.textContent = 'Save ' + (memberName ? memberName + '\u2019s entry' : 'entry');
    }
  }
}


async function applyDocToAllMembers(docId, memberIds) {
  const fieldsEl = document.getElementById('detail-fields-' + docId);
  if (!fieldsEl) return;
  const docType = fieldsEl.dataset.docType;
  const metadata = {};
  fieldsEl.querySelectorAll('[data-meta]').forEach(el => {
    metadata[el.dataset.meta] = el.value.trim() || null;
  });
  if (docType === 'PROCESS') {
    const stepRows = document.querySelectorAll('#process-steps-' + docId + ' .detail-step-row');
    metadata.steps = Array.from(stepRows).map(row => ({
      label: row.dataset.stepLabel,
      completed_date: row.querySelector('input[type="date"]').value || null,
    }));
  }
  const statusVal = document.getElementById('selected-status-' + docId)?.value;

  try {
    for (const mid of memberIds) {
      if (statusVal) {
        await fetch('/documents/' + docId + '/status', {
          method: 'PATCH',
          headers: { 'Content-Type': 'application/x-www-form-urlencoded' },
          body: 'status=' + encodeURIComponent(statusVal) + '&family_member_id=' + mid,
        });
      }
      await fetch('/documents/' + docId + '/metadata', {
        method: 'PATCH',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ family_member_id: mid, metadata }),
      });
    }
    showToast('Applied to all members');
  } catch (e) {
    showToast('Failed to apply to all members');
  }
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
    if (evt.detail.target.id === 'member-cards' && _activeMemberId) {
        activateMemberCard(_activeMemberId);
    }
});

document.addEventListener('DOMContentLoaded', function () {
  document.body.addEventListener('htmx:afterRequest', function (evt) {
    const path = evt.detail.pathInfo?.requestPath || '';
    if (path.startsWith('/documents/') && path.endsWith('/status')) {
      const ok = evt.detail.xhr?.status >= 200 && evt.detail.xhr?.status < 300;
      if (!ok) return;

      const elt    = evt.detail.elt?.closest('[data-status]') || evt.detail.elt;
      const status = elt?.dataset?.status || '';
      const memberId = String(elt?.dataset?.memberId || '');
      const docId  = path.split('/')[2];

      const picker = document.getElementById(`picker-${docId}-${memberId}`);
      if (picker) {
        // Summary view — update in-place, no panel reload
        const statusCss = status.replace('not_started', 'notstarted').replace('in_progress', 'started');
        const tag = picker.querySelector('.doc-member-tag');
        if (tag) {
          tag.className = tag.className.replace(/\bs-\w+\b/, `s-${statusCss}`);
          const card = picker.closest('.doc-section-card');
          if (card && card.dataset.shared === '1') {
            const label = status.replace(/_/g, ' ').replace(/\b\w/g, l => l.toUpperCase());
            const textNode = Array.from(tag.childNodes).find(n => n.nodeType === 3 && n.textContent.trim());
            if (textNode) textNode.textContent = label;
          }
        }
        const row = picker.closest('.doc-row-v2');
        if (row) {
          const dot = row.querySelector('.doc-left-dot');
          const statuses = Array.from(row.querySelectorAll('.doc-member-tag'))
            .map(t => { const m = t.className.match(/\bs-(\w+)\b/); return m ? m[1] : 'notstarted'; });
          let dotCls = 's-notstarted';
          if (statuses.every(c => c === 'finished'))  dotCls = 's-finished';
          else if (statuses.includes('blocked'))       dotCls = 's-blocked';
          else if (statuses.includes('started'))       dotCls = 's-started';
          if (dot) dot.className = dot.className.replace(/\bs-\w+\b/, dotCls);
          const title = row.querySelector('.doc-title-v2');
          if (title) title.classList.toggle('finished-title', dotCls === 's-finished');
        }
        htmx.ajax('GET', '/summary/stats', {target: '#member-cards', swap: 'innerHTML'});
        return;
      }

      // Member docs view — update pill and dot in-place
      const badge = document.getElementById(`badge-${docId}-${memberId}`);
      if (badge) {
        const statusCss = status.replace('not_started', 'notstarted').replace('in_progress', 'started');
        const labels = {not_started: 'Not Started', in_progress: 'In Progress', finished: 'Finished', blocked: 'Blocked'};
        const pill = badge.querySelector('.mdoc-pill');
        if (pill) {
          pill.className = pill.className.replace(/\bs-\w+\b/, `s-${statusCss}`);
          pill.textContent = labels[status] || status;
        }
        const row = badge.closest('.mdoc-row');
        if (row) {
          const dot = row.querySelector('.mdoc-dot');
          if (dot) dot.className = dot.className.replace(/\bs-\w+\b/, `s-${statusCss}`);
          const title = row.querySelector('.mdoc-title');
          if (title) title.classList.toggle('finished-title', status === 'finished');
        }
        closeAllPickers();
        htmx.ajax('GET', '/summary/stats', {target: '#member-cards', swap: 'innerHTML'});
        return;
      }

      closePicker(true);
    }
  });

  // ── HTMX error handling ────────────────────────────────────────────────
  document.body.addEventListener('htmx:responseError', function (evt) {
    const xhr = evt.detail.xhr;
    if (xhr.status === 401) {
      window.location.href = '/';
      return;
    }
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
      const elt = evt.detail.elt;
      const deleteUrl = elt && elt.getAttribute('hx-delete');
      if (deleteUrl && xhr.status >= 500 && !elt.dataset.deleteRetried) {
        elt.dataset.deleteRetried = '1';
        const target = elt.getAttribute('hx-target');
        setTimeout(() => htmx.ajax('DELETE', deleteUrl, { target, swap: 'outerHTML' }), 800);
        return;
      }
      closeAllPickers();
      showToast('Something went wrong. Please try again.');
    }
  });
});
