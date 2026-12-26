"""origine e data della ricerca della posizione degli indirizzi

Revision ID: 0004
Revises: 0003
Create Date: 2026-12-26

Regola: le migrazioni possono solo AGGIUNGERE colonne, tabelle e indici.
"""

from alembic import op
import sqlalchemy as sa


revision = '0004'
down_revision = '0003'
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column('indirizzi', sa.Column('ana_ind_posizione_origine', sa.Text(), nullable=True), schema='anagrafiche')
    op.add_column('indirizzi', sa.Column('ana_ind_posizione_cercata_il', sa.DateTime(timezone=True), nullable=True), schema='anagrafiche')


def downgrade() -> None:
    # Niente downgrade: le colonne non si cancellano (CLAUDE.md, sezione 5-bis).
    raise NotImplementedError("Le migrazioni non si annullano")
