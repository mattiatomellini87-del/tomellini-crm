"""agenti_ia: tempi di riferimento della porta AluK D77

Revision ID: 0005
Revises: 0004
Create Date: 2026-12-14

Tempi STIMA approvati da Mattia il 14/12/2026 (specifica 03, Allegato J; specifica 08, decisione 19).
Ore-uomo per pezzo. Delle correzioni del C77K vale per la porta solo la rimozione del vecchio
serramento; i m² oltre 2,5 sono già compresi nel tempo base.
Regola: le migrazioni possono solo AGGIUNGERE colonne, tabelle e indici (qui solo righe).
"""

from decimal import Decimal

import sqlalchemy as sa
from alembic import op

revision = '0005'
down_revision = '0004'
branch_labels = None
depends_on = None

# (tipologia, ore officina, ore cantiere)
TEMPI_D77 = [
    ("1 anta", "6.0", "5.0"),
    ("2 ante", "9.0", "7.0"),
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
            'aia_tem_categoria': "Porta AluK D77",
            'aia_tem_descrizione': tipologia,
            'aia_tem_unita': 'pz',
            'aia_tem_ore_officina': Decimal(officina),
            'aia_tem_ore_cantiere': Decimal(cantiere),
            'aia_tem_fonte': 'ricerca_iniziale',
            'aia_tem_riferimento': "Specifica 03, Allegato J — STIMA",
            'aia_tem_campioni': 0,
            'aia_tem_stato': 'attivo',
        }
        for tipologia, officina, cantiere in TEMPI_D77
    ])


def downgrade() -> None:
    raise NotImplementedError("Le migrazioni non si annullano: si aggiunge solo.")
