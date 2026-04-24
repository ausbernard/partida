"""phase7: add required_for, correct document_type, rename fbi doc_key

Revision ID: f3a9d2e1b8c7
Revises: beb28f83e166
Create Date: 2026-04-20

Changes:
- Add requiredfor enum: all, adults, spouse, children, household
- Add required_for column to personal_documents and family_documents
- Correct document_type assignments to match phase-7 canonical mapping
- Rename doc_key fbi_background_check_apostilled → fbi_apostilled
- Backfill required_for for all existing rows
"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = 'f3a9d2e1b8c7'
down_revision: Union[str, Sequence[str], None] = 'beb28f83e166'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

# ── Canonical mapping (source of truth) ───────────────────────────────────
# doc_key → (document_type, required_for)
_MAP = {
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
    "drivers_license":          ("BINARY",          "ADULTS"),
    "consulate_fee":            ("BINARY",          "ADULTS"),
    "proof_of_accommodation":   ("DATE_SENSITIVE",  "HOUSEHOLD"),
    "proof_of_subsistence":     ("DATE_SENSITIVE",  "HOUSEHOLD"),
    "portuguese_bank_account":  ("FIXED_VALIDITY",  "HOUSEHOLD"),
    "official_checklist":       ("BINARY",          "HOUSEHOLD"),
    "birth_certificate":                   ("BINARY",   "CHILDREN"),
    "birth_certificate_apostilled":        ("PROCESS",  "CHILDREN"),
}


def upgrade() -> None:
    conn = op.get_bind()

    # 1. Create requiredfor enum
    conn.execute(sa.text("DROP TYPE IF EXISTS requiredfor CASCADE"))
    conn.execute(sa.text(
        "CREATE TYPE requiredfor AS ENUM "
        "('ALL', 'ADULTS', 'SPOUSE', 'CHILDREN', 'HOUSEHOLD')"
    ))

    # 2. Add required_for column to both tables
    for table in ("personal_documents", "family_documents"):
        conn.execute(sa.text(
            f"ALTER TABLE {table} ADD COLUMN IF NOT EXISTS "
            f"required_for requiredfor"
        ))

    # 3. Rename fbi_background_check_apostilled → fbi_apostilled
    for table in ("personal_documents", "family_documents"):
        conn.execute(sa.text(
            f"UPDATE {table} SET doc_key = 'fbi_apostilled' "
            f"WHERE doc_key = 'fbi_background_check_apostilled'"
        ))

    # 4. Correct document_type + backfill required_for
    for doc_key, (doc_type, req_for) in _MAP.items():
        for table in ("personal_documents", "family_documents"):
            conn.execute(sa.text(
                f"UPDATE {table} "
                f"SET document_type = :doc_type, required_for = :req_for "
                f"WHERE doc_key = :doc_key"
            ), {"doc_type": doc_type, "req_for": req_for, "doc_key": doc_key})


def downgrade() -> None:
    conn = op.get_bind()

    # Restore fbi doc_key
    for table in ("personal_documents", "family_documents"):
        conn.execute(sa.text(
            f"UPDATE {table} SET doc_key = 'fbi_background_check_apostilled' "
            f"WHERE doc_key = 'fbi_apostilled'"
        ))

    # Drop required_for column
    for table in ("personal_documents", "family_documents"):
        conn.execute(sa.text(
            f"ALTER TABLE {table} DROP COLUMN IF EXISTS required_for"
        ))

    conn.execute(sa.text("DROP TYPE IF EXISTS requiredfor"))
