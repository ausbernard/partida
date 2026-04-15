import logging
from datetime import date as date_type
from datetime import datetime, timedelta

from app.database import get_db
from app.dependencies import require_lawyer, templates
from app.models import (
    CaseStep,
    CaseStepStatus,
    CaseType,
    CaseVisibility,
    HouseholdStatus,
    Member,
    User,
)
from app.models.member import MemberRole, MemberStatus
from app.services.case_service import (
    create_case_step,
    delete_case_step,
    get_steps_for_lawyer,
    update_case_step,
)
from app.services.lawyer_service import get_all_cases, get_case_by_id, update_case
from app.services.message_service import (
    get_messages_cursor,
    get_unread_count,
    mark_message_read,
    send_message,
)
from app.sse import broadcast
from fastapi import APIRouter, Depends, Form, Request
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

router = APIRouter(prefix="/lawyer", tags=["lawyer"], redirect_slashes=False)
logger = logging.getLogger(__name__)

# ── Shared helpers ─────────────────────────────────────────────────────────────

_STATUS_BADGE = {
    HouseholdStatus.NOT_STARTED: ("lp-badge-pending", "Pending"),
    HouseholdStatus.ACTIVE:      ("lp-badge-active",  "Active"),
    HouseholdStatus.PENDING:     ("lp-badge-review",  "In Review"),
    HouseholdStatus.CLOSED:      ("lp-badge-pending", "Closed"),
}

# Maps badge class → v2 pill class
_PILL_CLS = {
    "lp-badge-active":  "p-act",
    "lp-badge-review":  "p-rev",
    "lp-badge-pending": "p-ok",
    "lp-badge-urgent":  "p-urg",
}

_VISA_DISPLAY = {
    "D7":          "Passive Income (D7)",
    "D8":          "Digital Nomad (D8)",
    "D2":          "Freelancer (D2)",
    "golden_visa": "Golden Visa",
    "H1B":         "H-1B Petition",
    "EB2":         "EB-2 Green Card",
    "O1A":         "O-1A Petition",
}


def _get_initials(name: str) -> str:
    parts = name.split()
    if len(parts) >= 2:
        return (parts[0][0] + parts[-1][0]).upper()
    return name[:2].upper() if len(name) >= 2 else name[0].upper()


def _fmt_msg_time(dt) -> str:
    if not dt:
        return ""
    today = date_type.today()
    msg_date = dt.date() if hasattr(dt, "date") else dt
    if msg_date == today:
        return dt.strftime("%-I:%M %p")
    elif msg_date == today - timedelta(days=1):
        return "Yesterday"
    return dt.strftime("%b %-d")


async def _primary_name(db: AsyncSession, household_id: int) -> str:
    result = await db.execute(
        select(Member)
        .where(Member.household_id == household_id)
        .where(Member.role == MemberRole.ADULT)
        .where(Member.status == MemberStatus.ACTIVE)
        .limit(1)
    )
    m = result.scalar_one_or_none()
    return m.display_name if m else f"Case #{household_id}"


async def _progress(db: AsyncSession, household_id: int) -> int:
    result = await db.execute(
        select(CaseStep)
        .where(CaseStep.household_id == household_id)
        .where(CaseStep.deleted_at == None)
    )
    steps = result.scalars().all()
    if not steps:
        return 0
    done = sum(1 for s in steps if s.status == CaseStepStatus.COMPLETE)
    return int((done / len(steps)) * 100)


# ── HTML partial routes ────────────────────────────────────────────────────────
# NOTE: /cases/list MUST be registered before /cases/{id} to avoid shadowing.

