# app/dependencies.py
## Jinja2
import os

## Get Current User
from app.core.security import get_session_cookie, verify_token_with_firebase
from app.database import get_db
from app.models import User
from app.services.user_service import (
    check_onboarding_status,
    get_user_by_firebase_uid,
    update_last_logged_in,
)
from fastapi import Depends, Request
from fastapi.templating import Jinja2Templates
from sqlalchemy.ext.asyncio import AsyncSession

# ============================================
# Jinja2 Templating
# ============================================

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
templates = Jinja2Templates(directory=os.path.join(BASE_DIR, "templates"))

# ============================================
# get_current_user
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
