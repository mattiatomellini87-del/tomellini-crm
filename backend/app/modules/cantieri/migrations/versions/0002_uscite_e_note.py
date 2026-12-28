"""uscite con calendario, note da fare, non lavorato

Revision ID: 0002
Revises: 0001
Create Date: 2026-12-26

Regola: le migrazioni possono solo AGGIUNGERE colonne, tabelle e indici.
"""

from alembic import op
import sqlalchemy as sa

revision = '0002'
down_revision = '0001'
branch_labels = None
depends_on = None


def upgrade() -> None:
    s = 'cantieri'
    op.add_column('pianificazioni', sa.Column('can_pia_tecnici_cor_ute_id', sa.ARRAY(sa.Uuid()), nullable=True), schema=s)
    op.add_column('pianificazioni', sa.Column('can_pia_nota_evidenza', sa.Text(), nullable=True), schema=s)
    op.add_column('pianificazioni', sa.Column('can_pia_ora_inizio', sa.Time(), nullable=True), schema=s)
    op.add_column('pianificazioni', sa.Column('can_pia_ora_fine', sa.Time(), nullable=True), schema=s)
    op.add_column('pianificazioni', sa.Column('can_pia_cor_cal_id', sa.Uuid(), nullable=True), schema=s)
    op.add_column('pianificazioni', sa.Column('can_pia_annullata_il', sa.DateTime(timezone=True), nullable=True), schema=s)
    op.add_column('presenze', sa.Column('can_prs_nota_fatta_il', sa.DateTime(timezone=True), nullable=True), schema=s)
    op.add_column('presenze', sa.Column('can_prs_nota_fatta_da', sa.Uuid(), nullable=True), schema=s)
    op.add_column('presenze', sa.Column('can_prs_cor_cal_id', sa.Uuid(), nullable=True), schema=s)
    op.add_column('presenze', sa.Column('can_prs_com_man_id', sa.Uuid(), nullable=True), schema=s)
    op.add_column(
        'presenze',
        sa.Column('can_prs_non_lavorato', sa.Boolean(), server_default=sa.text('false'), nullable=False),
        schema=s,
    )
    op.add_column('presenze', sa.Column('can_prs_motivo_non_lavorato', sa.Text(), nullable=True), schema=s)


def downgrade() -> None:
    raise NotImplementedError("Le migrazioni non si annullano: si può solo aggiungere")
