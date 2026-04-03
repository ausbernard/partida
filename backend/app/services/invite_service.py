"""Create, validate token, accept"""

import logging
import secrets
from typing import Optional
from datetime import datetime, timezone, timedelta

from fastapi import HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from app.models import Invite, User

logger = logging.getLogger(__name__)
INVITE_EXPIRE_DAYS = 7

# ============================================
# CREATE INVITE
# ============================================
async def create_invite(
        db: AsyncSession,
        invited_by: int,
        household_id: int,
        email: str,
        member_id: int | None = None,
) -> Invite:
    """Create a new invite token for a client. 
    Lawyer passes their user id as invited_by.
    Lawyer → invites a client to a new case household
    Admin member → invites a spouse/partner to their existing household
    """

    token = secrets.token_urlsafe(32)

    invite = Invite(
        invited_by=invited_by,
        household_id=household_id,
        member_id=member_id,
        email=email,
        token=token,
        accepted=False,
        expires_at=datetime.now(timezone.utc) + timedelta(days=INVITE_EXPIRE_DAYS)
    )

    db.add(invite)
    await db.commit()
    await db.refresh(invite)    # need the household invite ID

    logger.info(f"Invite created | household_id={household_id} email={email}")

    return invite

# ============================================
# GET INVITE BY TOKEN
# ============================================
async def get_invite_by_token(
        db: AsyncSession,
        token: str,
) -> Invite:
    """Gets invite information by token and verifies it validity"""
    result = await db.execute(
        select(Invite).where(Invite.token == token)
    )

    invite = result.scalar_one_or_none()

    if not invite:
        logger.info(f"Token not found | token={token}")
        raise HTTPException(
            status_code=404, 
            detail="Invite not found."
        )

    if invite.accepted:
        logger.warning(f"Invite already accepted | token={token}")
        raise HTTPException(
            status_code=400, 
            detail="Invite already accepted."
        )
    
    if invite.expires_at < datetime.now(timezone.utc):
        logger.warning(f"Invite expired | token={token}")
        raise HTTPException(
            status_code=400, 
            detail="Invite expired."
        )

    logger.debug(f"Invite found | token={token} household_id={invite.household_id}")
    return invite


# ============================================
# ACCEPT INVITE FLOW
# ============================================
async def accept_invite(
        db: AsyncSession,
        token: str,
        user_id: int,
) -> Invite:
    """Complete Invite -> Acceptance Flow
    1. Get invite by token
    2. Set invite accepted to True
    3. Set the users household id to invite household id
    4. If member id is from client, set as invite member id
    5. Commit, refresh
    6. Return invite
    """
    # Step 1 - get_invite_by_token handles 404/expired/accepted
    invite = await get_invite_by_token(db, token)

    # Step 2 - mark accepted
    invite.accepted = True
    
    # Step 3 - get user and set household
    result = await db.execute(
        select(User).where(User.id == user_id)
    )

    user = result.scalar_one_or_none()

    if not user:
        raise HTTPException(
            status_code=404, 
            detail="User not found."
        )
    
    user.household_id = invite.household_id

    # Step 4 - if member scoped invite, link member
    if invite.member_id:
        user.member_id = invite.member_id
    
    # Step 5
    await db.commit()
    await db.refresh(invite)

    logger.info(f"Invite accepted | token={token} user_id={user_id}")

    # Step 6
    return invite