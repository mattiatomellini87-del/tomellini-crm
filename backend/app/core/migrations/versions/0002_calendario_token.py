"""calendario token

Revision ID: 0002
Revises: 0001
Create Date: 2026-12-03

Regola: le migrazioni possono solo AGGIUNGERE colonne, tabelle e indici.
"""

from alembic import op
import sqlalchemy as sa


revision = '0002'
down_revision = '0001'
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column('utenti', sa.Column('cor_ute_calendario_token', sa.Text(), nullable=True), schema='core')
    op.create_unique_constraint('utenti_cor_ute_calendario_token_key', 'utenti', ['cor_ute_calendario_token'], schema='core')


def downgrade() -> None:
    # Niente downgrade: le colonne non si cancellano (CLAUDE.md, sezione 5-bis).
    raise NotImplementedError("Le migrazioni non si annullano")
