"""backfill document_type from doc_key

Revision ID: a3c1d9e20f44
Revises: f7493f41825b
Create Date: 2026-04-07 00:00:00.000000

Backfills document_type for any rows where doc_key is set but document_type
is NULL. This covers households created after migration 745e7b78f03f which
added the column but did not cover future inserts (seed_household_documents
was not updated to set document_type at creation time).
"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = 'a3c1d9e20f44'
down_revision: Union[str, Sequence[str], None] = '24d13420a2b6'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

_DOC_KEY_TO_TYPE = {
    "passport":                        "DATE_SENSITIVE",
    "passport_photos":                 "FIXED_VALIDITY",
    "official_forms":                  "PROCESS",
    "fbi_background_check":            "DATE_SENSITIVE",
    "fbi_background_check_apostilled": "DATE_SENSITIVE",
    "nif":                             "PROCESS",
    "drivers_license":                 "FIXED_VALIDITY",
    "flight_tickets":                  "BINARY",
    "proof_of_accommodation":          "BINARY",
    "proof_of_subsistence":            "DATE_SENSITIVE",
    "bank_statement":                  "DATE_SENSITIVE",
    "printed_checklist":               "BINARY",
    "tax_return":                      "BINARY",
    "personal_statement":              "BINARY",
    "travel_insurance":                "FIXED_VALIDITY",
}


def upgrade() -> None:
    conn = op.get_bind()
    for doc_key, doc_type in _DOC_KEY_TO_TYPE.items():
        for table in ("personal_documents", "family_documents"):
            conn.execute(
                sa.text(
                    f"UPDATE {table} SET document_type = :dt "
                    f"WHERE doc_key = :dk AND document_type IS NULL"
                ),
                {"dt": doc_type, "dk": doc_key},
            )


def downgrade() -> None:
    pass  # data-only migration — leave values intact on downgrade