# ============================================
# GET /lawyer/cases/list
# ============================================
@router.get("/cases/list")
async def lawyer_case_list_partial(
    request: Request,
    db: AsyncSession = Depends(get_db),
    lawyer: User = Depends(require_lawyer),
):
    households = await get_all_cases(db, lawyer.id)

    cases = []
    for h in households:
        client_name = await _primary_name(db, h.id)
        unread      = await get_unread_count(db, h.id, lawyer.id)
        prog        = await _progress(db, h.id)

        badge_cls, badge_label = _STATUS_BADGE.get(h.case_status, ("lp-badge-pending", "Pending"))
        urgency = "normal"
        if h.lawyer_deadline:
            days_left = (h.lawyer_deadline.date() - date_type.today()).days
            if days_left < 7:
                urgency = "urgent"
                badge_cls, badge_label = "lp-badge-urgent", "▲ Urgent"

        cases.append({
            "household_id": h.id,
            "client_name":  client_name,
            "initial":      client_name[0].upper() if client_name else "?",
            "visa_display": _VISA_DISPLAY.get(h.visa_type, h.visa_type),
            "unread":       unread,
            "progress":     prog,
            "urgency":      urgency,
            "badge_cls":    badge_cls,
            "badge_label":  badge_label,
        })

    logger.debug(f"Case list partial | lawyer_id={lawyer.id} count={len(cases)}")
    return templates.TemplateResponse(request, "partials/lawyer_case_list.html", {
        "request": request,
        "cases":   cases,
        "total":   len(cases),
    })


# ============================================
# GET /lawyer/cases/{household_id}/panel
# ============================================
@router.get("/cases/{household_id}/panel")
async def lawyer_case_panel_partial(
    household_id: int,
    request: Request,
    db: AsyncSession = Depends(get_db),
    lawyer: User = Depends(require_lawyer),
):
    household   = await get_case_by_id(db, lawyer.id, household_id)
    client_name = await _primary_name(db, household_id)
    badge_cls, badge_label = _STATUS_BADGE.get(household.case_status, ("lp-badge-pending", "Pending"))
    pill_cls = _PILL_CLS.get(badge_cls, "p-ok")

    if household.lawyer_deadline:
        days_left = (household.lawyer_deadline.date() - date_type.today()).days
        if days_left < 7:
            badge_label, pill_cls = "Urgent", "p-urg"

    logger.debug(f"Case panel partial | household_id={household_id} lawyer_id={lawyer.id}")
    return templates.TemplateResponse(request, "partials/lawyer_case_panel.html", {
        "request":      request,
        "household_id": household_id,
        "client_name":  client_name,
        "initial":      _get_initials(client_name),
        "visa_display": _VISA_DISPLAY.get(household.visa_type, household.visa_type),
        "badge_cls":    badge_cls,
        "badge_label":  badge_label,
        "pill_cls":     pill_cls,
        "deadline":     household.lawyer_deadline,
    })


# ============================================
# GET /lawyer/cases/{household_id}/chat/older
# NOTE: must be registered before /chat to avoid route shadowing
# ============================================
@router.get("/cases/{household_id}/chat/older")
async def lawyer_chat_older_partial(
    household_id: int,
    cursor: int,
    request: Request,
    db: AsyncSession = Depends(get_db),
    lawyer: User = Depends(require_lawyer),
):
    await get_case_by_id(db, lawyer.id, household_id)  # access guard

    msg_data     = await get_messages_cursor(db, household_id, cursor=cursor, limit=20)
    messages_raw = list(reversed(msg_data["messages"]))  # oldest first

    sender_ids = {m.sender_id for m in messages_raw}
    users_map  = {}
    if sender_ids:
        u_res = await db.execute(select(User).where(User.id.in_(sender_ids)))
        users_map = {u.id: u for u in u_res.scalars().all()}

    messages = []
    for m in messages_raw:
        is_me  = m.sender_id == lawyer.id
        sender = users_map.get(m.sender_id)
        sender_name = "⚖ Attorney" if is_me else (
            (sender.full_name or sender.email) if sender else "Client"
        )
        ts = m.created_at.strftime("%-m/%-d, %-I:%M %p") if m.created_at else ""
        messages.append({
            "body":        m.body,
            "is_me":       is_me,
            "sender_name": sender_name,
            "ts":          ts,
        })

    logger.debug(f"Chat older partial | household_id={household_id} lawyer_id={lawyer.id} cursor={cursor} msgs={len(messages)}")
    return templates.TemplateResponse(request, "partials/lawyer_messages_older.html", {
        "request":      request,
        "household_id": household_id,
        "messages":     messages,
        "has_more":     msg_data["has_more"],
        "next_cursor":  msg_data["next_cursor"],
    })


