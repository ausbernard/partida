// ── Lawyer Portal — JS ───────────────────────────────────────────────────────

const LP_CASES = [
  {
    id: "C001", client: "Maria Santos", flag: "🇧🇷", visaType: "H-1B Petition",
    status: "Active", urgency: "normal", unread: 2,
    opened: "2024-01-15", deadline: "2024-04-15",
    employer: "TechCorp Inc.", nationality: "Brazilian",
    email: "maria.santos@email.com", phone: "+1 (415) 555-0192",
    progress: 60,
    milestones: [
      { label: "Retainer Signed",     date: "Jan 15", done: true,  note: "Engagement letter executed" },
      { label: "Documents Collected", date: "Feb 02", done: true,  note: "All initial docs received" },
      { label: "Petition Drafted",    date: "Feb 28", done: true,  note: "I-129 + support letter done" },
      { label: "Attorney Review",     date: "Mar 10", done: false, note: "Currently in review" },
      { label: "USCIS Filing",        date: "Apr 01", done: false, note: "Target: Premium processing" },
      { label: "Receipt Notice",      date: "Apr 10", done: false, note: "Estimated 3–5 business days" },
      { label: "Approval / RFE",      date: "Jun 30", done: false, note: "Standard: ~3 months" },
    ],
    documents: [
      { name: "Passport (Maria Santos).pdf",  size: "2.4 MB", date: "Feb 01", status: "verified" },
      { name: "Employment Offer Letter.pdf",  size: "1.1 MB", date: "Jan 28", status: "verified" },
      { name: "I-129 Draft.pdf",              size: "3.8 MB", date: "Feb 28", status: "review"   },
      { name: "Degree Certificate.pdf",       size: "0.9 MB", date: "Feb 02", status: "verified" },
      { name: "LCA Approval.pdf",             size: "0.5 MB", date: "Feb 15", status: "verified" },
      { name: "Pay Stubs (3 months).pdf",     size: "1.2 MB", date: "—",      status: "missing"  },
    ],
    messages: [
      { id: 1, from: "lawyer", text: "Hello Maria! I've reviewed your employment offer. We're ready to start the H-1B petition. First step is collecting your documents.", ts: "Jan 15, 9:14 AM" },
      { id: 2, from: "client", text: "Thank you! I'm so relieved to have expert help. What do you need from me first?", ts: "Jan 15, 9:32 AM" },
      { id: 3, from: "lawyer", text: "Please upload your passport, degree certificates, and last 3 pay stubs. I'll prepare the I-129 form once I have those.", ts: "Jan 15, 9:40 AM" },
      { id: 4, from: "system", text: "📎 Passport (Maria Santos).pdf uploaded", ts: "Feb 01, 11:05 AM" },
      { id: 5, from: "client", text: "I uploaded my passport! Still gathering the pay stubs from HR.", ts: "Feb 01, 11:06 AM" },
      { id: 6, from: "lawyer", text: "Got it — passport looks great. No rush on the pay stubs, we have time. I'll start drafting the petition support letter.", ts: "Feb 01, 2:20 PM" },
    ],
  },
  {
    id: "C002", client: "Wei Zhang", flag: "🇨🇳", visaType: "EB-2 Green Card",
    status: "Review", urgency: "high", unread: 0,
    opened: "2023-09-01", deadline: "2024-05-30",
    employer: "Quantum Labs", nationality: "Chinese",
    email: "wei.zhang@qlabs.com", phone: "+1 (212) 555-0847",
    progress: 80,
    milestones: [
      { label: "Retainer Signed",       date: "Sep 01", done: true,  note: "" },
      { label: "PERM Labor Cert.",       date: "Oct 20", done: true,  note: "Approved Oct 20" },
      { label: "I-140 Filed",            date: "Nov 15", done: true,  note: "Premium processing" },
      { label: "I-140 Approved",         date: "Dec 02", done: true,  note: "Approved in 8 days" },
      { label: "Priority Date Current",  date: "Mar 01", done: true,  note: "VB March 2024" },
      { label: "I-485 Filed",            date: "Mar 20", done: false, note: "Ready to file" },
      { label: "Interview / Approval",   date: "Jul 2024", done: false, note: "Estimated" },
    ],
    documents: [
      { name: "I-140 Approval.pdf",    size: "0.8 MB", date: "Dec 02", status: "verified" },
      { name: "PERM Cert.pdf",         size: "1.5 MB", date: "Oct 20", status: "verified" },
      { name: "I-485 Draft.pdf",       size: "4.2 MB", date: "Mar 18", status: "review"   },
      { name: "Medical Exam (I-693)",  size: "2.1 MB", date: "Mar 15", status: "verified" },
      { name: "Birth Certificate.pdf", size: "0.4 MB", date: "Sep 10", status: "verified" },
    ],
    messages: [
      { id: 1, from: "lawyer", text: "Wei, excellent news — your priority date became current in the March 2024 Visa Bulletin! We should file I-485 immediately.", ts: "Mar 01, 8:00 AM" },
      { id: 2, from: "client", text: "That is incredible news! I have been waiting for this for so long. What do we do next?", ts: "Mar 01, 8:45 AM" },
      { id: 3, from: "lawyer", text: "I've already started drafting the I-485. I need you to complete a medical exam (I-693) with a USCIS-certified physician. I'll send you a list.", ts: "Mar 01, 9:10 AM" },
      { id: 4, from: "system", text: "📎 Medical Exam (I-693).pdf uploaded", ts: "Mar 15, 3:30 PM" },
      { id: 5, from: "client", text: "Medical exam done and uploaded. The doctor said everything looks good.", ts: "Mar 15, 3:31 PM" },
    ],
  },
  {
    id: "C003", client: "Arjun Patel", flag: "🇮🇳", visaType: "O-1A Petition",
    status: "Pending", urgency: "normal", unread: 1,
    opened: "2024-02-10", deadline: "2024-06-01",
    employer: "Self-Sponsored", nationality: "Indian",
    email: "arjun.patel@dev.io", phone: "+1 (650) 555-0334",
    progress: 35,
    milestones: [
      { label: "Retainer Signed",    date: "Feb 10", done: true,  note: "" },
      { label: "Evidence Collected", date: "Mar 01", done: true,  note: "Patents + publications" },
      { label: "Expert Letters",     date: "Apr 01", done: false, note: "3 letters needed" },
      { label: "Petition Drafted",   date: "Apr 20", done: false, note: "" },
      { label: "USCIS Filing",       date: "May 01", done: false, note: "" },
      { label: "Approval",           date: "Jun 01", done: false, note: "Standard processing" },
    ],
    documents: [
      { name: "CV + Publication List.pdf", size: "0.6 MB", date: "Feb 12", status: "verified" },
      { name: "Patent 1 (USPTO).pdf",      size: "1.8 MB", date: "Feb 14", status: "verified" },
      { name: "Patent 2 (USPTO).pdf",      size: "2.1 MB", date: "Feb 14", status: "verified" },
      { name: "Expert Letter 1.pdf",       size: "—",      date: "—",      status: "missing"  },
      { name: "Expert Letter 2.pdf",       size: "—",      date: "—",      status: "missing"  },
    ],
    messages: [
      { id: 1, from: "lawyer", text: "Arjun, your profile is exceptional — 3 patents, 12 publications, and conference speaking history. This is a strong O-1A case.", ts: "Feb 10, 2:00 PM" },
      { id: 2, from: "client", text: "Thank you! I've uploaded my CV and both patents. What else do you need?", ts: "Feb 12, 10:00 AM" },
      { id: 3, from: "lawyer", text: "We need 3 expert recommendation letters from prominent figures in your field. I'll draft templates for you to send to colleagues.", ts: "Feb 12, 11:30 AM" },
      { id: 4, from: "client", text: "I have two colleagues at MIT who can write letters. Is that sufficient?", ts: "Mar 01, 9:15 AM" },
    ],
  },
  {
    id: "C004", client: "Elena Popescu", flag: "🇷🇴", visaType: "Asylum Claim",
    status: "Urgent", urgency: "urgent", unread: 3,
    opened: "2023-11-20", deadline: "2024-04-03",
    employer: "N/A", nationality: "Romanian",
    email: "elena.popescu@mail.ro", phone: "+1 (718) 555-0021",
    progress: 70,
    milestones: [
      { label: "Initial Consultation", date: "Nov 20", done: true,  note: "Fear of persecution documented" },
      { label: "I-589 Filed",          date: "Dec 15", done: true,  note: "Within 1-year deadline" },
      { label: "Biometrics",           date: "Jan 08", done: true,  note: "Completed" },
      { label: "Hearing Prep",         date: "Mar 25", done: true,  note: "Mock interview completed" },
      { label: "Merits Hearing",       date: "Apr 03", done: false, note: "⚠ RESCHEDULED — URGENT" },
      { label: "Decision",             date: "TBD",    done: false, note: "" },
    ],
    documents: [
      { name: "I-589 Application.pdf",             size: "5.2 MB", date: "Dec 15", status: "verified" },
      { name: "Country Condition Evidence.pdf",    size: "8.1 MB", date: "Dec 10", status: "verified" },
      { name: "Personal Declaration.pdf",          size: "1.4 MB", date: "Dec 01", status: "verified" },
      { name: "Police Report (translated).pdf",    size: "0.9 MB", date: "Nov 25", status: "verified" },
      { name: "Hearing Brief.pdf",                 size: "3.3 MB", date: "Mar 20", status: "review"   },
    ],
    messages: [
      { id: 1, from: "system", text: "⚠ ALERT: Hearing rescheduled to April 3rd — 6 days from now", ts: "Mar 28, 7:00 AM", alert: true },
      { id: 2, from: "lawyer", text: "Elena, urgent — your hearing has been moved to April 3rd. We must meet this week to finalize your testimony prep. Are you available Wednesday afternoon?", ts: "Mar 28, 7:15 AM" },
      { id: 3, from: "client", text: "Yes, Wednesday 2pm works. I am very nervous. Is everything going to be okay?", ts: "Mar 28, 8:30 AM" },
      { id: 4, from: "lawyer", text: "I understand — this is stressful. But your case is very strong. We've documented everything thoroughly. Wednesday we'll go through every question the judge might ask. You're prepared.", ts: "Mar 28, 9:00 AM" },
      { id: 5, from: "client", text: "Thank you. I will be there. Should I bring anything?", ts: "Mar 28, 9:45 AM" },
    ],
  },
];

