# app/routers/onboarding.py

import logging

from app.core.security import get_session_cookie, verify_token_with_firebase
from app.database import get_db
from app.dependencies import (
    base_context,
    get_current_user_no_onboarding_check,
    templates,
)
from sqlalchemy import update
from app.models.user import User
from app.schemas import OnboardingRequest, OnboardingStepRequest, OnboardingResponse, PartnerSchema, ChildSchema
from app.services.household_service import create_household
from app.services.user_service import get_user_by_firebase_uid, upsert_user_from_token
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
    
    # Has user, not yet onboarded — show onboarding with saved data
    onboarding_metadata = current_user.onboarding_metadata or {}
    current_step = onboarding_metadata.get("current_step", 1)

    return templates.TemplateResponse(request, "pages/onboarding.html", {
            **base_context(request),
            "onboarding_metadata": onboarding_metadata,
            "current_step": current_step
    })
    
# ============================================
# PATCH /onboarding/step
# ============================================

@router.patch("/step")
async def save_onboarding_step(
    payload: OnboardingStepRequest,
    request: Request,
    db: AsyncSession = Depends(get_db)
):
    # Log the request details
    logger.info(f"🔵 PATCH /step endpoint called")
    logger.info(f"🔵 Request headers: {dict(request.headers)}")
    
    # Get raw body for debugging
    body = await request.body()
    logger.info(f"🔵 Raw request body: {body}")
    
    logger.info(f"🔵 Parsed payload: {payload.model_dump()}")

    session_cookie = await get_session_cookie(request)
    decoded = await verify_token_with_firebase(session_cookie)
    user, _ = await upsert_user_from_token(db, decoded["uid"], decoded.get("email", ""))
    
    # Log current state for debugging
    logger.info(f"Current onboarding_metadata for user {user.id}: {user.onboarding_metadata}")
    logger.info(f"Payload received: {payload.model_dump()}")
    
    # merge new data into existing metadata
    existing = user.onboarding_metadata or {}
    incoming = payload.model_dump(exclude_none=True, exclude={"step"})
    
    # Handle date serialization
    if "target_move_date" in incoming and incoming["target_move_date"]:
        # If it's a date object, convert to ISO string
        if hasattr(incoming["target_move_date"], "isoformat"):
            incoming["target_move_date"] = incoming["target_move_date"].isoformat()
        else:
            incoming["target_move_date"] = str(incoming["target_move_date"])
    
    updated = {**existing, **incoming, "current_step": payload.step}
    
    # IMPORTANT: Update the user object directly (not via execute)
    user.onboarding_metadata = updated
    
    # Commit the changes
    await db.commit()
    
    # Refresh to ensure we have the latest state
    await db.refresh(user)
    
    logger.info(f"Saved onboarding_metadata: {user.onboarding_metadata}")
    
    return {
        "current_step": payload.step, 
        "onboarding_metadata": user.onboarding_metadata
    }

# @router.patch("/step")
# async def save_onboarding_step(
#     payload: OnboardingStepRequest,
#     request: Request,
#     db: AsyncSession = Depends(get_db)
# ):
#     session_cookie = await get_session_cookie(request)
#     decoded = await verify_token_with_firebase(session_cookie)
#     user, _ = await upsert_user_from_token(db, decoded["uid"], decoded.get("email", ""))
    
#     # merge new data into existing metadata
#     existing = user.onboarding_metadata or {}
#     incoming = payload.model_dump(exclude_none=True, exclude={"step"})
    
#     # serialize date to string so JSON can store it
#     if "target_move_date" in incoming and incoming["target_move_date"]:
#         incoming["target_move_date"] = str(incoming["target_move_date"])
        
#     updated = {**existing, **incoming, "current_step": payload.step}
    
#     await db.execute(
#         update(User)
#         .where(User.id == user.id)
#         .values(onboarding_metadata=updated)
#     )
#     await db.commit()
    
#     logger.info(f"Onboarding step saved | user_id={user.id} step={payload.step}")
#     return {"current_step": payload.step, "onboarding_metadata": updated}
    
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

# ============================================
# POST /onboarding/complete
# ============================================
@router.post("/complete", response_model=OnboardingResponse)
async def onboarding_complete(
    request: Request,
    db: AsyncSession = Depends(get_db),
):
    session_cookie = await get_session_cookie(request)
    decoded = await verify_token_with_firebase(session_cookie)
    user, _ = await upsert_user_from_token(db, decoded["uid"], decoded.get("email", ""))

    if user.onboarding_complete:
        raise HTTPException(status_code=409, detail="User already onboarded")

    meta = user.onboarding_metadata or {}
    try:
        data = OnboardingRequest(
            full_name=meta["full_name"],
            visa_type=meta["visa_type"],
            moving_situation=meta["moving_situation"],
            target_move_date=meta.get("target_move_date"),
            partner=PartnerSchema(**meta["partner"]) if meta.get("partner") else None,
            children=[ChildSchema(**c) for c in meta.get("children", [])],
        )
    except KeyError as e:
        raise HTTPException(
            status_code=400,
            detail=f"Incomplete onboarding data — missing {e}. Please complete all steps."
        )

    result = await create_household(
        db=db,
        firebase_uid=decoded["uid"],
        email=decoded.get("email", ""),
        data=data,
    )

    logger.info(f"Onboarding complete | user_id={user.id} household_id={result['household_id']}")
    return OnboardingResponse(**result)