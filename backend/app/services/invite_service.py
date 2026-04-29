import logging
import secrets
from datetime import datetime, timedelta, timezone

from app.models.invite import HouseholdInvite
from app.models.member import Member, MemberStatus
from app.models.user import User
from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

logger = logging.getLogger(__name__)


async def get_invite_by_token(db: AsyncSession, token: str) -> HouseholdInvite | None:
    result = await db.execute(
        select(HouseholdInvite).where(HouseholdInvite.token == token)
    )
    return result.scalar_one_or_none()


async def accept_invite(db: AsyncSession, invite: HouseholdInvite, user: User) -> None:
    """Link the authenticated user to the pre-created member row and mark invite accepted."""
    await db.execute(
        update(User)
        .where(User.id == user.id)
        .values(
            member_id=invite.member_id,
            household_id=invite.household_id,
            onboarding_complete=True,
        )
    )

    await db.execute(
        update(HouseholdInvite)
        .where(HouseholdInvite.id == invite.id)
        .values(accepted=True)
    )

    await db.execute(
        update(Member)
        .where(Member.id == invite.member_id)
        .values(status=MemberStatus.ACTIVE)
    )

    await db.commit()
    logger.info(f"Invite accepted | invite_id={invite.id} user_id={user.id} member_id={invite.member_id}")


async def regenerate_invite(db: AsyncSession, invite: HouseholdInvite) -> HouseholdInvite:
    new_token = secrets.token_urlsafe(32)
    new_expires = datetime.now(timezone.utc) + timedelta(days=3)
    await db.execute(
        update(HouseholdInvite)
        .where(HouseholdInvite.id == invite.id)
        .values(token=new_token, expires_at=new_expires)
    )
    await db.commit()
    await db.refresh(invite)
    return invite