// ── State ─────────────────────────────────────────────────────────────────────
let lp = {
  cases:       LP_CASES.map(c => ({ ...c, messages: [...c.messages], documents: [...c.documents] })),
  activeId:    "C001",
  tab:         "chat",
  role:        "lawyer",
  sidebarOpen: window.innerWidth > 768,  // desktop: open; mobile: closed
};

const activeCase = () => lp.cases.find(c => c.id === lp.activeId);

// ── Bootstrap ─────────────────────────────────────────────────────────────────
document.addEventListener('DOMContentLoaded', () => {
  applySidebarState();
  renderSidebar();
  renderCaseHeader();
  renderActiveTab();
  bindInputs();
});

// ── Sidebar ───────────────────────────────────────────────────────────────────
function renderSidebar() {
  const hdr = document.getElementById('lp-sidebar-header');
  if (hdr) hdr.textContent = lp.role === 'lawyer'
    ? `${lp.cases.length} Active Cases`
    : 'Your Cases';

  const list = document.getElementById('lp-case-list');
  if (!list) return;
  list.innerHTML = lp.cases.map(c => `
    <div class="lp-case-item ${c.id === lp.activeId ? 'active' : ''}"
         onclick="lpSelectCase('${c.id}')">
      <div class="lp-case-top">
        <div class="lp-case-info">
          <span class="lp-case-flag">${c.flag}</span>
          <div>
            <div class="lp-case-name">${c.client}</div>
            <div class="lp-case-type">${c.visaType}</div>
          </div>
        </div>
        ${c.unread > 0 ? `<span class="lp-unread">${c.unread}</span>` : ''}
      </div>
      <div class="lp-case-bottom">
        <div class="lp-progress-track">
          <div class="lp-progress-fill ${c.urgency === 'urgent' ? 'urgent' : ''}" style="width:${c.progress}%"></div>
        </div>
        ${lpBadgeHtml(c.status)}
      </div>
    </div>
  `).join('');
}

