"""agenti_ia: tempi del monoblocco con cassonetto Alpac

Revision ID: 0007
Revises: 0006
Create Date: 2026-12-14

Stime approvate da Mattia il 14/12/2026 (specifica 03 Allegato L.5, specifica 08 decisione 21),
in ore-uomo a pezzo. Officina 0 h: il monoblocco arriva assemblato.
Regola: le migrazioni possono solo AGGIUNGERE (qui solo righe).
"""

from decimal import Decimal

import sqlalchemy as sa
from alembic import op

revision = '0007'
down_revision = '0006'
branch_labels = None
depends_on = None

CATEGORIA = "Complementi"
RIFERIMENTO = "STIMA, specifica 03 Allegato L.5: arriva assemblato, quindi niente ore di officina"

# (descrizione, ore officina, ore cantiere) a pezzo
TEMPI_MONOBLOCCO = [
    ("Monoblocco Alpac, montaggio Tomellini", "0.0", "1.5"),
    ("Monoblocco Alpac, posa Alpac (nostra assistenza)", "0.0", "0.5"),
]


def upgrade() -> None:
    tabella = sa.table(
        'tempi_riferimento',
        sa.column('aia_tem_categoria', sa.Text()),
        sa.column('aia_tem_descrizione', sa.Text()),
        sa.column('aia_tem_unita', sa.Text()),
        sa.column('aia_tem_ore_officina', sa.Numeric(10, 2)),
        sa.column('aia_tem_ore_cantiere', sa.Numeric(10, 2)),
        sa.column('aia_tem_fonte', sa.Text()),
        sa.column('aia_tem_riferimento', sa.Text()),
        sa.column('aia_tem_campioni', sa.Integer()),
        sa.column('aia_tem_stato', sa.Text()),
        schema='agenti_ia',
    )
    op.bulk_insert(tabella, [
        {
            'aia_tem_categoria': CATEGORIA,
            'aia_tem_descrizione': descrizione,
            'aia_tem_unita': 'pezzo',
            'aia_tem_ore_officina': Decimal(officina),
            'aia_tem_ore_cantiere': Decimal(cantiere),
            'aia_tem_fonte': 'ricerca_iniziale',
            'aia_tem_riferimento': RIFERIMENTO,
            'aia_tem_campioni': 0,
            'aia_tem_stato': 'attivo',
        }
        for descrizione, officina, cantiere in TEMPI_MONOBLOCCO
    ])


def downgrade() -> None:
    raise NotImplementedError("Le migrazioni non si annullano: si aggiunge solo.")
