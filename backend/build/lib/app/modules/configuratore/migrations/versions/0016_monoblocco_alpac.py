"""monoblocco con cassonetto Alpac Fix New, posa Alpac a scelta, nuovo listino LIS-2027-04

Revision ID: 0016
Revises: 0015
Create Date: 2026-12-14

Specifica 03, Allegato L (approvato da Mattia il 14/12/2026). Prezzi dalla fattura Alpac 901/1 del 28/02/2026
(costo × 1,10 spese generali × 1,20 utile), senza la tapparella che è già nella sua voce.

Solo aggiunte, per ogni serramento con il cassonetto (C77K, PVC, legno, acciaio):
- valore MONOBLOCCO nell'opzione CASSONETTO;
- opzione POSA_MONOBLOCCO (Montaggio Tomellini / Posa Alpac), solo con il monoblocco;
- regole R32 (monoblocco senza tapparella, blocca), R33 (posa Alpac senza monoblocco, blocca),
  R34 (monoblocco oltre 1.600 mm di altezza, avviso);
- listino LIS-2027-04 in vigore dal 14/12/2026: copia di LIS-2027-03 più monoblocco e posa Alpac.
  LIS-2027-03 non cambia.
"""

import uuid
from datetime import date
from decimal import Decimal

import sqlalchemy as sa
from alembic import op

revision = '0016'
down_revision = '0015'
branch_labels = None
depends_on = None

S = 'configuratore'
SPAZIO = uuid.UUID('6f1b8c55-3a3e-4f1c-9a43-0c77c0c77c00')
VECCHIO = 'LIS-2027-03'
NUOVO = 'LIS-2027-04'
MONOBLOCCO_PEZZO = Decimal('335')  # 253,51 € × 1,32
MONOBLOCCO_METRO = Decimal('130')  # 98,84 €/m × 1,32, minimo 1 m
POSA_ALPAC = Decimal('226')  # (153,37 + 18,72) € × 1,32
AIUTO_POSA = "Il monoblocco lo montiamo noi oppure lo posa Alpac in cantiere."


def _id(*parti: str) -> uuid.UUID:
    return uuid.uuid5(SPAZIO, '/'.join(parti))


def _tabella(nome: str, *colonne: str) -> sa.Table:
    return sa.table(nome, *(sa.column(c) for c in colonne), schema=S)