# ============================================
# GET /lawyer/cases/{household_id}/chat
# ============================================
@router.get("/cases/{household_id}/chat")
async def lawyer_chat_partial(
    household_id: int,
    request: Request,
    db: AsyncSession = Depends(get_db),
    lawyer: User = Depends(require_lawyer),
):
    await get_case_by_id(db, lawyer.id, household_id)  # access guard

    msg_data     = await get_messages_cursor(db, household_id, limit=50)
    messages_raw = list(reversed(msg_data["messages"]))  # oldest first

    sender_ids = {m.sender_id for m in messages_raw}
    users_map  = {}
    if sender_ids:
        u_res = await db.execute(select(User).where(User.id.in_(sender_ids)))
        users_map = {u.id: u for u in u_res.scalars().all()}

    messages = []
    for m in messages_raw:
        is_me  = m.sender_id == lawyer.id
        sender = users_map.get(m.sender_id)
        sender_name = "⚖ Attorney" if is_me else (
            (sender.full_name or sender.email) if sender else "Client"
        )
        ts = m.created_at.strftime("%-m/%-d, %-I:%M %p") if m.created_at else ""
        messages.append({
            "body":        m.body,
            "is_me":       is_me,
            "sender_name": sender_name,
            "ts":          ts,
        })

    await mark_message_read(db, household_id, lawyer.id)

    logger.debug(f"Chat partial | household_id={household_id} lawyer_id={lawyer.id} msgs={len(messages)}")
    return templates.TemplateResponse(request, "partials/lawyer_chat.html", {
        "request":         request,
        "household_id":    household_id,
        "messages":        messages,
        "current_user_id": lawyer.id,
        "has_more":        msg_data["has_more"],
        "next_cursor":     msg_data["next_cursor"],
    })


# ============================================
# POST /lawyer/cases/{household_id}/messages  (HTML bubble response)
# ============================================
@router.post("/cases/{household_id}/messages")
async def lawyer_send_message(
    household_id: int,
    request: Request,
    body: str = Form(...),
    db: AsyncSession = Depends(get_db),
    lawyer: User = Depends(require_lawyer),
):
    await get_case_by_id(db, lawyer.id, household_id)  # access guard

    message = await send_message(db, household_id, body, sender_id=lawyer.id)
    await broadcast(household_id, message.to_dict())

    ts = message.created_at.strftime("%-m/%-d, %-I:%M %p") if message.created_at else ""

    logger.info(f"Message sent via lawyer portal | household_id={household_id} lawyer_id={lawyer.id} message_id={message.id}")
    return templates.TemplateResponse(request, "partials/lawyer_message_bubble.html", {
        "request":     request,
        "body":        message.body,
        "is_me":       True,
        "sender_name": "⚖ Attorney",
        "ts":          ts,
    })


# ============================================
# GET /lawyer/cases/{household_id}/timeline
# ============================================
@router.get("/cases/{household_id}/timeline")
async def lawyer_timeline_partial(
    household_id: int,
    request: Request,
    db: AsyncSession = Depends(get_db),
    lawyer: User = Depends(require_lawyer),
):
    household = await get_case_by_id(db, lawyer.id, household_id)
    steps     = await get_steps_for_lawyer(db, household_id)

    total    = len(steps)
    done_cnt = sum(1 for s in steps if s.status == CaseStepStatus.COMPLETE)
    progress = int((done_cnt / total) * 100) if total else 0

    # Client contact via primary member → user
    m_res  = await db.execute(
        select(Member)
        .where(Member.household_id == household_id)
        .where(Member.role == MemberRole.ADULT)
        .where(Member.status == MemberStatus.ACTIVE)
        .limit(1)
    )
    member       = m_res.scalar_one_or_none()
    client_email = None
    if member:
        u_res = await db.execute(select(User).where(User.member_id == member.id))
        u     = u_res.scalar_one_or_none()
        if u:
            client_email = u.email

    logger.debug(f"Timeline partial | household_id={household_id} lawyer_id={lawyer.id}")
    return templates.TemplateResponse(request, "partials/lawyer_timeline.html", {
        "request":        request,
        "household":      household,
        "steps":          steps,
        "progress":       progress,
        "client_email":   client_email,
        "CaseStepStatus": CaseStepStatus,
    })


