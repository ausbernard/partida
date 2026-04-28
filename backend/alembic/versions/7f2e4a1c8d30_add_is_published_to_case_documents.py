"""add_is_published_to_case_documents

Revision ID: 7f2e4a1c8d30
Revises: 3a8c1d9f2b05
Create Date: 2026-04-15 20:00:00.000000

"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = '7f2e4a1c8d30'
down_revision: Union[str, Sequence[str], None] = '3a8c1d9f2b05'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        'case_documents',
        sa.Column('is_published', sa.Boolean(), nullable=False, server_default=sa.false()),
    )


def downgrade() -> None:
    op.drop_column('case_documents', 'is_published')
