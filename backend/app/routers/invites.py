import logging
from datetime import datetime, timezone

from app.core.config import settings
from app.database import get_db
from app.dependencies import get_current_user_no_onboarding_check, templates
from app.models.invite import HouseholdInvite
from app.models.user import User
from app.services.email_service import send_invite_email
from app.services.invite_service import (
    accept_invite,
    get_invite_by_token,
    regenerate_invite,
)
from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import RedirectResponse
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/invites", redirect_slashes=False)


def _firebase_ctx(request: Request) -> dict:
    return {
        "request": request,
        "firebase_api_key":             settings.firebase_api_key,
        "firebase_auth_domain":         settings.firebase_auth_domain,
        "firebase_project_id":          settings.firebase_project_id,
        "firebase_storage_bucket":      settings.firebase_storage_bucket,
        "firebase_messaging_sender_id": settings.firebase_messaging_sender_id,
        "firebase_app_id":              settings.firebase_app_id,
    }


# ── GET /invites/{token} — landing page (no auth required) ───────────────────
@router.get("/{token}")
async def invite_landing(
    token: str,
    request: Request,
    db: AsyncSession = Depends(get_db),
):
    invite = await get_invite_by_token(db, token)
    if not invite:
        return templates.TemplateResponse(
            request, "pages/invite.html",
            {**_firebase_ctx(request), "error": "This invite link is invalid or has already been used."},
        )

    now = datetime.now(timezone.utc)
    if invite.accepted or invite.expires_at < now:
        return templates.TemplateResponse(
            request, "pages/invite.html",
            {**_firebase_ctx(request), "error": "This invite link has expired or already been accepted. Ask the primary account holder to resend it."},
        )

    return templates.TemplateResponse(
        request, "pages/invite.html",
        {**_firebase_ctx(request), "token": token, "email": invite.email},
    )


# ── POST /invites/{token}/accept — called after Firebase sign-in ──────────────
@router.post("/{token}/accept")
async def accept_invite_route(
    token: str,
    request: Request,
    db: AsyncSession = Depends(get_db),
    current_user: User | None = Depends(get_current_user_no_onboarding_check),
):
    if not current_user:
        raise HTTPException(status_code=401, detail="Must be signed in to accept an invite")

    invite = await get_invite_by_token(db, token)
    if not invite:
        raise HTTPException(status_code=404, detail="Invite not found")

    now = datetime.now(timezone.utc)
    if invite.accepted:
        raise HTTPException(status_code=409, detail="Invite already accepted")
    if invite.expires_at < now:
        raise HTTPException(status_code=410, detail="Invite expired")

    await accept_invite(db, invite, current_user)
    logger.info(f"Invite accepted | invite_id={invite.id} user_id={current_user.id} household_id={invite.household_id}")
    return RedirectResponse(url="/dashboard", status_code=302)


# ── POST /invites/{invite_id}/resend — admin resends a pending invite ─────────
@router.post("/{invite_id}/resend")
async def resend_invite(
    invite_id: int,
    request: Request,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user_no_onboarding_check),
):
    if not current_user:
        raise HTTPException(status_code=401, detail="Not authenticated")

    result = await db.execute(
        select(HouseholdInvite).where(
            HouseholdInvite.id == invite_id,
            HouseholdInvite.household_id == current_user.household_id,
        )
    )
    invite = result.scalar_one_or_none()
    if not invite:
        raise HTTPException(status_code=404, detail="Invite not found")
    if invite.accepted:
        raise HTTPException(status_code=409, detail="Invite already accepted")

    invite = await regenerate_invite(db, invite)

    if invite.email:
        await send_invite_email(
            to_email=invite.email,
            token=invite.token,
            invited_by_name=current_user.full_name or current_user.email,
        )

    logger.info(f"Invite resent | invite_id={invite.id} to={invite.email} by=user_id={current_user.id}")
    return {"status": "ok", "token": invite.token}
