"""fix fbi_background_check_apostilled document type to BINARY

Revision ID: 71c29176a3c9
Revises: 745e7b78f03f
Create Date: 2026-04-01

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = '71c29176a3c9'
down_revision: Union[str, Sequence[str], None] = '745e7b78f03f'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    conn = op.get_bind()
    for table in ("personal_documents", "family_documents"):
        conn.execute(
            sa.text(
                f"UPDATE {table} SET document_type = 'BINARY' "
                f"WHERE doc_key = 'fbi_background_check_apostilled'"
            )
        )


def downgrade() -> None:
    conn = op.get_bind()
    for table in ("personal_documents", "family_documents"):
        conn.execute(
            sa.text(
                f"UPDATE {table} SET document_type = 'DATE_SENSITIVE' "
                f"WHERE doc_key = 'fbi_background_check_apostilled'"
            )
        )
