"""veneziana interna 25 mm, prezzi delle tapparelle da fattura, nuovo listino LIS-2027-03

Revision ID: 0015
Revises: 0014
Create Date: 2026-12-14

Specifica 03, Allegato K (approvato da Mattia il 14/12/2026). Prezzi = costo netto delle fatture del fornitore
(V04847 del 30/10/2026 e V05398 del 30/11/2026) × 1,10 spese generali × 1,20 utile, sola fornitura.

Solo aggiunte:
- colonna cfg_prz_larghezza_da_mm: la riga di prezzo vale solo oltre questa larghezza (rinforzo del PVC);
- valore VENEZIANA_25 nell'opzione ACCESSORI di ogni serramento che la ha;
- regola R31 (blocca): niente veneziana sulle forme ad arco e a trapezio;
- listino LIS-2027-03 in vigore dal 14/12/2026: copia di LIS-2027-02 con i prezzi nuovi delle tapparelle,
  il rinforzo del PVC e la veneziana. LIS-2027-02 non cambia.
Aggiornamenti: solo il testo di descrizione delle tapparelle.
"""

import uuid
from datetime import date
from decimal import Decimal

import sqlalchemy as sa
from alembic import op

revision = '0015'
down_revision = '0014'
branch_labels = None
depends_on = None

S = 'configuratore'
SPAZIO = uuid.UUID('6f1b8c55-3a3e-4f1c-9a43-0c77c0c77c00')
VECCHIO = 'LIS-2027-02'
NUOVO = 'LIS-2027-03'

VENEZIANA = 'VENEZIANA_25'
PREZZO_VENEZIANA = ('mq', Decimal('37'), Decimal('1.0'))  # 28,35 €/m² × 1,32, minimo 1 m² (STIMA)
# (opzione, valore) → nuovo importo €/m² (il minimo resta quello di prima, 1,7 m²)
PREZZI_TAPPARELLE = {
    ('TAPPARELLA', 'SERA_ALLUMINIO'): Decimal('44'),  # 33,60 × 1,32
    ('TAPPARELLA', 'SERA_PVC'): Decimal('37'),  # 27,85 × 1,32
}
RINFORZO = (Decimal('5'), Decimal('1.7'), 1500)  # +3,58 × 1,32 €/m² oltre 1.500 mm di larghezza
TESTI = {
    ('TAPPARELLA', 'SERA_ALLUMINIO'): 'Stecche in alluminio con schiuma isolante. Prezzo da fattura del fornitore.',
    ('TAPPARELLA', 'SERA_PVC'): 'Stecche in PVC, leggere ed economiche. Oltre 1.500 mm di larghezza si aggiunge '
                                'il rinforzo. Prezzo da fattura del fornitore.',
}
FORME_SPECIALI = ['ARCO_TUTTO_SESTO', 'ARCO_RIBASSATO', 'TRAPEZIO']


def _id(*parti: str) -> uuid.UUID:
    return uuid.uuid5(SPAZIO, '/'.join(parti))


def _tabella(nome: str, *colonne: str) -> sa.Table:
    return sa.table(nome, *(sa.column(c) for c in colonne), schema=S)


