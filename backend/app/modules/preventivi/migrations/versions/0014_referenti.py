"""Preventivi: referenti scelti nel preventivo

Revision ID: 0014
Revises: 0013
Create Date: 2026-12-29

Specifica 04, §4.2-duodecies. Elenco degli id dei referenti; vuota = vale il solo pre_pre_ana_ref_id.

Regola: le migrazioni possono solo AGGIUNGERE colonne, tabelle e indici.
"""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = '0014'
down_revision = '0013'
branch_labels = None
depends_on = None

S = 'preventivi'


def upgrade() -> None:
    op.add_column('preventivi', sa.Column('pre_pre_referenti', postgresql.JSONB(), nullable=True), schema=S)


def downgrade() -> None:
    raise NotImplementedError("Le migrazioni non si annullano: i dati non si cancellano")
