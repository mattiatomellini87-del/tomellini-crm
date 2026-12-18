"""versioni: casella "Mostra trasmittanza Uw nel PDF"

Revision ID: 0010
Revises: 0009
Create Date: 2026-12-18

Specifica 04, §4.4 (decisione di Mattia del 18/12/2026): con la casella attiva il PDF stampa la trasmittanza Uw
calcolata dal Configuratore (spec 03, Allegato X) sotto ogni posizione che ce l'ha. Spenta di base.

Regola: le migrazioni possono solo AGGIUNGERE colonne, tabelle e indici.
"""

import sqlalchemy as sa
from alembic import op

revision = '0010'
down_revision = '0009'
branch_labels = None
depends_on = None

S = 'preventivi'


def upgrade() -> None:
    op.add_column(
        'versioni',
        sa.Column('pre_ver_mostra_uw', sa.Boolean(), nullable=False, server_default=sa.text('false')),
        schema=S,
    )


def downgrade() -> None:
    raise NotImplementedError("Le migrazioni non si annullano: i dati non si cancellano")