def upgrade() -> None:
    op.add_column('prezzi', sa.Column('cfg_prz_larghezza_da_mm', sa.Integer()), schema=S)
    conn = op.get_bind()
    vecchio = conn.execute(sa.text(f"SELECT cfg_lis_id FROM {S}.listini WHERE cfg_lis_codice = :c"),
                           {'c': VECCHIO}).scalar()
    if vecchio is None:
        return  # database senza i dati iniziali (es. prove)

    # 1. Veneziana negli Accessori.
    accessori = conn.execute(sa.text(
        f"SELECT o.cfg_opz_id, o.cfg_opz_cfg_prd_id, p.cfg_prd_codice, "
        f"(SELECT coalesce(max(v.cfg_val_ordine), 0) FROM {S}.valori v WHERE v.cfg_val_cfg_opz_id = o.cfg_opz_id) "
        f"AS ordine FROM {S}.opzioni o JOIN {S}.prodotti p ON p.cfg_prd_id = o.cfg_opz_cfg_prd_id "
        "WHERE o.cfg_opz_codice = 'ACCESSORI' AND o.cfg_opz_stato = 'attiva'")).mappings().all()
    valori, nuovi_prezzi = [], []
    nuovo = _id('listino', NUOVO)
    for a in accessori:
        val = _id('valore', a['cfg_prd_codice'], 'ACCESSORI', VENEZIANA)
        valori.append(dict(
            cfg_val_id=val, cfg_val_cfg_opz_id=a['cfg_opz_id'], cfg_val_codice=VENEZIANA,
            cfg_val_nome='Tenda alla veneziana interna 25 mm', cfg_val_ordine=a['ordine'] + 1, cfg_val_stato='attivo',
            cfg_val_descrizione='Lamelle in alluminio da 25 mm, all\'interno della finestra, colore standard. '
                                'Prezzo da fattura del fornitore.',
        ))
        nuovi_prezzi.append(dict(
            cfg_prz_id=_id('prezzo', NUOVO, str(val)), cfg_prz_cfg_lis_id=nuovo,
            cfg_prz_cfg_prd_id=a['cfg_opz_cfg_prd_id'], cfg_prz_cfg_val_id=val, cfg_prz_tipo=PREZZO_VENEZIANA[0],
            cfg_prz_importo=PREZZO_VENEZIANA[1], cfg_prz_larghezza_fino_mm=None, cfg_prz_altezza_fino_mm=None,
            cfg_prz_minimo_mq=PREZZO_VENEZIANA[2], cfg_prz_minimo_ml=None, cfg_prz_larghezza_da_mm=None,
        ))
    if valori:
        op.bulk_insert(_tabella('valori', *valori[0].keys()), valori)

    # 2. Regola R31 sui prodotti con la forma speciale.
    t_regole = sa.table('regole', sa.column('cfg_reg_id'), sa.column('cfg_reg_cfg_prd_id'),
                        sa.column('cfg_reg_tipo'), sa.column('cfg_reg_condizione', sa.JSON),
                        sa.column('cfg_reg_effetto', sa.JSON), sa.column('cfg_reg_gravita'),
                        sa.column('cfg_reg_messaggio'), sa.column('cfg_reg_stato'), schema=S)
    con_forma = conn.execute(sa.text(
        f"SELECT o.cfg_opz_cfg_prd_id, p.cfg_prd_codice FROM {S}.opzioni o "
        f"JOIN {S}.prodotti p ON p.cfg_prd_id = o.cfg_opz_cfg_prd_id "
        "WHERE o.cfg_opz_codice = 'FORMA' AND o.cfg_opz_cfg_prd_id IN "
        f"(SELECT cfg_opz_cfg_prd_id FROM {S}.opzioni WHERE cfg_opz_codice = 'ACCESSORI')")).mappings().all()
    if con_forma:
        op.bulk_insert(t_regole, [
            dict(cfg_reg_id=_id('regola', r['cfg_prd_codice'], 'R31'), cfg_reg_cfg_prd_id=r['cfg_opz_cfg_prd_id'],
                 cfg_reg_tipo='incompatibilita',
                 cfg_reg_condizione={'FORMA': FORME_SPECIALI, 'ACCESSORI': {'contiene': VENEZIANA}},
                 cfg_reg_effetto={}, cfg_reg_gravita='blocca',
                 cfg_reg_messaggio='La tenda alla veneziana si monta solo sulle finestre rettangolari',
                 cfg_reg_stato='attiva')
            for r in con_forma
        ])

    # 3. Listino LIS-2027-03: copia di LIS-2027-02 con i prezzi nuovi delle tapparelle, rinforzo e veneziana.
    op.bulk_insert(_tabella('listini', 'cfg_lis_id', 'cfg_lis_codice', 'cfg_lis_nome', 'cfg_lis_valido_dal',
                            'cfg_lis_valido_al', 'cfg_lis_stato'), [dict(
        cfg_lis_id=nuovo, cfg_lis_codice=NUOVO,
        cfg_lis_nome='Listino con tapparelle e veneziane da fattura (fatture V04847 e V05398, 14/12/2026)',
        cfg_lis_valido_dal=date(2026, 12, 14), cfg_lis_valido_al=None, cfg_lis_stato='pubblicato',
    )])
    colonne = ['cfg_prz_cfg_prd_id', 'cfg_prz_cfg_val_id', 'cfg_prz_tipo', 'cfg_prz_importo',
               'cfg_prz_larghezza_fino_mm', 'cfg_prz_altezza_fino_mm', 'cfg_prz_minimo_mq', 'cfg_prz_minimo_ml']
    righe = conn.execute(sa.text(
        f"SELECT z.*, o.cfg_opz_codice, v.cfg_val_codice FROM {S}.prezzi z "
        f"LEFT JOIN {S}.valori v ON v.cfg_val_id = z.cfg_prz_cfg_val_id "
        f"LEFT JOIN {S}.opzioni o ON o.cfg_opz_id = v.cfg_val_cfg_opz_id "
        "WHERE z.cfg_prz_cfg_lis_id = :l"), {'l': vecchio}).mappings().all()
    copiati = []
    for z in righe:
        riga = {c: z[c] for c in colonne}
        riga['cfg_prz_larghezza_da_mm'] = None
        chiave = (z['cfg_opz_codice'], z['cfg_val_codice'])
        if chiave in PREZZI_TAPPARELLE:
            riga['cfg_prz_importo'] = PREZZI_TAPPARELLE[chiave]
        riga['cfg_prz_id'] = _id('prezzo', NUOVO, str(z['cfg_prz_id']))
        riga['cfg_prz_cfg_lis_id'] = nuovo
        copiati.append(riga)
        if chiave == ('TAPPARELLA', 'SERA_PVC'):
            copiati.append(dict(
                cfg_prz_id=_id('prezzo', NUOVO, 'rinforzo', str(z['cfg_prz_cfg_val_id'])),
                cfg_prz_cfg_lis_id=nuovo, cfg_prz_cfg_prd_id=z['cfg_prz_cfg_prd_id'],
                cfg_prz_cfg_val_id=z['cfg_prz_cfg_val_id'], cfg_prz_tipo='mq', cfg_prz_importo=RINFORZO[0],
                cfg_prz_larghezza_fino_mm=None, cfg_prz_altezza_fino_mm=None, cfg_prz_minimo_mq=RINFORZO[1],
                cfg_prz_minimo_ml=None, cfg_prz_larghezza_da_mm=RINFORZO[2],
            ))
    copiati.extend(nuovi_prezzi)
    op.bulk_insert(_tabella('prezzi', *copiati[0].keys()), copiati)

    # 4. Testi delle tapparelle.
    for (cod_opz, cod_val), testo in TESTI.items():
        conn.execute(sa.text(
            f"UPDATE {S}.valori SET cfg_val_descrizione = :t, cfg_val_modificato_il = now() "
            f"WHERE cfg_val_codice = :v AND cfg_val_cfg_opz_id IN "
            f"(SELECT cfg_opz_id FROM {S}.opzioni WHERE cfg_opz_codice = :o)"),
            {'t': testo, 'v': cod_val, 'o': cod_opz})


def downgrade() -> None:
    # Niente downgrade: i dati non si cancellano (CLAUDE.md, regola zero 5).
    raise NotImplementedError("Le migrazioni non si annullano")