# ============================================
# GET /lawyer/cases/{household_id}/docs
# ============================================
@router.get("/cases/{household_id}/docs")
async def lawyer_docs_partial(
    household_id: int,
    request: Request,
    db: AsyncSession = Depends(get_db),
    lawyer: User = Depends(require_lawyer),
):
    return templates.TemplateResponse(request, "partials/lawyer_docs.html", {
        "request":      request,
        "household_id": household_id,
    })


# ============================================
# GET /lawyer/onboarding
# ============================================
@router.get("/onboarding")
async def lawyer_onboarding_page(
    request: Request,
    lawyer: User = Depends(require_lawyer),
):
    return templates.TemplateResponse(request, "lawyer_onboarding.html", {
        "request": request,
    })


# ============================================
# GET /lawyer/cases/{household_id}/checklist
# ============================================
@router.get("/cases/{household_id}/checklist")
async def lawyer_checklist_partial(
    household_id: int,
    request: Request,
    db: AsyncSession = Depends(get_db),
    lawyer: User = Depends(require_lawyer),
):
    await get_case_by_id(db, lawyer.id, household_id)  # access guard
    steps = await get_steps_for_lawyer(db, household_id)

    next_action = None
    for s in steps:
        if s.status == CaseStepStatus.IN_PROGRESS:
            next_action = s
            break
    if not next_action:
        for s in steps:
            if s.status == CaseStepStatus.NOT_STARTED:
                next_action = s
                break

    logger.debug(f"Checklist partial | household_id={household_id} lawyer_id={lawyer.id}")
    return templates.TemplateResponse(request, "partials/lawyer_checklist.html", {
        "request":     request,
        "steps":       steps,
        "next_action": next_action,
    })


# ============================================
# GET /lawyer/pages/home
# ============================================
@router.get("/pages/home")
async def lawyer_page_home(
    request: Request,
    db: AsyncSession = Depends(get_db),
    lawyer: User = Depends(require_lawyer),
):
    households = await get_all_cases(db, lawyer.id)
    total_clients = len(households)
    total_unread = 0
    unread_cases = 0
    total_pending = 0
    upcoming_deadlines = []
    recent_messages = []
    urgent_notice = None

    for h in households:
        client_name = await _primary_name(db, h.id)
        unread = await get_unread_count(db, h.id, lawyer.id)
        total_unread += unread
        if unread > 0:
            unread_cases += 1

        # Pending steps
        steps = await get_steps_for_lawyer(db, h.id)
        total_pending += sum(1 for s in steps if s.status != CaseStepStatus.COMPLETE)

        # Upcoming deadline
        if h.lawyer_deadline:
            days_left = (h.lawyer_deadline.date() - date_type.today()).days
            upcoming_deadlines.append({
                "date": h.lawyer_deadline,
                "client_name": client_name,
                "days_left": days_left,
            })
            if days_left <= 7 and not urgent_notice:
                urgent_notice = f"{client_name}'s deadline is in {days_left} day{'s' if days_left != 1 else ''}."

        # Recent messages
        msg_data = await get_messages_cursor(db, h.id, limit=1)
        last_msg = msg_data["messages"][0] if msg_data["messages"] else None
        if last_msg:
            recent_messages.append({
                "household_id": h.id,
                "client_name":  client_name,
                "initial":      _get_initials(client_name),
                "preview":      (last_msg.body or "")[:70],
                "ts":           _fmt_msg_time(last_msg.created_at),
                "unread":       unread > 0,
                "_raw_ts":      last_msg.created_at,
            })

    upcoming_deadlines.sort(key=lambda x: x["date"])
    recent_messages.sort(key=lambda x: x.get("_raw_ts") or datetime.min, reverse=True)

    next_deadline = upcoming_deadlines[0] if upcoming_deadlines else None

    logger.debug(f"Home page partial | lawyer_id={lawyer.id}")
    return templates.TemplateResponse(request, "partials/lawyer_page_home.html", {
        "request":            request,
        "total_clients":      total_clients,
        "total_unread":       total_unread,
        "unread_cases":       unread_cases,
        "total_pending":      total_pending,
        "next_deadline":      next_deadline,
        "urgent_notice":      urgent_notice,
        "recent_messages":    recent_messages[:4],
        "upcoming_deadlines": upcoming_deadlines[:4],
    })


