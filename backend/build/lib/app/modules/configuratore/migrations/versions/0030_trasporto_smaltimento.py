"""trasporto e smaltimento su serramenti e persiane del listino Tomellini

Revision ID: 0030
Revises: 0029
Create Date: 2026-12-18

Specifica 03, Allegato P.12 (Mattia, 18/12/2026: "Trasporto metti 10€ a serramento di base, smaltimento 10 euro a mq
di base, crea flag selezionabile per tutti i serramenti e persiane", poi "Ok facciamo 25€ al mq lo smaltimento" e
"Segna trasporto e smaltimento come voce"). Solo inserimenti:
- a ogni articolo dei gruppi serramenti (alluminio, PVC, legno, acciaio, REI) e persiane si aggiungono due opzioni
  facoltative con un solo valore, che nel Dettaglio articolo sono due caselle: TOM_TRASPORTO e TOM_SMALTIMENTO.
  Il codice comincia con TOM_ perché nel preventivo la voce si chiami solo "Trasporto" / "Smaltimento" come le altre
  varianti del listino Tomellini;
- i loro prezzi nel listino LIS-TOM-2026, validi dal 18/12/2026: trasporto 10 € a pezzo, smaltimento 25 €/m²
  sulla superficie vera (larghezza × altezza), senza minimo. Nessuna stima: il consigliato resta "= listino".
Id deterministici (uuid5).
"""

import uuid
from datetime import UTC, date, datetime
from decimal import Decimal

import sqlalchemy as sa
from alembic import op

revision = '0030'
down_revision = '0029'
branch_labels = None
depends_on = None

S = 'configuratore'
SPAZIO = uuid.UUID('2f0c7a51-6c1e-4b2a-9d3f-70a1c5e00030')
LISTINO = 'LIS-TOM-2026'
DAL = date(2026, 12, 18)
GRUPPI = (
    'TOM_SERRAMENTI', 'TOM_SERRAMENTI_PVC', 'TOM_SERRAMENT_LEGNO', 'TOM_SERRAMENT_ACCIA', 'TOM_SERR_REI',
    'TOM_PERSIANE_NEW',
)
# (codice opzione, nome, codice valore, descrizione, tipo prezzo, importo, ordine)
VOCI = (
    ('TOM_TRASPORTO', 'Trasporto', 'TRASPORTO', 'Trasporto', 'pezzo', Decimal('10'), 990),
    ('TOM_SMALTIMENTO', 'Smaltimento', 'SMALTIMENTO', 'Smaltimento', 'mq', Decimal('25'), 991),
)


def _id(*parti) -> uuid.UUID:
    return uuid.uuid5(SPAZIO, '/'.join(str(p) for p in parti))


def upgrade() -> None:
    conn = op.get_bind()
    listino = conn.execute(sa.text(f"SELECT cfg_lis_id FROM {S}.listini WHERE cfg_lis_codice = :c"), {'c': LISTINO}).scalar()
    if listino is None:
        return
    prodotti = conn.execute(sa.text(f"""
        SELECT p.cfg_prd_id FROM {S}.prodotti p JOIN {S}.categorie c ON c.cfg_cat_id = p.cfg_prd_cfg_cat_id
        WHERE c.cfg_cat_codice IN :g AND p.cfg_prd_codice_esterno IS NOT NULL
          AND NOT EXISTS (SELECT 1 FROM {S}.opzioni x WHERE x.cfg_opz_cfg_prd_id = p.cfg_prd_id
                          AND x.cfg_opz_codice IN :v)
        ORDER BY p.cfg_prd_id
    """).bindparams(sa.bindparam('g', expanding=True), sa.bindparam('v', expanding=True)),
        {'g': list(GRUPPI), 'v': [v[0] for v in VOCI]}).scalars().all()
    if not prodotti:
        return

    adesso = datetime.now(UTC)
    opzioni, valori, prezzi = [], [], []
    for prd in prodotti:
        for codice, nome, valore, descrizione, tipo, importo, ordine in VOCI:
            opz, val = _id('opzione', prd, codice), _id('valore', prd, codice, valore)
            opzioni.append(dict(
                cfg_opz_id=opz, cfg_opz_cfg_prd_id=prd, cfg_opz_codice=codice, cfg_opz_nome=nome,
                cfg_opz_tipo='scelta_singola', cfg_opz_obbligatoria=False, cfg_opz_predefinito_cfg_val_id=None,
                cfg_opz_ordine=ordine, cfg_opz_stato='attiva', cfg_opz_passo='vetri_accessori',
                cfg_opz_aiuto=None, cfg_opz_visibile=True,
            ))
            valori.append(dict(
                cfg_val_id=val, cfg_val_cfg_opz_id=opz, cfg_val_codice=valore, cfg_val_nome=nome,
                cfg_val_descrizione=descrizione, cfg_val_ordine=1, cfg_val_stato='attivo',
            ))
            prezzi.append(dict(
                cfg_prz_id=_id('prezzo', prd, codice), cfg_prz_cfg_lis_id=listino, cfg_prz_cfg_prd_id=prd,
                cfg_prz_cfg_val_id=val, cfg_prz_tipo=tipo, cfg_prz_importo=importo, cfg_prz_valido_dal=DAL,
                cfg_prz_creato_il=adesso, cfg_prz_modificato_il=adesso,
            ))

    def tab(nome: str, righe: list[dict]) -> None:
        t = sa.table(nome, *(sa.column(c) for c in righe[0]), schema=S)
        for i in range(0, len(righe), 1000):
            conn.execute(sa.insert(t), righe[i:i + 1000])

    tab('opzioni', opzioni)
    tab('valori', valori)
    tab('prezzi', prezzi)


def downgrade() -> None:
    raise NotImplementedError("Le migrazioni non si annullano")
