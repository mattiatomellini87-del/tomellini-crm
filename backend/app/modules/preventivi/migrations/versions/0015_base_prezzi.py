"""Preventivi: prezzo di listino o consigliato

Revision ID: 0015
Revises: 0014
Create Date: 2026-12-29

Specifica 04, §4.2-terdecies. Vuote = listino: i preventivi già fatti non cambiano.

Regola: le migrazioni possono solo AGGIUNGERE colonne, tabelle e indici.
"""

import sqlalchemy as sa
from alembic import op

revision = '0015'
down_revision = '0014'
branch_labels = None
depends_on = None

S = 'preventivi'


def upgrade() -> None:
    op.add_column('versioni', sa.Column('pre_ver_base_prezzi', sa.Text(), nullable=True), schema=S)
    op.add_column('righe', sa.Column('pre_rig_base_prezzo', sa.Text(), nullable=True), schema=S)
    op.add_column('righe', sa.Column('pre_rig_prezzo_consigliato', sa.Numeric(12, 2), nullable=True), schema=S)


def downgrade() -> None:
    raise NotImplementedError("Le migrazioni non si annullano: i dati non si cancellano")
