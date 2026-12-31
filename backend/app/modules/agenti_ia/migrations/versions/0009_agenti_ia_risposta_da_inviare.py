"""agenti_ia: testo della Prima risposta da inviare a mano (specifica 08, §4.6)

Revision ID: 0009
Revises: 0008
Create Date: 2026-12-31

Regola: le migrazioni possono solo AGGIUNGERE colonne, tabelle e indici.
"""

import sqlalchemy as sa
from alembic import op

revision = '0009'
down_revision = '0008'
branch_labels = None
depends_on = None


def upgrade() -> None:
    for colonna in (
        sa.Column('aia_per_risposta_testo', sa.Text(), nullable=True),
        sa.Column('aia_per_risposta_passo', sa.Text(), nullable=True),
        sa.Column('aia_per_risposta_canale', sa.Text(), nullable=True),
        sa.Column('aia_per_risposta_preparata_il', sa.DateTime(timezone=True), nullable=True),
    ):
        op.add_column('percorsi', colonna, schema='agenti_ia')


def downgrade() -> None:
    raise NotImplementedError("Le migrazioni non si annullano: si aggiunge solo.")
