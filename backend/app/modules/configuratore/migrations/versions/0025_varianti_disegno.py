"""scelte di disegno delle varianti (inferriata nel serramento)

Revision ID: 0025
Revises: 0024
Create Date: 2026-12-17

Specifica 03, Allegato U (approvato da Mattia il 17/12/2026: "Sì, procedi"). Solo una colonna nuova,
facoltativa: configurazioni.cfg_cnf_varianti_disegno (JSONB), con le scelte di disegno delle varianti di un
serramento, per esempio {"TOM_INFERRIATE_NEW": {"ante": 2, "lato": "sinistra"}}. Le ante della configurazione
restano in cfg_cnf_ante.
"""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import JSONB

revision = '0025'
down_revision = '0024'
branch_labels = None
depends_on = None

S = 'configuratore'


def upgrade() -> None:
    op.add_column('configurazioni', sa.Column('cfg_cnf_varianti_disegno', JSONB()), schema=S)


def downgrade() -> None:
    # Niente downgrade: le colonne non si cancellano (CLAUDE.md, sezione 5-bis).
    raise NotImplementedError("Le migrazioni non si annullano")
