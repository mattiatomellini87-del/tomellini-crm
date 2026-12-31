"""documenti visibili ai tecnici (specifica 05, 4.5, 26/12/2026)

Revision ID: 0003
Revises: 0002
Create Date: 2026-12-26
"""

import sqlalchemy as sa
from alembic import op

revision = '0003'
down_revision = '0002'
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        'documenti',
        sa.Column('com_doc_visibile_tecnici', sa.Boolean(), server_default=sa.text('false'), nullable=False),
        schema='commesse',
    )


def downgrade() -> None:
    raise NotImplementedError("Le migrazioni non si annullano")
