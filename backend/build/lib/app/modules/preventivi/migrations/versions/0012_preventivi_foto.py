"""preventivi: foto e video del lavoro, solo interni

Revision ID: 0012
Revises: 0011
Create Date: 2026-12-26

Specifica 04, §4.2-nonies. Elenco di {cor_doc_id, spuntata, provenienza}; i file restano in core.documenti.

Regola: le migrazioni possono solo AGGIUNGERE colonne, tabelle e indici.
"""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = '0012'
down_revision = '0011'
branch_labels = None
depends_on = None

S = 'preventivi'


def upgrade() -> None:
    op.add_column('preventivi', sa.Column('pre_pre_foto', postgresql.JSONB(), nullable=True), schema=S)


def downgrade() -> None:
    raise NotImplementedError("Le migrazioni non si annullano: i dati non si cancellano")
