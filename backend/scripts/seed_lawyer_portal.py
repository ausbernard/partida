"""
seed_lawyer_portal.py
─────────────────────
Populates the database with a lawyer user and three realistic client cases
so the lawyer portal can be tested end-to-end without Firebase auth.

Usage
-----
  cd backend
  python scripts/seed_lawyer_portal.py           # seed (skips if data exists)
  python scripts/seed_lawyer_portal.py --reset   # wipe seed data then re-seed

Configuration
-------------
Set LAWYER_FIREBASE_UID to the Firebase UID of your test lawyer account.
You can find it in the Firebase console or by logging in once and checking the DB.
"""

from pathlib import Path
import sys
import asyncio

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from datetime import datetime, timezone, timedelta
from sqlalchemy import select, delete

from app.database import SessionLocal, init_db
from app.models.user import User, PlatformRole
from app.models.household import Household, HouseholdStatus
from app.models.member import Member, MemberRole, MemberPermission, MemberStatus
from app.models.case import CaseStep, CaseStepStatus, CaseVisibility, CaseType
from app.models.message import Message

# ── Configuration ─────────────────────────────────────────────────────────────
# Set LAWYER_FIREBASE_UID to your actual Firebase UID to log in as this lawyer.
# It can be any unique string if you only want to inspect the DB.
LAWYER_FIREBASE_UID = "cg9y4TXes1VbQIW1iK10PvfEW3D3"
LAWYER_EMAIL        = "sandratest@partida.dev"
LAWYER_NAME         = "Sandra Partida"

# ── Helpers ───────────────────────────────────────────────────────────────────
NOW = datetime.now(timezone.utc)

def ago(days=0, hours=0, minutes=0) -> datetime:
    return NOW - timedelta(days=days, hours=hours, minutes=minutes)

def future(days=0) -> datetime:
    return NOW + timedelta(days=days)

# ── Sample data ───────────────────────────────────────────────────────────────
CASES = [
    {
        "visa_type":        "D7",
        "moving_situation": "family",
        "case_status":      HouseholdStatus.ACTIVE,
        "lawyer_deadline":  future(90),
        "client": {
            "name":         "Maria Santos",
            "firebase_uid": "seed_client_001",
            "email":        "maria.santos@partida-seed.dev",
        },
        "steps": [
            ("Retainer Signed",       "Engagement letter executed",            ago(60),  CaseStepStatus.COMPLETE,     1),
            ("Documents Collected",   "Passport, proof of income, NIF",        ago(40),  CaseStepStatus.COMPLETE,     2),
            ("Application Drafted",   "D7 application form prepared",          ago(15),  CaseStepStatus.COMPLETE,     3),
            ("Attorney Review",       "Currently under attorney review",       ago(5),   CaseStepStatus.IN_PROGRESS,  4),
            ("Consulate Submission",  "Target: Lisbon consulate",              future(20), CaseStepStatus.NOT_STARTED, 5),
            ("Visa Decision",         "Standard processing 8–12 weeks",        future(80), CaseStepStatus.NOT_STARTED, 6),
        ],
        "messages": [
            ("lawyer", "Hello Maria! I've reviewed your employment offer. We're ready to start the D7 application. First step is collecting your documents.", ago(60, hours=2)),
            ("client", "Thank you! I'm so relieved to have expert help. What do you need from me first?", ago(60, hours=1)),
            ("lawyer", "Please upload your passport, proof of passive income (last 3 months), and your NIF certificate. I'll start the application once I have those.", ago(59)),
            ("client", "I uploaded everything! Let me know if anything is missing.", ago(40)),
            ("lawyer", "Perfect — all documents look great. I'm now drafting the application. I'll have it ready for your review within the week.", ago(39)),
        ],
    },
    {
        "visa_type":        "D8",
        "moving_situation": "me_and_partner",
        "case_status":      HouseholdStatus.PENDING,
        "lawyer_deadline":  future(60),
        "client": {
            "name":         "Wei Zhang",
            "firebase_uid": "seed_client_002",
            "email":        "wei.zhang@partida-seed.dev",
        },
        "steps": [
            ("Retainer Signed",       "Engagement confirmed",                  ago(90),  CaseStepStatus.COMPLETE,     1),
            ("Employment Contract",   "Remote work contract certified",        ago(70),  CaseStepStatus.COMPLETE,     2),
            ("NIF Registration",      "Tax ID obtained in Portugal",           ago(50),  CaseStepStatus.COMPLETE,     3),
            ("Bank Account Opened",   "Portuguese bank account active",        ago(30),  CaseStepStatus.COMPLETE,     4),
            ("Application Filed",     "D8 application submitted",             ago(10),  CaseStepStatus.IN_PROGRESS,  5),
            ("Awaiting Decision",     "Processing time ~4–6 weeks",            future(40), CaseStepStatus.NOT_STARTED, 6),
        ],
        "messages": [
            ("lawyer", "Wei, great news — your remote work contract qualifies you for the D8 Digital Nomad visa. Let's get started.", ago(90, hours=3)),
            ("client", "Excellent! I have been researching Portugal for months. What is the first step?", ago(90, hours=2)),
            ("lawyer", "First, you'll need a Portuguese NIF (tax number) and a local bank account. I can guide you through both remotely.", ago(89)),
            ("client", "I have the NIF and bank account now. What is next?", ago(30)),
            ("lawyer", "Fantastic progress. I've submitted the D8 application today. We should have a decision within 4–6 weeks.", ago(10)),
        ],
    },
    {
        "visa_type":        "D2",
        "moving_situation": "just_me",
        "case_status":      HouseholdStatus.ACTIVE,
        "lawyer_deadline":  future(4),
        "client": {
            "name":         "Elena Popescu",
            "firebase_uid": "seed_client_003",
            "email":        "elena.popescu@partida-seed.dev",
        },
        "steps": [
            ("Retainer Signed",       "Engagement letter executed",            ago(45),  CaseStepStatus.COMPLETE,     1),
            ("Business Plan Review",  "Freelance business plan approved",      ago(30),  CaseStepStatus.COMPLETE,     2),
            ("Documents Collected",   "All supporting documents received",     ago(20),  CaseStepStatus.COMPLETE,     3),
            ("Application Submitted", "D2 application filed",                  ago(7),   CaseStepStatus.COMPLETE,     4),
            ("Consulate Interview",   "⚠ Rescheduled — URGENT: 4 days away",  future(4),  CaseStepStatus.IN_PROGRESS,  5),
            ("Decision",              "Expected within 2 weeks post-interview",future(18), CaseStepStatus.NOT_STARTED, 6),
        ],
        "messages": [
            ("lawyer", "Elena, urgent update — your consulate interview has been rescheduled to 4 days from now. We must meet this week to finalise your prep.", ago(2, hours=5)),
            ("client", "Yes, Wednesday 2pm works. I am very nervous. Is everything going to be okay?", ago(2, hours=4)),
            ("lawyer", "I understand — this is stressful. But your case is very strong. Wednesday we'll go through every question the consular officer might ask.", ago(2, hours=3)),
            ("client", "Thank you. I will be there. Should I bring anything extra?", ago(2, hours=2)),
            ("lawyer", "Bring two copies of all documents, photo ID, and your business plan summary. I'll email you a checklist tonight.", ago(2, hours=1)),
        ],
    },
]

