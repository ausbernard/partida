"""add finished_at to case_documents

Revision ID: b3e1f8a2c047
Revises: 7f2e4a1c8d30
Create Date: 2026-04-16

"""
from alembic import op
import sqlalchemy as sa

revision = 'b3e1f8a2c047'
down_revision = '7f2e4a1c8d30'
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        'case_documents',
        sa.Column('finished_at', sa.DateTime(timezone=True), nullable=True)
    )


def downgrade() -> None:
    op.drop_column('case_documents', 'finished_at')