def upgrade() -> None:
    conn = op.get_bind()
    vecchio = conn.execute(sa.text(f"SELECT cfg_lis_id FROM {S}.listini WHERE cfg_lis_codice = :c"),
                           {'c': VECCHIO}).scalar()
    if vecchio is None:
        return  # database senza i dati iniziali (es. prove)
    nuovo = _id('listino', NUOVO)

    t_opzioni = _tabella('opzioni', 'cfg_opz_id', 'cfg_opz_cfg_prd_id', 'cfg_opz_codice', 'cfg_opz_nome',
                         'cfg_opz_tipo', 'cfg_opz_obbligatoria', 'cfg_opz_predefinito_cfg_val_id', 'cfg_opz_ordine',
                         'cfg_opz_stato', 'cfg_opz_passo', 'cfg_opz_visibile', 'cfg_opz_aiuto')
    t_valori = _tabella('valori', 'cfg_val_id', 'cfg_val_cfg_opz_id', 'cfg_val_codice', 'cfg_val_nome',
                        'cfg_val_ordine', 'cfg_val_stato', 'cfg_val_descrizione')
    t_regole = sa.table('regole', sa.column('cfg_reg_id'), sa.column('cfg_reg_cfg_prd_id'),
                        sa.column('cfg_reg_tipo'), sa.column('cfg_reg_condizione', sa.JSON),
                        sa.column('cfg_reg_effetto', sa.JSON), sa.column('cfg_reg_gravita'),
                        sa.column('cfg_reg_messaggio'), sa.column('cfg_reg_stato'), schema=S)

    cassonetti = conn.execute(sa.text(
        f"SELECT o.cfg_opz_id, o.cfg_opz_cfg_prd_id, p.cfg_prd_codice FROM {S}.opzioni o "
        f"JOIN {S}.prodotti p ON p.cfg_prd_id = o.cfg_opz_cfg_prd_id "
        "WHERE o.cfg_opz_codice = 'CASSONETTO' AND o.cfg_opz_stato = 'attiva'")).mappings().all()
    opzioni, valori, regole, prezzi = [], [], [], []
    for c in cassonetti:
        codice, prd = c['cfg_prd_codice'], c['cfg_opz_cfg_prd_id']
        mono = _id('valore', codice, 'CASSONETTO', 'MONOBLOCCO')
        posa = _id('opzione', codice, 'POSA_MONOBLOCCO')
        nostra = _id('valore', codice, 'POSA_MONOBLOCCO', 'NOSTRA')
        alpac = _id('valore', codice, 'POSA_MONOBLOCCO', 'ALPAC')
        valori.append(dict(
            cfg_val_id=mono, cfg_val_cfg_opz_id=c['cfg_opz_id'], cfg_val_codice='MONOBLOCCO',
            cfg_val_nome='Monoblocco con cassonetto Alpac', cfg_val_ordine=3, cfg_val_stato='attivo',
            cfg_val_descrizione='Alpac Fix New con guide isolate, sottobancale e celino, da intonacare. '
                                'Tapparella a parte. Prezzo da fattura del fornitore.',
        ))
        opzioni.append(dict(
            cfg_opz_id=posa, cfg_opz_cfg_prd_id=prd, cfg_opz_codice='POSA_MONOBLOCCO',
            cfg_opz_nome='Posa del monoblocco', cfg_opz_tipo='scelta_singola', cfg_opz_obbligatoria=False,
            cfg_opz_predefinito_cfg_val_id=nostra, cfg_opz_ordine=23, cfg_opz_stato='attiva',
            cfg_opz_passo='vetri_accessori', cfg_opz_visibile=True, cfg_opz_aiuto=AIUTO_POSA,
        ))
        valori += [
            dict(cfg_val_id=nostra, cfg_val_cfg_opz_id=posa, cfg_val_codice='NOSTRA',
                 cfg_val_nome='Montaggio Tomellini', cfg_val_ordine=1, cfg_val_stato='attivo',
                 cfg_val_descrizione='Lo montano le nostre squadre insieme al serramento.'),
            dict(cfg_val_id=alpac, cfg_val_cfg_opz_id=posa, cfg_val_codice='ALPAC', cfg_val_nome='Posa Alpac',
                 cfg_val_ordine=2, cfg_val_stato='attivo',
                 cfg_val_descrizione='Posa e materiali di posa di Alpac. Prezzo da fattura del fornitore.'),
        ]
        regole += [
            dict(cfg_reg_id=_id('regola', codice, 'R32'), cfg_reg_cfg_prd_id=prd, cfg_reg_tipo='incompatibilita',
                 cfg_reg_condizione={'CASSONETTO': 'MONOBLOCCO', 'TAPPARELLA': ['NESSUNA', None]},
                 cfg_reg_effetto={}, cfg_reg_gravita='blocca',
                 cfg_reg_messaggio='Il monoblocco con cassonetto si sceglie solo con la tapparella',
                 cfg_reg_stato='attiva'),
            dict(cfg_reg_id=_id('regola', codice, 'R33'), cfg_reg_cfg_prd_id=prd, cfg_reg_tipo='incompatibilita',
                 cfg_reg_condizione={'POSA_MONOBLOCCO': 'ALPAC', 'CASSONETTO': ['NESSUNO', 'LEGNO', None]},
                 cfg_reg_effetto={}, cfg_reg_gravita='blocca',
                 cfg_reg_messaggio='La posa Alpac si sceglie solo con il monoblocco', cfg_reg_stato='attiva'),
            dict(cfg_reg_id=_id('regola', codice, 'R34'), cfg_reg_cfg_prd_id=prd, cfg_reg_tipo='incompatibilita',
                 cfg_reg_condizione={'CASSONETTO': 'MONOBLOCCO', 'altezza_mm': {'>': 1600}},
                 cfg_reg_effetto={}, cfg_reg_gravita='avviso',
                 cfg_reg_messaggio='Monoblocco oltre 1.600 mm di altezza: prezzo da verificare con Alpac',
                 cfg_reg_stato='attiva'),
        ]
        riga = dict(cfg_prz_cfg_lis_id=nuovo, cfg_prz_cfg_prd_id=prd, cfg_prz_larghezza_fino_mm=None,
                    cfg_prz_altezza_fino_mm=None, cfg_prz_minimo_mq=None, cfg_prz_larghezza_da_mm=None)
        prezzi += [
            dict(riga, cfg_prz_id=_id('prezzo', NUOVO, codice, 'MONOBLOCCO', 'pezzo'), cfg_prz_cfg_val_id=mono,
                 cfg_prz_tipo='pezzo', cfg_prz_importo=MONOBLOCCO_PEZZO, cfg_prz_minimo_ml=None),
            dict(riga, cfg_prz_id=_id('prezzo', NUOVO, codice, 'MONOBLOCCO', 'metro'), cfg_prz_cfg_val_id=mono,
                 cfg_prz_tipo='ml_larghezza', cfg_prz_importo=MONOBLOCCO_METRO, cfg_prz_minimo_ml=Decimal('1')),
            dict(riga, cfg_prz_id=_id('prezzo', NUOVO, codice, 'POSA_MONOBLOCCO', 'ALPAC'), cfg_prz_cfg_val_id=alpac,
                 cfg_prz_tipo='pezzo', cfg_prz_importo=POSA_ALPAC, cfg_prz_minimo_ml=None),
        ]
    if opzioni:
        op.bulk_insert(t_opzioni, opzioni)
        op.bulk_insert(t_valori, valori)
        op.bulk_insert(t_regole, regole)

    # Listino LIS-2027-04: copia di LIS-2027-03 più monoblocco e posa Alpac.
    op.bulk_insert(_tabella('listini', 'cfg_lis_id', 'cfg_lis_codice', 'cfg_lis_nome', 'cfg_lis_valido_dal',
                            'cfg_lis_valido_al', 'cfg_lis_stato'), [dict(
        cfg_lis_id=nuovo, cfg_lis_codice=NUOVO,
        cfg_lis_nome='Listino con monoblocco Alpac (fattura Alpac 901/1 del 28/02/2026, 14/12/2026)',
        cfg_lis_valido_dal=date(2026, 12, 14), cfg_lis_valido_al=None, cfg_lis_stato='pubblicato',
    )])
    colonne = ['cfg_prz_cfg_prd_id', 'cfg_prz_cfg_val_id', 'cfg_prz_tipo', 'cfg_prz_importo',
               'cfg_prz_larghezza_fino_mm', 'cfg_prz_altezza_fino_mm', 'cfg_prz_minimo_mq', 'cfg_prz_minimo_ml',
               'cfg_prz_larghezza_da_mm']
    copiati = []
    for z in conn.execute(sa.text(f"SELECT * FROM {S}.prezzi WHERE cfg_prz_cfg_lis_id = :l"),
                          {'l': vecchio}).mappings():
        riga = {c: z[c] for c in colonne}
        riga['cfg_prz_id'] = _id('prezzo', NUOVO, str(z['cfg_prz_id']))
        riga['cfg_prz_cfg_lis_id'] = nuovo
        copiati.append(riga)
    copiati += prezzi
    op.bulk_insert(_tabella('prezzi', *copiati[0].keys()), copiati)


def downgrade() -> None:
    # Niente downgrade: i dati non si cancellano (CLAUDE.md, regola zero 5).
    raise NotImplementedError("Le migrazioni non si annullano")
