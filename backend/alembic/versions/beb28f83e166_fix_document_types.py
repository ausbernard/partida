"""fix document type assignments

passport → FIXED_VALIDITY (has doc number + expiry)
fbi_background_check → BINARY (just completed date)
passport_photos → BINARY
drivers_license → BINARY

Revision ID: beb28f83e166
Revises: 71c29176a3c9
Create Date: 2026-04-01

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = 'beb28f83e166'
down_revision: Union[str, Sequence[str], None] = '71c29176a3c9'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

_CHANGES = [
    ("passport",         "FIXED_VALIDITY"),
    ("fbi_background_check", "BINARY"),
    ("passport_photos",  "BINARY"),
    ("drivers_license",  "BINARY"),
]

_ROLLBACK = [
    ("passport",         "DATE_SENSITIVE"),
    ("fbi_background_check", "DATE_SENSITIVE"),
    ("passport_photos",  "FIXED_VALIDITY"),
    ("drivers_license",  "FIXED_VALIDITY"),
]


def _apply(conn, changes):
    for doc_key, doc_type in changes:
        for table in ("personal_documents", "family_documents"):
            conn.execute(
                sa.text(
                    f"UPDATE {table} SET document_type = :doc_type "
                    f"WHERE doc_key = :doc_key"
                ),
                {"doc_type": doc_type, "doc_key": doc_key},
            )


def upgrade() -> None:
    _apply(op.get_bind(), _CHANGES)


def downgrade() -> None:
    _apply(op.get_bind(), _ROLLBACK)
