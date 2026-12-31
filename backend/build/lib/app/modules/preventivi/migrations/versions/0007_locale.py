"""locale della posizione (Riepilogo del preventivo)

Revision ID: 0007
Revises: 0006
Create Date: 2026-12-16

Specifica 04 (decisione di Mattia del 16/12/2026): nel Riepilogo ogni posizione ha il suo locale, testo libero
(es. "Piano terra"), sulla riga del prodotto o sulla riga libera.

Regola: le migrazioni possono solo AGGIUNGERE colonne, tabelle e indici.
"""

import sqlalchemy as sa
from alembic import op

revision = '0007'
down_revision = '0006'
branch_labels = None
depends_on = None

S = 'preventivi'


def upgrade() -> None:
    op.add_column('righe', sa.Column('pre_rig_locale', sa.Text(), nullable=True), schema=S)


def downgrade() -> None:
    raise NotImplementedError("Le migrazioni non si annullano: i dati non si cancellano")
