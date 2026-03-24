# Refactoring a FastAPI + HTMX App: From F-Strings to Jinja2 Templates

## Background

I'm building a D7 visa tracker — a small FastAPI app that helps my family track immigration document statuses. The UI is powered by HTMX: the server returns HTML fragments that get swapped into the page without a full reload.

It started simple, but the codebase had grown into a maintainability problem.

---

## The Problem: Everything in One Place

The app had two files doing all the heavy lifting:

**`frontend/index.html`** — a single 440-line file containing:
- All CSS (inline `<style>` block)
- All JavaScript (inline `<script>` block)
- The page shell (header, tab bar, content area)

**`routers/documents.py`** — a 380-line file containing:
- All FastAPI route handlers
- All HTML generation as Python f-strings (helper functions like `_status_badge_html()`, `_doc_row_html()`, `_error_banner()`)
- Status metadata constants

Adding a new feature meant editing both files, mixing concerns, and risking breaking something unrelated. There was also no concept of "pages" — just one HTMX panel with member-level tabs.

---

## The Goal

1. Extract all HTML into **Jinja2 templates** — no more f-string HTML in Python  
2. Move CSS and JS to **static files** served by FastAPI  
3. Introduce a **multi-page architecture** so new pages (Learning, Timeline, Costs) can be added by touching only 3 files  
4. Establish a clear **component / fragment / page** hierarchy in the template tree  

---

## New Directory Structure
```ini
backend/
app/
dependencies.py
static/
css/styles.css
js/app.js
templates/
base.html
pages/
documents.html
learning.html
fragments/
tabs.html
summary.html
member_docs.html
member_name_label.html
status_badge_fragment.html
components/
status_badge.html
doc_row.html
routers/
documents.py
learning.py
main.py
```