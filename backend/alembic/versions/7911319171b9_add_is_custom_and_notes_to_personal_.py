"""add_is_custom_and_notes_to_personal_documents

Revision ID: 7911319171b9
Revises: a1b2c3d4e5f6
Create Date: 2026-05-06 14:13:49.074475

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

# revision identifiers, used by Alembic.
revision: str = '7911319171b9'
down_revision: Union[str, Sequence[str], None] = 'a1b2c3d4e5f6'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column('personal_documents', sa.Column('is_custom', sa.Boolean(), server_default='false', nullable=False))
    op.add_column('personal_documents', sa.Column('notes', sa.String(), nullable=True))


def downgrade() -> None:
    op.drop_column('personal_documents', 'notes')
    op.drop_column('personal_documents', 'is_custom')
