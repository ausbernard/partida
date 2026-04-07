from collections import defaultdict
from datetime import date, timedelta

from app.constants import LEAD_TIMES
from app.database import get_db
from app.dependencies import base_context, get_current_user, templates
from app.models.household import Household
from app.models.member import Member
from app.models.user import User
from app.services.document_service import get_member_documents, get_summary_stats
from app.services.member_service import get_all_household_members
from app.services.queue import Priority, QueueItem, build_member_queue
from fastapi import APIRouter, Depends, Request
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

router = APIRouter(tags=["pages"], redirect_slashes=False)

_DOC_KEY_TO_CATEGORY: dict[str, str] = {
    "passport":                         "Identity",
    "passport_photos":                  "Identity",
    "drivers_license":                  "Identity",
    "fbi_background_check":             "Legal",
    "fbi_background_check_apostilled":  "Legal",
    "official_forms":                   "Legal",
    "nif":                              "Tax & Registration",
    "bank_statement":                   "Financial",
    "proof_of_subsistence":             "Financial",
    "tax_return":                       "Financial",
    "proof_of_accommodation":           "Supporting",
    "flight_tickets":                   "Supporting",
    "printed_checklist":                "Supporting",
    "personal_statement":               "Supporting",
    "travel_insurance":                 "Supporting",
}

_DOC_KEY_TO_HINT: dict[str, str] = {
    "fbi_background_check":             "8–12 week lead time",
    "fbi_background_check_apostilled":  "Must be apostilled after obtaining",
    "official_forms":                   "SEF application forms",
    "nif":                              "Portuguese tax identification number",
    "bank_statement":                   "Must show 3 months of statements",
    "proof_of_subsistence":             "3 months statements or pension letter",
    "proof_of_accommodation":           "Lease, deed, or hotel booking",
    "drivers_license":                  "Color photocopy required",
    "personal_statement":               "Letter explaining reason for D7",
    "travel_insurance":                 "Must cover full stay duration",
    "passport":                         "Must be valid for 6+ months after intended stay"
}

_CATEGORY_ORDER = [
    "Identity", "Legal", "Financial", "Tax & Registration",
    "Supporting", "Shared", "Personal",
]


def _build_subtitle(doc: dict) -> str:
    meta = doc.get("metadata_json") or {}
    notes = meta.get("notes")
    if notes:
        return notes
    doc_key = doc.get("doc_key") or ""
    return _DOC_KEY_TO_HINT.get(doc_key, "")

@router.get("/pages/tracker")
async def tracker_page(
    request: Request,
    current_user: User = Depends(get_current_user),
):
    return templates.TemplateResponse(
        request,
        "fragments/tracker.html",
        {**base_context(request), "user": current_user},
    )

