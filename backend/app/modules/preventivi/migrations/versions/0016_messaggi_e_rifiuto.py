"""Preventivi: messaggi automatici fermati e motivo del rifiuto

Revision ID: 0016
Revises: 0015
Create Date: 2026-12-31

Specifica 04, §4.10 e §4.11.

Regola: le migrazioni possono solo AGGIUNGERE colonne, tabelle e indici.
"""

import sqlalchemy as sa
from alembic import op

revision = '0016'
down_revision = '0015'
branch_labels = None
depends_on = None

S = 'preventivi'


def upgrade() -> None:
    op.add_column('preventivi', sa.Column('pre_pre_messaggi_fermati_il', sa.DateTime(timezone=True), nullable=True), schema=S)
    op.add_column('preventivi', sa.Column('pre_pre_rifiuto_motivo', sa.Text(), nullable=True), schema=S)
    op.add_column('preventivi', sa.Column('pre_pre_rifiuto_nota', sa.Text(), nullable=True), schema=S)
    op.add_column('preventivi', sa.Column('pre_pre_da_richiesta_il', sa.DateTime(timezone=True), nullable=True), schema=S)


def downgrade() -> None:
    raise NotImplementedError("Le migrazioni non si annullano: i dati non si cancellano")
