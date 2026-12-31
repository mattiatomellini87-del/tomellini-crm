"""lavoro pronto (specifica 05, 4.2, 31/12/2026)

Revision ID: 0004
Revises: 0003
Create Date: 2026-12-31
"""

import sqlalchemy as sa
from alembic import op

revision = '0004'
down_revision = '0003'
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column('commesse', sa.Column('com_com_pronta_il', sa.DateTime(timezone=True), nullable=True), schema='commesse')
    op.add_column('commesse', sa.Column('com_com_pronta_da', sa.Uuid(), nullable=True), schema='commesse')


def downgrade() -> None:
    raise NotImplementedError("Le migrazioni non si annullano")
