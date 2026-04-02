import logging
from datetime import date
from typing import Optional

from app.database import get_db
from app.dependencies import base_context, get_current_user, templates
from app.models.household import Household
from app.models.member import Member
from app.models.user import User
from fastapi import APIRouter, Depends, Form, HTTPException, Request
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

router = APIRouter(tags=["settings"], redirect_slashes=False)
logger = logging.getLogger(__name__)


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
    members = members_result.scalars().all()

    return {"household": household, "members": members, "is_admin": is_admin}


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