# ── Seed logic ─────────────────────────────────────────────────────────────────

async def reset_seed(db):
    """Delete all previously seeded data in reverse FK order."""
    print("🗑  Resetting seeded data...")

    # Collect client emails to find their user IDs
    client_emails = [c["client"]["email"] for c in CASES]

    # Find seeded client users
    client_users_res = await db.execute(
        select(User).where(User.email.in_(client_emails))
    )
    client_users = client_users_res.scalars().all()
    client_user_ids = [u.id for u in client_users]

    # Find households assigned to the lawyer
    lawyer_res = await db.execute(
        select(User).where(User.email == LAWYER_EMAIL)
    )
    lawyer = lawyer_res.scalar_one_or_none()

    # Also find lawyer by firebase_uid in case email differs
    if not lawyer:
        lawyer_res2 = await db.execute(
            select(User).where(User.firebase_uid == LAWYER_FIREBASE_UID)
        )
        lawyer = lawyer_res2.scalar_one_or_none()

    if lawyer:
        household_res = await db.execute(
            select(Household).where(Household.lawyer_id == lawyer.id)
        )
        households = household_res.scalars().all()
        household_ids = [h.id for h in households]

        if household_ids:
            await db.execute(delete(Message).where(Message.household_id.in_(household_ids)))
            await db.execute(delete(CaseStep).where(CaseStep.household_id.in_(household_ids)))

        # Also delete any messages where sender is a seeded client (handles orphaned rows)
        if client_user_ids:
            await db.execute(delete(Message).where(Message.sender_id.in_(client_user_ids)))
            await db.execute(delete(User).where(User.id.in_(client_user_ids)))

        if household_ids:
            await db.execute(delete(Member).where(Member.household_id.in_(household_ids)))
            await db.execute(delete(Household).where(Household.id.in_(household_ids)))

    await db.commit()
    print("   Done.")


