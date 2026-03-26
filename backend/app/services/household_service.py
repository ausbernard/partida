import logging
import secrets
from datetime import datetime, timedelta, timezone

from app.models import Household, HouseholdInvite, Member, User
from app.models.member import MemberRole, MemberPermission, MemberStatus
from app.schemas import OnboardingRequest
from fastapi import HTTPException, status
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncSession

logger = logging.getLogger(__name__)

# ============================================
# CREATE HOUSEHOLD (atomic transaction)
# ============================================
async def create_household(
    db: AsyncSession,
    firebase_uid: str,
    email: str,
    data: OnboardingRequest
) -> dict:
    try:
        # ── Step 1: Create Household ──────────────────────────────
        household = Household(
            visa_type = data.visa_type.value,
            moving_situation = data.moving_situation.value,
            target_move_date = data.target_move_date
        )
        db.add(household)
        await db.flush()        # get household.id without committing
        logger.info(f"Household created | household_id={household.id}")

        # ── Step 2: Create primary Member ─────────────────────────
        primary_member = Member(
            household_id = household.id,
            name = data.full_name,
            role = MemberRole.ADULT,
            permission = MemberPermission.ADMIN,
            status = MemberStatus.ACTIVE,
        )
        db.add(primary_member)
        await db.flush()        # get primary_member.id without committing
        logger.info(f"Primary member created | member_id={primary_member.id}")
        
        # ── Step 3: Create User ───────────────────────────────────
        user = User(
            member_id = primary_member.id,
            firebase_uid = firebase_uid,
            household_id = household.id,
            email = email,
            full_name = data.full_name,
            onboarding_complete = True
        )
        db.add(user)
        await db.flush()              # get user.id without committing
        logger.info(f"User created | user_id={user.id} firebase_uid={firebase_uid}")

        # ── Step 4: Partner invite ────────────────────────────────
        invite_sent = False
        if data.partner:
            partner_member = Member(
                household_id = household.id,
                name = data.partner.full_name,
                role = MemberRole.ADULT,
                permission = MemberPermission.ADMIN,
                status = MemberStatus.PENDING,
            )
            db.add(partner_member)
            await db.flush()
        
            invite = HouseholdInvite(
                household_id = household.id,
                member_id =  partner_member.id,
                email = data.partner.email,
                token = secrets.token_urlsafe(32),
                expires_at = datetime.now(timezone.utc) + timedelta(days=3)
            )         
            db.add(invite)
            invite_sent = True
            logger.info(f"Partner invite created | member_id={partner_member.id} email={data.partner.email}")
            
        # ── Step 5: Children ──────────────────────────────────────
        children_added = 0
        if data.children:
            for child in data.children:
                child_member = Member(
                    household_id = household.id,
                    name = child.full_name,
                    role = MemberRole.CHILD,
                    permission = MemberPermission.VIEWER,
                    status = MemberStatus.ACTIVE,
                )
                db.add(child_member)
                children_added += 1
            logger.info(f"Children added | count={children_added}")
                
        # ── Step 6: Commit everything ─────────────────────────────
        await db.commit()
        logger.info(f"Onboarding complete | household_id={household.id} user_id={user.id}")
        
        return {
            "household_id": household.id,
            "member_id": primary_member.id,
            "invite_sent": invite_sent,
            "children_added": children_added
        }

    except SQLAlchemyError as e:
        await db.rollback()
        logger.error(f"Onboarding transaction failed | error={str(e)}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to complete onboarding"
        )
        