function lpBadgeHtml(status) {
  const map = {
    Active:  ['lp-badge-active',  'Active'],
    Review:  ['lp-badge-review',  'In Review'],
    Pending: ['lp-badge-pending', 'Pending'],
    Urgent:  ['lp-badge-urgent',  '⚠ Urgent'],
  };
  const [cls, label] = map[status] || map.Active;
  return `<span class="lp-badge ${cls}">${label}</span>`;
}

// ── Case header ───────────────────────────────────────────────────────────────
function renderCaseHeader() {
  const c = activeCase();
  if (!c) return;
  const hdr = document.getElementById('lp-case-header');
  if (!hdr) return;
  hdr.innerHTML = `
    <div class="lp-case-header-inner">
      <div class="lp-case-header-left">
        <span class="lp-case-header-flag">${c.flag}</span>
        <div>
          <div class="lp-case-header-title">
            ${c.client} ${lpBadgeHtml(c.status)}
          </div>
          <div class="lp-case-header-meta">
            ${c.visaType} · Case ${c.id} · ${c.nationality} · Deadline: ${c.deadline}
          </div>
        </div>
      </div>
      <div class="lp-tab-group">
        <button class="lp-tab-btn ${lp.tab === 'chat' ? 'active' : ''}" onclick="lpSetTab('chat')">💬 Chat</button>
        <button class="lp-tab-btn ${lp.tab === 'docs' ? 'active' : ''}" onclick="lpSetTab('docs')">📂 Docs</button>
        <button class="lp-tab-btn ${lp.tab === 'timeline' ? 'active' : ''}" onclick="lpSetTab('timeline')">📋 Timeline</button>
      </div>
    </div>
  `;
}

