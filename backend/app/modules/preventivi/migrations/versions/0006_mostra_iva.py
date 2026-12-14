"""caselle "Mostra IVA" e "Schema IVA agevolata" (con quota manodopera) sulla versione

Revision ID: 0006
Revises: 0005
Create Date: 2026-12-14

Specifica 04 (decisione di Mattia del 14/12/2026): il PDF nel layout aziendale mostra sconto e imponibile con
la nota "IVA esclusa"; con la casella attiva mostra anche IVA e totale. Lo schema IVA agevolata calcola l'IVA
sul totale con una quota di manodopera (di partenza 20%).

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
    op.add_column(
        'versioni',
        sa.Column('pre_ver_schema_iva_agevolata', sa.Boolean(), nullable=False, server_default=sa.text('false')),
        schema=S,
    )
    op.add_column(
        'versioni',
        sa.Column('pre_ver_quota_manodopera', sa.Numeric(5, 2), nullable=False, server_default=sa.text('20')),
        schema=S,
    )


def downgrade() -> None:
    raise NotImplementedError("Le migrazioni non si annullano: i dati non si cancellano")
