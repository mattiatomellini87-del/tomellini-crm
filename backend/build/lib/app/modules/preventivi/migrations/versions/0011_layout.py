"""versioni: layout del PDF e dei messaggi, privato o azienda

Revision ID: 0011
Revises: 0010
Create Date: 2026-12-23

Specifica 04, §4.4 (decisione di Mattia del 23/12/2026). Vuota = proposto dal tipo di cliente in Anagrafiche;
all'invio si salva il layout usato.

Regola: le migrazioni possono solo AGGIUNGERE colonne, tabelle e indici.
"""

import sqlalchemy as sa
from alembic import op

revision = '0011'
down_revision = '0010'
branch_labels = None
depends_on = None

S = 'preventivi'


def upgrade() -> None:
    op.add_column('versioni', sa.Column('pre_ver_layout', sa.Text(), nullable=True), schema=S)


def downgrade() -> None:
    raise NotImplementedError("Le migrazioni non si annullano: i dati non si cancellano")
