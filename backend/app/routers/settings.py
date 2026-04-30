import logging
from datetime import date, datetime, timezone
from typing import Optional

from app.database import get_db
from app.dependencies import base_context, get_current_user, templates
from app.models.household import Household
from app.models.invite import HouseholdInvite
from app.models.member import Member
from app.models.user import User
from app.services.document_service import get_summary_stats, reset_household_progress
from fastapi import APIRouter, Depends, Form, HTTPException, Request
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

router = APIRouter(tags=["settings"], redirect_slashes=False)
logger = logging.getLogger(__name__)

_SITUATION_LABELS = {
    "just_me":        "🧳 Just me",
    "me_and_partner": "👫 Couple",
    "family":         "👨‍👩‍👧 Family",
}

_VISA_LABELS = {
    "d7": "D7 · Passive Income",
    "D7": "D7 · Passive Income",
    "d8": "D8 · Digital Nomad",
    "D8": "D8 · Digital Nomad",
}

_MEMBER_AVATAR_COLORS = ["#2c4a6e", "#4a7c6e", "#6e4a2c", "#6e2c4a", "#4a6e2c"]


async def _settings_context(db: AsyncSession, current_user: User) -> dict:
    household_result = await db.execute(
        select(Household).where(Household.id == current_user.household_id)
    )
    household = household_result.scalar_one()

    member_result = await db.execute(
        select(Member).where(Member.id == current_user.member_id)
    )
    member = member_result.scalar_one_or_none()
    is_admin = bool(member and member.effective_permission == "admin")

    members_result = await db.execute(
        select(Member)
        .where(Member.household_id == current_user.household_id)
        .order_by(Member.role, Member.permission, Member.created_at)
    )
    raw_members = members_result.scalars().all()

    # Fetch summary stats for member progress bars
    ctx = await get_summary_stats(db, current_user.household_id)
    member_stats = ctx.get("member_stats", {})

    today = date.today()

    # Compute days_away + pace for appointment row
    appt = household.consulate_appointment_date
    days_away = (appt - today).days if appt else None

    def _appt_pace(pct, days):
        if days is None: return ""
        if days <= 0: return "past due"
        if days < 14:
            if pct < 60: return "at risk"
            if pct < 85: return "behind pace"
            return "on track"
        if days < 30:
            if pct < 30: return "at risk"
            if pct < 65: return "behind pace"
            return "on track"
        if days < 60:
            if pct < 10: return "at risk"
            if pct < 40: return "behind pace"
            return "on track"
        if pct < 5: return "at risk"
        if pct < 15: return "behind pace"
        return "on track"

    ov_pct = ctx.get("ov_pct", 0)
    appt_pace = _appt_pace(ov_pct, days_away)

    # Enrich members with stats + avatar color
    members = []
    for i, m in enumerate(raw_members):
        stats = member_stats.get(m.id, {})
        total = stats.get("total", 0)
        finished = stats.get("finished", 0)
        pct = round(finished / total * 100) if total else 0
        members.append({
            "id":         m.id,
            "name":       m.name,
            "role":       m.role.value,
            "permission": m.permission.value,
            "status":     m.status.value,
            "pct":        pct,
            "done":       finished,
            "total":      total,
            "color":      _MEMBER_AVATAR_COLORS[i % len(_MEMBER_AVATAR_COLORS)],
            "is_self":    m.id == current_user.member_id,
        })

    # All non-accepted invites — used for member row resend buttons (includes expired)
    now = datetime.now(timezone.utc)
    all_invites_result = await db.execute(
        select(HouseholdInvite).where(
            HouseholdInvite.household_id == current_user.household_id,
            HouseholdInvite.accepted == False,
        )
    )
    all_pending = all_invites_result.scalars().all()

    # Separate section only shows non-expired
    pending_invites = [inv for inv in all_pending if inv.expires_at > now]

    # Map member_id → invite (includes expired so the resend button always appears)
    invite_by_member = {inv.member_id: inv for inv in all_pending}
    for m in members:
        inv = invite_by_member.get(m["id"])
        m["invite_id"]    = inv.id    if inv else None
        m["invite_token"] = inv.token if inv else None

    return {
        "household":          household,
        "members":            members,
        "is_admin":           is_admin,
        "today":              today,
        "days_away":          days_away,
        "appt_pace":          appt_pace,
        "current_member_id":  current_user.member_id,
        "current_user_email": current_user.email,
        "visa_label":         _VISA_LABELS.get(household.visa_type, household.visa_type.upper()),
        "situation_label":    _SITUATION_LABELS.get(household.moving_situation, household.moving_situation.replace("_", " ").title()),
        "pending_invites":    pending_invites,
    }


@router.get("/pages/settings")
async def settings_page(
    request: Request,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    ctx = await _settings_context(db, current_user)
    return templates.TemplateResponse(
        request,
        "fragments/settings.html",
        {**base_context(request), **ctx},
    )


@router.patch("/household/settings")
async def update_household_settings(
    request: Request,
    target_move_date: Optional[str] = Form(None),
    consulate_appointment_date: Optional[str] = Form(None),
    consulate_location: Optional[str] = Form(""),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    member_result = await db.execute(
        select(Member).where(Member.id == current_user.member_id)
    )
    member = member_result.scalar_one_or_none()
    if not member or member.effective_permission != "admin":
        raise HTTPException(status_code=403, detail="Admin access required")

    household_result = await db.execute(
        select(Household).where(Household.id == current_user.household_id)
    )
    household = household_result.scalar_one()

    try:
        household.target_move_date = date.fromisoformat(target_move_date) if target_move_date else None
    except ValueError:
        household.target_move_date = None

    try:
        household.consulate_appointment_date = date.fromisoformat(consulate_appointment_date) if consulate_appointment_date else None
    except ValueError:
        household.consulate_appointment_date = None

    household.consulate_location = consulate_location.strip() or None

    await db.commit()
    logger.info(f"Household settings updated | household_id={current_user.household_id}")

    ctx = await _settings_context(db, current_user)
    return templates.TemplateResponse(
        request,
        "fragments/settings.html",
        {**base_context(request), **ctx},
    )


@router.post("/household/reset-progress")
async def reset_progress(
    request: Request,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    member_result = await db.execute(select(Member).where(Member.id == current_user.member_id))
    member = member_result.scalar_one_or_none()
    if not member or member.effective_permission != "admin":
        raise HTTPException(status_code=403, detail="Admin access required")

    count = await reset_household_progress(db, current_user.household_id)
    logger.info(f"Progress reset | household_id={current_user.household_id} docs_reset={count}")

    ctx = await _settings_context(db, current_user)
    return templates.TemplateResponse(
        request,
        "fragments/settings.html",
        {**base_context(request), **ctx},
    )
