import logging
import secrets
from datetime import datetime, timedelta, timezone

from app.models import Household, HouseholdInvite, Member, User
from app.models.member import MemberPermission, MemberRole, MemberStatus
from app.schemas import OnboardingRequest
from app.services.document_service import seed_household_documents
from app.services.email_service import send_invite_email
from fastapi import HTTPException, status
from sqlalchemy import select, update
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
        
        # ── Step 3: Patch existing user ───────────────────────────────────
        result = await db.execute(
            select(User).where(User.firebase_uid == firebase_uid)
        )
        user = result.scalar_one_or_none()

        if not user:
            raise HTTPException(status_code=404, detail="User not found")

        await db.execute(
            update(User)
            .where(User.firebase_uid == firebase_uid)
            .values(
                member_id = primary_member.id,
                household_id=household.id,
                full_name = data.full_name,
                onboarding_complete = True,
                onboarding_metadata = None
            )
        )
        await db.flush()              # get user.id without committing
        logger.info(f"User patched | user_id={user.id} firebase_uid={firebase_uid}")

        # ── Step 4: Partner invite ────────────────────────────────
        invite_sent = False
        partner_member = None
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
            # Send invite email after commit (fire-and-forget; don't block onboarding)
            _invite_token = invite.token
            _invite_email = data.partner.email
            
        # ── Step 5: Children ──────────────────────────────────────
        child_member_ids = []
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
            await db.flush()  # get child IDs for document seeding
            # re-query to collect all child IDs after flush
            child_rows = await db.execute(
                select(Member).where(
                    Member.household_id == household.id,
                    Member.role == MemberRole.CHILD,
                )
            )
            child_member_ids = [m.id for m in child_rows.scalars().all()]
            logger.info(f"Children added | count={children_added}")

        # ── Step 6: Seed documents ────────────────────────────────
        adult_member_ids = [primary_member.id]
        spouse_member_ids = []
        if data.partner:
            adult_member_ids.append(partner_member.id)
            spouse_member_ids = [primary_member.id, partner_member.id]
        await seed_household_documents(
            db=db,
            household_id=household.id,
            adult_member_ids=adult_member_ids,
            child_member_ids=child_member_ids,
            spouse_member_ids=spouse_member_ids,
        )

        # ── Step 7: Commit everything ─────────────────────────────
        await db.commit()
        logger.info(f"Onboarding complete | household_id={household.id} user_id={user.id}")

        # Send invite email after commit so token is persisted
        if invite_sent:
            await send_invite_email(
                to_email=_invite_email,
                token=_invite_token,
                invited_by_name=data.full_name,
            )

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
        