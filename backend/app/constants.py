# ── Status metadata ───────────────────────────────────────────────────────────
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

# ── Consulate locations ───────────────────────────────────────────────────────
CONSULATE_LOCATIONS = {
    "🇺🇸 United States": [
        "San Francisco",
        "Houston",
        "Washington D.C.",
        "Miami",
        "New York",
    ],
}

# ── Category display order ────────────────────────────────────────────────────
CATEGORY_ORDER = [
    "Identity", "Legal", "Financial", "Tax & Registration",
    "Supporting", "Shared", "Personal", "Special Circumstances",
]

# ── Document registry — single source of truth for all doc metadata ───────────
#
# Keys:
#   title        — canonical seeding title (space format); absent on legacy aliases
#   category     — UI grouping label
#   hint         — short subtitle shown in the document list view
#   detail_hint  — longer instructional text shown in the detail panel
#   lead_days    — how many days before the anchor to start (None = no lead time)
#   validity_days— how many days the document is valid (None = no generic window)
#   legacy       — True for old doc_key aliases kept for backward compat with DB rows
#
DOC_REGISTRY: dict[str, dict] = {
    # ── Identity ─────────────────────────────────────────────────────────────
    "passport": {
        "title":       "Passport",
        "category":    "Identity",
        "hint":        "A valid passport with a minimum of six months' validity remaining",
        "detail_hint": (
            "Valid for 3 months after the duration of the stay. Also, take notarized "
            "color copies of the biographic pages. The passport cannot have been issued "
            "more than 10 years ago."
        ),
        "lead_days":     None,
        "validity_days": None,  # metadata-aware logic in timing.py
    },
    "passport_photos": {
        "title":       "Two Passport Photos",
        "category":    "Identity",
        "hint":        "Recent color photographs (35mm x 45mm)",
        "detail_hint": (
            "Recent color photographs (35mm x 45mm), up-to-date and of sufficient "
            "quality to clearly identify the applicants."
        ),
        "lead_days":     None,
        "validity_days": 180,
    },
    "drivers_license": {
        "title":       "Drivers License Color Copy",
        "category":    "Identity",
        "hint":        "Color photocopy required",
        "detail_hint": "A color photocopy is required — black and white copies are not accepted.",
        "lead_days":     None,
        "validity_days": None,
    },

    # ── Legal ─────────────────────────────────────────────────────────────────
    "fbi_background_check": {
        "title":       "FBI Background Check",
        "category":    "Legal",
        "hint":        "Fingerprints taken from an FBI-partnered facility",
        "detail_hint": (
            "Valid for 90 days. See for more information: "
            "https://www.fbi.gov/how-we-can-help-you/more-fbi-services-and-information/"
            "identity-history-summary-checks"
        ),
        "lead_days":     None,
        "validity_days": 90,
    },
    "fbi_apostilled": {
        "title":       "FBI Background Check Apostilled",
        "category":    "Legal",
        "hint":        "Must be notarized and apostilled after obtaining",
        "detail_hint": (
            "Must be apostilled after obtaining the FBI check. Factor in additional "
            "processing time.\nTo request the apostille, you can use the following "
            "service:\nhttps://www.expressapostilledocumentservices.com/"
        ),
        "lead_days":     28,
        "validity_days": 90,
    },
    "official_forms": {
        "title":       "Official Forms",
        "category":    "Legal",
        "hint":        "SEF application forms",
        "detail_hint": "Official SEF application forms — download from the Portuguese immigration authority portal.",
        "lead_days":     14,
        "validity_days": None,
    },
    "marriage_certificate": {
        "title":       "Marriage Certificate",
        "category":    "Legal",
        "hint":        "Official marriage certificate from your country of origin",
        "detail_hint": "Official marriage certificate from your country of origin.",
        "lead_days":     None,
        "validity_days": None,
    },
    "marriage_certificate_apostilled": {
        "title":       "Marriage Certificate Apostilled",
        "category":    "Legal",
        "hint":        "Marriage certificate notarized and apostilled",
        "detail_hint": (
            "Must be apostilled after obtaining the marriage certificate. "
            "Factor in additional processing time."
        ),
        "lead_days":     28,
        "validity_days": None,
    },
    "birth_certificate": {
        "title":       "Birth Certificate",
        "category":    "Legal",
        "hint":        "Official birth certificate from your country of origin",
        "detail_hint": "Official birth certificate from your country of origin.",
        "lead_days":     None,
        "validity_days": None,
    },
    "birth_certificate_apostilled": {
        "title":       "Birth Certificate Apostilled",
        "category":    "Legal",
        "hint":        "Birth certificate notarized and apostilled",
        "detail_hint": (
            "Must be apostilled after obtaining the birth certificate. "
            "Factor in additional processing time."
        ),
        "lead_days":     28,
        "validity_days": None,
    },

    # ── Tax & Registration ────────────────────────────────────────────────────
    "nif": {
        "title":       "Portuguese Tax Number (NIF)",
        "category":    "Tax & Registration",
        "hint":        "Portuguese tax identification number",
        "detail_hint": "Both pages of the NIF document need to be printed out.",
        "lead_days":     28,
        "validity_days": None,
    },
    "tax_return": {
        "title":       "Tax Return",
        "category":    "Tax & Registration",
        "hint":        "Most recent filed tax return",
        "detail_hint": "Most recent filed federal tax return, including all schedules.",
        "lead_days":     None,
        "validity_days": None,
    },

    # ── Financial ─────────────────────────────────────────────────────────────
    "portuguese_bank_account": {
        "title":       "Portuguese Bank Account Extract",
        "category":    "Financial",
        "hint":        "Roughly 12,000€, plus 50% per accompanying adult and 30% per child",
        "detail_hint": (
            "With an amount of 12,000€, plus 50% for accompanying family members "
            "and 30% for each child."
        ),
        "lead_days":     28,
        "validity_days": 90,
    },
    "proof_of_subsistence": {
        "title":       "Proof of Means of Subsistence",
        "category":    "Financial",
        "hint":        "Recent bank statements, income sources, and any properties owned",
        "detail_hint": (
            "Proof of means of subsistence as required by law: bank statements for the "
            "last 4 months (electronic printouts are accepted, must include full statements "
            "for each month), along with documentation of all sources of income and any "
            "properties owned. It is extremely important to provide proof of financial "
            "capacity, especially passive income, as it forms the basis for the D7 visa "
            "approval. The more you show, the better."
        ),
        "lead_days":     None,
        "validity_days": 90,
    },

    # ── Supporting ────────────────────────────────────────────────────────────
    "proof_of_accommodation": {
        "title":       "Proof of Accommodation",
        "category":    "Supporting",
        "hint":        "Deed or lease agreement signed and notarized, for a minimum of 12 months",
        "detail_hint": (
            "Documents of your property (Deed or Lease Agreement signed and notarized, "
            "for a minimum of 12 months). In the case of a lease agreement, additional "
            "documents are required: Registry of the lease with the tax authority and an "
            "electronic rental receipt. In the case of a deed, additional documents needed "
            "include a Land Registry certificate (Certidão Permanente) and a Tax Registry "
            "certificate (Registo Predial)."
        ),
        "lead_days":     None,
        "validity_days": None,
    },
    "flight_tickets": {
        "title":       "Flight Tickets",
        "category":    "Supporting",
        "hint":        "Booked or purchased flight tickets for all household members",
        "detail_hint": "Booked or purchased flight tickets for all household members.",
        "lead_days":     None,
        "validity_days": None,
    },
    "printed_checklist": {
        "title":       "Printed Official Checklist",
        "category":    "Supporting",
        "hint":        "VFS Portugal — Residency checklist for Long Stay (type D), printed and signed",
        "detail_hint": (
            "Download here: https://www.vfsglobal.com/Portugal/USA/pdf/"
            "Portugal-Residency-Check-List-Visa-D-Revised.pdf"
        ),
        "lead_days":     None,
        "validity_days": None,
    },
    "personal_statement": {
        "title":       "Personal Statement",
        "category":    "Supporting",
        "hint":        "Statement outlining reason for settling in Portugal, intended residence, means of support, and accommodation type",
        "detail_hint": (
            "This statement is made by the undersigned applicants, specifying the reasons "
            "for settling in Portugal, the intended area of residency, the means of "
            "subsistence, and the type of accommodation (rental, purchase of private "
            "property, or family home). Additionally, an index is provided outlining all "
            "financial means and the list of documents to be presented during the "
            "appointment. Upon completion, this document must be signed by all applicants."
        ),
        "lead_days":     None,
        "validity_days": None,
    },
    "travel_insurance": {
        "title":       "Travel Insurance",
        "category":    "Supporting",
        "hint":        "Medical insurance covering emergencies and repatriation, at least 30,000€ coverage, valid for 12 months",
        "detail_hint": (
            "Allowing medical coverage, including medical emergencies and repatriation, "
            "with a minimum coverage of 30,000€ and valid for 12 months."
        ),
        "lead_days":     14,
        "validity_days": None,  # metadata-aware logic in timing.py
    },

    # ── Legacy aliases — old DB rows only, not used in new seeding ────────────
    "bank_statement": {
        "legacy":      True,
        "category":    "Financial",
        "hint":        "Roughly 12,000€, plus 50% per accompanying adult and 30% per child",
        "detail_hint": (
            "This is not set in stone — it is always variable to change. Roughly with "
            "an amount of 12,000€, plus 50% for accompanying family members and 30% "
            "for each child."
        ),
        "lead_days":     None,
        "validity_days": None,
    },
    "official_checklist": {
        "legacy":      True,
        "category":    "Supporting",
        "hint":        "VFS Portugal — Residency checklist for Long Stay (type D), printed and signed",
        "detail_hint": (
            "Download here: https://www.vfsglobal.com/Portugal/USA/pdf/"
            "Portugal-Residency-Check-List-Visa-D-Revised.pdf"
        ),
        "lead_days":     None,
        "validity_days": None,
    },
    "fbi_background_check_apostilled": {
        "legacy":      True,
        "category":    "Legal",
        "hint":        "Must be notarized and apostilled after obtaining",
        "detail_hint": (
            "Must be apostilled after obtaining the FBI check. Factor in additional "
            "processing time.\nTo request the apostille, you can use the following "
            "service:\nhttps://www.expressapostilledocumentservices.com/"
        ),
        "lead_days":     None,
        "validity_days": None,
    },
}

# ── Derived lookups — computed from DOC_REGISTRY, do not edit directly ────────
LEAD_TIMES: dict[str, int] = {
    k: v["lead_days"]
    for k, v in DOC_REGISTRY.items()
    if v.get("lead_days") is not None
}

VALIDITY_WINDOWS: dict[str, int] = {
    k: v["validity_days"]
    for k, v in DOC_REGISTRY.items()
    if v.get("validity_days") is not None
}
