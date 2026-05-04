"""Development seed script.
Creates a test household with members and D7 documents.

Usage:
  python scripts/seed.py          # skip if data exists
  python scripts/seed.py --reset  # wipe test data and reseed
"""

import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import asyncio
from sqlalchemy import select, delete
from app.database import SessionLocal, init_db
from app.models.household import Household
from app.models.member import Member, MemberRole, MemberPermission, MemberStatus
from app.models.user import User
from app.models.document import PersonalDocument, FamilyDocument
from app.models.invite import HouseholdInvite
from app.services.document_service import seed_household_documents
from datetime import datetime, timezone

# ============================================
# TEST DATA
# ============================================
TEST_EMAIL = "test@partida.com"
TEST_FIREBASE_UID = "r2PD0eNZxacmbLkRndblmjdIj0a2"
TEST_HOUSEHOLD_VISA = "d7"

# ============================================
# SEED
# ============================================
async def seed(reset: bool = False):
    print("🌱 Seeding database...")
    await init_db()

    async with SessionLocal() as db:
        # ── Check / reset ────────────────────────────────────────────────
        existing_user = (await db.execute(
            select(User).where(User.email == TEST_EMAIL)
        )).scalar_one_or_none()

        if existing_user:
            if not reset:
                print("⚠️  Test data already exists — skipping seed")
                print("    Run with --reset to wipe and reseed")
                return
            # Wipe existing test data
            household_id = existing_user.household_id
            await db.execute(delete(PersonalDocument).where(
                PersonalDocument.member_id.in_(
                    select(Member.id).where(Member.household_id == household_id)
                )
            ))
            await db.execute(delete(FamilyDocument).where(
                FamilyDocument.household_id == household_id
            ))
            await db.execute(delete(User).where(User.household_id == household_id))
            await db.execute(delete(HouseholdInvite).where(HouseholdInvite.household_id == household_id))
            await db.execute(delete(Member).where(Member.household_id == household_id))
            await db.execute(delete(Household).where(Household.id == household_id))
            await db.commit()
            print("🗑️  Existing test data wiped")

        # ── Step 1: Create Household ─────────────────────────────────────
        household = Household(
            visa_type=TEST_HOUSEHOLD_VISA,
            moving_situation="family",
            target_move_date=None
        )
        db.add(household)
        await db.flush()
        print(f"✅ Household created | id={household.id}")

        # ── Step 2: Create Members ───────────────────────────────────────
        primary = Member(
            household_id=household.id,
            name="Test User",
            role=MemberRole.ADULT,
            permission=MemberPermission.ADMIN,
            status=MemberStatus.ACTIVE
        )
        spouse = Member(
            household_id=household.id,
            name="Test Spouse",
            role=MemberRole.ADULT,
            permission=MemberPermission.ADMIN,
            status=MemberStatus.ACTIVE
        )
        child_1 = Member(
            household_id=household.id,
            name="Test Child 1",
            role=MemberRole.CHILD,
            permission=MemberPermission.VIEWER,
            status=MemberStatus.ACTIVE
        )
        child_2 = Member(
            household_id=household.id,
            name="Test Child 2",
            role=MemberRole.CHILD,
            permission=MemberPermission.VIEWER,
            status=MemberStatus.ACTIVE
        )

        db.add_all([primary, spouse, child_1, child_2])
        await db.flush()
        print(f"✅ Members created | primary={primary.id} spouse={spouse.id} "
              f"child_1={child_1.id} child_2={child_2.id}")

        # ── Step 3: Create User ──────────────────────────────────────────
        user = User(
            firebase_uid=TEST_FIREBASE_UID,
            email=TEST_EMAIL,
            member_id=primary.id,
            household_id=household.id,
            full_name="Test User",
            onboarding_complete=True
        )
        db.add(user)
        await db.flush()
        print(f"✅ User created | id={user.id}")

        # ── Step 4: Seed documents via service ───────────────────────────
        await seed_household_documents(
            db=db,
            household_id=household.id,
            adult_member_ids=[primary.id, spouse.id],
            child_member_ids=[child_1.id, child_2.id],
            spouse_member_ids=[primary.id, spouse.id],
        )

        # ── Step 5: Commit ───────────────────────────────────────────────
        await db.commit()

        # Count seeded docs for summary
        personal_count = (await db.execute(
            select(PersonalDocument).where(
                PersonalDocument.member_id.in_([primary.id, spouse.id, child_1.id, child_2.id])
            )
        )).scalars().all()
        family_count = (await db.execute(
            select(FamilyDocument).where(FamilyDocument.household_id == household.id)
        )).scalars().all()

        print(f"✅ {len(personal_count)} personal docs + {len(family_count)} family docs seeded")
        print("")
        print("🎉 Seed complete!")
        print(f"   Household ID : {household.id}")
        print(f"   Primary ID   : {primary.id}")
        print(f"   User ID      : {user.id}")
        print(f"   Email        : {TEST_EMAIL}")
        print(f"   Firebase UID : {TEST_FIREBASE_UID}")

if __name__ == "__main__":
    reset = "--reset" in sys.argv
    asyncio.run(seed(reset=reset))
