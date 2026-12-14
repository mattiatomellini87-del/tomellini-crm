"""vetri da listino Leali Vetri: base 3+3 / argon / 3+3, nuovi vetri, nuovo listino LIS-2027-06

Revision ID: 0018
Revises: 0017
Create Date: 2026-12-14

Specifica 03, Allegato N (Mattia, 14/12/2026: "metti come vetro base il 33 camera 33" e "+57 €/m²").
Costi da fatture e offerte Leali Vetri (luglio-dicembre 2026); maggiorazione = (costo − 65,70) × 1,584.

Solo aggiunte e aggiornamenti di dati, per C77K, PVC, legno e acciaio:
- il valore DOPPIO diventa "Doppio stratificato 3+3 / argon / 3+3 basso emissivo" (stesso codice);
- il valore STRATIFICATO si archivia (ora è il vetro base); TRIPLO cambia solo nome;
- nuovi valori ACUSTICO, SICUREZZA, TRIPLO_SATINATO, TRIPLO_ACUSTICO;
- pesi del vetro per il controllo del peso delle ante (stima_peso delle regole);
- listino LIS-2027-06 in vigore dal 14/12/2026: copia di LIS-2027-05 con le tipologie +57 €/m² e i vetri nuovi.
LIS-2027-05 non cambia. Porta D77 e tagliafuoco invariati.
"""

import json
import uuid
from datetime import date
from decimal import Decimal

import sqlalchemy as sa
from alembic import op

revision = '0018'
down_revision = '0017'
branch_labels = None
depends_on = None

S = 'configuratore'
SPAZIO = uuid.UUID('6f1b8c55-3a3e-4f1c-9a43-0c77c0c77c00')
VECCHIO = 'LIS-2027-05'
NUOVO = 'LIS-2027-06'
PRODOTTI = ['ALU-C77K', 'PVC-VEKA76', 'LEG-78', 'ACC-EBE85']
AUMENTO_BASE = Decimal('57')  # (65,70 − 30) × 1,584: il vetro base costa di più

