"""portoni: portoni a battente e tabelle L × H corrette

Revision ID: 0034
Revises: 0033
Create Date: 2026-12-20

Specifica 03, Allegato AD (Mattia, 20/12/2026: "1 si 2 si 3 si 4 correggi", poi "Ok procedi" sulle correzioni).
Solo inserimenti, id deterministici (uuid5):
- AD.8: due articoli nuovi nel gruppo "Portoni sezionali - basculanti - scorrevoli", portone a battente 1 anta e
  2 ante in acciaio zincato, 290 €/m² (STIMA dalla basculante manuale del listino), minimo 2 e 3 m².
- AD.10: nuove righe delle tabelle L × H di sezionale, sezionale con porta e scorrevole cieco, valide dal
  20/12/2026. Regola della tabella (da 2000 mm in su tutte le celle la seguono): 3.200 € a 2000 × 2000, più 100 €
  ogni 250 mm in più di larghezza o di altezza; la riga e la colonna 1750 si correggono con la stessa regola.
  Sezionale con porta = × 630/560, scorrevole cieco = × 530/560 (prezzi al m² scritti sulle voci del listino),
  arrotondati ai 10 €. Le righe vecchie restano: un prezzo passato non si sovrascrive.
"""

import uuid
from datetime import date
from decimal import ROUND_HALF_UP, Decimal
from fractions import Fraction

import sqlalchemy as sa
from alembic import op

revision = '0034'
down_revision = '0033'
branch_labels = None
depends_on = None

S = 'configuratore'
SPAZIO = uuid.UUID('2f0c7a51-6c1e-4b2a-9d3f-70a1c5e00034')
GRUPPO = 'TOM_PORTONI_NEW'
VALIDO_DAL = date(2026, 12, 20)
DESCRIZIONE_BATTENTE = (
    "Fornitura e posa in opera di portone a battente {ante} realizzato con telaio e ante in acciaio zincato, "
    "tamponamento in lamiera grecata o pannelli coibentati, cerniere, serratura e maniglia. Escluso opere murarie."
)
BATTENTI = (
    ('TOM-PORTONE-BATT-1', 'Portone a battente 1 anta in acciaio zincato', 'a 1 anta', Decimal('2')),
    ('TOM-PORTONE-BATT-2', 'Portone a battente 2 ante in acciaio zincato', 'a 2 ante', Decimal('3')),
)
PREZZO_BATTENTE = Decimal('290')
TABELLE = {  # codice prodotto → fattore sulla tabella del sezionale
    'TOM-PORTONE-SEZIONALE': Fraction(1),
    'TOM-POR-SEZ-PORT': Fraction(630, 560),
    'TOM-PORTONE-SCORR-CIECO': Fraction(530, 560),
}


def prezzo_tabella(larghezza_mm: int, altezza_mm: int, fattore: Fraction = Fraction(1)) -> Decimal:
    """Prezzo della cella (AD.10): 3.200 € a 2000 × 2000, +100 € ogni 250 mm, per il fattore, ai 10 €."""
    base = 3200 + 100 * Fraction(larghezza_mm - 2000, 250) + 100 * Fraction(altezza_mm - 2000, 250)
    valore = Decimal(base.numerator) / Decimal(base.denominator) * Decimal(fattore.numerator) / Decimal(fattore.denominator)
    return (valore / 10).quantize(Decimal(1), rounding=ROUND_HALF_UP) * 10