// ── Tab routing ───────────────────────────────────────────────────────────────
function renderActiveTab() {
  document.querySelectorAll('.lp-tab-panel').forEach(p => p.classList.remove('active'));
  const panel = document.getElementById(`lp-panel-${lp.tab}`);
  if (panel) panel.classList.add('active');

  if (lp.tab === 'chat')     renderChat();
  if (lp.tab === 'docs')     renderDocs();
  if (lp.tab === 'timeline') renderTimeline();
}

// ── Chat ──────────────────────────────────────────────────────────────────────
function renderChat() {
  const c = activeCase();
  if (!c) return;

  const msgs = document.getElementById('lp-chat-messages');
  if (!msgs) return;
  msgs.innerHTML = c.messages.map(m => renderMessage(m, c)).join('');

  // Update placeholder
  const input = document.getElementById('lp-msg-input');
  if (input) input.placeholder = `Message ${c.client}…`;

  // Update hint
  const hint = document.getElementById('lp-chat-hint');
  if (hint) hint.textContent = lp.role === 'lawyer'
    ? '💡 AI will simulate client response after you send'
    : 'Press Enter to send · 📎 for attachments';

  scrollMsgs();
}

function renderMessage(msg, c) {
  if (msg.from === 'system') return `
    <div class="lp-msg-system">
      <div class="lp-msg-system-inner ${msg.alert ? 'alert' : ''}">${msg.text}</div>
    </div>`;

  const isMe = (lp.role === 'lawyer' && msg.from === 'lawyer') ||
               (lp.role === 'client' && msg.from === 'client');
  const who = msg.from === 'lawyer' ? '⚖ Attorney' : `👤 ${c.client}`;
  return `
    <div class="lp-msg-row ${msg.from}">
      <div class="lp-msg-meta">${who} · ${msg.ts}</div>
      <div class="lp-msg-bubble ${msg.from}">${escHtml(msg.text)}</div>
    </div>`;
}

function scrollMsgs() {
  const msgs = document.getElementById('lp-chat-messages');
  if (msgs) setTimeout(() => { msgs.scrollTop = msgs.scrollHeight; }, 30);
}

