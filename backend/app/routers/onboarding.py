# app/routers/onboarding.py

import logging

from app.core.security import get_session_cookie, verify_token_with_firebase
from app.database import get_db
from app.dependencies import (
    base_context,
    get_current_user_no_onboarding_check,
    templates,
)
from app.models.user import User
from app.schemas import OnboardingRequest, OnboardingResponse
from app.services.household_service import create_household
from app.services.user_service import get_user_by_firebase_uid
from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import RedirectResponse
from sqlalchemy.ext.asyncio import AsyncSession

router = APIRouter(prefix="/onboarding", tags=["onboarding"], redirect_slashes=False)
logger = logging.getLogger(__name__)

# ── Status metadata (also imported by main.py for Jinja2 globals) ──────────

# ── Pages ──────────────────────────────────────────────────────────────────

# ── Fragments ──────────────────────────────────────────────────────────────
# ============================================
# GET /onboarding
# ============================================
@router.get("")  # resolves to /onboarding because prefix is already /onboarding
async def onboarding_page(
    request: Request,
    current_user: User | None = Depends(get_current_user_no_onboarding_check),
):
    # No valid Firebase session — send to login
    if current_user is None:
        # Check if they have a cookie at all
        session_cookie = request.cookies.get("session")
        if not session_cookie:
            # No cookie at all — send to login
            return RedirectResponse(url="/", status_code=302)
        # Has a cookie but no DB user yet — brand new user, show onboarding
        return templates.TemplateResponse(request, "pages/onboarding.html", {
            **base_context(request),
        })

    # Already onboarded - send to dashboard
    if current_user.onboarding_complete:
        return RedirectResponse(url="/dashboard", status_code=302)

    # Has user, not yet onboarded — show onboarding
    return templates.TemplateResponse(request, "pages/onboarding.html", {
            **base_context(request),
    })
# ============================================
# POST /onboarding/setup
# ============================================
@router.post("/setup", response_model=OnboardingResponse)
async def onboarding_setup(
    payload: OnboardingRequest,
    request: Request,
    db: AsyncSession = Depends(get_db)
):
    """Complete household onboarding"""
    # Step 1: verify session cookie — user must be logged in
    session_cookie = await get_session_cookie(request)
    decoded = await verify_token_with_firebase(session_cookie)
    firebase_uid = decoded["uid"]
    email = decoded.get("email", "")
    
    # Step 2: ensure user hasn't already onboarded
    try:
        existing = await get_user_by_firebase_uid(db, firebase_uid)
        if existing.onboarding_complete:
            raise HTTPException(status_code=409, detail="User already onboarded")
    except HTTPException as e:
        if e.status_code == 409:                # 401 from get_user_by_firebase_uid = new user, that's fine → continue
            raise
    
    # Step 3-6: atomic transaction
    result = await create_household(
        db=db,
        firebase_uid=firebase_uid,
        email=email,
        data = payload
    )
    
    logger.info(f"Onboarding complete | firebase_uid={firebase_uid} household_id={result['household_id']}")
    
    return OnboardingResponse(**result)

    