# ============================================
# GET /lawyer/pages/clients
# ============================================
@router.get("/pages/clients")
async def lawyer_page_clients(
    request: Request,
    db: AsyncSession = Depends(get_db),
    lawyer: User = Depends(require_lawyer),
):
    households = await get_all_cases(db, lawyer.id)
    clients = []

    for h in households:
        client_name = await _primary_name(db, h.id)
        badge_cls, badge_label = _STATUS_BADGE.get(h.case_status, ("lp-badge-pending", "Pending"))
        pill_cls = _PILL_CLS.get(badge_cls, "p-ok")

        if h.lawyer_deadline:
            days_left = (h.lawyer_deadline.date() - date_type.today()).days
            if days_left < 7:
                badge_label, pill_cls = "Urgent", "p-urg"

        steps = await get_steps_for_lawyer(db, h.id)
        docs_awaited = sum(1 for s in steps if s.status != CaseStepStatus.COMPLETE)

        msg_data = await get_messages_cursor(db, h.id, limit=1)
        last_msg = msg_data["messages"][0] if msg_data["messages"] else None

        clients.append({
            "household_id": h.id,
            "client_name":  client_name,
            "initial":      _get_initials(client_name),
            "visa_display": _VISA_DISPLAY.get(h.visa_type, h.visa_type),
            "badge_label":  badge_label,
            "pill_cls":     pill_cls,
            "deadline":     h.lawyer_deadline,
            "docs_awaited": docs_awaited,
            "last_message": (last_msg.body or "")[:70] if last_msg else None,
            "last_contact": _fmt_msg_time(last_msg.created_at) if last_msg else None,
        })

    logger.debug(f"Clients page partial | lawyer_id={lawyer.id}")
    return templates.TemplateResponse(request, "partials/lawyer_page_clients.html", {
        "request": request,
        "clients": clients,
        "total":   len(clients),
    })


# ============================================
# GET /lawyer/pages/messages
# ============================================
@router.get("/pages/messages")
async def lawyer_page_messages(
    request: Request,
    db: AsyncSession = Depends(get_db),
    lawyer: User = Depends(require_lawyer),
):
    households = await get_all_cases(db, lawyer.id)
    messages = []

    for h in households:
        client_name = await _primary_name(db, h.id)
        unread = await get_unread_count(db, h.id, lawyer.id)
        msg_data = await get_messages_cursor(db, h.id, limit=1)
        last_msg = msg_data["messages"][0] if msg_data["messages"] else None

        messages.append({
            "household_id": h.id,
            "client_name":  client_name,
            "initial":      _get_initials(client_name),
            "preview":      (last_msg.body or "")[:70] if last_msg else None,
            "ts":           _fmt_msg_time(last_msg.created_at) if last_msg else "",
            "unread":       unread > 0,
            "_raw_ts":      last_msg.created_at if last_msg else None,
        })

    messages.sort(key=lambda x: x.get("_raw_ts") or datetime.min, reverse=True)

    logger.debug(f"Messages page partial | lawyer_id={lawyer.id}")
    return templates.TemplateResponse(request, "partials/lawyer_page_messages.html", {
        "request":  request,
        "messages": messages,
    })