function lpSendMsg() {
  const input = document.getElementById('lp-msg-input');
  const text  = input?.value?.trim();
  if (!text) return;

  const c = activeCase();
  const from = lp.role === 'lawyer' ? 'lawyer' : 'client';
  const ts   = new Date().toLocaleString('en-US', { month: 'short', day: 'numeric', hour: 'numeric', minute: '2-digit' });

  c.messages.push({ id: Date.now(), from, text, ts });
  input.value = '';
  input.style.height = 'auto';
  renderChat();

  // Reset unread for active case
  c.unread = 0;
  renderSidebar();
}

// ── Docs ──────────────────────────────────────────────────────────────────────
function renderDocs() {
  const c = activeCase();
  if (!c) return;
  const panel = document.getElementById('lp-docs-content');
  if (!panel) return;

  const verified = c.documents.filter(d => d.status === 'verified').length;
  const missing  = c.documents.filter(d => d.status === 'missing').length;

  panel.innerHTML = `
    <div class="lp-docs-top">
      <div>
        <div class="lp-docs-title">Case Documents</div>
        <div class="lp-docs-sub">${verified} verified · ${missing} missing</div>
      </div>
      <button class="lp-upload-btn" onclick="document.getElementById('lp-file-input').click()">+ Upload</button>
    </div>
    <div class="lp-dropzone" onclick="document.getElementById('lp-file-input').click()">
      <div class="lp-dropzone-icon">📁</div>
      <div class="lp-dropzone-text">Drag & drop or click to upload documents</div>
    </div>
    <div class="lp-doc-list">
      ${c.documents.map(doc => renderDocRow(doc)).join('')}
    </div>
  `;
}

function renderDocRow(doc) {
  const badgeClass = `lp-doc-badge-${doc.status}`;
  const badgeLabels = { verified: '✓ Verified', review: '◐ Review', missing: '✕ Missing' };
  const meta = doc.date !== '—'
    ? `${doc.size !== '—' ? doc.size + ' · ' : ''}Uploaded ${doc.date}`
    : 'Not yet uploaded';

  return `
    <div class="lp-doc-row">
      <div class="lp-doc-icon">${doc.status === 'missing' ? '📭' : '📄'}</div>
      <div class="lp-doc-info">
        <div class="lp-doc-name ${doc.status === 'missing' ? 'missing' : ''}">${escHtml(doc.name)}</div>
        <div class="lp-doc-meta">${meta}</div>
      </div>
      <div class="lp-doc-actions">
        <span class="lp-doc-badge ${badgeClass}">${badgeLabels[doc.status]}</span>
        ${doc.status !== 'missing' ? `<button class="lp-download-btn">⬇ Download</button>` : ''}
      </div>
    </div>`;
}

function lpHandleUpload(e) {
  const files = Array.from(e.target.files || []);
  if (!files.length) return;
  const c = activeCase();
  const ts = new Date().toLocaleString('en-US', { month: 'short', day: 'numeric', hour: 'numeric', minute: '2-digit' });

  files.forEach(file => {
    c.documents.push({
      name:   file.name,
      size:   `${(file.size / 1024 / 1024).toFixed(1)} MB`,
      date:   new Date().toLocaleDateString('en-US', { month: 'short', day: 'numeric' }),
      status: 'review',
    });
    c.messages.push({ id: Date.now() + Math.random(), from: 'system', text: `📎 ${file.name} uploaded`, ts });
  });

  e.target.value = '';
  if (lp.tab === 'docs') renderDocs();
  if (lp.tab === 'chat') renderChat();
}

