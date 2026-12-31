"""integrazioni: scelte (pulsanti ed elenchi) negli invii

Revision ID: 0003
Revises: 0002
Create Date: 2026-12-31

Regola: le migrazioni possono solo AGGIUNGERE colonne, tabelle e indici.
"""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = '0003'
down_revision = '0002'
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column('invii', sa.Column('int_inv_scelte', postgresql.JSONB(), nullable=True), schema='integrazioni')


def downgrade() -> None:
    # Niente downgrade: le colonne non si cancellano (CLAUDE.md, sezione 5-bis).
    raise NotImplementedError("Le migrazioni non si annullano")
