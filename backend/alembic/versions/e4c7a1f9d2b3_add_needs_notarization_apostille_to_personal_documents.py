"""add needs_notarization and needs_apostille to personal_documents

Revision ID: e4c7a1f9d2b3
Revises: 8a2f1c3d9e4b
Create Date: 2026-05-20 00:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = 'e4c7a1f9d2b3'
down_revision: Union[str, Sequence[str], None] = '8a2f1c3d9e4b'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column('personal_documents', sa.Column('needs_notarization', sa.Boolean(), server_default='false', nullable=False))
    op.add_column('personal_documents', sa.Column('needs_apostille',    sa.Boolean(), server_default='false', nullable=False))


def downgrade() -> None:
    op.drop_column('personal_documents', 'needs_apostille')
    op.drop_column('personal_documents', 'needs_notarization')
