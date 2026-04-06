import os

from app.constants import ALL_STATUSES, STATUS_META
from app.core.security import get_session_cookie, verify_token_with_firebase
from app.database import get_db
from app.models import User, Household, UserPermission
from app.services.user_service import (
    check_onboarding_status,
    get_user_by_firebase_uid,
    update_last_logged_in,
)
from app.models.user import PlatformRole
from fastapi import Depends, HTTPException, Request
from fastapi.templating import Jinja2Templates
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

# ============================================
# Setting App Dirs
# ============================================

APP_DIR      = os.path.dirname(os.path.abspath(__file__))
BACKEND_DIR  = os.path.dirname(APP_DIR)
REPO_ROOT    = os.path.dirname(BACKEND_DIR)

# ============================================
# Jinja2 Templating
# ============================================

templates = Jinja2Templates(directory=os.path.join(REPO_ROOT, "frontend", "templates"))
templates.env.globals["STATUS_META"] = STATUS_META
templates.env.globals["ALL_STATUSES"] = ALL_STATUSES

def base_context(request: Request) -> dict:
    return {
        "request": request,
        "STATUS_META": STATUS_META,
        "ALL_STATUSES": ALL_STATUSES,
    }

# ============================================
# get_current_user
# Raises on failure — use on API/protected routes.
# ============================================
async def get_current_user(
    request: Request,
    db: AsyncSession = Depends(get_db)
) -> User:
    """Master auth dependency. Every protected route depends on this. FastAPI runs this before the route handler — if any step fails, the route never runs."""
    
    # Step 1: extract the session cookie from the request
    session_cookie = await get_session_cookie(request)

    # Step 2: verify the session cookie with Firebase
    decoded_token = await verify_token_with_firebase(session_cookie)

    # Step 3: look up user
    user = await get_user_by_firebase_uid(db, decoded_token["uid"])
    
    # Step 4: check onboarding
    user = await check_onboarding_status(user)
    
    # Step 5: update last logged in
    await update_last_logged_in(db, user)
    
    return user

# ============================================
# get_current_user_or_none
# Soft wrapper around get_current_user that catches any exception and returns None
# Use on page routes that need to decide login vs redirect.
# ============================================
async def get_current_user_or_none(
    request: Request,
    db: AsyncSession = Depends(get_db)
) -> User | None:
    try:
        return await get_current_user(request, db)
    except Exception:
        return None
    
async def get_current_user_no_onboarding_check(
    request: Request,
    db: AsyncSession = Depends(get_db)
) -> User:
    """For use on the onboarding route itself — skips the onboarding gate."""
    try:
        session_cookie = await get_session_cookie(request)
        decoded_token = await verify_token_with_firebase(session_cookie)
    except HTTPException:
        return None

    try:
        user = await get_user_by_firebase_uid(db, decoded_token["uid"])
        await update_last_logged_in(db, user)
        return user
    except HTTPException:
        return None
    
# ============================================
# lawyer guard - require lawyer
# ============================================
async def require_lawyer(
    current_user: User | None = Depends(get_current_user_no_onboarding_check),
) -> User:
    if current_user is None:
        raise HTTPException(status_code=401, detail="Not authenticated")
    if current_user.platform_role != PlatformRole.LAWYER:
        raise HTTPException(status_code=403, detail="Lawyer access required")
    return current_user


# ======================================================
# household guard - user owns or is assigned lawyer role
# ======================================================
async def household_guard(
    household_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> Household:
    result =  await db.execute(
        select(Household)
        .where(Household.id == household_id)
    )

    household = result.scalar_one_or_none()

    if not household:
        raise HTTPException(status_code=404, detail="Household not found")
    
    # Case 1: User is the client (owns this household)
    if current_user.household_id == household_id:
        return household
    
    # Case 2: User is a lawyer assigned to this household
    if current_user.platform_role == PlatformRole.LAWYER and household.lawyer_id == current_user.id:
        return household
    
    raise HTTPException(status_code=403, detail="Access denied")

    