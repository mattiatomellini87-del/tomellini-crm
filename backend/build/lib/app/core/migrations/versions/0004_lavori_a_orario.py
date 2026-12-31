"""lavori a orario

Revision ID: 0004
Revises: 0003
Create Date: 2026-12-05

Regola: le migrazioni possono solo AGGIUNGERE colonne, tabelle e indici.
"""

from alembic import op
import sqlalchemy as sa


revision = '0004'
down_revision = '0003'
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table('lavori',
    sa.Column('cor_lav_id', sa.Uuid(), nullable=False),
    sa.Column('cor_lav_nome', sa.Text(), nullable=False),
    sa.Column('cor_lav_orario', sa.Text(), nullable=False),
    sa.Column('cor_lav_giorno', sa.Date(), nullable=True),
    sa.Column('cor_lav_ultima_esecuzione_il', sa.DateTime(timezone=True), nullable=True),
    sa.Column('cor_lav_esito', sa.Text(), nullable=True),
    sa.Column('cor_lav_errore', sa.Text(), nullable=True),
    sa.Column('cor_lav_tentativi', sa.Integer(), server_default='0', nullable=False),
    sa.Column('cor_lav_creato_il', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.Column('cor_lav_modificato_il', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.Column('cor_lav_creato_da', sa.Uuid(), nullable=True),
    sa.Column('cor_lav_modificato_da', sa.Uuid(), nullable=True),
    sa.PrimaryKeyConstraint('cor_lav_id'),
    sa.UniqueConstraint('cor_lav_nome'),
    schema='core'
    )


def downgrade() -> None:
    # Niente downgrade: le colonne non si cancellano (CLAUDE.md, sezione 5-bis).
    raise NotImplementedError("Le migrazioni non si annullano")
