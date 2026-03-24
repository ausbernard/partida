# ── Status metadata (also imported by main.py for Jinja2 globals) ──────────
STATUS_META = {
    "not_started": ("Not Started", "s-notstarted"),
    "in_progress":  ("In Progress",  "s-started"),
    "finished":     ("Finished",     "s-finished"),
    "blocked":      ("Blocked",      "s-blocked"),
}

ALL_STATUSES = [
    ("not_started", "Not Started", "s-notstarted"),
    ("in_progress",  "In Progress",  "s-started"),
    ("finished",     "Finished",     "s-finished"),
    ("blocked",      "Blocked",      "s-blocked"),
]