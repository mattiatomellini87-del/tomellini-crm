"""listino Tomellini caricato dal file del programma preventivi (LIS-TOM-2026)

Revision ID: 0020
Revises: 0019
Create Date: 2026-12-16

Specifica 03, Allegato P (approvato da Mattia il 16/12/2026). Solo inserimenti, dai dati di
`migrations/dati/listino_tomellini_2026.json` (prodotti dallo strumento tools/importa_listino_lst.py):
- una categoria per ogni gruppo di articoli che si vendono da soli;
- un prodotto per ogni articolo (codice TOM-…), con il codice del programma in cfg_prd_codice_esterno;
- per ogni prodotto, un'opzione per ogni gruppo di varianti collegato (codice TOM_…), con i suoi articoli come valori;
- listino LIS-TOM-2026 in vigore dal 16/12/2026 con il prezzo Tomellini e, dove c'è una stima, il prezzo consigliato;
- regole "non compatibile" dalle incompatibilità tra articoli del programma.
I prodotti e i listini creati prima restano come sono (lo schermo mostra solo il listino Tomellini).
Gli id sono deterministici (uuid5), così la migrazione dà gli stessi id in ogni database.
"""

import json
import uuid
from datetime import date
from decimal import Decimal
from pathlib import Path

import sqlalchemy as sa
from alembic import op

revision = '0020'
down_revision = '0019'
branch_labels = None
depends_on = None

S = 'configuratore'
SPAZIO = uuid.UUID('2f0c7a51-6c1e-4b2a-9d3f-70a1c5e00020')
DATI = Path(__file__).resolve().parent.parent / 'dati' / 'listino_tomellini_2026.json'
BLOCCO = 1000


def _id(*parti: str) -> uuid.UUID:
    return uuid.uuid5(SPAZIO, '/'.join(parti))


def _tabella(nome: str, *colonne: str) -> sa.Table:
    return sa.table(nome, *(sa.column(c) for c in colonne), schema=S)


def _dec(v) -> Decimal | None:
    return None if v is None else Decimal(str(v))


def _righe_prezzo(prezzo: dict, listino, prodotto, valore) -> list[dict]:
    """Righe di configuratore.prezzi per un articolo (prodotto o variante)."""
    base = dict(cfg_prz_cfg_lis_id=listino, cfg_prz_cfg_prd_id=prodotto, cfg_prz_cfg_val_id=valore,
                cfg_prz_importo_consigliato=_dec(prezzo.get('consigliato')),
                cfg_prz_fonte_consigliato=prezzo.get('fonte'))
    chiave = f"{prodotto}/{valore}"
    if prezzo['tipo'] == 'tabella':
        return [dict(base, cfg_prz_id=_id('prezzo', chiave, str(l), str(h)), cfg_prz_tipo='tabella',
                     cfg_prz_importo=_dec(importo), cfg_prz_larghezza_fino_mm=l, cfg_prz_altezza_fino_mm=h,
                     cfg_prz_importo_consigliato=None, cfg_prz_fonte_consigliato=None)
                for l, h, importo in prezzo['tabella']]
    if valore is not None and not prezzo['importo'] and prezzo.get('consigliato') is None:
        return []  # variante compresa nel prezzo: nessuna riga
    riga = dict(base, cfg_prz_id=_id('prezzo', chiave), cfg_prz_tipo=prezzo['tipo'], cfg_prz_importo=_dec(prezzo['importo']))
    if prezzo['tipo'] == 'mq':
        riga['cfg_prz_minimo_mq'] = _dec(prezzo.get('minimo'))
    elif prezzo['tipo'] == 'formula':
        riga['cfg_prz_formula_quantita'] = prezzo['formula']
        riga['cfg_prz_minimo_quantita'] = _dec(prezzo.get('minimo'))
    return [riga]


