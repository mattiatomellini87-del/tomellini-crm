"""righe: disegno della posizione ritagliato dagli allegati

Revision ID: 0009
Revises: 0008
Create Date: 2026-12-17

Specifica 04, §4.8 (decisione di Mattia del 17/12/2026): quando il Configuratore non sa disegnare una posizione
del preventivo creato dagli allegati, la riga usa il disegno preso dall'allegato (immagine in core.documenti).

Regola: le migrazioni possono solo AGGIUNGERE colonne, tabelle e indici.
"""

import sqlalchemy as sa
from alembic import op

revision = '0009'
down_revision = '0008'
branch_labels = None
depends_on = None

S = 'preventivi'


def upgrade() -> None:
    op.add_column('righe', sa.Column('pre_rig_disegno_cor_doc_id', sa.Uuid(), nullable=True), schema=S)


def downgrade() -> None:
    raise NotImplementedError("Le migrazioni non si annullano: i dati non si cancellano")
