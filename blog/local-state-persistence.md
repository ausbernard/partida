# Wizard State Persistence Without a Database: What We Built and Why

When building the onboarding wizard for Partida, we ran into a classic problem: what happens when a user fills out half the form, clicks "Save & exit," and comes back later? Their progress should be there.

The naive answer is "save it to the database." The practical answer, at least for an MVP, is "save it to localStorage." Here's what we built, why we made the tradeoffs we did, and what a production-grade solution would look like.

---

## The Wizard

The onboarding flow has four steps:

1. **Visa & situation** — D7 visa type, moving solo vs. family
2. **Household** — full name, partner invite, children
3. **Timeline** — target move date, urgency level
4. **Review & submit** — confirm everything, fire the API

Each step feeds into a single `state` object in JavaScript:

```js
const state = {
  visa_type:        'd7',
  moving_situation: 'family',
  full_name:        '',
  partner:          null,
  children:         [],
  target_move_date: null,
  urgency:          'on_track'
};
```

The final submit (`POST /onboarding/setup`) takes this state and atomically creates the household, members, and seeds every document checklist in one transaction.

---

## The Problem: State Lives Nowhere

When the user fills out step 1 and clicks "Save & exit," where does that go? The backend only has one write endpoint — the final submit. There's no `PATCH /onboarding/step` yet. Refreshing the page resets everything.

This is a real UX failure. Onboarding forms are long. People get interrupted. If the form doesn't remember where they were, they bounce.

---

## The Solution: localStorage as a Draft Store

Every time state changes — selecting a visa type, blurring a name field, picking a date — we write the full current state to localStorage:

```js
async function saveCurrentStep(stepNumber) {
  try {
    localStorage.setItem('onboarding_draft', JSON.stringify({ ...state, _step: stepNumber }));
  } catch (_) {}

  // also attempts PATCH /onboarding/step for future server-side persistence
}
```

On page load, we check for a server-provided data island first, then fall back to localStorage:

```js
const _sd = document.getElementById('onboarding-server-data');
let savedMeta = _sd ? JSON.parse(_sd.textContent) : null;
let savedStep = _sd ? (parseInt(_sd.dataset.step, 10) || 1) : 1;

if (!savedMeta) {
  try {
    const draft = JSON.parse(localStorage.getItem('onboarding_draft') || 'null');
    if (draft) { savedMeta = draft; savedStep = draft._step || 1; }
  } catch (_) {}
}
```

When onboarding completes, we clear the draft so it doesn't bleed into a future signup:

```js
try { localStorage.removeItem('onboarding_draft'); } catch (_) {}
window.location.href = '/dashboard';
```

---

## Wiring Up Every State Change

A common mistake with local state is only saving on "next" button clicks. That misses all the intermediate changes. We hooked into every interaction that changes state:

**Option cards** (`selectOpt`, `selectOptRow`):
```js
function selectOpt(el, group) {
  // update UI selection...
  if (group === 'visa') state.visa_type = el.dataset.value;
  saveCurrentStep(currentStep);  // save on every click
}
```