def upgrade() -> None:
    dati = json.loads(DATI.read_text(encoding='utf-8'))
    conn = op.get_bind()
    listino = _id('listino', dati['listino']['codice'])

    t_categorie = _tabella('categorie', 'cfg_cat_id', 'cfg_cat_codice', 'cfg_cat_nome', 'cfg_cat_ordine', 'cfg_cat_stato')
    t_prodotti = _tabella('prodotti', 'cfg_prd_id', 'cfg_prd_cfg_cat_id', 'cfg_prd_codice', 'cfg_prd_nome',
                          'cfg_prd_descrizione', 'cfg_prd_unita_misura', 'cfg_prd_larghezza_min_mm',
                          'cfg_prd_larghezza_max_mm', 'cfg_prd_altezza_min_mm', 'cfg_prd_altezza_max_mm',
                          'cfg_prd_stato', 'cfg_prd_codice_esterno')
    t_opzioni = _tabella('opzioni', 'cfg_opz_id', 'cfg_opz_cfg_prd_id', 'cfg_opz_codice', 'cfg_opz_nome',
                         'cfg_opz_tipo', 'cfg_opz_obbligatoria', 'cfg_opz_predefinito_cfg_val_id', 'cfg_opz_ordine',
                         'cfg_opz_stato', 'cfg_opz_passo', 'cfg_opz_visibile')
    t_valori = _tabella('valori', 'cfg_val_id', 'cfg_val_cfg_opz_id', 'cfg_val_codice', 'cfg_val_nome',
                        'cfg_val_descrizione', 'cfg_val_ordine', 'cfg_val_stato', 'cfg_val_codice_esterno')
    t_listini = _tabella('listini', 'cfg_lis_id', 'cfg_lis_codice', 'cfg_lis_nome', 'cfg_lis_valido_dal', 'cfg_lis_stato')
    colonne_prezzi = ('cfg_prz_id', 'cfg_prz_cfg_lis_id', 'cfg_prz_cfg_prd_id', 'cfg_prz_cfg_val_id', 'cfg_prz_tipo',
                      'cfg_prz_importo', 'cfg_prz_larghezza_fino_mm', 'cfg_prz_altezza_fino_mm', 'cfg_prz_minimo_mq',
                      'cfg_prz_importo_consigliato', 'cfg_prz_fonte_consigliato', 'cfg_prz_formula_quantita',
                      'cfg_prz_minimo_quantita')
    t_prezzi = _tabella('prezzi', *colonne_prezzi)
    t_regole = sa.table('regole', sa.column('cfg_reg_id'), sa.column('cfg_reg_cfg_prd_id'), sa.column('cfg_reg_tipo'),
                        sa.column('cfg_reg_condizione', sa.JSON), sa.column('cfg_reg_effetto', sa.JSON),
                        sa.column('cfg_reg_gravita'), sa.column('cfg_reg_messaggio'), sa.column('cfg_reg_stato'), schema=S)

    categorie = {c['gruppo']: _id('categoria', c['codice']) for c in dati['categorie']}
    op.bulk_insert(t_categorie, [dict(cfg_cat_id=categorie[c['gruppo']], cfg_cat_codice=c['codice'], cfg_cat_nome=c['nome'],
                                      cfg_cat_ordine=c['ordine'], cfg_cat_stato='attiva') for c in dati['categorie']])
    l = dati['listino']
    op.bulk_insert(t_listini, [dict(cfg_lis_id=listino, cfg_lis_codice=l['codice'], cfg_lis_nome=l['nome'],
                                    cfg_lis_valido_dal=date.fromisoformat(l['valido_dal']), cfg_lis_stato='pubblicato')])

    gruppi = dati['gruppi']
    incompatibili = [tuple(c) for c in dati['incompatibili']]
    prodotti, opzioni, valori, prezzi, regole = [], [], [], [], []
    for p in dati['prodotti']:
        prd = _id('prodotto', p['codice'])
        prodotti.append(dict(
            cfg_prd_id=prd, cfg_prd_cfg_cat_id=categorie[p['gruppo']], cfg_prd_codice=p['codice'], cfg_prd_nome=p['nome'],
            cfg_prd_descrizione=p['descrizione'], cfg_prd_unita_misura=p['unita'],
            cfg_prd_larghezza_min_mm=p['larghezza_min_mm'], cfg_prd_larghezza_max_mm=p['larghezza_max_mm'],
            cfg_prd_altezza_min_mm=p['altezza_min_mm'], cfg_prd_altezza_max_mm=p['altezza_max_mm'],
            cfg_prd_stato='attivo', cfg_prd_codice_esterno=p['codice_esterno'],
        ))
        # Il prezzo base c'è sempre (anche 0), così il listino vale per il prodotto.
        prezzi += _righe_prezzo(p['prezzo'], listino, prd, None)
        dove: dict[str, tuple[str, str, str]] = {}  # codice articolo → (opzione, valore, nome)
        cod = p['codice_esterno']
        vietati = {y for x, y in incompatibili if x == cod} | {x for x, y in incompatibili if y == cod}
        for v in p['varianti']:
            g = gruppi[v['gruppo']]
            opz = _id('opzione', p['codice'], g['codice'])
            # Proposto all'apertura: l'articolo standard del gruppo, se il prodotto lo ammette, o il primo ammesso.
            ammessi = [x for x in g['valori'] if x['codice_esterno'] not in vietati] or g['valori']
            primo = next((x for x in ammessi if x['codice_esterno'] == g.get('preferito')), ammessi[0])
            predefinito = _id('valore', p['codice'], g['codice'], primo['codice']) if v['obbligatoria'] else None
            opzioni.append(dict(
                cfg_opz_id=opz, cfg_opz_cfg_prd_id=prd, cfg_opz_codice=g['codice'], cfg_opz_nome=g['nome'],
                cfg_opz_tipo='scelta_multipla' if g['multipla'] else 'scelta_singola',
                cfg_opz_obbligatoria=v['obbligatoria'], cfg_opz_predefinito_cfg_val_id=predefinito, cfg_opz_ordine=g['ordine'],
                cfg_opz_stato='attiva', cfg_opz_passo=g['passo'], cfg_opz_visibile=True,
            ))
            for n, a in enumerate(g['valori']):
                val = _id('valore', p['codice'], g['codice'], a['codice'])
                valori.append(dict(cfg_val_id=val, cfg_val_cfg_opz_id=opz, cfg_val_codice=a['codice'], cfg_val_nome=a['nome'],
                                   cfg_val_descrizione=a['descrizione'], cfg_val_ordine=n, cfg_val_stato='attivo',
                                   cfg_val_codice_esterno=a['codice_esterno']))
                prezzi += _righe_prezzo(a['prezzo'], listino, prd, val)
                dove[a['codice_esterno']] = (g['codice'], a['codice'], a['nome'])
        # Incompatibilità del programma: con il prodotto stesso, o tra due varianti scelte insieme.
        multiple = {gruppi[v['gruppo']]['codice'] for v in p['varianti'] if gruppi[v['gruppo']]['multipla']}
        for a, b in incompatibili:
            if a == p['codice_esterno'] and b in dove:
                condizione, vietato, nome = {}, dove[b], p['nome']
            elif b == p['codice_esterno'] and a in dove:
                condizione, vietato, nome = {}, dove[a], p['nome']
            elif a in dove and b in dove and (dove[a][0] != dove[b][0] or dove[a][0] in multiple):
                condizione, vietato, nome = {dove[a][0]: dove[a][1]}, dove[b], dove[a][2]
            else:
                continue
            regole.append(dict(
                cfg_reg_id=_id('regola', p['codice'], a, b), cfg_reg_cfg_prd_id=prd, cfg_reg_tipo='incompatibilita',
                cfg_reg_condizione=condizione, cfg_reg_effetto={'vieta': {vietato[0]: [vietato[1]]}},
                cfg_reg_gravita='blocca', cfg_reg_stato='attiva',
                cfg_reg_messaggio=f"{vietato[2]} non è compatibile con {nome} (listino Tomellini)",
            ))

    for tabella, righe in ((t_prodotti, prodotti), (t_opzioni, opzioni), (t_valori, valori), (t_regole, regole)):
        for i in range(0, len(righe), BLOCCO):
            op.bulk_insert(tabella, righe[i:i + BLOCCO])
    for i in range(0, len(prezzi), BLOCCO):
        op.bulk_insert(t_prezzi, [{c: r.get(c) for c in colonne_prezzi} for r in prezzi[i:i + BLOCCO]])


def downgrade() -> None:
    # Niente downgrade: i dati non si cancellano (CLAUDE.md, regola zero 5).
    raise NotImplementedError("Le migrazioni non si annullano")
