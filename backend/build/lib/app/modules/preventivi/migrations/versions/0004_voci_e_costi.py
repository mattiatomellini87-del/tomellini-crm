"""voci separate dei prodotti e costi per riga

Revision ID: 0004
Revises: 0003
Create Date: 2026-12-10

Specifica 04, §4.2-quater (decisione di Mattia del 10/12/2026): ogni prodotto è diviso in voci (serramento e
accessori) con prezzo proprio; per ogni riga costo materiale, ore officina e ore montaggio, con stima di partenza.

Regola: le migrazioni possono solo AGGIUNGERE colonne, tabelle e indici.
"""

import sqlalchemy as sa
from alembic import op

revision = '0004'
down_revision = '0003'
branch_labels = None
depends_on = None

S = 'preventivi'


def upgrade() -> None:
    op.add_column('righe', sa.Column('pre_rig_voce', sa.Text(), nullable=True), schema=S)
    op.add_column('righe', sa.Column('pre_rig_costo_materiale', sa.Numeric(12, 2), nullable=True), schema=S)
    op.add_column('righe', sa.Column('pre_rig_ore_officina', sa.Numeric(8, 2), nullable=True), schema=S)
    op.add_column('righe', sa.Column('pre_rig_ore_montaggio', sa.Numeric(8, 2), nullable=True), schema=S)
    op.add_column(
        'righe',
        sa.Column('pre_rig_costi_stimati', sa.Boolean(), nullable=False, server_default=sa.text('false')),
        schema=S,
    )


def downgrade() -> None:
    raise NotImplementedError("Le migrazioni non si annullano: i dati non si cancellano")
