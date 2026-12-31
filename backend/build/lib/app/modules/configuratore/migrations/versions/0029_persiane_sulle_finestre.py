"""profilo e tinta della persiana sui serramenti del listino Tomellini

Revision ID: 0029
Revises: 0028
Create Date: 2026-12-17

Specifica 03, Allegato P.11 (Mattia, 17/12/2026: "quando aggiungo una persiana in una finestra non mi apre la
selezione del gruppo profilo persiana e tinta persiana o scuri"; "da scegliere ogni volta"; "si procedi").
Nel listino del programma i serramenti hanno il gruppo "Persiane" ma non "Profilo per persiane" né "Tinta colore
scuri": la persiana come variante vale 0 €/m² e il prezzo sta nel profilo. Solo inserimenti:
- a ogni articolo con il gruppo Persiane (TOM_PERSIANE_NEW) si aggiungono le opzioni TOM_PROFILO_PERSIAN e
  TOM_TINTA_SCURI_NEW, facoltative e senza valore proposto, con gli stessi articoli delle persiane vendute da sole;
- i prezzi in vigore di quegli articoli nel listino LIS-TOM-2026 (prezzo nostro e stima) si copiano sulle nuove varianti;
- una regola che blocca: con una persiana scelta, profilo e tinta sono obbligatori.
Le opzioni si copiano da un articolo del gruppo Persiane che le ha già (fonte). Id deterministici (uuid5).
"""

import uuid
from datetime import UTC, date, datetime

import sqlalchemy as sa
from alembic import op

revision = '0029'
down_revision = '0028'
branch_labels = None
depends_on = None

S = 'configuratore'
SPAZIO = uuid.UUID('2f0c7a51-6c1e-4b2a-9d3f-70a1c5e00029')
LISTINO = 'LIS-TOM-2026'
PERSIANE = 'TOM_PERSIANE_NEW'
GRUPPI = ('TOM_PROFILO_PERSIAN', 'TOM_TINTA_SCURI_NEW')
COLONNE_PREZZO = (
    'cfg_prz_tipo', 'cfg_prz_importo', 'cfg_prz_larghezza_fino_mm', 'cfg_prz_altezza_fino_mm', 'cfg_prz_minimo_mq',
    'cfg_prz_minimo_ml', 'cfg_prz_larghezza_da_mm', 'cfg_prz_importo_consigliato', 'cfg_prz_fonte_consigliato',
    'cfg_prz_formula_quantita', 'cfg_prz_minimo_quantita', 'cfg_prz_valido_dal',
)


def _id(*parti) -> uuid.UUID:
    return uuid.uuid5(SPAZIO, '/'.join(str(p) for p in parti))


def _ordine(r) -> tuple:
    return (r.cfg_prz_valido_dal or date.min, r.cfg_prz_creato_il or datetime.min.replace(tzinfo=UTC))