// ── Timeline ──────────────────────────────────────────────────────────────────
function renderTimeline() {
  const c = activeCase();
  if (!c) return;
  const panel = document.getElementById('lp-timeline-content');
  if (!panel) return;

  panel.innerHTML = `
    <div class="lp-timeline-inner">
      <div class="lp-timeline-head">
        <div class="lp-timeline-title">Case Timeline</div>
        <div class="lp-timeline-sub">${c.visaType} · ${c.progress}% complete</div>
        <div class="lp-timeline-bar">
          <div class="lp-timeline-fill ${c.urgency === 'urgent' ? 'urgent' : ''}" style="width:${c.progress}%"></div>
        </div>
      </div>

      <div class="lp-key-info">
        <div class="lp-key-card"><div class="lp-key-label">📅 Opened</div><div class="lp-key-val">${c.opened}</div></div>
        <div class="lp-key-card"><div class="lp-key-label">⏰ Deadline</div><div class="lp-key-val">${c.deadline}</div></div>
        <div class="lp-key-card"><div class="lp-key-label">🏢 Employer</div><div class="lp-key-val">${c.employer}</div></div>
      </div>

      <div class="lp-milestones">
        ${c.milestones.map((m, i) => `
          <div class="lp-milestone-row">
            <div class="lp-milestone-spine">
              <div class="lp-milestone-dot ${m.done ? 'done' : ''}">${m.done ? '✓' : '○'}</div>
              ${i < c.milestones.length - 1 ? `<div class="lp-milestone-line ${m.done ? 'done' : ''}"></div>` : ''}
            </div>
            <div class="lp-milestone-content">
              <div class="lp-milestone-label-row">
                <span class="lp-milestone-label ${m.done ? 'done' : ''}">${escHtml(m.label)}</span>
                <span class="lp-milestone-date">${m.date}</span>
                ${m.note && m.note.includes('⚠') ? `<span class="lp-urgent-tag">Urgent</span>` : ''}
              </div>
              ${m.note ? `<div class="lp-milestone-note">${escHtml(m.note)}</div>` : ''}
            </div>
          </div>
        `).join('')}
      </div>

      <div class="lp-contact-card">
        <div class="lp-contact-title">Client Contact</div>
        <div class="lp-contact-row">
          <div class="lp-contact-item"><span style="color:var(--lp-muted)">✉</span> ${escHtml(c.email)}</div>
          <div class="lp-contact-item"><span style="color:var(--lp-muted)">📞</span> ${escHtml(c.phone)}</div>
        </div>
      </div>
    </div>
  `;
}

// ── Selection & tab switching ─────────────────────────────────────────────────
function lpSelectCase(id) {
  lp.activeId = id;
  lp.tab = 'chat';
  // Auto-close sidebar on mobile after selecting a case
  if (window.innerWidth <= 768) {
    lp.sidebarOpen = false;
    applySidebarState();
  }
  renderSidebar();
  renderCaseHeader();
  renderActiveTab();
}

// ── Sidebar toggle ────────────────────────────────────────────────────────────
function lpToggleSidebar() {
  lp.sidebarOpen = !lp.sidebarOpen;
  applySidebarState();
}

function applySidebarState() {
  const root = document.querySelector('.lp-root');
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

function lpSetTab(tab) {
  lp.tab = tab;
  renderCaseHeader();
  renderActiveTab();
}

function lpSetRole(role) {
  lp.role = role;
  document.querySelectorAll('.lp-role-btn').forEach(b => {
    b.classList.toggle('active', b.dataset.role === role);
  });
  renderSidebar();
  renderCaseHeader();
  renderActiveTab();
}

// ── Input bindings ────────────────────────────────────────────────────────────
function bindInputs() {
  const input = document.getElementById('lp-msg-input');
  if (!input) return;
  input.addEventListener('input', () => lpAutoGrow(input));
  input.addEventListener('keydown', e => {
    if (e.key !== 'Enter') return;
    const mobile = window.matchMedia('(pointer: coarse)').matches;
    if (mobile) {
      // Mobile: Enter adds a newline, Send button sends
      return;
    } else {
      // Desktop: Enter sends, Shift+Enter adds newline
      if (!e.shiftKey) { e.preventDefault(); lpSendMsg(); }
    }
  });
}

function lpAutoGrow(el) {
  el.style.height = 'auto';
  el.style.height = Math.min(el.scrollHeight, 140) + 'px';
}

// ── Utility ───────────────────────────────────────────────────────────────────
function escHtml(str) {
  return String(str)
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;');
}
