"""
fix_doc_id_collisions.py
────────────────────────
Finds personal_documents rows whose ID collides with a family_documents row
in a live household, then deletes the orphaned personal doc (old seed data
with member_ids that don't belong to any current household).

Run:
    cd backend
    python scripts/fix_doc_id_collisions.py [--dry-run]

Flags:
    --dry-run   Print what would be deleted without touching the DB (default).
    --execute   Actually delete the orphaned rows.
"""

import argparse
import os

from sqlalchemy import create_engine, text

DATABASE_URL = os.getenv("DATABASE_URL", "postgresql://kaus@localhost/visa_documents")
DATABASE_URL = DATABASE_URL.replace("postgres://", "postgresql://")
DATABASE_URL = DATABASE_URL.replace("+asyncpg", "")

engine = create_engine(DATABASE_URL, echo=False)


FIND_COLLISIONS = """
SELECT
    pd.id              AS doc_id,
    pd.title           AS pd_title,
    pd.member_id       AS pd_member_id,
    fd.title           AS fd_title,
    fd.household_id    AS fd_household_id,
    fd.member_ids      AS fd_member_ids
FROM personal_documents pd
JOIN family_documents   fd ON pd.id = fd.id
ORDER BY pd.id;
"""

FIND_ORPHANED_MEMBERS = """
-- Member IDs in personal_documents that don't exist in the members table
SELECT DISTINCT pd.member_id
FROM personal_documents pd
LEFT JOIN members m ON pd.member_id = m.id
WHERE m.id IS NULL;
"""

DELETE_ORPHANED_PERSONAL = """
DELETE FROM personal_documents
WHERE id IN (
    SELECT pd.id
    FROM personal_documents pd
    JOIN family_documents fd ON pd.id = fd.id   -- colliding ID
    LEFT JOIN members m ON pd.member_id = m.id  -- orphaned member
    WHERE m.id IS NULL                           -- member no longer exists
)
RETURNING id, title, member_id;
"""


def main(execute: bool):
    with engine.connect() as conn:
        print("=" * 60)
        print("Step 1 — ID collisions (same id in both tables)")
        print("=" * 60)
        rows = conn.execute(text(FIND_COLLISIONS)).fetchall()
        if not rows:
            print("  ✅ No collisions found.")
        else:
            for r in rows:
                print(
                    f"  id={r.doc_id} | personal: member_id={r.pd_member_id} '{r.pd_title}'"
                    f" | family: household={r.fd_household_id} '{r.fd_title}'"
                )

        print()
        print("=" * 60)
        print("Step 2 — Orphaned member IDs (member no longer in DB)")
        print("=" * 60)
        orphans = conn.execute(text(FIND_ORPHANED_MEMBERS)).fetchall()
        if not orphans:
            print("  ✅ No orphaned member IDs.")
        else:
            for o in orphans:
                print(f"  member_id={o.member_id} has no members row")

        print()
        print("=" * 60)
        print("Step 3 — Rows to DELETE (collision + orphaned member)")
        print("=" * 60)

        preview = conn.execute(text(
            """
            SELECT pd.id, pd.title, pd.member_id
            FROM personal_documents pd
            JOIN family_documents fd ON pd.id = fd.id
            LEFT JOIN members m ON pd.member_id = m.id
            WHERE m.id IS NULL
            ORDER BY pd.id;
            """
        )).fetchall()

        if not preview:
            print("  ✅ Nothing to delete — no unsafe collisions found.")
            return

        for r in preview:
            print(f"  WOULD DELETE personal_documents id={r.id} '{r.title}' member_id={r.member_id}")

        print()
        if not execute:
            print("🔍 DRY RUN — pass --execute to apply deletions.")
            return

        deleted = conn.execute(text(DELETE_ORPHANED_PERSONAL)).fetchall()
        conn.commit()
        print(f"🗑  Deleted {len(deleted)} orphaned personal document(s):")
        for r in deleted:
            print(f"   id={r.id} '{r.title}' member_id={r.member_id}")
        print("✅ Done.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--execute", action="store_true", help="Actually delete rows")
    args = parser.parse_args()
    main(execute=args.execute)
