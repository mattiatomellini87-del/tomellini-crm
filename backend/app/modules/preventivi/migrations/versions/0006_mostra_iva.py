"""casella "Mostra IVA nel PDF" sulla versione

Revision ID: 0006
Revises: 0005
Create Date: 2026-12-14

Specifica 04 (decisione di Mattia del 14/12/2026): il PDF nel layout aziendale mostra sconto e imponibile con
la nota "IVA esclusa"; con la casella attiva mostra anche IVA e totale.

Regola: le migrazioni possono solo AGGIUNGERE colonne, tabelle e indici.
"""

import sqlalchemy as sa
from alembic import op

revision = '0006'
down_revision = '0005'
branch_labels = None
depends_on = None

S = 'preventivi'


def upgrade() -> None:
    op.add_column(
        'versioni',
        sa.Column('pre_ver_mostra_iva', sa.Boolean(), nullable=False, server_default=sa.text('false')),
        schema=S,
    )


def downgrade() -> None:
    raise NotImplementedError("Le migrazioni non si annullano: i dati non si cancellano")
