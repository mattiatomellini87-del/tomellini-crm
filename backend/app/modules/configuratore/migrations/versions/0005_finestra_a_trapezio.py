"""finestra a trapezio: valore TRAPEZIO, opzioni LATO_ALTO e ALTEZZA_MINORE, regole R16-R21, maggiorazione

Revision ID: 0005
Revises: 0004
Create Date: 2026-12-07

Specifica 03, Allegato E (revisione 3, approvata da Mattia il 07/12/2026).
Solo inserimenti: nessuna colonna nuova, nessun dato esistente cambia.
La maggiorazione per il trapezio (+30% della fornitura) è una STIMA approvata da Mattia.
"""

import uuid
from decimal import Decimal

import sqlalchemy as sa
from alembic import op

revision = '0005'
down_revision = '0004'
branch_labels = None
depends_on = None

S = 'configuratore'
SPAZIO = uuid.UUID('6f1b8c55-3a3e-4f1c-9a43-0c77c0c77c00')
PRODOTTO = 'ALU-C77K'
LISTINO = 'LIS-2027-01'


def _id(*parti: str) -> uuid.UUID:
    return uuid.uuid5(SPAZIO, '/'.join(parti))


# codice, nome, tipo, ordine, aiuto
OPZIONI = [
    ('LATO_ALTO', 'Lato più alto', 'scelta_singola', 3, 'Da che parte la finestra è più alta, vista dall\'interno.'),
    ('ALTEZZA_MINORE', 'Altezza del lato più basso (mm)', 'numero', 3,
     "L'altezza della finestra è quella del lato più alto. Il lato più basso va da 300 mm all'altezza totale."),
]

# opzione, codice, nome, ordine, descrizione
VALORI = [
    ('FORMA', 'TRAPEZIO', 'Trapezio', 4, 'Lato alto inclinato, per esempio sotto la falda del tetto.'),
    ('LATO_ALTO', 'SINISTRA', 'Più alta a sinistra', 1, None),
    ('LATO_ALTO', 'DESTRA', 'Più alta a destra', 2, None),
]

REGOLE = [
    ('R16', 'obbligo', {'FORMA': 'TRAPEZIO'}, {'obbligatorie': ['LATO_ALTO', 'ALTEZZA_MINORE']}, 'blocca',
     "Per il trapezio indica il lato più alto e l'altezza del lato più basso"),
    ('R17', 'limite_misura', {'FORMA': 'TRAPEZIO', 'ALTEZZA_MINORE': {'<': 300}}, {}, 'blocca',
     "L'altezza del lato più basso va da 300 mm all'altezza totale"),
    ('R17B', 'limite_misura', {'FORMA': 'TRAPEZIO', 'trapezio_dislivello_mm': {'<=': 0}}, {}, 'blocca',
     "L'altezza del lato più basso va da 300 mm all'altezza totale"),
    ('R18', 'limite_misura', {'FORMA': 'TRAPEZIO', 'trapezio_margine_sopraluce_mm': {'<=': 0}}, {}, 'blocca',
     "L'inclinazione è più alta del sopraluce: aumenta il sopraluce"),
    ('R19', 'incompatibilita', {'FORMA': 'TRAPEZIO', 'trapezio_sulle_ante': 1, 'ante_ribalta': {'>': 0}}, {},
     'blocca', "Un'anta a trapezio si apre solo a battente: scegli battente o aggiungi un sopraluce fisso a trapezio"),
    ('R20', 'incompatibilita', {'FORMA': 'TRAPEZIO', 'SOPRALUCE': 'SOPRALUCE_VASISTAS'}, {}, 'blocca',
     'Il sopraluce a trapezio può essere solo fisso'),
    ('R21', 'limite_misura', {'FORMA': 'TRAPEZIO', 'trapezio_inclinazione_gradi': {'>': 45}}, {}, 'fuori_standard',
     "Inclinazione oltre 45°: serve la validazione dell'Ufficio"),
]

PREZZI = [
    ('FORMA', 'TRAPEZIO', 'maggiorazione_percentuale', '30'),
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
                 cfg_opz_predefinito_cfg_val_id=None,
                 cfg_opz_ordine=ordine, cfg_opz_stato='attiva', cfg_opz_passo='misure', cfg_opz_visibile=True,
                 cfg_opz_aiuto=aiuto)
            for codice, nome, tipo, ordine, aiuto in OPZIONI
        ],
    )
    op.bulk_insert(
        _tabella('valori', 'cfg_val_id', 'cfg_val_cfg_opz_id', 'cfg_val_codice', 'cfg_val_nome', 'cfg_val_ordine',
                 'cfg_val_stato', 'cfg_val_descrizione'),
        [
            dict(cfg_val_id=_id('valore', opzione, codice), cfg_val_cfg_opz_id=_id('opzione', opzione),
                 cfg_val_codice=codice, cfg_val_nome=nome, cfg_val_ordine=ordine, cfg_val_stato='attivo',
                 cfg_val_descrizione=descrizione)
            for opzione, codice, nome, ordine, descrizione in VALORI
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
