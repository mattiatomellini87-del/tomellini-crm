"""finestra ad arco: opzioni FORMA e FRECCIA_ARCO, regole R11-R15, maggiorazione nel listino

Revision ID: 0004
Revises: 0003
Create Date: 2026-12-07

Specifica 03, Allegato D (revisione 2, approvata da Mattia il 07/12/2026).
Solo inserimenti: nessuna colonna nuova, nessun dato esistente cambia.
La maggiorazione per l'arco (+50% della fornitura) è una STIMA approvata da Mattia.
"""

import uuid
from decimal import Decimal

import sqlalchemy as sa
from alembic import op

revision = '0004'
down_revision = '0003'
branch_labels = None
depends_on = None

S = 'configuratore'
SPAZIO = uuid.UUID('6f1b8c55-3a3e-4f1c-9a43-0c77c0c77c00')
PRODOTTO = 'ALU-C77K'
LISTINO = 'LIS-2027-01'


def _id(*parti: str) -> uuid.UUID:
    return uuid.uuid5(SPAZIO, '/'.join(parti))


ARCHI = ['ARCO_TUTTO_SESTO', 'ARCO_RIBASSATO']

# codice, nome, tipo, predefinito, ordine, aiuto
OPZIONI = [
    ('FORMA', 'Forma', 'scelta_singola', 'RETTANGOLARE', 2, None),
    ('FRECCIA_ARCO', "Freccia dell'arco (mm)", 'numero', None, 2,
     "Altezza dell'arco, dalla linea dove parte al punto più alto. Da 100 mm a metà della larghezza."),
]

VALORI_FORMA = [
    ('RETTANGOLARE', 'Rettangolare', None),
    ('ARCO_TUTTO_SESTO', 'Arco a tutto sesto', "Semicerchio: l'arco è alto metà della larghezza."),
    ('ARCO_RIBASSATO', 'Arco ribassato', "Arco più basso del semicerchio: scrivi la freccia in mm."),
]

REGOLE = [
    ('R11', 'limite_misura', {'FORMA': 'ARCO_RIBASSATO', 'FRECCIA_ARCO': {'<': 100}}, {}, 'blocca',
     "La freccia dell'arco va da 100 mm a metà della larghezza"),
    ('R11B', 'limite_misura', {'FORMA': 'ARCO_RIBASSATO', 'arco_margine_larghezza_mm': {'<': 0}}, {}, 'blocca',
     "La freccia dell'arco va da 100 mm a metà della larghezza"),
    ('R11C', 'obbligo', {'FORMA': 'ARCO_RIBASSATO'}, {'obbligatorie': ['FRECCIA_ARCO']}, 'blocca',
     "Per l'arco ribassato scrivi la freccia dell'arco"),
    ('R12', 'limite_misura', {'FORMA': ARCHI, 'arco_margine_altezza_mm': {'<=': 0}}, {}, 'blocca',
     "L'arco è più alto della parte che lo contiene: aumenta l'altezza"),
    ('R13', 'incompatibilita', {'FORMA': ARCHI, 'arco_sulle_ante': 1, 'ante_ribalta': {'>': 0}}, {}, 'blocca',
     "Un'anta ad arco si apre solo a battente: scegli battente o aggiungi un sopraluce fisso ad arco"),
    ('R14', 'incompatibilita', {'FORMA': ARCHI, 'SOPRALUCE': 'SOPRALUCE_VASISTAS'}, {}, 'blocca',
     'Il sopraluce ad arco può essere solo fisso'),
    ('R15', 'limite_misura', {'FORMA': ARCHI, 'larghezza_mm': {'>': 2000}}, {}, 'fuori_standard',
     "Arco oltre 2.000 mm: serve la validazione dell'Ufficio"),
]

PREZZI = [
    ('FORMA', 'ARCO_TUTTO_SESTO', 'maggiorazione_percentuale', '50'),
    ('FORMA', 'ARCO_RIBASSATO', 'maggiorazione_percentuale', '50'),
]


