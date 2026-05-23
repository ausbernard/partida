from collections import defaultdict
from datetime import date, timedelta

from app.constants import CATEGORY_ORDER, DOC_REGISTRY, LEAD_TIMES
from app.database import get_db
from app.dependencies import base_context, get_current_user, templates
from app.models.document import DocumentStatus, FamilyDocument, PersonalDocument
from app.models.household import Household
from app.models.member import Member, MemberRole, MemberStatus
from app.models.user import User
from app.services.document_service import get_member_documents, get_summary_stats
from app.services.member_service import get_all_household_members
from app.services.queue import Priority, QueueItem, build_member_queue
from fastapi import APIRouter, Depends, Request
from sqlalchemy import and_, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

router = APIRouter(tags=["pages"], redirect_slashes=False)


def _build_subtitle(doc: dict) -> str:
    doc_key = doc.get("doc_key") or ""
    return DOC_REGISTRY.get(doc_key, {}).get("hint", "")

@router.get("/pages/home")
async def home_page(
    request: Request,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    hh_result = await db.execute(select(Household).where(Household.id == current_user.household_id))
    household = hh_result.scalar_one()

    full_name = current_user.full_name or ""
    parts = full_name.split()
    if household.moving_situation == "family":
        greeting = f"{parts[-1]} Family" if parts else "Your Family"
    else:
        greeting = parts[0] if parts else "there"

    today = date.today()
    has_appointment = household.consulate_appointment_date is not None
    appointment_past = has_appointment and household.consulate_appointment_date < today
    days_away = (household.consulate_appointment_date - today).days if has_appointment else None

    # Step 1→2 transition: all non-apostille docs finished
    member_ids_result = await db.execute(
        select(Member.id, Member.role).where(
            Member.household_id == current_user.household_id,
            Member.status != MemberStatus.REMOVED,
        )
    )
    members_data = member_ids_result.all()
    member_ids   = [row.id for row in members_data]

    # Income calc uses only ACTIVE members (pending haven't confirmed they're traveling)
    active_result = await db.execute(
        select(Member.id, Member.role).where(
            Member.household_id == current_user.household_id,
            Member.status == MemberStatus.ACTIVE,
        )
    )
    active_data  = active_result.all()
    num_adults   = sum(1 for row in active_data if row.role == MemberRole.ADULT)
    num_children = sum(1 for row in active_data if row.role == MemberRole.CHILD)

    base_income     = 920
    income_required = round(base_income + (base_income * 0.5 * max(0, num_adults - 1)) + (base_income * 0.3 * num_children))

    non_apostille_result = await db.execute(
        select(PersonalDocument.status).where(
            PersonalDocument.member_id.in_(member_ids),
            or_(
                and_(
                    PersonalDocument.is_custom == True,
                    PersonalDocument.needs_apostille == False,
                ),
                and_(
                    PersonalDocument.is_custom == False,
                    or_(
                        PersonalDocument.doc_key.is_(None),
                        PersonalDocument.doc_key.notlike("%apostilled%"),
                    ),
                ),
            ),
        )
    )
    non_apostille_statuses = [r for r, in non_apostille_result.all()]

    # Family/shared docs are all step-1 docs — include them in the step 1 completion check
    family_result = await db.execute(
        select(FamilyDocument.status).where(FamilyDocument.household_id == current_user.household_id)
    )
    family_statuses = [r for r, in family_result.all()]
    non_apostille_statuses = non_apostille_statuses + family_statuses

    non_apostille_total = len(non_apostille_statuses)
    non_apostille_done  = sum(1 for s in non_apostille_statuses if s == DocumentStatus.FINISHED)
    non_apostille_complete = non_apostille_total > 0 and non_apostille_done == non_apostille_total

    apostille_result = await db.execute(
        select(PersonalDocument.status).where(
            PersonalDocument.member_id.in_(member_ids),
            or_(
                and_(
                    PersonalDocument.is_custom == True,
                    PersonalDocument.needs_apostille == True,
                ),
                and_(
                    PersonalDocument.is_custom == False,
                    PersonalDocument.doc_key.like("%apostilled%"),
                ),
            ),
        )
    )
    apostille_statuses = [r for r, in apostille_result.all()]
    apostille_total = len(apostille_statuses)
    apostille_done  = sum(1 for s in apostille_statuses if s == DocumentStatus.FINISHED)
    apostille_complete = apostille_total > 0 and apostille_done == apostille_total

    if appointment_past:
        current_step = 4
    elif non_apostille_complete and apostille_complete:
        current_step = 3
    elif non_apostille_complete:
        current_step = 2
    else:
        current_step = 1

    fbi_warn = has_appointment and not appointment_past and days_away is not None and days_away <= 49

    # Accommodation warning: D7 visa, proof_of_accommodation not finished
    show_accommodation_warn = False
    accom_show_children_tip = False
    if (household.visa_type or "").lower() == "d7":
        accom_result = await db.execute(
            select(PersonalDocument.status).where(
                PersonalDocument.member_id.in_(member_ids),
                PersonalDocument.doc_key == "proof_of_accommodation",
            )
        )
        accom_statuses = [r for r, in accom_result.all()]
        show_accommodation_warn = (
            not accom_statuses or
            any(s != DocumentStatus.FINISHED for s in accom_statuses)
        )
        accom_show_children_tip = show_accommodation_warn and num_children > 0

    # FBI nudge: check done but apostille not yet finished
    fbi_check_result = await db.execute(
        select(PersonalDocument.status).where(
            PersonalDocument.member_id.in_(member_ids),
            PersonalDocument.doc_key == "fbi_background_check",
        )
    )
    fbi_apostille_result = await db.execute(
        select(PersonalDocument.status).where(
            PersonalDocument.member_id.in_(member_ids),
            PersonalDocument.doc_key == "fbi_apostilled",
        )
    )
    fbi_check_statuses     = [r for r, in fbi_check_result.all()]
    fbi_apostille_statuses = [r for r, in fbi_apostille_result.all()]
    fbi_check_any_done      = any(s == DocumentStatus.FINISHED for s in fbi_check_statuses)
    fbi_apostille_all_done  = fbi_apostille_statuses and all(s == DocumentStatus.FINISHED for s in fbi_apostille_statuses)
    show_fbi_nudge = fbi_check_any_done and not fbi_apostille_all_done

    if show_fbi_nudge:
        if days_away is None or appointment_past:
            fbi_nudge_advice  = "Mail it to the U.S. Dept. of State, Office of Authentications (44132 Mercure Cir., PO Box 1206, Sterling, VA 20166-1206). Allow 5+ weeks for processing."
            fbi_nudge_tone    = None
            fbi_nudge_cta     = None
        elif days_away >= 35:
            fbi_nudge_advice  = "Mail it to the U.S. Dept. of State, Office of Authentications (44132 Mercure Cir., PO Box 1206, Sterling, VA 20166-1206). Allow 5+ weeks for processing."
            fbi_nudge_tone    = None
            fbi_nudge_cta     = None
        elif days_away >= 14:
            fbi_nudge_advice  = "You have a few options: hire a walk-in courier service (most expensive), go to Washington DC yourself, or have someone there drop it off for you. The Office of Authentications is at 600 19th St NW — walk-ins accepted Mon–Thu, 7:30–9:00 am. Bring the document and completed Form DS-4194."
            fbi_nudge_tone    = "amber"
            fbi_nudge_cta     = None
        else:
            fbi_nudge_advice  = "You're cutting it too close for comfort — you may not get it back in time. Your best shot: email to request a Friday courtesy slot (10 am–2:30 pm, FBI checks only) and attach your FBI docs, Form DS-4194, and proof of your visa appointment. If needed, fly to Washington DC to try for a same-day appointment. No promises, but it's worth trying."
            fbi_nudge_tone    = "red"
            fbi_nudge_cta     = {"label": "Email CA-PPT-TO-AUT@state.gov", "href": "mailto:CA-PPT-TO-AUT@state.gov"}
    else:
        fbi_nudge_advice  = None
        fbi_nudge_tone    = None
        fbi_nudge_cta     = None

    _visa = (household.visa_type or "D7").upper()
    step_sentences = {
        1: f"Track down each required document and check it off as you go. Your checklist is pre-filled for the {_visa} visa.",
        2: "Submit your apostille docs — federal processing takes 4–6 weeks so don't wait.",
        3: f"Bring originals and certified copies of everything. Allow extra time at the consulate.",
        4: "Portugal typically takes 60–90 days. You'll receive a letter at your registered address.",
    }

    if current_step == 1:
        docs_left = non_apostille_total - non_apostille_done
    elif current_step == 2:
        docs_left = apostille_total - apostille_done
    else:
        docs_left = 0

    # Appointment pill — shared across steps 1 and 2
    appt_pill = None
    if has_appointment and not appointment_past and days_away is not None:
        if days_away <= 49:
            appt_tone = "red"
        elif days_away <= 77:
            appt_tone = "amber"
        else:
            appt_tone = None
        appt_pill = {"text": f"{days_away} days to appointment", "tone": appt_tone}

    pills = []
    visa = (household.visa_type or "").lower()

    if current_step == 1:
        if appt_pill:
            pills.append(appt_pill)
        if household.moving_situation == "family":
            pills.append({"text": "Each member needs their own docs", "tone": None})
        if visa in ("d7", "d8"):
            pills.append({
                "text":        f"~€{income_required:,}/mo income required",
                "tone":        None,
                "expand":      True,
                "expand_type": "income",
                "income":      income_required,
            })
        if not has_appointment:
            pills.append({"text": "Book via VFS Global, not the embassy", "tone": None})

    elif current_step == 2:
        if appt_pill:
            pills.append(appt_pill)
        pills.append({
            "text":        "FBI apostille: 6-wk lead time" if fbi_warn else "FBI apostille — federal only",
            "tone":        "red" if fbi_warn else None,
            "expand":      True,
            "expand_type": "fbi_apostille",
            "days_away":   days_away,
        })
        if num_adults > 1:
            pills.append({
                "text":        "Marriage or partnership certificate",
                "tone":        None,
                "expand":      True,
                "expand_type": "marriage",
            })
        if num_children > 0:
            pills.append({
                "text":        "Birth certificates",
                "tone":        None,
                "expand":      True,
                "expand_type": "birth",
            })

    elif current_step == 3:
        if appt_pill:
            pills.append(appt_pill)
        pills.append({"text": "Originals + 2 certified copies each", "tone": None})
        pills.append({"text": "Portuguese translations where required", "tone": None})
        if not has_appointment:
            pills.append({"text": "Book via VFS Global, not the embassy", "tone": None})

    return templates.TemplateResponse(
        request,
        "fragments/home.html",
        {
            **base_context(request),
            "user":               current_user,
            "greeting":           greeting,
            "current_step":       current_step,
            "step_sentence":      step_sentences[current_step],
            "pills":              pills,
            "days_away":          days_away,
            "docs_left":          docs_left,
            "consulate_location": household.consulate_location,
            "show_accommodation_warn":  show_accommodation_warn,
            "accom_show_children_tip": accom_show_children_tip,
            "show_fbi_nudge":     show_fbi_nudge,
            "fbi_nudge_advice":   fbi_nudge_advice,
            "fbi_nudge_tone":     fbi_nudge_tone,
            "fbi_nudge_cta":      fbi_nudge_cta,
        },
    )


@router.get("/pages/tracker")
async def tracker_page(
    request: Request,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    ctx = await get_summary_stats(db, current_user.household_id)
    hh_result = await db.execute(select(Household).where(Household.id == current_user.household_id))
    household = hh_result.scalar_one()
    today = date.today()
    days_away = (household.consulate_appointment_date - today).days if household.consulate_appointment_date else None

    members = []
    for mid in ctx["all_members"]:
        stats = ctx["member_stats"][mid]
        pct = round(stats["finished"] / stats["total"] * 100) if stats["total"] else 0
        pace, pace_label = _member_pace(pct, days_away)
        members.append({
            "id":          mid,
            "name":        ctx["member_labels"][mid],
            "total":       stats["total"],
            "done":        stats["finished"],
            "in_progress": stats["inprog"],
            "pct":         pct,
            "pace":        pace,
            "pace_label":  pace_label,
        })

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
        "fragments/tracker.html",
        {
            **base_context(request),
            "user":              current_user,
            "members":           members,
            "current_member_id": current_user.member_id,
            "household":         household,
            "today":             today,
            "overall":           overall,
            "validation_issues": [],
        },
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
        fam_statuses = {current_user.member_id: StatusObj(doc["status"])}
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

@router.get("/summary/stats")
async def summary_stats(
    request: Request,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Lightweight endpoint — returns only member cards + overall progress, not the full doc list."""
    ctx = await get_summary_stats(db, current_user.household_id)

    result = await db.execute(select(Household).where(Household.id == current_user.household_id))
    household = result.scalar_one()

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
        "fragments/summary_stats.html",
        {
            **base_context(request),
            "household": household,
            "members":   members,
            "overall":   overall,
            "today":     date.today(),
            "documents": [],
            "validation_issues": [],
        },
    )

_VISA_LABELS: dict[str, str] = {
    "d7":     "Passive Income (D7)",
    "D7":     "Passive Income (D7)",
    "d8":     "Digital Nomad (D8)",
    "D8":     "Digital Nomad (D8)",
    "golden": "Golden Visa",
}


def _member_pace(pct: int, days_away: int | None) -> tuple[str, str]:
    """Return (pace_css, pace_label) using the same thresholds as the summary view."""
    if days_away is None:
        return "", ""
    if days_away <= 0:
        return "at_risk", "Past due"
    if days_away < 14:
        if pct < 60:  return "at_risk", "At risk"
        if pct < 85:  return "behind",  "Behind"
        return "on_track", "On track"
    if days_away < 30:
        if pct < 30:  return "at_risk", "At risk"
        if pct < 65:  return "behind",  "Behind"
        return "on_track", "On track"
    if days_away < 60:
        if pct < 10:  return "at_risk", "At risk"
        if pct < 40:  return "behind",  "Behind"
        return "on_track", "On track"
    if pct < 5:   return "at_risk", "At risk"
    if pct < 15:  return "behind",  "Behind"
    return "on_track", "On track"


@router.get("/members/{member_id}/documents")
async def member_documents(
    member_id: int,
    request: Request,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    member_result = await db.execute(select(Member).where(Member.id == member_id))
    member = member_result.scalar_one()

    hh_result = await db.execute(select(Household).where(Household.id == current_user.household_id))
    household = hh_result.scalar_one()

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
    today   = date.today()
    total   = len(docs)
    done    = sum(1 for d in docs if d["status"] == "finished")
    in_prog = sum(1 for d in docs if d["status"] == "in_progress")
    left    = total - done - in_prog
    pct     = round(done / total * 100) if total else 0

    # Pace
    days_away = (household.consulate_appointment_date - today).days if household.consulate_appointment_date else None
    pace, pace_label = _member_pace(pct, days_away)

    # Group by category
    grouped: dict[str, list] = defaultdict(list)
    for doc in docs:
        if doc.get("is_custom"):
            cat = "Special Circumstances"
        elif "member_ids" in doc:
            cat = "Shared"
        else:
            doc_key = doc.get("doc_key") or ""
            cat = DOC_REGISTRY.get(doc_key, {}).get("category", "Personal")
        grouped[cat].append(doc)

    groups = [
        {"category": cat, "docs": grouped[cat]}
        for cat in CATEGORY_ORDER
        if cat in grouped
    ]

    is_admin = current_user.member_id == member_id or (
        await db.execute(select(Member).where(Member.id == current_user.member_id))
    ).scalar_one().effective_permission == "admin"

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
            "member_left":        left,
            "visa_label":         _VISA_LABELS.get(household.visa_type, household.visa_type.upper()),
            "pace":               pace,
            "pace_label":         pace_label,
            "groups":             groups,
            "family_member_id":   member_id,
            "is_admin":           is_admin,
        },
    )


# ── What's Next helpers ────────────────────────────────────────────────────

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


# ── What's Next routes ─────────────────────────────────────────────────────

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


@router.get("/pages/special")
async def special_page(
    request: Request,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    members = await get_all_household_members(db, current_user.household_id)
    member_ids = [m.id for m in members]

    result = await db.execute(
        select(PersonalDocument).where(
            PersonalDocument.member_id.in_(member_ids),
            PersonalDocument.is_custom == True,
        ).order_by(PersonalDocument.created_at.desc())
    )
    custom_docs = [d.to_dict() for d in result.scalars().all()]

    member_map = {m.id: m.name for m in members}
    docs_by_member: dict[int, list] = defaultdict(list)
    for doc in custom_docs:
        docs_by_member[doc["family_member_id"]].append(doc)

    current_member = (await db.execute(
        select(Member).where(Member.id == current_user.member_id)
    )).scalar_one()
    is_admin = current_member.effective_permission == "admin"

    return templates.TemplateResponse(
        request,
        "fragments/special.html",
        {
            **base_context(request),
            "members":        members,
            "member_map":     member_map,
            "docs_by_member": dict(docs_by_member),
            "is_admin":       is_admin,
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