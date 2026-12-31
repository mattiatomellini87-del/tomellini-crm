"""Preventivi: detrazione fiscale nel layout "Privato - da convincere"

Revision ID: 0017
Revises: 0016
Create Date: 2026-12-31

Specifica 04, §4.12.

Regola: le migrazioni possono solo AGGIUNGERE colonne, tabelle e indici.
"""

import sqlalchemy as sa
from alembic import op

revision = '0017'
down_revision = '0016'
branch_labels = None
depends_on = None

S = 'preventivi'


def upgrade() -> None:
    op.add_column('versioni', sa.Column('pre_ver_detrazione_percentuale', sa.Numeric(5, 2), nullable=True), schema=S)
    op.add_column('righe', sa.Column('pre_rig_detraibile', sa.Boolean(), nullable=True), schema=S)


def downgrade() -> None:
    raise NotImplementedError("Le migrazioni non si annullano: i dati non si cancellano")