**Text inputs** (blur, not input — we don't need to save on every keystroke):
```js
document.getElementById('full-name')?.addEventListener('blur', (e) => {
  state.full_name = e.target.value.trim();
  saveCurrentStep(currentStep);
});
```

**Date input** (change event — month pickers fire change, not blur):
```js
document.getElementById('move-date')?.addEventListener('change', (e) => {
  state.target_move_date = e.target.value ? e.target.value + '-01' : null;
  saveCurrentStep(currentStep);
});
```

The date one caught us — `state.target_move_date` was previously only set inside `renderReview()`, which only runs when navigating to step 4. So if you left from step 3, the date was always saved as `null`.

---

## Hydrating the UI on Return

Saving state is half the problem. The other half is making the wizard look correct when the user comes back. We can't just update the `state` object — we also need to visually re-select the right options and repopulate inputs.

For option cards, we use the same scoping pattern as the click handlers:

```js
const visaOpt = document.querySelector(`.opt[data-value="${state.visa_type}"]`);
if (visaOpt) {
  visaOpt.closest('.option-grid').querySelectorAll('.opt:not(.disabled)')
    .forEach(o => o.classList.remove('selected'));
  visaOpt.classList.add('selected');
}
```

For the date input, there's a format mismatch to handle. We store `YYYY-MM-DD` (because the backend expects a full date) but `<input type="month">` only accepts `YYYY-MM`:

```js
if (state.target_move_date)
  document.getElementById('move-date').value = state.target_move_date.slice(0, 7);
```

---

## Passing Server Data Safely to JavaScript

We originally tried injecting the saved state directly into the `<script>` block via Jinja2:

```js
const savedMeta = {{ onboarding_metadata | tojson | safe }};
```

This caused a hard-to-diagnose bug: when `onboarding_metadata` wasn't in the template context, Jinja2 rendered nothing, producing `const savedMeta = ;` — a SyntaxError that silently killed the entire script. All click handlers stopped working.

The fix: use a `<script type="application/json">` data island. The browser never executes it, so a bad render can't break JavaScript:

```html
<script type="application/json" id="onboarding-server-data" data-step="{{ current_step | default(1) }}">
  {{ onboarding_metadata | default(none) | tojson | safe }}
</script>
```

Then read it safely at runtime:

```js
const _sd = document.getElementById('onboarding-server-data');
const savedMeta = _sd ? JSON.parse(_sd.textContent) : null;
```

Even if the JSON is malformed, `JSON.parse` throws inside a try/catch — it can't produce a SyntaxError that prevents the rest of the script from loading.

---

## Is localStorage a Security Concern Here?

Not meaningfully. The data is:

- Name, visa type, family members, a target move date
- No tokens, no credentials, no financial data
- Same-origin only — no other site can read it
- Cleared on successful submit

The only real limitation is **cross-device resume**. If someone starts on their phone and wants to finish on a laptop, the draft won't be there. That's the legitimate reason to eventually add server-side persistence.

---

## What a Production Solution Looks Like

When cross-device resume matters, the path is:

1. Add an `onboarding_metadata` JSONB column to the `User` model and run a migration
2. Implement `PATCH /onboarding/step` — updates the column with partial state
3. Update `GET /onboarding` to query and pass `onboarding_metadata` and `current_step` to the template
4. The data island pattern already handles the rest — no frontend changes needed

The localStorage fallback stays as a backup for cases where the API call fails.

---

## Takeaways

- **Save on every interaction, not just "next"** — option clicks, input blurs, date changes
- **localStorage is the right call for draft form state** at MVP scale
- **Never inject server data directly into `<script>` blocks** — use a data island instead
- **Format mismatches bite you on hydration** — always check what format your inputs actually accept




  "Why I stopped using React for internal tools"
  The HTMX + FastAPI + Jinja2 stack is genuinely counter-cultural right now. The argument writes itself: full interactivity,
  no build step, server-rendered, less code. The document checklist — status dropdowns, inline notes, publish toggles — all
  working without a single line of frontend state management.

  "The <details> trick and why HTMX outerHTML swaps break your events"
  This is a genuine gotcha that people hit. The story arc is good: tried HTMX events → detached element problem →
  MutationObserver. Short, technical, useful. Someone will Google "htmx afterSettle not firing outerHTML" and land on it.

  "Building a lawyer CRM with FastAPI + HTMX from scratch"
  More of a tutorial series. The whole arc — per-case document checklist, publish-to-timeline, expiry tracking, audit
  timestamps — covers a real product being built incrementally. Shows how HTMX handles partial renders naturally.

  "FastAPI Form() validation is lying to you"
  The 422 Unprocessable Entity debugging story where Form() parameters silently failed and await request.form() fixed
  everything. Short post, highly searchable.

  The second one (HTMX events + MutationObserver) is probably the tightest and most shareable — specific problem, non-obvious
  cause, clean solution. Want me to draft it?



    1. Soft delete the DB user (is_active = False) — keeps audit history, messages, household links intact
  2. Delete from Firebase — revokes auth
  3. Clear the session cookie