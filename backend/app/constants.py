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
    "fbi_apostilled":           90,   # 90 days from apostille completion
    "fbi_background_check":     90,   # 90 days from report received
    "passport_photos":         180,   # 6 months from obtained_date
    "proof_of_subsistence":     90,   # 90 days from most recent statement
    "portuguese_bank_account":  90,   # 90 days from verified_date
    # passport and travel_insurance use metadata-aware logic in timing.py
}

CONSULATE_LOCATIONS = {
    "🇺🇸 United States": [
        "San Francisco",
        "Houston",
        "Washington D.C.",
        "Miami",
        "New York",
    ],
}

LEAD_TIMES = {
    "fbi_apostilled":       28,   # 4 weeks apostille processing (background check itself is near-instant)
    "nif":                  28,   # 4 weeks
    "official_forms":       14,   # 2 weeks
    "travel_insurance":               14,   # 2 weeks
    "portuguese_bank_account":        28,   # 4 weeks
    "marriage_certificate_apostilled": 28,  # 4 weeks apostille processing
    "birth_certificate_apostilled":    28,  # 4 weeks apostille processing
}