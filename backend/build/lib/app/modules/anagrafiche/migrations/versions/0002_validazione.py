"""validazione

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
    op.add_column('soggetti', sa.Column('ana_sog_stato_validazione', sa.Text(), server_default=sa.text("'da_verificare'"), nullable=False), schema='anagrafiche')
    op.add_column('soggetti', sa.Column('ana_sog_validazione_nota', sa.Text(), nullable=True), schema='anagrafiche')
    op.add_column('soggetti', sa.Column('ana_sog_validato_il', sa.DateTime(timezone=True), nullable=True), schema='anagrafiche')
    op.add_column('soggetti', sa.Column('ana_sog_duplicato_ana_sog_id', sa.Uuid(), nullable=True), schema='anagrafiche')
    op.create_index(op.f('ix_anagrafiche_soggetti_ana_sog_stato_validazione'), 'soggetti', ['ana_sog_stato_validazione'], unique=False, schema='anagrafiche')
    op.create_foreign_key('fk_anagrafiche_soggetti_duplicato', 'soggetti', 'soggetti', ['ana_sog_duplicato_ana_sog_id'], ['ana_sog_id'], source_schema='anagrafiche', referent_schema='anagrafiche')


def downgrade() -> None:
    # Niente downgrade: le colonne non si cancellano (CLAUDE.md, sezione 5-bis).
    raise NotImplementedError("Le migrazioni non si annullano")
