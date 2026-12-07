"""maggiorazione del trapezio portata dal 30% al 50%, come l'arco

Revision ID: 0006
Revises: 0005
Create Date: 2026-12-07

Decisione di Mattia del 07/12/2026 (specifica 03, Allegato E, E.3). Si cambia solo l'importo della riga
di prezzo inserita dalla migrazione 0005 lo stesso giorno: le configurazioni già salvate conservano il prezzo
calcolato al salvataggio. Nessuna colonna cambia.
"""

import uuid
from decimal import Decimal

import sqlalchemy as sa
from alembic import op

revision = '0006'
down_revision = '0005'
branch_labels = None
depends_on = None

S = 'configuratore'
SPAZIO = uuid.UUID('6f1b8c55-3a3e-4f1c-9a43-0c77c0c77c00')
LISTINO = 'LIS-2027-01'


def _id(*parti: str) -> uuid.UUID:
    return uuid.uuid5(SPAZIO, '/'.join(parti))


def upgrade() -> None:
    prezzi = sa.table('prezzi', sa.column('cfg_prz_id'), sa.column('cfg_prz_importo'), schema=S)
    op.execute(
        prezzi.update().where(prezzi.c.cfg_prz_id == _id('prezzo', LISTINO, 'FORMA', 'TRAPEZIO'))
        .values(cfg_prz_importo=Decimal('50'))
    )


def downgrade() -> None:
    # Niente downgrade: i dati non si cancellano (CLAUDE.md, regola zero 5).
    raise NotImplementedError("Le migrazioni non si annullano")
