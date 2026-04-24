"""
Phase 7 backfill — idempotent.

Applies the canonical doc_key → document_type + required_for mapping
to all existing personal_documents and family_documents rows.
Also renames doc_key fbi_background_check_apostilled → fbi_apostilled.

Safe to run multiple times.

Usage:
  docker compose exec backend python scripts/backfill_phase7.py
"""
import asyncio
import sys
import os

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from sqlalchemy import text
from app.database import SessionLocal as AsyncSessionLocal

# ── Canonical mapping ──────────────────────────────────────────────────────
# doc_key → (document_type, required_for)
CANONICAL: dict[str, tuple[str, str]] = {
    "official_forms":           ("BINARY",         "ALL"),
    "passport":                 ("FIXED_VALIDITY",  "ALL"),
    "passport_photos":          ("DATE_SENSITIVE",  "ALL"),
    "travel_insurance":         ("FIXED_VALIDITY",  "ALL"),
    "personal_statement":       ("BINARY",          "ALL"),
    "flight_tickets":           ("BINARY",          "ALL"),
    "luggage_certificate":      ("BINARY",          "ALL"),
    "fbi_background_check":     ("PROCESS",         "ADULTS"),
    "fbi_apostilled":           ("PROCESS",         "ADULTS"),
    "nif":                      ("PROCESS",         "ADULTS"),
    "tax_return":               ("BINARY",          "ADULTS"),
    "marriage_certificate":                ("BINARY",   "SPOUSE"),
    "marriage_certificate_apostilled":    ("PROCESS",  "SPOUSE"),
    "drivers_license":                    ("BINARY",   "ADULTS"),
    "consulate_fee":            ("BINARY",          "ADULTS"),
    "proof_of_accommodation":   ("DATE_SENSITIVE",  "HOUSEHOLD"),
    "proof_of_subsistence":     ("DATE_SENSITIVE",  "HOUSEHOLD"),
    "portuguese_bank_account":  ("FIXED_VALIDITY",  "HOUSEHOLD"),
    "official_checklist":       ("BINARY",          "HOUSEHOLD"),
    "birth_certificate":                   ("BINARY",   "CHILDREN"),
    "birth_certificate_apostilled":        ("PROCESS",  "CHILDREN"),
}

TABLES = ("personal_documents", "family_documents")


async def run() -> None:
    async with AsyncSessionLocal() as db:

        # 1. Ensure requiredfor enum exists with correct uppercase values
        #    Drop and recreate if it exists with wrong values
        await db.execute(text("DROP TYPE IF EXISTS requiredfor CASCADE"))
        await db.execute(text(
            "CREATE TYPE requiredfor AS ENUM "
            "('ALL', 'ADULTS', 'SPOUSE', 'CHILDREN', 'HOUSEHOLD')"
        ))
        print("  requiredfor enum: ok")

        # 2. Add required_for column if missing
        for table in TABLES:
            await db.execute(text(
                f"ALTER TABLE {table} ADD COLUMN IF NOT EXISTS "
                f"required_for requiredfor"
            ))
        print("  required_for columns: ok")

        await db.commit()

        # 3. Rename legacy fbi doc_key
        for table in TABLES:
            result = await db.execute(text(
                f"UPDATE {table} "
                f"SET doc_key = 'fbi_apostilled' "
                f"WHERE doc_key = 'fbi_background_check_apostilled'"
            ))
            if result.rowcount:
                print(f"  Renamed fbi_background_check_apostilled → fbi_apostilled "
                      f"in {table} ({result.rowcount} rows)")

        # 4. Apply canonical mapping
        total = 0
        for doc_key, (doc_type, req_for) in CANONICAL.items():
            for table in TABLES:
                result = await db.execute(text(
                    f"UPDATE {table} "
                    f"SET document_type = '{doc_type}', "
                    f"    required_for = '{req_for}' "
                    f"WHERE doc_key = '{doc_key}' "
                    f"AND (document_type::text != '{doc_type}' "
                    f"     OR required_for IS NULL "
                    f"     OR required_for::text != '{req_for}')"
                ))
                if result.rowcount:
                    print(f"  {table}: {doc_key} → {doc_type} / {req_for} "
                          f"({result.rowcount} rows)")
                    total += result.rowcount

        await db.commit()
        print(f"\nBackfill complete. {total} rows updated.")


if __name__ == "__main__":
    asyncio.run(run())
