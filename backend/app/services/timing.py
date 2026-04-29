"""
timing.py — Piece 2 of the Phase 7 intelligence layer.

Exports:
  TimingStatus          — result dataclass
  TimingResult          — alias for backward compat (queue.py, documents.py)
  get_validation_anchor — derive anchor from household
  check_document_timing — core timing check, optionally metadata-aware
"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, timedelta
from typing import TYPE_CHECKING

from app.constants import LEAD_TIMES, VALIDITY_WINDOWS

if TYPE_CHECKING:
    from app.models.household import Household


# ── TimingStatus ──────────────────────────────────────────────────────────

@dataclass
class TimingStatus:
    doc_key:           str
    is_calculable:     bool               # False when anchor is None
    is_valid:          bool               # timing check passed
    start_by:          date | None        # anchor - lead_time
    expires_by:        date | None        # when the doc lapses (from metadata)
    days_remaining:    int | None         # anchor - today
    needs_refresh:     bool               # expires_by < anchor
    validation_issues: list[str] = field(default_factory=list)


# Backward-compat alias — queue.py and documents.py use TimingResult
TimingResult = TimingStatus


# ── Validation anchor ─────────────────────────────────────────────────────

def get_validation_anchor(household: "Household") -> date | None:
    """
    validation_anchor =
      consulate_appointment_date
      OR target_move_date - 30 days
      OR None  →  TimingStatus(is_calculable=False)
    """
    if household.consulate_appointment_date:
        return household.consulate_appointment_date
    if household.target_move_date:
        return household.target_move_date - timedelta(days=30)
    return None


# ── Core timing check ─────────────────────────────────────────────────────

def check_document_timing(
    doc_key: str,
    anchor_date: date | None,
    metadata: dict | None = None,
) -> TimingStatus:
    """
    Returns a TimingStatus for a single document.

    anchor_date  — pass result of get_validation_anchor(); None → is_calculable=False
    metadata     — raw metadata_json dict from the document row (optional).
                   When present, enables precise expires_by computation for
                   date-sensitive and fixed-validity documents.
    """
    if anchor_date is None:
        return TimingStatus(
            doc_key=doc_key,
            is_calculable=False,
            is_valid=True,
            start_by=None,
            expires_by=None,
            days_remaining=None,
            needs_refresh=False,
        )

    today           = date.today()
    meta            = metadata or {}
    lead_time_days  = LEAD_TIMES.get(doc_key)
    validity_days   = VALIDITY_WINDOWS.get(doc_key)

    # ── start_by ──────────────────────────────────────────────────────────
    start_by: date | None = None
    if lead_time_days:
        start_by = anchor_date - timedelta(days=lead_time_days)

    # ── days_remaining ────────────────────────────────────────────────────
    days_remaining = (anchor_date - today).days

    # ── expires_by (metadata-aware) ───────────────────────────────────────
    expires_by: date | None = None
    issues: list[str] = []

    if doc_key == "fbi_apostilled":
        # 90 days from apostille completion date (last step)
        steps = meta.get("steps", [])
        apostille_step = next(
            (s for s in reversed(steps) if s.get("label") == "Apostille received"),
            None,
        )
        if apostille_step and apostille_step.get("completed_date"):
            apostille_date = _parse_date(apostille_step["completed_date"])
            if apostille_date:
                expires_by = apostille_date + timedelta(days=90)

    elif doc_key == "fbi_background_check":
        # 90 days from report received date
        steps = meta.get("steps", [])
        report_step = next(
            (s for s in steps if s.get("label") == "Report received"),
            None,
        )
        if report_step and report_step.get("completed_date"):
            report_date = _parse_date(report_step["completed_date"])
            if report_date:
                expires_by = report_date + timedelta(days=90)

    elif doc_key == "passport_photos":
        obtained = _parse_date(meta.get("obtained_date"))
        if obtained:
            expires_by = obtained + timedelta(days=180)

    elif doc_key == "proof_of_subsistence":
        # 90 days from the most recent statement month
        months = meta.get("months", [])
        dates = [_parse_date(m.get("obtained_date")) for m in months]
        dates = [d for d in dates if d]
        if dates:
            expires_by = max(dates) + timedelta(days=90)

    elif doc_key == "passport":
        # Must be valid 3 months beyond anchor
        expiry = _parse_date(meta.get("expiry_date"))
        if expiry:
            expires_by = expiry
            required_expiry = anchor_date + timedelta(days=90)
            if expiry < required_expiry:
                issues.append(
                    f"Passport expires {expiry} — must be valid until at least "
                    f"{required_expiry} (3 months after appointment)"
                )
        issue_date = _parse_date(meta.get("issue_date"))
        if issue_date and (today - issue_date).days > 365 * 10:
            issues.append("Passport was issued more than 10 years ago")

    elif doc_key == "travel_insurance":
        start = _parse_date(meta.get("start_date"))
        end   = _parse_date(meta.get("end_date"))
        if start and end:
            expires_by = end
            duration = (end - start).days
            if duration < 365:
                issues.append(
                    f"Travel insurance duration is {duration} days — minimum 365 required"
                )
            coverage = meta.get("coverage_amount")
            if coverage is not None and coverage < 30_000:
                issues.append(
                    f"Coverage amount €{coverage:,.0f} is below the €30,000 minimum"
                )

    elif doc_key == "portuguese_bank_account":
        verified = _parse_date(meta.get("verified_date"))
        if verified:
            expires_by = verified + timedelta(days=90)

    elif validity_days:
        # Generic simple-window doc (fallback)
        obtained = _parse_date(meta.get("obtained_date") or meta.get("completed_date"))
        if obtained:
            expires_by = obtained + timedelta(days=validity_days)

    # ── needs_refresh ─────────────────────────────────────────────────────
    needs_refresh = bool(expires_by and expires_by < anchor_date)

    # ── is_valid ──────────────────────────────────────────────────────────
    is_valid = not issues and not needs_refresh

    return TimingStatus(
        doc_key=doc_key,
        is_calculable=True,
        is_valid=is_valid,
        start_by=start_by,
        expires_by=expires_by,
        days_remaining=days_remaining,
        needs_refresh=needs_refresh,
        validation_issues=issues,
    )


# ── helpers ───────────────────────────────────────────────────────────────

def _parse_date(value: str | date | None) -> date | None:
    if value is None:
        return None
    if isinstance(value, date):
        return value
    try:
        return date.fromisoformat(str(value))
    except (ValueError, TypeError):
        return None