def upgrade() -> None:
    conn = op.get_bind()
    listino = conn.execute(sa.text(f"SELECT cfg_lis_id FROM {S}.listini WHERE cfg_lis_codice = :c"), {'c': LISTINO}).scalar()
    if listino is None:
        return
    # Articolo fonte: una persiana venduta da sola che ha entrambi i gruppi.
    fonte = conn.execute(sa.text(f"""
        SELECT o.cfg_opz_cfg_prd_id FROM {S}.opzioni o
        WHERE o.cfg_opz_codice IN :g AND o.cfg_opz_stato <> 'archiviata'
        GROUP BY o.cfg_opz_cfg_prd_id HAVING count(DISTINCT o.cfg_opz_codice) = 2
        ORDER BY o.cfg_opz_cfg_prd_id LIMIT 1
    """).bindparams(sa.bindparam('g', expanding=True)), {'g': list(GRUPPI)}).scalar()
    if fonte is None:
        return
    opzioni_fonte = {o.cfg_opz_codice: o for o in conn.execute(sa.text(
        f"SELECT * FROM {S}.opzioni WHERE cfg_opz_cfg_prd_id = :p AND cfg_opz_codice IN :g"
    ).bindparams(sa.bindparam('g', expanding=True)), {'p': fonte, 'g': list(GRUPPI)})}
    valori_fonte = {c: list(conn.execute(sa.text(
        f"SELECT * FROM {S}.valori WHERE cfg_val_cfg_opz_id = :o ORDER BY cfg_val_ordine"), {'o': o.cfg_opz_id}))
        for c, o in opzioni_fonte.items()}
    # Prezzi in vigore delle varianti della fonte (la più recente per ogni chiave).
    prezzi_fonte: dict[tuple, object] = {}
    for r in conn.execute(sa.text(f"""
        SELECT z.* FROM {S}.prezzi z JOIN {S}.valori v ON v.cfg_val_id = z.cfg_prz_cfg_val_id
        JOIN {S}.opzioni o ON o.cfg_opz_id = v.cfg_val_cfg_opz_id
        WHERE z.cfg_prz_cfg_lis_id = :lis AND o.cfg_opz_cfg_prd_id = :p AND o.cfg_opz_codice IN :g
    """).bindparams(sa.bindparam('g', expanding=True)), {'lis': listino, 'p': fonte, 'g': list(GRUPPI)}):
        k = (r.cfg_prz_cfg_val_id, r.cfg_prz_larghezza_fino_mm, r.cfg_prz_altezza_fino_mm, r.cfg_prz_larghezza_da_mm)
        if k not in prezzi_fonte or _ordine(r) >= _ordine(prezzi_fonte[k]):
            prezzi_fonte[k] = r

    # Articoli con le persiane che non hanno ancora i due gruppi (le persiane vendute da sole li hanno già).
    destinazioni = conn.execute(sa.text(f"""
        SELECT o.cfg_opz_cfg_prd_id AS prd FROM {S}.opzioni o
        WHERE o.cfg_opz_codice = :pers AND o.cfg_opz_stato <> 'archiviata'
          AND NOT EXISTS (SELECT 1 FROM {S}.opzioni x WHERE x.cfg_opz_cfg_prd_id = o.cfg_opz_cfg_prd_id
                          AND x.cfg_opz_codice IN :g)
    """).bindparams(sa.bindparam('g', expanding=True)), {'pers': PERSIANE, 'g': list(GRUPPI)}).scalars().all()
    if not destinazioni:
        return

    adesso = datetime.now(UTC)
    opzioni, valori, prezzi, regole = [], [], [], []
    for prd in destinazioni:
        for codice, o in opzioni_fonte.items():
            opz = _id('opzione', prd, codice)
            opzioni.append(dict(
                cfg_opz_id=opz, cfg_opz_cfg_prd_id=prd, cfg_opz_codice=codice, cfg_opz_nome=o.cfg_opz_nome,
                cfg_opz_tipo=o.cfg_opz_tipo, cfg_opz_obbligatoria=False, cfg_opz_predefinito_cfg_val_id=None,
                cfg_opz_ordine=o.cfg_opz_ordine, cfg_opz_stato='attiva', cfg_opz_passo='vetri_accessori',
                cfg_opz_aiuto='Con la persiana', cfg_opz_visibile=True,
            ))
            for v in valori_fonte[codice]:
                val = _id('valore', prd, codice, v.cfg_val_codice)
                valori.append(dict(
                    cfg_val_id=val, cfg_val_cfg_opz_id=opz, cfg_val_codice=v.cfg_val_codice, cfg_val_nome=v.cfg_val_nome,
                    cfg_val_descrizione=v.cfg_val_descrizione, cfg_val_ordine=v.cfg_val_ordine, cfg_val_stato=v.cfg_val_stato,
                    cfg_val_codice_esterno=v.cfg_val_codice_esterno, cfg_val_colore_hex=v.cfg_val_colore_hex,
                ))
                for k, r in prezzi_fonte.items():
                    if k[0] != v.cfg_val_id:
                        continue
                    riga = {c: getattr(r, c) for c in COLONNE_PREZZO}
                    riga.update(cfg_prz_id=_id('prezzo', prd, codice, v.cfg_val_codice, *k[1:]), cfg_prz_cfg_lis_id=listino,
                                cfg_prz_cfg_prd_id=prd, cfg_prz_cfg_val_id=val,
                                cfg_prz_creato_il=adesso, cfg_prz_modificato_il=adesso)
                    prezzi.append(riga)
        regole.append(dict(
            cfg_reg_id=_id('regola', prd, 'persiana'), cfg_reg_cfg_prd_id=prd, cfg_reg_tipo='obbligo',
            cfg_reg_condizione={PERSIANE: {'!=': ''}}, cfg_reg_effetto={'obbligatorie': list(GRUPPI)},
            cfg_reg_gravita='blocca', cfg_reg_stato='attiva',
            cfg_reg_messaggio='Con la persiana scegli il profilo e la tinta della persiana',
        ))

    def tab(nome: str, righe: list[dict], json_col: tuple[str, ...] = ()) -> None:
        colonne = list(righe[0])
        t = sa.table(nome, *(sa.column(c, sa.JSON) if c in json_col else sa.column(c) for c in colonne), schema=S)
        for i in range(0, len(righe), 1000):
            conn.execute(sa.insert(t), righe[i:i + 1000])

    tab('opzioni', opzioni)
    tab('valori', valori)
    if prezzi:
        tab('prezzi', prezzi)
    tab('regole', regole, ('cfg_reg_condizione', 'cfg_reg_effetto'))


def downgrade() -> None:
    raise NotImplementedError("Le migrazioni non si annullano")