@router.get("/tabs")
async def tabs(
    request: Request,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    members = await get_all_household_members(db, current_user.household_id)
    return templates.TemplateResponse(
        request,
        "fragments/tabs.html",
        {**base_context(request), "members": members},
    )

@router.get("/overall-progress")
async def overall_progress(
    request: Request,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    ctx = await get_summary_stats(db, current_user.household_id)
    overall = {
        "total":       ctx["ov_total"],
        "finished":    ctx["ov_finished"],
        "in_progress": ctx["ov_inprog"],
        "blocked":     ctx["ov_blocked"],
        "not_started": ctx["ov_notstart"],
        "pct":         ctx["ov_pct"],
    }
    return templates.TemplateResponse(
        request,
        "fragments/overall_progress.html",
        {**base_context(request), "overall": overall},
    )


@router.get("/summary")
async def summary(
    request: Request,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    ctx = await get_summary_stats(db, current_user.household_id)

    # Fetch household for appointment banner
    result = await db.execute(
        select(Household).where(Household.id == current_user.household_id)
    )
    household = result.scalar_one()

    # Bridge member_stats → members list
    members = [
        {
            "id":          mid,
            "name":        ctx["member_labels"][mid],
            "total":       ctx["member_stats"][mid]["total"],
            "done":        ctx["member_stats"][mid]["finished"],
            "in_progress": ctx["member_stats"][mid]["inprog"],
            "pct":         round(
                               ctx["member_stats"][mid]["finished"] /
                               ctx["member_stats"][mid]["total"] * 100
                           ) if ctx["member_stats"][mid]["total"] else 0,
        }
        for mid in ctx["all_members"]
    ]

    # Bridge flat ov_ keys → overall dict
    overall = {
        "total":       ctx["ov_total"],
        "finished":    ctx["ov_finished"],
        "in_progress": ctx["ov_inprog"],
        "blocked":     ctx["ov_blocked"],
        "not_started": ctx["ov_notstart"],
        "pct":         ctx["ov_pct"],
    }

    # Bridge grouped_personal + family_docs → flat documents list
    class StatusObj:
        def __init__(self, value):
            self.raw   = value
            self.value = value.replace("not_started", "notstarted").replace("in_progress", "started")
            self.label = value.replace("_", " ").title()

    documents = []
    doc_num = 1
    for title, docs in ctx["grouped_personal"].items():
        # group by title — one row per title, statuses keyed by member_id
        raw_statuses = {doc["family_member_id"]: StatusObj(doc["status"]) for doc in docs}
        statuses = {mid: raw_statuses[mid] for mid in ctx["all_members"] if mid in raw_statuses}
        member_doc_ids = {doc["family_member_id"]: doc["id"] for doc in docs}
        first = docs[0]
        documents.append({
            "id":             first["id"],
            "member_doc_ids": member_doc_ids,
            "num":            doc_num,
            "title":          title,
            "note":           first.get("note") or "",
            "shared":         False,
            "depends_on":     first.get("depends_on_ids", [None])[0] if first.get("depends_on_ids") else None,
            "category":       "Personal Documents",
            "statuses":       statuses,
        })
        doc_num += 1

    for doc in ctx["family_docs"]:
        fam_member_id = doc["member_ids"][0] if doc.get("member_ids") else None
        fam_statuses = {fam_member_id: StatusObj(doc["status"])} if fam_member_id else {}
        documents.append({
            "id":         doc["id"],
            "num":        doc_num,
            "title":      doc["title"],
            "note":       doc.get("note") or "",
            "shared":     True,
            "depends_on": None,
            "category":   "Shared",
            "statuses":   fam_statuses,
        })
        doc_num += 1

    personal_list = [d for d in documents if not d["shared"]]
    shared_list   = [d for d in documents if d["shared"]]
    documents = personal_list + shared_list
    for i, doc in enumerate(documents, 1):
        doc["num"] = i

    # status_options for the picker dropdowns
    status_options = [
        StatusObj("not_started"),
        StatusObj("in_progress"),
        StatusObj("finished"),
        StatusObj("blocked"),
    ]

    return templates.TemplateResponse(
        request,
        "fragments/summary.html",
        {
            **base_context(request),
            **ctx,
            "household":         household,
            "members":           members,
            "overall":           overall,
            "documents":         documents,
            "status_options":    status_options,
            "today":             date.today(),
            "validation_issues": [],
        },
    )

@router.get("/members/{member_id}/documents")
async def member_documents(
    member_id: int,
    request: Request,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    member_result = await db.execute(select(Member).where(Member.id == member_id))
    member = member_result.scalar_one()

    docs = await get_member_documents(
        db,
        member_id=member_id,
        household_id=current_user.household_id,
    )
    for doc in docs:
        if "depends_on" in doc and doc["depends_on"]:
            if isinstance(doc["depends_on"][0], dict):
                doc["depends_on"] = [d["id"] for d in doc["depends_on"]]
        doc["subtitle"] = _build_subtitle(doc)

    # Stats
    total   = len(docs)
    done    = sum(1 for d in docs if d["status"] == "finished")
    in_prog = sum(1 for d in docs if d["status"] == "in_progress")
    pct     = round(done / total * 100) if total else 0

    # Group by category
    grouped: dict[str, list] = defaultdict(list)
    for doc in docs:
        doc_key = doc.get("doc_key") or ""
        cat = "Shared" if "member_ids" in doc else _DOC_KEY_TO_CATEGORY.get(doc_key, "Personal")
        grouped[cat].append(doc)

    groups = [
        {"category": cat, "docs": grouped[cat]}
        for cat in _CATEGORY_ORDER
        if cat in grouped
    ]

    return templates.TemplateResponse(
        request,
        "fragments/member_docs.html",
        {
            **base_context(request),
            "member_name":        member.name,
            "member_pct":         pct,
            "member_done":        done,
            "member_total":       total,
            "member_in_progress": in_prog,
            "groups":             groups,
            "family_member_id":   member_id,
        },
    )


# ── Smart Queue helpers ────────────────────────────────────────────────────

_PRIORITY_ORDER = [Priority.URGENT, Priority.HIGH, Priority.MEDIUM, Priority.LOW]


def _reason(item: QueueItem, today: date) -> str:
    if item.priority == Priority.URGENT:
        lead = LEAD_TIMES.get(item.doc_key, 0)
        weeks = round(lead / 7) if lead else None
        if weeks:
            return f"⚠ {weeks}–{weeks + 2} wk lead time — start now or miss appointment"
        return "⚠ Action required — start immediately"
    if item.priority == Priority.HIGH and item.start_by:
        days_left = (item.start_by - today).days
        return f"Start by {item.start_by.strftime('%b %-d')} · {days_left} days"
    return ""


def _to_display(item: QueueItem, member_labels: dict, today: date) -> dict:
    status_css = item.status.replace("not_started", "notstarted").replace("in_progress", "started")
    status_label = item.status.replace("_", " ").title()
    if item.priority == Priority.URGENT:
        pill_label, pill_style = "Start Now", "queue-pill-urgent"
    elif item.priority == Priority.HIGH:
        pill_label, pill_style = "Review", "queue-pill-high"
    else:
        pill_label, pill_style = status_label, f"status-badge s-{status_css}"
    return {
        "id":          item.document_id,
        "title":       item.title,
        "note":        "",
        "member_id":   item.member_id,
        "member_name": member_labels.get(item.member_id, "") if item.member_id else "",
        "priority":    item.priority.value,
        "is_shared":   item.is_shared,
        "status":      status_css,
        "status_label": status_label,
        "pill_label":  pill_label,
        "pill_style":  pill_style,
        "reason":      _reason(item, today),
    }


def _group(display_items: list[dict]) -> list[dict]:
    urgent  = [i for i in display_items if i["priority"] == "URGENT"]
    do_now  = [i for i in display_items if i["priority"] == "HIGH"]
    in_prog = [i for i in display_items if i["priority"] == "LOW"]
    to_do   = [i for i in display_items if i["priority"] == "MEDIUM"]
    groups = []
    if urgent:
        groups.append({"label": "URGENT",      "total": len(urgent),  "style": "urgent",      "docs": urgent})
    if do_now:
        groups.append({"label": "DO NOW",       "total": len(do_now),  "style": "do-now",      "docs": do_now})
    if in_prog:
        groups.append({"label": "IN PROGRESS",  "total": len(in_prog), "style": "in-progress", "docs": in_prog})
    if to_do:
        groups.append({"label": "TO DO",         "total": len(to_do),   "style": "to-do",       "docs": to_do})
    return groups


async def _get_anchor(db: AsyncSession, household_id: int) -> tuple:
    """Returns (household, anchor_date)."""
    result = await db.execute(select(Household).where(Household.id == household_id))
    hh = result.scalar_one()
    anchor = hh.consulate_appointment_date or (date.today() + timedelta(days=180))
    return hh, anchor


# ── Smart Queue routes ─────────────────────────────────────────────────────

@router.get("/pages/smart-queue")
async def smart_queue_page(
    request: Request,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    members = await get_all_household_members(db, current_user.household_id)
    return templates.TemplateResponse(
        request,
        "fragments/smart_queue_page.html",
        {**base_context(request), "members": members},
    )


@router.get("/queue")
async def queue_all(
    request: Request,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    ctx = await get_summary_stats(db, current_user.household_id)
    member_labels = ctx["member_labels"]
    hh, anchor = await _get_anchor(db, current_user.household_id)
    today = date.today()

    all_items: list[QueueItem] = []
    seen_shared: set[int] = set()
    for mid in ctx["all_members"]:
        for item in await build_member_queue(db, mid, current_user.household_id, anchor):
            if item.is_shared:
                if item.document_id not in seen_shared:
                    seen_shared.add(item.document_id)
                    all_items.append(item)
            else:
                all_items.append(item)

    all_items.sort(key=lambda x: _PRIORITY_ORDER.index(x.priority))
    display = [_to_display(i, member_labels, today) for i in all_items]

    return templates.TemplateResponse(
        request,
        "fragments/smart_queue.html",
        {
            **base_context(request),
            "groups":          _group(display),
            "has_appointment": hh.consulate_appointment_date is not None,
            "today":           today,
        },
    )


@router.get("/queue/{member_id}")
async def queue_member(
    member_id: int,
    request: Request,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    ctx = await get_summary_stats(db, current_user.household_id)
    member_labels = ctx["member_labels"]
    hh, anchor = await _get_anchor(db, current_user.household_id)
    today = date.today()

    items = await build_member_queue(db, member_id, current_user.household_id, anchor)
    items.sort(key=lambda x: _PRIORITY_ORDER.index(x.priority))
    display = [_to_display(i, member_labels, today) for i in items]

    return templates.TemplateResponse(
        request,
        "fragments/smart_queue.html",
        {
            **base_context(request),
            "groups":          _group(display),
            "has_appointment": hh.consulate_appointment_date is not None,
            "today":           today,
        },
    )