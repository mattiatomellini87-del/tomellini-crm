"""consenso e stop ai messaggi automatici

Revision ID: 0006
Revises: 0005
Create Date: 2026-12-31

Regola: le migrazioni possono solo AGGIUNGERE colonne, tabelle e indici.
"""

from alembic import op
import sqlalchemy as sa


revision = '0006'
down_revision = '0005'
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column('soggetti', sa.Column('ana_sog_messaggi_consenso_il', sa.DateTime(timezone=True), nullable=True), schema='anagrafiche')
    op.add_column('soggetti', sa.Column('ana_sog_messaggi_stop_il', sa.DateTime(timezone=True), nullable=True), schema='anagrafiche')


def downgrade() -> None:
    # Niente downgrade: le colonne non si cancellano (CLAUDE.md, sezione 5-bis).
    raise NotImplementedError("Le migrazioni non si annullano")
