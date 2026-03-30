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

VALIDITY_WINDOWS = {
    "bank_statement": 90,
    "fbi_background_check": 90,     #valid for 90 days
    "proof_of_subsistence": 90,      # 3 months statements
    "passport_photos": 180      # 6 months
}

LEAD_TIMES = {
    "fbi_background_check": 84,     # 12 weeks
    "nif": 28,                      # 4 weeks
    "official_forms": 14            # 2 weeks
}