def upgrade() -> None:
    conn = op.get_bind()
    categoria = conn.execute(sa.text(f"SELECT cfg_cat_id FROM {S}.categorie WHERE cfg_cat_codice = :c"),
                             {'c': GRUPPO}).scalar()
    if categoria is None:
        return  # database senza listino Tomellini
    t_prodotti = sa.table('prodotti', *(sa.column(c) for c in (
        'cfg_prd_id', 'cfg_prd_cfg_cat_id', 'cfg_prd_codice', 'cfg_prd_nome', 'cfg_prd_descrizione',
        'cfg_prd_unita_misura', 'cfg_prd_stato', 'cfg_prd_codice_esterno')), schema=S)
    colonne_prezzi = ('cfg_prz_id', 'cfg_prz_cfg_lis_id', 'cfg_prz_cfg_prd_id', 'cfg_prz_cfg_val_id', 'cfg_prz_tipo',
                      'cfg_prz_importo', 'cfg_prz_larghezza_fino_mm', 'cfg_prz_altezza_fino_mm', 'cfg_prz_minimo_mq',
                      'cfg_prz_valido_dal')
    t_prezzi = sa.table('prezzi', *(sa.column(c) for c in colonne_prezzi), schema=S)

    def prodotto(codice: str):
        return conn.execute(sa.text(f"SELECT cfg_prd_id FROM {S}.prodotti WHERE cfg_prd_codice = :c"),
                            {'c': codice}).scalar()

    # Listino degli articoli del gruppo: quello della basculante manuale.
    listino = conn.execute(sa.text(f"""
        SELECT z.cfg_prz_cfg_lis_id FROM {S}.prezzi z JOIN {S}.prodotti p ON p.cfg_prd_id = z.cfg_prz_cfg_prd_id
        WHERE p.cfg_prd_codice = 'TOM-BASCULANTE-MANUALE' AND z.cfg_prz_cfg_val_id IS NULL
        ORDER BY z.cfg_prz_valido_dal DESC NULLS LAST LIMIT 1
    """)).scalar()
    if listino is None:
        return

    prezzi = []
    for codice, nome, ante, minimo in BATTENTI:
        if prodotto(codice) is not None:
            continue
        prd = uuid.uuid5(SPAZIO, f'prodotto/{codice}')
        op.bulk_insert(t_prodotti, [dict(
            cfg_prd_id=prd, cfg_prd_cfg_cat_id=categoria, cfg_prd_codice=codice, cfg_prd_nome=nome,
            cfg_prd_descrizione=DESCRIZIONE_BATTENTE.format(ante=ante), cfg_prd_unita_misura='mq',
            cfg_prd_stato='attivo', cfg_prd_codice_esterno=codice,
        )])
        prezzi.append(dict(cfg_prz_id=uuid.uuid5(SPAZIO, f'prezzo/{codice}'), cfg_prz_cfg_lis_id=listino,
                           cfg_prz_cfg_prd_id=prd, cfg_prz_tipo='mq', cfg_prz_importo=PREZZO_BATTENTE,
                           cfg_prz_minimo_mq=minimo, cfg_prz_valido_dal=VALIDO_DAL))

    for codice, fattore in TABELLE.items():
        prd = prodotto(codice)
        if prd is None:
            continue
        celle = conn.execute(sa.text(f"""
            SELECT DISTINCT cfg_prz_larghezza_fino_mm, cfg_prz_altezza_fino_mm FROM {S}.prezzi
            WHERE cfg_prz_cfg_prd_id = :p AND cfg_prz_cfg_lis_id = :l AND cfg_prz_tipo = 'tabella'
              AND cfg_prz_cfg_val_id IS NULL
            ORDER BY 1, 2
        """), {'p': prd, 'l': listino}).all()
        for larghezza, altezza in celle:
            prezzi.append(dict(
                cfg_prz_id=uuid.uuid5(SPAZIO, f'tabella/{codice}/{larghezza}/{altezza}'), cfg_prz_cfg_lis_id=listino,
                cfg_prz_cfg_prd_id=prd, cfg_prz_tipo='tabella',
                cfg_prz_importo=prezzo_tabella(larghezza, altezza, fattore),
                cfg_prz_larghezza_fino_mm=larghezza, cfg_prz_altezza_fino_mm=altezza, cfg_prz_valido_dal=VALIDO_DAL,
            ))
    if prezzi:
        op.bulk_insert(t_prezzi, [{c: r.get(c) for c in colonne_prezzi} for r in prezzi])


def downgrade() -> None:
    raise NotImplementedError("Le migrazioni non si annullano")
