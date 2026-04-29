"""Delete a household and all related data by email or household ID.

Usage:
  python scripts/delete_household.py --email user@example.com
  python scripts/delete_household.py --household-id 41
"""

import sys
import asyncio
import argparse
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from sqlalchemy import text
from app.database import SessionLocal
from app.core.firebase import init_firebase
from firebase_admin import auth as fb_auth


# Deletion order matters — respect FK constraints:
#   personal_documents → members
#   family_documents   → households
#   household_invites  → households
#   invites            → members
#   users              → households
#   members            → households
#   households

STEPS = [
    ("personal_documents", "member_id IN (SELECT id FROM members WHERE household_id = :hid)"),
    ("family_documents",   "household_id = :hid"),
    ("household_invites",  "household_id = :hid"),
    ("invites",            "member_id IN (SELECT id FROM members WHERE household_id = :hid)"),
    ("users",              "household_id = :hid"),
    ("members",            "household_id = :hid"),
    ("households",         "id = :hid"),
]


async def resolve_household_id(db, email: str | None, household_id: int | None) -> int:
    if household_id:
        return household_id
    row = (await db.execute(
        text("SELECT household_id FROM users WHERE email = :email"),
        {"email": email},
    )).fetchone()
    if not row:
        print(f"No user found with email '{email}'")
        sys.exit(1)
    if not row.household_id:
        print(f"User '{email}' has no household assigned")
        sys.exit(1)
    return row.household_id


async def delete_firebase_users(emails: list[str], dry_run: bool) -> None:
    for email in emails:
        try:
            user = fb_auth.get_user_by_email(email)
            if dry_run:
                print(f"  would delete Firebase user {email} ({user.uid})")
            else:
                fb_auth.delete_user(user.uid)
                print(f"  deleted Firebase user {email} ({user.uid})")
        except fb_auth.UserNotFoundError:
            print(f"  Firebase user {email} not found (skipping)")


async def delete_household(email: str | None, household_id: int | None, dry_run: bool) -> None:
    init_firebase()

    async with SessionLocal() as db:
        hid = await resolve_household_id(db, email, household_id)
        print(f"Deleting household {hid}{'  [DRY RUN]' if dry_run else ''}")

        emails = [
            row[0] for row in (await db.execute(
                text("SELECT email FROM users WHERE household_id = :hid AND email IS NOT NULL"),
                {"hid": hid},
            )).fetchall()
        ]

        for table, where in STEPS:
            stmt = f"DELETE FROM {table} WHERE {where}"
            if dry_run:
                count = (await db.execute(
                    text(f"SELECT COUNT(*) FROM {table} WHERE {where}"), {"hid": hid}
                )).scalar()
                print(f"  would delete {count:>4} row(s) from {table}")
            else:
                result = await db.execute(text(stmt), {"hid": hid})
                print(f"  deleted {result.rowcount:>4} row(s) from {table}")

        if not dry_run:
            await db.commit()

        await delete_firebase_users(emails, dry_run)

        print("Done.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--email",        help="Email of any user in the household")
    group.add_argument("--household-id", type=int, help="Household ID directly")
    parser.add_argument("--dry-run", action="store_true", help="Show row counts without deleting")
    args = parser.parse_args()

    asyncio.run(delete_household(args.email, args.household_id, args.dry_run))
