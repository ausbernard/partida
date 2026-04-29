# app/services/user_service.py
"""Business logic for user management. 
security.py hands us a verified firebase_uid — we take it from there."""

import logging
from datetime import datetime, timezone

from app import models
from fastapi import HTTPException, status
from sqlalchemy import (  # noqa: F401 (update used in upsert + update_last_logged_in)
    select,
    update,
)
from sqlalchemy.ext.asyncio import AsyncSession

logger = logging.getLogger(__name__)


# ============================================
# STEP 3: LOOK UP USER IN OUR DATABASE, MAKE USER
# ============================================

async def upsert_user_from_token(
    db: AsyncSession, 
    firebase_uid:str, 
    email: str, 
) -> tuple[models.User, bool]:
    """Create user row on first Firebase login, return existing on subsequent logins.
    Returns (user, is_new) tuple. 
    Never raises — if user exists, returns it. If not, creates minimal record."""
    
    # Check if user already exists (prevent duplicates)
    result = await db.execute(
        select(models.User).where(models.User.firebase_uid == firebase_uid)
    )
    
    user = result.scalar_one_or_none()
    
    if user:
        logger.debug(f"Existing user found | user_id={user.id} firebase_uid={firebase_uid}")
        return user, False

    # No match by firebase_uid — check by email (handles invited partner signing up for the first time)
    if email:
        email_result = await db.execute(
            select(models.User).where(models.User.email == email)
        )
        user = email_result.scalar_one_or_none()
        if user:
            await db.execute(
                update(models.User)
                .where(models.User.id == user.id)
                .values(firebase_uid=firebase_uid)
            )
            await db.commit()
            await db.refresh(user)
            logger.info(f"Linked new Firebase UID to existing user | user_id={user.id} email={email}")
            return user, False

    # Create new user
    user = models.User(
        firebase_uid = firebase_uid,
        email = email,
    )

    db.add(user)
    await db.commit()
    await db.refresh(user)

    logger.info(f"Created new user {user.id} from Firebase UID {firebase_uid}")

    return user, True

# ============================================
# STEP 4: CHECK ONBOARDING STATUS
# ============================================
async def check_onboarding_status(user: models.User, redirect_url: str = "/onboarding") -> models.User:
    """
    Check if user has completed onboarding.
    Redirects to /onboarding if not complete.
    Returns the user object if onboarding is complete.
    """
    if not user.onboarding_complete:
        logger.info(f"User {user.id} redirected to onboarding (onboarding_complete=False)")
        raise HTTPException(
            status_code=status.HTTP_307_TEMPORARY_REDIRECT, 
            headers={"Location": redirect_url}
        )

    # - If complete → return the User object to the route
    logger.debug(f"User {user.id} has been onboarded: {user.onboarding_complete}")
    return user

# ============================================
# STEP 5: UPDATE LAST LOGGED IN
# ============================================
async def update_last_logged_in(db: AsyncSession, user: models.User) -> None:
    """Update user's last logged timestamp

    Args:
        db (AsyncSession): _description_
        user (models.User): _description_
    """
    # Update using SQLAlchemy
    await db.execute(
        update(models.User)
        .where(models.User.id == user.id)
        .values(last_logged_in=datetime.now(timezone.utc))
    )
    
    logger.debug(f"Updated last_logged_in for user {user.id}")
    await db.commit()
    await db.refresh(user)  
    return user             

# ============================================
# COMBINED FLOW FOR ROUTE USE
# ============================================
async def authenticate_user(db: AsyncSession, firebase_uid:str) -> models.User:
    """Complete user authentication flow:
    1. Get user by Firebase UID
    2. Check onboarding status
    3. Update last logged in
    Returns authenticated user if all checks pass.

    Args:
        db (AsyncSession): _description_
        firebase_uid (str): _description_

    Returns:
        models.User: _description_
    """
    # Step 1: Look up user
    user = await get_user_by_firebase_uid(db, firebase_uid)

    # Step 2: Check onboarding status (potential 307 redirect)
    user = await check_onboarding_status(user)
    
    # Step 3: If we get here, user is authenticated AND onboarded - update last logged in
    await update_last_logged_in(db, user)
    
    return user

# ============================================
# HELPER FUNCTIONS FOR ONBOARDING
# ============================================

async def get_user_by_firebase_uid(db: AsyncSession, firebase_uid: str) -> models.User:
    """Look up a user by their Firebase UID. Raises 401 if user exists in Firebase but not in our database."""
    
    # Execute async query
    result = await db.execute(
        select(models.User).where(models.User.firebase_uid == firebase_uid)
    )
    
    user = result.scalar_one_or_none()
    
    # - If no User found → raise 401 (Firebase knows them, we don't yet)
    if not user: 
        logger.info(f"Firebase UID {firebase_uid} authenticated but not found in database")
        raise HTTPException(
            status_code=401, 
            detail="User authenticated but not registered. Please complete onboarding."
        )
    
    # - If User found → continue
    logger.debug(f"Found user {user.id} for Firebase UID {firebase_uid}")
    return user