NOMI = {
    'DOPPIO': ('Doppio stratificato 3+3 / argon / 3+3 basso emissivo',
               'Vetrocamera con due lastre stratificate di sicurezza, compreso nel prezzo.'),
    'TRIPLO': ('Triplo 3+3 / 4 basso emissivo / 3+3', 'Tre lastre, le esterne stratificate, gas argon.'),
}
# codice, nome, descrizione, €/m² di maggiorazione, ordine
NUOVI = [
    ('ACUSTICO', 'Doppio acustico Silence 3+3 / 3+3', 'Stratificato acustico Silence, gas argon.', '18', 2),
    ('SICUREZZA', 'Doppio di sicurezza 5+5 / 6+4', 'Stratificati più spessi, pvb 0,76.', '49', 3),
    ('TRIPLO_SATINATO', 'Triplo con satinato Sandwhite', 'Lastra esterna satinata per la privacy.', '58', 5),
    ('TRIPLO_ACUSTICO', 'Triplo acustico Silence 4+4 / 4 / 6+6', 'Il più isolante dal rumore.', '102', 6),
]
PREZZO_TRIPLO = Decimal('42')
PESI = {'DOPPIO': 30, 'ACUSTICO': 30, 'SICUREZZA': 50, 'TRIPLO': 40, 'TRIPLO_SATINATO': 40, 'TRIPLO_ACUSTICO': 60}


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

    vetri = conn.execute(sa.text(
        f"SELECT o.cfg_opz_id, o.cfg_opz_cfg_prd_id, p.cfg_prd_codice FROM {S}.opzioni o "
        f"JOIN {S}.prodotti p ON p.cfg_prd_id = o.cfg_opz_cfg_prd_id "
        "WHERE o.cfg_opz_codice = 'VETRO' AND p.cfg_prd_codice = ANY(:p)"), {'p': PRODOTTI}).mappings().all()
    valori, prezzi_nuovi, prodotti = [], [], set()
    for v in vetri:
        codice, prd, opz = v['cfg_prd_codice'], v['cfg_opz_cfg_prd_id'], v['cfg_opz_id']
        prodotti.add(prd)
        for cod_val, (nome, descr) in NOMI.items():
            conn.execute(sa.text(
                f"UPDATE {S}.valori SET cfg_val_nome = :n, cfg_val_descrizione = :d, cfg_val_modificato_il = now() "
                "WHERE cfg_val_cfg_opz_id = :o AND cfg_val_codice = :c"), {'n': nome, 'd': descr, 'o': opz, 'c': cod_val})
        conn.execute(sa.text(
            f"UPDATE {S}.valori SET cfg_val_stato = 'archiviato', cfg_val_modificato_il = now() "
            "WHERE cfg_val_cfg_opz_id = :o AND cfg_val_codice = 'STRATIFICATO'"), {'o': opz})
        conn.execute(sa.text(
            f"UPDATE {S}.valori SET cfg_val_ordine = 4 WHERE cfg_val_cfg_opz_id = :o AND cfg_val_codice = 'TRIPLO'"),
            {'o': opz})
        conn.execute(sa.text(
            f"UPDATE {S}.valori SET cfg_val_ordine = 9 WHERE cfg_val_cfg_opz_id = :o AND cfg_val_codice = 'ALTRO'"),
            {'o': opz})
        for cod_val, nome, descr, importo, ordine in NUOVI:
            val = _id('valore', codice, 'VETRO', cod_val)
            valori.append(dict(cfg_val_id=val, cfg_val_cfg_opz_id=opz, cfg_val_codice=cod_val, cfg_val_nome=nome,
                               cfg_val_ordine=ordine, cfg_val_stato='attivo',
                               cfg_val_descrizione=f'{descr} Prezzo da fattura Leali Vetri.'))
            prezzi_nuovi.append(dict(
                cfg_prz_id=_id('prezzo', NUOVO, codice, 'VETRO', cod_val), cfg_prz_cfg_lis_id=nuovo,
                cfg_prz_cfg_prd_id=prd, cfg_prz_cfg_val_id=val, cfg_prz_tipo='mq', cfg_prz_importo=Decimal(importo),
                cfg_prz_larghezza_fino_mm=None, cfg_prz_altezza_fino_mm=None, cfg_prz_minimo_mq=None,
                cfg_prz_minimo_ml=None, cfg_prz_larghezza_da_mm=None,
            ))
    if valori:
        op.bulk_insert(_tabella('valori', *valori[0].keys()), valori)

    # Pesi dei vetri nelle regole del peso delle ante.
    for r in conn.execute(sa.text(
            f"SELECT cfg_reg_id, cfg_reg_effetto FROM {S}.regole WHERE cfg_reg_cfg_prd_id = ANY(:p) "
            "AND cfg_reg_effetto::text LIKE '%kg_mq_vetro%'"), {'p': list(prodotti)}).mappings():
        effetto = r['cfg_reg_effetto'] if isinstance(r['cfg_reg_effetto'], dict) else json.loads(r['cfg_reg_effetto'])
        effetto['stima_peso']['kg_mq_vetro'].update(PESI)
        conn.execute(sa.text(f"UPDATE {S}.regole SET cfg_reg_effetto = CAST(:e AS jsonb), "
                             "cfg_reg_modificato_il = now() WHERE cfg_reg_id = :i"),
                     {'e': json.dumps(effetto), 'i': r['cfg_reg_id']})

    # Listino LIS-2027-06.
    op.bulk_insert(_tabella('listini', 'cfg_lis_id', 'cfg_lis_codice', 'cfg_lis_nome', 'cfg_lis_valido_dal',
                            'cfg_lis_valido_al', 'cfg_lis_stato'), [dict(
        cfg_lis_id=nuovo, cfg_lis_codice=NUOVO,
        cfg_lis_nome='Listino con vetri Leali Vetri e vetro base 3+3 / 3+3 (14/12/2026)',
        cfg_lis_valido_dal=date(2026, 12, 14), cfg_lis_valido_al=None, cfg_lis_stato='pubblicato',
    )])
    colonne = ['cfg_prz_cfg_prd_id', 'cfg_prz_cfg_val_id', 'cfg_prz_tipo', 'cfg_prz_importo',
               'cfg_prz_larghezza_fino_mm', 'cfg_prz_altezza_fino_mm', 'cfg_prz_minimo_mq', 'cfg_prz_minimo_ml',
               'cfg_prz_larghezza_da_mm']
    copiati = []
    for z in conn.execute(sa.text(
            f"SELECT z.*, o.cfg_opz_codice, v.cfg_val_codice FROM {S}.prezzi z "
            f"LEFT JOIN {S}.valori v ON v.cfg_val_id = z.cfg_prz_cfg_val_id "
            f"LEFT JOIN {S}.opzioni o ON o.cfg_opz_id = v.cfg_val_cfg_opz_id "
            "WHERE z.cfg_prz_cfg_lis_id = :l"), {'l': vecchio}).mappings():
        riga = {c: z[c] for c in colonne}
        if z['cfg_prz_cfg_prd_id'] in prodotti:
            if z['cfg_opz_codice'] == 'TIPOLOGIA' and z['cfg_prz_tipo'] == 'mq':
                riga['cfg_prz_importo'] = z['cfg_prz_importo'] + AUMENTO_BASE
            elif (z['cfg_opz_codice'], z['cfg_val_codice']) == ('VETRO', 'TRIPLO'):
                riga['cfg_prz_importo'] = PREZZO_TRIPLO
        riga['cfg_prz_id'] = _id('prezzo', NUOVO, str(z['cfg_prz_id']))
        riga['cfg_prz_cfg_lis_id'] = nuovo
        copiati.append(riga)
    copiati += prezzi_nuovi
    op.bulk_insert(_tabella('prezzi', *copiati[0].keys()), copiati)


def downgrade() -> None:
    # Niente downgrade: i dati non si cancellano (CLAUDE.md, regola zero 5).
    raise NotImplementedError("Le migrazioni non si annullano")
