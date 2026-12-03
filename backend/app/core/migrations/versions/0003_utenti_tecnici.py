"""utenti tecnici

Revision ID: 0003
Revises: 0002
Create Date: 2026-12-04

Regola: le migrazioni possono solo AGGIUNGERE colonne, tabelle e indici.
"""

from alembic import op
import sqlalchemy as sa


revision = '0003'
down_revision = '0002'
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column('utenti', sa.Column('cor_ute_tecnico', sa.Boolean(), server_default=sa.text('false'), nullable=False), schema='core')


def downgrade() -> None:
    # Niente downgrade: le colonne non si cancellano (CLAUDE.md, sezione 5-bis).
    raise NotImplementedError("Le migrazioni non si annullano")
