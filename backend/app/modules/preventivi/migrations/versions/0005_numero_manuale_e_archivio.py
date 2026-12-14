"""archivio dei preventivi

Revision ID: 0005
Revises: 0004
Create Date: 2026-12-10

Specifica 04 (decisione di Mattia del 10/12/2026): "Archivia" separato da "Elimina". Il preventivo archiviato
esce dagli elenchi, tiene il suo stato (anche firmato) e si può ripristinare. Il numero manuale usa la colonna
pre_pre_numero già esistente.

Regola: le migrazioni possono solo AGGIUNGERE colonne, tabelle e indici.
"""

import sqlalchemy as sa
from alembic import op

revision = '0005'
down_revision = '0004'
branch_labels = None
depends_on = None

S = 'preventivi'


def upgrade() -> None:
    op.add_column('preventivi', sa.Column('pre_pre_archiviato_il', sa.DateTime(timezone=True), nullable=True), schema=S)


def downgrade() -> None:
    raise NotImplementedError("Le migrazioni non si annullano: i dati non si cancellano")
