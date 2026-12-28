"""foto da collegare dopo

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
    op.create_table('foto_da_collegare',
    sa.Column('can_fdc_id', sa.Uuid(), nullable=False),
    sa.Column('can_fdc_cor_doc_id', sa.Uuid(), nullable=False),
    sa.Column('can_fdc_cor_ute_id', sa.Uuid(), nullable=False),
    sa.Column('can_fdc_scattata_il', sa.DateTime(timezone=True), nullable=False),
    sa.Column('can_fdc_lat', sa.Numeric(precision=9, scale=6), nullable=True),
    sa.Column('can_fdc_lng', sa.Numeric(precision=9, scale=6), nullable=True),
    sa.Column('can_fdc_tipo', sa.Text(), nullable=False),
    sa.Column('can_fdc_stato', sa.Text(), nullable=False),
    sa.Column('can_fdc_can_can_id', sa.Uuid(), nullable=True),
    sa.Column('can_fdc_ana_sog_id', sa.Uuid(), nullable=True),
    sa.Column('can_fdc_collegata_il', sa.DateTime(timezone=True), nullable=True),
    sa.Column('can_fdc_creato_il', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.Column('can_fdc_modificato_il', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.Column('can_fdc_creato_da', sa.Uuid(), nullable=True),
    sa.Column('can_fdc_modificato_da', sa.Uuid(), nullable=True),
    sa.ForeignKeyConstraint(['can_fdc_can_can_id'], ['cantieri.cantieri.can_can_id'], ),
    sa.PrimaryKeyConstraint('can_fdc_id'),
    schema='cantieri'
    )
    op.create_index(op.f('ix_cantieri_foto_da_collegare_can_fdc_stato'), 'foto_da_collegare', ['can_fdc_stato'], unique=False, schema='cantieri')


def downgrade() -> None:
    raise NotImplementedError("Le migrazioni non si annullano: si può solo aggiungere")
