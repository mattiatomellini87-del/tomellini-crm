"""righe: "nascondi nel PDF" e "importo compreso in un'altra riga"

Revision ID: 0008
Revises: 0007
Create Date: 2026-12-17

Specifica 04 (decisione di Mattia del 17/12/2026, collegata agli articoli della spec 03, Allegato R.5): una riga
si può nascondere nel PDF (il totale non cambia) o avere l'importo compreso in un'altra riga della stessa versione.

Regola: le migrazioni possono solo AGGIUNGERE colonne, tabelle e indici.
"""

import sqlalchemy as sa
from alembic import op

revision = '0008'
down_revision = '0007'
branch_labels = None
depends_on = None

S = 'preventivi'


def upgrade() -> None:
    op.add_column(
        'righe',
        sa.Column('pre_rig_nascondi_pdf', sa.Boolean(), nullable=False, server_default=sa.text('false')),
        schema=S,
    )
    op.add_column('righe', sa.Column('pre_rig_compresa_in_pre_rig_id', sa.Uuid(), nullable=True), schema=S)


def downgrade() -> None:
    raise NotImplementedError("Le migrazioni non si annullano: i dati non si cancellano")