def _tabella(nome: str, *colonne: str) -> sa.Table:
    return sa.table(nome, *(sa.column(c) for c in colonne), schema=S)


def upgrade() -> None:
    prodotto = _id('prodotto', PRODOTTO)
    op.bulk_insert(
        _tabella('opzioni', 'cfg_opz_id', 'cfg_opz_cfg_prd_id', 'cfg_opz_codice', 'cfg_opz_nome', 'cfg_opz_tipo',
                 'cfg_opz_obbligatoria', 'cfg_opz_predefinito_cfg_val_id', 'cfg_opz_ordine', 'cfg_opz_stato',
                 'cfg_opz_passo', 'cfg_opz_visibile', 'cfg_opz_aiuto'),
        [
            dict(cfg_opz_id=_id('opzione', codice), cfg_opz_cfg_prd_id=prodotto, cfg_opz_codice=codice,
                 cfg_opz_nome=nome, cfg_opz_tipo=tipo, cfg_opz_obbligatoria=False,
                 cfg_opz_predefinito_cfg_val_id=_id('valore', codice, predefinito) if predefinito else None,
                 cfg_opz_ordine=ordine, cfg_opz_stato='attiva', cfg_opz_passo='misure', cfg_opz_visibile=True,
                 cfg_opz_aiuto=aiuto)
            for codice, nome, tipo, predefinito, ordine, aiuto in OPZIONI
        ],
    )
    op.bulk_insert(
        _tabella('valori', 'cfg_val_id', 'cfg_val_cfg_opz_id', 'cfg_val_codice', 'cfg_val_nome', 'cfg_val_ordine',
                 'cfg_val_stato', 'cfg_val_descrizione'),
        [
            dict(cfg_val_id=_id('valore', 'FORMA', codice), cfg_val_cfg_opz_id=_id('opzione', 'FORMA'),
                 cfg_val_codice=codice, cfg_val_nome=nome, cfg_val_ordine=ordine, cfg_val_stato='attivo',
                 cfg_val_descrizione=descrizione)
            for ordine, (codice, nome, descrizione) in enumerate(VALORI_FORMA, start=1)
        ],
    )
    tabella_regole = sa.table(
        'regole', sa.column('cfg_reg_id'), sa.column('cfg_reg_cfg_prd_id'), sa.column('cfg_reg_tipo'),
        sa.column('cfg_reg_condizione', sa.JSON), sa.column('cfg_reg_effetto', sa.JSON),
        sa.column('cfg_reg_gravita'), sa.column('cfg_reg_messaggio'), sa.column('cfg_reg_stato'), schema=S,
    )
    op.bulk_insert(tabella_regole, [
        dict(cfg_reg_id=_id('regola', codice), cfg_reg_cfg_prd_id=prodotto, cfg_reg_tipo=tipo,
             cfg_reg_condizione=condizione, cfg_reg_effetto=effetto, cfg_reg_gravita=gravita,
             cfg_reg_messaggio=messaggio, cfg_reg_stato='attiva')
        for codice, tipo, condizione, effetto, gravita, messaggio in REGOLE
    ])
    op.bulk_insert(
        _tabella('prezzi', 'cfg_prz_id', 'cfg_prz_cfg_lis_id', 'cfg_prz_cfg_prd_id', 'cfg_prz_cfg_val_id',
                 'cfg_prz_tipo', 'cfg_prz_importo'),
        [
            dict(cfg_prz_id=_id('prezzo', LISTINO, opzione, valore), cfg_prz_cfg_lis_id=_id('listino', LISTINO),
                 cfg_prz_cfg_prd_id=prodotto, cfg_prz_cfg_val_id=_id('valore', opzione, valore), cfg_prz_tipo=tipo,
                 cfg_prz_importo=Decimal(importo))
            for opzione, valore, tipo, importo in PREZZI
        ],
    )


def downgrade() -> None:
    # Niente downgrade: i dati non si cancellano (CLAUDE.md, regola zero 5).
    raise NotImplementedError("Le migrazioni non si annullano")