# ── JSON API routes ────────────────────────────────────────────────────────────

# ============================================
# GET /lawyer/cases
# ============================================
@router.get("/cases")
async def list_cases(
    db: AsyncSession = Depends(get_db),
    lawyer: User = Depends(require_lawyer),
):
    cases = await get_all_cases(db, lawyer.id)
    logger.debug(f"Cases fetched | lawyer_id={lawyer.id}")
    return [c.to_dict() for c in cases]


# ============================================
# GET /lawyer/cases/{id}
# ============================================
@router.get("/cases/{id}")
async def get_case(
    id: int,
    db: AsyncSession = Depends(get_db),
    lawyer: User = Depends(require_lawyer),
):
    case = await get_case_by_id(db, lawyer.id, id)
    logger.debug(f"Case fetched | lawyer_id={lawyer.id} id={id}")
    return case.to_dict()


# ============================================
# PATCH /lawyer/cases/{id}
# ============================================
@router.patch("/cases/{id}")
async def case_update(
    id: int,
    lawyer_status: HouseholdStatus = Form(...),
    lawyer_deadline: datetime | None = Form(None),
    db: AsyncSession = Depends(get_db),
    lawyer: User = Depends(require_lawyer),
):
    case = await update_case(db, lawyer.id, id, lawyer_status, lawyer_deadline)
    logger.info(f"Case updated | household_id={id} lawyer_id={lawyer.id}")
    return case.to_dict()


# ============================================
# GET /lawyer/cases/{id}/steps
# ============================================
@router.get("/cases/{id}/steps")
async def get_case_steps(
    id: int,
    db: AsyncSession = Depends(get_db),
    lawyer: User = Depends(require_lawyer),
):
    case_steps = await get_steps_for_lawyer(db, household_id=id)
    logger.debug(f"Case steps | household_id={id} lawyer_id={lawyer.id}")
    return [c.to_dict() for c in case_steps]


# ============================================
# POST /lawyer/cases/{id}/steps
# ============================================
@router.post("/cases/{id}/steps")
async def create_step(
    id: int,
    step_date: datetime = Form(...),
    order: int = Form(...),
    title: str = Form(...),
    description: str = Form(...),
    visibility: CaseVisibility = Form(CaseVisibility.CLIENT_AND_LAWYER),
    case_type: CaseType = Form(CaseType.MILESTONE),
    db: AsyncSession = Depends(get_db),
    lawyer: User = Depends(require_lawyer),
):
    case_step = await create_case_step(
        db,
        household_id=id,
        title=title,
        description=description,
        step_date=step_date,
        order=order,
        visibility=visibility,
        case_type=case_type,
    )
    logger.info(f"Case step created | case_step_id={case_step.id} household_id={id} lawyer_id={lawyer.id}")
    return case_step.to_dict()


# ============================================
# PATCH /lawyer/cases/{id}/steps/{step_id}
# ============================================
@router.patch("/cases/{id}/steps/{step_id}")
async def update_step(
    id: int,
    step_id: int,
    status: CaseStepStatus = Form(...),
    db: AsyncSession = Depends(get_db),
    lawyer: User = Depends(require_lawyer),
):
    case_step = await update_case_step(db, household_id=id, casestep_id=step_id, status=status)
    logger.info(f"Case step updated | case_step_id={case_step.id} household_id={id} lawyer_id={lawyer.id}")
    return case_step.to_dict()


# ============================================
# DELETE /lawyer/cases/{id}/steps/{step_id}
# ============================================
@router.delete("/cases/{id}/steps/{step_id}")
async def delete_step(
    id: int,
    step_id: int,
    db: AsyncSession = Depends(get_db),
    lawyer: User = Depends(require_lawyer),
):
    case_step = await delete_case_step(db, household_id=id, casestep_id=step_id)
    logger.info(f"Case step deleted | case_step_id={case_step.id} household_id={id} lawyer_id={lawyer.id}")
    return case_step.to_dict()
