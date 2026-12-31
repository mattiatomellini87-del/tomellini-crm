"""preventivi: ore di cantiere corrette a mano

Revision ID: 0013
Revises: 0012
Create Date: 2026-12-29

Specifica 04, §4.2-decies. Solo le correzioni dell'ufficio, {gruppo: {operatori, ore}}; vuota = stima dal foglio.

Regola: le migrazioni possono solo AGGIUNGERE colonne, tabelle e indici.
"""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = '0013'
down_revision = '0012'
branch_labels = None
depends_on = None

S = 'preventivi'


def upgrade() -> None:
    op.add_column('versioni', sa.Column('pre_ver_ore_cantiere', postgresql.JSONB(), nullable=True), schema=S)


def downgrade() -> None:
    raise NotImplementedError("Le migrazioni non si annullano: i dati non si cancellano")
