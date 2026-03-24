"""Development seed script.
Creates a test household with members and D7 documents.
Safe to run multiple times — skips if data already exists."""

import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import asyncio
from sqlalchemy import select
from app.database import SessionLocal, init_db
from app.models.household import Household
from app.models.member import Member, MemberRole, MemberPermission, MemberStatus
from app.models.user import User
from app.models.document import PersonalDocument, FamilyDocument, DocumentStatus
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
async def seed():
    print("🌱 Seeding database...")
    await init_db()

    async with SessionLocal() as db:
        # ── Check if already seeded ──────────────────────────────────────
        existing = await db.execute(
            select(User).where(User.email == TEST_EMAIL)
        )
        if existing.scalar_one_or_none():
            print("⚠️  Test data already exists — skipping seed")
            print("    To reseed, delete the test user from the database first")
            return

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
        print(f"✅ Members created | primary={primary.id} spouse={spouse.id} child_1={child_1.id} child_2={child_2.id}")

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

        # ── Step 4: Personal Documents ───────────────────────────────────
        print("Adding personal documents...")
        personal_docs = [
            # (title, member, depends_on_ids)
            # Primary
            ("Passport",                                primary.id, []),
            ("Two Passport Photos",                     primary.id, []),
            ("Official Forms",                          primary.id, []),
            ("FBI Background Check",                    primary.id, []),
            ("Portuguese Tax Number (NIF)",             primary.id, []),
            ("Drivers License Color Copy",              primary.id, []),
            ("Flight Tickets",                          primary.id, []),

            # Spouse
            ("Passport",                                spouse.id, []),
            ("Two Passport Photos",                     spouse.id, []),
            ("Official Forms",                          spouse.id, []),
            ("FBI Background Check",                    spouse.id, []),
            ("Portuguese Tax Number (NIF)",             spouse.id, []),
            ("Drivers License Color Copy",              spouse.id, []),
            ("Flight Tickets",                          spouse.id, []),

            # Children
            ("Passport",                                child_1.id, []),
            ("Two Passport Photos",                     child_1.id, []),
            ("Official Forms",                          child_1.id, []),
            ("Flight Tickets",                          child_1.id, []),

            ("Passport",                                child_2.id, []),
            ("Two Passport Photos",                     child_2.id, []),
            ("Official Forms",                          child_2.id, []),
            ("Flight Tickets",                          child_2.id, []),
        ]

        doc_objects = []
        for title, member_id, depends_on in personal_docs:
            doc_objects.append(PersonalDocument(
                title=title,
                member_id=member_id,
                status=DocumentStatus.NOT_STARTED,
                depends_on_ids=depends_on
            ))

        db.add_all(doc_objects)
        await db.flush()
        print(f"✅ {len(doc_objects)} personal documents added")

        # ── Step 5: FBI Apostilled (depends on FBI check) ───────────────
        # Need FBI doc IDs first — fetch them
        fbi_primary = await db.execute(
            select(PersonalDocument).where(
                PersonalDocument.member_id == primary.id,
                PersonalDocument.title == "FBI Background Check"
            )
        )
        fbi_primary_id = fbi_primary.scalar_one().id

        fbi_spouse = await db.execute(
            select(PersonalDocument).where(
                PersonalDocument.member_id == spouse.id,
                PersonalDocument.title == "FBI Background Check"
            )
        )
        fbi_spouse_id = fbi_spouse.scalar_one().id

        apostille_docs = [
            PersonalDocument(
                title="FBI Background Check Apostilled",
                member_id=primary.id,
                status=DocumentStatus.NOT_STARTED,
                depends_on_ids=[fbi_primary_id]
            ),
            PersonalDocument(
                title="FBI Background Check Apostilled",
                member_id=spouse.id,
                status=DocumentStatus.NOT_STARTED,
                depends_on_ids=[fbi_spouse_id]
            ),
        ]
        db.add_all(apostille_docs)
        await db.flush()
        print(f"✅ Apostille documents added with correct dependencies")

        # ── Step 6: Family Documents ─────────────────────────────────────
        print("Adding family documents...")
        all_member_ids = [primary.id, spouse.id, child_1.id, child_2.id]

        family_docs = [
            ("Proof of Accommodation",          all_member_ids, []),
            ("Proof of Means of Subsistence",   all_member_ids, []),
            ("Portuguese Bank Account Extract", all_member_ids, []),
            ("Printed Official Checklist",      all_member_ids, []),
            ("Tax Return",                      all_member_ids, []),
            ("Personal Statement",              all_member_ids, []),
            ("Travel Insurance",                all_member_ids, []),
        ]

        family_doc_objects = []
        for title, member_ids, depends_on in family_docs:
            family_doc_objects.append(FamilyDocument(
                title=title,
                household_id=household.id,
                member_ids=member_ids,
                status=DocumentStatus.NOT_STARTED,
                depends_on_ids=depends_on
            ))

        db.add_all(family_doc_objects)

        # ── Step 7: Commit everything ────────────────────────────────────
        await db.commit()
        print(f"✅ {len(family_doc_objects)} family documents added")
        print("")
        print("🎉 Seed complete!")
        print(f"   Household ID : {household.id}")
        print(f"   Primary ID   : {primary.id}")
        print(f"   User ID      : {user.id}")
        print(f"   Email        : {TEST_EMAIL}")
        print(f"   Firebase UID : {TEST_FIREBASE_UID}")

if __name__ == "__main__":
    asyncio.run(seed())