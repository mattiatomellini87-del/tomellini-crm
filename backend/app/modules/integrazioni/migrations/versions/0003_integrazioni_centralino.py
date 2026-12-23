"""integrazioni: centralino (interni, trascrizione delle chiamate in entrata)

Revision ID: 0003
Revises: 0002
Create Date: 2026-12-21

Regola: le migrazioni possono solo AGGIUNGERE colonne, tabelle e indici.
"""

import sqlalchemy as sa
from alembic import op

revision = '0003'
down_revision = '0002'
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table('interni',
    sa.Column('int_itr_id', sa.Uuid(), nullable=False),
    sa.Column('int_itr_numero', sa.Text(), nullable=False),
    sa.Column('int_itr_descrizione', sa.Text(), nullable=True),
    sa.Column('int_itr_cor_ute_id', sa.Uuid(), nullable=True),
    sa.Column('int_itr_avvisi', sa.Boolean(), nullable=False),
    sa.Column('int_itr_attivo', sa.Boolean(), nullable=False),
    sa.Column('int_itr_creato_il', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.Column('int_itr_modificato_il', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.Column('int_itr_creato_da', sa.Uuid(), nullable=True),
    sa.Column('int_itr_modificato_da', sa.Uuid(), nullable=True),
    sa.ForeignKeyConstraint(['int_itr_cor_ute_id'], ['core.utenti.cor_ute_id']),
    sa.PrimaryKeyConstraint('int_itr_id'),
    schema='integrazioni'
    )
    op.create_index('ux_integrazioni_interni_numero', 'interni', ['int_itr_numero'], unique=True, schema='integrazioni')
    op.add_column('ricezioni', sa.Column('int_ric_trascrizione', sa.Text(), nullable=True), schema='integrazioni')
    op.add_column('ricezioni', sa.Column('int_ric_trascrizione_cancellata_il', sa.DateTime(timezone=True), nullable=True), schema='integrazioni')


def downgrade() -> None:
    # Niente downgrade: le colonne non si cancellano (CLAUDE.md, sezione 5-bis).
    raise NotImplementedError("Le migrazioni non si annullano")
