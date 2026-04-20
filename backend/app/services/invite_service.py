"""Create, validate token, accept"""

import hashlib
import logging
import secrets
from datetime import datetime, timedelta, timezone

from app.models import Invite, User
from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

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
) -> tuple[Invite, str]:
    """Create a new invite token for a client. 
    Lawyer passes their user id as invited_by.
    Lawyer → invites a client to a new case household
    Admin member → invites a spouse/partner to their existing household
    """

    token = secrets.token_urlsafe(32)
    token_hash = hashlib.sha256(token.encode("utf-8")).hexdigest()

    invite = Invite(
        invited_by=invited_by,
        household_id=household_id,
        member_id=member_id,
        email=email,
        token_hash=token_hash,
        accepted=False,
        expires_at=datetime.now(timezone.utc) + timedelta(days=INVITE_EXPIRE_DAYS)
    )

    db.add(invite)
    await db.commit()
    await db.refresh(invite)    # need the household invite ID

    logger.info(f"Invite created | household_id={household_id} email={email}")

    # return invite and plaintext token so caller can send it to the user
    return invite, token

# ============================================
# GET INVITE BY TOKEN
# ============================================
async def get_invite_by_token(
    db: AsyncSession,
    token: str,
) -> Invite:
    """Fetch and validate invite — raises on not found, accepted, or expired."""
    token_hash = hashlib.sha256(token.encode("utf-8")).hexdigest()

    result = await db.execute(
        select(Invite).where(Invite.token_hash == token_hash)
    )

    invite = result.scalar_one_or_none()

    if not invite:
        logger.info("Token not found.")
        raise HTTPException(
            status_code=404, 
            detail="Invite not found."
        )

    if invite.accepted:
        logger.warning(f"Invite already accepted | invite_id={invite.id}")
        raise HTTPException(
            status_code=400, 
            detail="Invite already accepted."
        )
    
    if invite.expires_at < datetime.now(timezone.utc):
        logger.warning(f"Invite expired | invite_id={invite.id}")
        raise HTTPException(
            status_code=400, 
            detail="Invite expired."
        )

    logger.debug(f"Invite found | invite_id={invite.id} household_id={invite.household_id}")
    return invite


# ============================================
# ACCEPT INVITE FLOW
# ============================================
async def accept_invite(
    db: AsyncSession,
    token: str,
    user_id: int,
) -> Invite:
    """
    1. Validate token
    2. Mark accepted
    3. Link user to household
    4. If member scoped, link member
    5. Commit, return invite
    """

    # Step 1 — validates 404 / accepted / expired
    invite = await get_invite_by_token(db, token)

    # Step 2 — get user
    result = await db.execute(
        select(User).where(User.id == user_id)
    )
    user = result.scalar_one_or_none()
    if not user:
        raise HTTPException(status_code=404, detail="User not found.")
    
    # Step 3 — mark accepted + link household + mark onboarding done
    # (lawyer already set up the household — client skips the onboarding flow)
    invite.accepted = True
    user.household_id = invite.household_id
    user.onboarding_complete = True

    # Step 4 — link member if scoped
    if invite.member_id:
        user.member_id = invite.member_id

    # Step 5
    await db.commit()
    await db.refresh(invite)
    logger.info(f"Invite accepted | user_id={user_id} invite_id={invite.id}")
    return invite
