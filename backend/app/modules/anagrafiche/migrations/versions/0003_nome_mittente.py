"""nome del mittente e scheda suggerita

Revision ID: 0003
Revises: 0002
Create Date: 2026-12-26

Regola: le migrazioni possono solo AGGIUNGERE colonne, tabelle e indici.
"""

from alembic import op
import sqlalchemy as sa


revision = '0003'
down_revision = '0002'
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column('contatti', sa.Column('ana_con_nome_mittente', sa.Text(), nullable=True), schema='anagrafiche')
    op.add_column('contatti', sa.Column('ana_con_suggerito_ana_sog_id', sa.Uuid(), nullable=True), schema='anagrafiche')
    op.create_foreign_key('fk_anagrafiche_contatti_suggerito', 'contatti', 'soggetti', ['ana_con_suggerito_ana_sog_id'], ['ana_sog_id'], source_schema='anagrafiche', referent_schema='anagrafiche')


def downgrade() -> None:
    # Niente downgrade: le colonne non si cancellano (CLAUDE.md, sezione 5-bis).
    raise NotImplementedError("Le migrazioni non si annullano")
