"""agenti_ia: tempi di montaggio di tutti gli accessori e complementi

Revision ID: 0006
Revises: 0005
Create Date: 2026-12-14

Stime approvate da Mattia il 14/12/2026 (specifica 08, decisione 20), in ore-uomo per finestra.
Le 3 righe della migrazione 0004 (solo cantiere) passano allo stato "archiviato": non si cancellano.
Regola: le migrazioni possono solo AGGIUNGERE colonne, tabelle e indici (qui righe e un cambio di stato).
"""

from decimal import Decimal

import sqlalchemy as sa
from alembic import op

revision = '0006'
down_revision = '0005'
branch_labels = None
depends_on = None

CATEGORIA = "Complementi"
RIFERIMENTO = (
    "STIMA tarata su un caso reale di posa (finestra 2 ante: 1,5 h con squadra di 2, cioè 3 ore-uomo); "
    "i prezzari regionali non danno tempi di posa degli accessori"
)

# (descrizione, ore officina, ore cantiere) per finestra
TEMPI_ACCESSORI = [
    ("Zanzariera verticale", "0.5", "1.0"),
    ("Zanzariera orizzontale (laterale)", "0.5", "1.2"),
    ("Tapparella Seraplastic alluminio coibentato", "1.0", "2.0"),
    ("Tapparella Seraplastic PVC", "0.8", "2.0"),
    ("Cassonetto in legno (fatto e verniciato in officina)", "4.0", "1.5"),
    ("Scuro alluminio T34, 1 anta", "3.0", "1.5"),
    ("Scuro alluminio T34, 2 ante", "5.0", "2.5"),
    ("Scuro alluminio T34, a libro 2+2", "8.0", "3.5"),
    ("Scuro: lamelle fisse, in più", "0.5", "0.0"),
    ("Scuro: lamelle orientabili, in più", "1.0", "0.0"),
    ("Scuro in legno, 2 ante (fatto in officina)", "10.0", "2.5"),
    ("Veneziana", "0.3", "0.5"),
    ("Ferramenta antieffrazione RC2", "1.5", "0.5"),
    ("Cerniere a scomparsa", "0.8", "0.0"),
]

DA_ARCHIVIARE = ("Montaggio zanzariera", "Montaggio tapparella", "Montaggio scuro")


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
    op.execute(
        tabella.update()
        .where(tabella.c.aia_tem_categoria == CATEGORIA, tabella.c.aia_tem_descrizione.in_(DA_ARCHIVIARE))
        .values(aia_tem_stato='archiviato')
    )
    op.bulk_insert(tabella, [
        {
            'aia_tem_categoria': CATEGORIA,
            'aia_tem_descrizione': descrizione,
            'aia_tem_unita': 'finestra',
            'aia_tem_ore_officina': Decimal(officina),
            'aia_tem_ore_cantiere': Decimal(cantiere),
            'aia_tem_fonte': 'ricerca_iniziale',
            'aia_tem_riferimento': RIFERIMENTO,
            'aia_tem_campioni': 0,
            'aia_tem_stato': 'attivo',
        }
        for descrizione, officina, cantiere in TEMPI_ACCESSORI
    ])


def downgrade() -> None:
    raise NotImplementedError("Le migrazioni non si annullano: si aggiunge solo.")