async def seed():
    await init_db()

    reset = "--reset" in sys.argv

    async with SessionLocal() as db:
        # Check by firebase_uid first (authoritative), fall back to email
        existing = await db.execute(select(User).where(User.firebase_uid == LAWYER_FIREBASE_UID))
        lawyer = existing.scalar_one_or_none()
        if not lawyer:
            existing = await db.execute(select(User).where(User.email == LAWYER_EMAIL))
            lawyer = existing.scalar_one_or_none()

        if lawyer and not reset:
            print(f"ℹ  Lawyer '{LAWYER_EMAIL}' already exists. Pass --reset to wipe and re-seed.")
            return

        if reset:
            await reset_seed(db)
            # Re-fetch after reset — lawyer record is kept, only cases/clients are wiped
            existing = await db.execute(select(User).where(User.firebase_uid == LAWYER_FIREBASE_UID))
            lawyer = existing.scalar_one_or_none()
            if not lawyer:
                existing = await db.execute(select(User).where(User.email == LAWYER_EMAIL))
                lawyer = existing.scalar_one_or_none()

        # ── 1. Create or update lawyer user ──────────────────────────────
        if not lawyer:
            lawyer = User(
                firebase_uid      = LAWYER_FIREBASE_UID,
                email             = LAWYER_EMAIL,
                full_name         = LAWYER_NAME,
                platform_role     = PlatformRole.LAWYER,
                onboarding_complete = True,
                is_active         = True,
                created_at        = ago(180),
            )
            db.add(lawyer)
            await db.flush()
            print(f"   Lawyer created: {LAWYER_NAME} (id={lawyer.id})")
        else:
            lawyer.firebase_uid       = LAWYER_FIREBASE_UID
            lawyer.email              = LAWYER_EMAIL
            lawyer.full_name          = LAWYER_NAME
            lawyer.platform_role      = PlatformRole.LAWYER
            lawyer.onboarding_complete = True
            await db.flush()
            print(f"   Lawyer updated: {LAWYER_NAME} (id={lawyer.id})")

        step_count = 0
        msg_count  = 0

        # ── 2. Create cases ───────────────────────────────────────────────
        for case_data in CASES:
            client_data = case_data["client"]

            # Household
            household = Household(
                visa_type        = case_data["visa_type"],
                moving_situation = case_data["moving_situation"],
                case_status      = case_data["case_status"],
                lawyer_id        = lawyer.id,
                lawyer_deadline  = case_data["lawyer_deadline"],
                created_at       = ago(days=120),
            )
            db.add(household)
            await db.flush()

            # Primary member
            member = Member(
                household_id = household.id,
                name         = client_data["name"],
                role         = MemberRole.ADULT,
                permission   = MemberPermission.ADMIN,
                status       = MemberStatus.ACTIVE,
            )
            db.add(member)
            await db.flush()

            # Client user
            client_user = User(
                firebase_uid        = client_data["firebase_uid"],
                email               = client_data["email"],
                full_name           = client_data["name"],
                platform_role       = PlatformRole.CLIENT,
                household_id        = household.id,
                member_id           = member.id,
                onboarding_complete = True,
                is_active           = True,
                created_at          = ago(days=110),
            )
            db.add(client_user)
            await db.flush()

            # CaseSteps
            for title, description, step_date, status, order in case_data["steps"]:
                is_complete  = status == CaseStepStatus.COMPLETE
                completed_at = step_date if is_complete else None
                db.add(CaseStep(
                    household_id = household.id,
                    title        = title,
                    description  = description,
                    step_date    = step_date,
                    status       = status,
                    is_complete  = is_complete,
                    completed_at = completed_at,
                    order        = order,
                    visibility   = CaseVisibility.CLIENT_AND_LAWYER,
                    case_type    = CaseType.MILESTONE,
                ))
                step_count += 1

            # Messages
            for sender, body, created_at in case_data["messages"]:
                sender_id = lawyer.id if sender == "lawyer" else client_user.id
                db.add(Message(
                    household_id = household.id,
                    sender_id    = sender_id,
                    body         = body,
                    is_read      = True,
                    created_at   = created_at,
                ))
                msg_count += 1

            print(f"   Case: {client_data['name']} ({case_data['visa_type']}, household_id={household.id})")

        await db.commit()
        print(f"\n✅ Seeded: 1 lawyer, {len(CASES)} households, {len(CASES)} members, "
              f"{len(CASES)} clients, {step_count} steps, {msg_count} messages")
        print(f"\n   Lawyer login:")
        print(f"     Firebase UID : {LAWYER_FIREBASE_UID}")
        print(f"     Email        : {LAWYER_EMAIL}")
        print(f"\n   Set LAWYER_FIREBASE_UID at the top of this file to match your")
        print(f"   actual Firebase account UID to log in as this lawyer.\n")


if __name__ == "__main__":
    asyncio.run(seed())
