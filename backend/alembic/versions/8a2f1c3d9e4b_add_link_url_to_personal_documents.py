"""add link_url to personal_documents

Revision ID: 8a2f1c3d9e4b
Revises: 7911319171b9
Create Date: 2026-05-06 18:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = '8a2f1c3d9e4b'
down_revision: Union[str, Sequence[str], None] = '7911319171b9'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column('personal_documents', sa.Column('link_url', sa.String(), nullable=True))


def downgrade() -> None:
    op.drop_column('personal_documents', 'link_url')
