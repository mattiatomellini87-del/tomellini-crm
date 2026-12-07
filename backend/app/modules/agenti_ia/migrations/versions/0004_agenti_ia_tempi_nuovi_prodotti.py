"""agenti_ia: tempi di riferimento dei nuovi prodotti del Configuratore e dei complementi

Revision ID: 0004
Revises: 0003
Create Date: 2026-12-07

Tempi approvati da Mattia il 07/12/2026 (specifica 03, Allegati F e G; specifica 08, decisione 18).
Tutti STIMA: ore di officina dai tempi del C77K per un coefficiente del materiale, ore di cantiere
uguali al C77K tranne il tagliafuoco (×1,3). Il tagliafuoco ha solo fisso, 1 anta e 2 ante (Allegato F).
Le correzioni del C77K valgono per tutti i prodotti, senza coefficienti.
Regola: le migrazioni possono solo AGGIUNGERE colonne, tabelle e indici (qui solo righe).
"""

from decimal import Decimal

import sqlalchemy as sa
from alembic import op

revision = '0004'
down_revision = '0003'
branch_labels = None
depends_on = None

# Tempi base del C77K (migrazione 0003): tipologia → (ore officina, ore cantiere) per pezzo.
BASE_C77K = {
    "Fisso": ("2.0", "2.0"),
    "1 anta o vasistas": ("3.5", "3.0"),
    "2 ante": ("5.0", "4.0"),
    "3 ante": ("6.5", "5.0"),
    "4 ante": ("8.0", "6.0"),
}
TUTTE = list(BASE_C77K)

# codice prodotto → (coefficiente officina, coefficiente cantiere, tipologie ammesse)
PRODOTTI = {
    "PVC-VEKA76": ("0.9", "1.0", TUTTE),
    "LEG-78": ("1.2", "1.0", TUTTE),
    "ACC-EBE85": ("1.5", "1.0", TUTTE),
    "REI-ACC": ("1.5", "1.3", ["Fisso", "1 anta", "2 ante"]),
}

# Montaggio dei complementi in cantiere, per finestra (Allegato G).
COMPLEMENTI = [
    ("Zanzariera", "0.5"),
    ("Tapparella", "1.0"),
    ("Scuro", "1.5"),
]


def _ore(base: str, coefficiente: str) -> Decimal:
    return (Decimal(base) * Decimal(coefficiente)).quantize(Decimal("0.01"))


def righe() -> list[dict]:
    elenco = []
    for codice, (coeff_officina, coeff_cantiere, tipologie) in PRODOTTI.items():
        for tipologia in tipologie:
            officina, cantiere = BASE_C77K["1 anta o vasistas" if tipologia == "1 anta" else tipologia]
            elenco.append({
                'aia_tem_categoria': f"Finestra {codice}",
                'aia_tem_descrizione': tipologia,
                'aia_tem_unita': 'pz',
                'aia_tem_ore_officina': _ore(officina, coeff_officina),
                'aia_tem_ore_cantiere': _ore(cantiere, coeff_cantiere),
                'aia_tem_riferimento': (
                    f"Specifica 03, Allegato F — STIMA: tempi C77K, officina ×{coeff_officina.replace('.', ',')}"
                    + (f", cantiere ×{coeff_cantiere.replace('.', ',')}" if coeff_cantiere != "1.0" else "")
                ),
            })
    for nome, cantiere in COMPLEMENTI:
        elenco.append({
            'aia_tem_categoria': "Complementi",
            'aia_tem_descrizione': f"Montaggio {nome.lower()}",
            'aia_tem_unita': 'finestra',
            'aia_tem_ore_officina': Decimal("0.00"),
            'aia_tem_ore_cantiere': Decimal(cantiere).quantize(Decimal("0.01")),
            'aia_tem_riferimento': "Specifica 03, Allegato G — STIMA",
        })
    for r in elenco:
        r.update({'aia_tem_fonte': 'ricerca_iniziale', 'aia_tem_campioni': 0, 'aia_tem_stato': 'attivo'})
    return elenco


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
    op.bulk_insert(tabella, righe())


def downgrade() -> None:
    raise NotImplementedError("Le migrazioni non si annullano: si aggiunge solo.")
