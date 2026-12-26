"""lavori non in elenco cantieri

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
    op.create_table('lavori_manuali',
    sa.Column('can_lma_id', sa.Uuid(), nullable=False),
    sa.Column('can_lma_cor_ute_id', sa.Uuid(), nullable=False),
    sa.Column('can_lma_data', sa.Date(), nullable=False),
    sa.Column('can_lma_ore', sa.Numeric(precision=5, scale=2), nullable=False),
    sa.Column('can_lma_cliente', sa.Text(), nullable=True),
    sa.Column('can_lma_luogo', sa.Text(), nullable=True),
    sa.Column('can_lma_descrizione', sa.Text(), nullable=True),
    sa.Column('can_lma_note', sa.Text(), nullable=True),
    sa.Column('can_lma_stato', sa.Text(), nullable=False),
    sa.Column('can_lma_motivo_scarto', sa.Text(), nullable=True),
    sa.Column('can_lma_can_prs_id', sa.Uuid(), nullable=True),
    sa.Column('can_lma_nota_fatta_il', sa.DateTime(timezone=True), nullable=True),
    sa.Column('can_lma_nota_fatta_da', sa.Uuid(), nullable=True),
    sa.Column('can_lma_cor_cal_id', sa.Uuid(), nullable=True),
    sa.Column('can_lma_com_man_id', sa.Uuid(), nullable=True),
    sa.Column('can_lma_creato_il', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.Column('can_lma_modificato_il', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.Column('can_lma_creato_da', sa.Uuid(), nullable=True),
    sa.Column('can_lma_modificato_da', sa.Uuid(), nullable=True),
    sa.ForeignKeyConstraint(['can_lma_can_prs_id'], ['cantieri.presenze.can_prs_id'], ),
    sa.PrimaryKeyConstraint('can_lma_id'),
    schema='cantieri'
    )
    op.create_index(op.f('ix_cantieri_lavori_manuali_can_lma_cor_ute_id'), 'lavori_manuali', ['can_lma_cor_ute_id'], unique=False, schema='cantieri')
    op.create_index(op.f('ix_cantieri_lavori_manuali_can_lma_data'), 'lavori_manuali', ['can_lma_data'], unique=False, schema='cantieri')
    op.create_index(op.f('ix_cantieri_lavori_manuali_can_lma_stato'), 'lavori_manuali', ['can_lma_stato'], unique=False, schema='cantieri')


def downgrade() -> None:
    raise NotImplementedError("Le migrazioni non si annullano: si può solo aggiungere")
