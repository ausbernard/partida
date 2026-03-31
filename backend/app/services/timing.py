from dataclasses import dataclass
from datetime import date, timedelta

from app.constants import LEAD_TIMES, VALIDITY_WINDOWS


@dataclass
class TimingResult:
    doc_key: str
    is_valid: bool
    start_by: date | None
    expires_by: date | None
    days_remaining: int | None
    validation_issues: list[str]

def check_document_timing(doc_key: str, anchor_date: date) -> TimingResult:
    """checks document timing
        1. Look up lead_time_days from LEAD_TIMES for this doc_key (might be None)
        2. Look up validity_days from VALIDITY_WINDOWS for this doc_key (might be None)
        3. Calculate start_by — only if lead time exists
        4. Calculate expires_by — only if validity window exists
        5. Calculate days_remaining — today vs anchor_date
        6. Return TimingResult with all fields, validation_issues=[] for now
    """
    lead_time_days = LEAD_TIMES.get(doc_key)
    validity_days = VALIDITY_WINDOWS.get(doc_key)
    start_by = None
    expires_by = None

    current_date = date.today()

    # calculations
    if lead_time_days:
        # start by = anchor_date - (lead_time_days - 3)
        buffer_days = 3
        adjusted_lead_time = lead_time_days - buffer_days
        start_by = anchor_date - timedelta(days=adjusted_lead_time)

    days_remaining = (anchor_date - current_date).days

    is_valid = True if validity_days is None else days_remaining > 0        # Docs without one (like personal_statement, flight_tickets) are always valid since they don't expire.

    return TimingResult(
        doc_key= doc_key,
        is_valid=is_valid,
        start_by= start_by,
        expires_by=expires_by,
        days_remaining=days_remaining,
        validation_issues=[]
    )