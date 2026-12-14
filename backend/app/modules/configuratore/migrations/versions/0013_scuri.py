"""scuri: ante (1, 2, a libro), tipologia (antone, lamelle fisse, lamelle orientabili) e ferramenta

Revision ID: 0013
Revises: 0012
Create Date: 2026-12-14

Specifica 03, Allegato G (Mattia, 14/12/2026). Solo inserimenti, per ogni serramento con lo scuro (tutti tranne
il tagliafuoco): opzioni ANTE_SCURO e TIPO_SCURO, senza valore predefinito (il gestionale le imposta quando si
sceglie lo scuro), righe "pezzo" della ferramenta nel listino LIS-2027-01 (tutte STIMA) e regole R29-R30.
Il prezzo dello scuro al m² non cambia. Nessun aggiornamento di dati esistenti (SCURO ha ordine 24, le nuove 25 e 26).
"""

import uuid
from decimal import Decimal

import sqlalchemy as sa
from alembic import op

revision = '0013'
down_revision = '0012'
branch_labels = None
depends_on = None

S = 'configuratore'
SPAZIO = uuid.UUID('6f1b8c55-3a3e-4f1c-9a43-0c77c0c77c00')
LISTINO = 'LIS-2027-01'
PRODOTTI = ['ALU-C77K', 'PVC-VEKA76', 'LEG-78', 'ACC-EBE85']
NOTA = 'Ferramenta: STIMA.'

# codice, nome, ordine, aiuto, valori: (codice, nome, descrizione, prezzo ferramenta a pezzo o None)
OPZIONI = [
    ('ANTE_SCURO', 'Ante dello scuro', 25, 'Numero di ante dello scuro; a libro = due ante per lato che si piegano.', [
        ('ANTE_1', '1 anta', f'Un\'anta sola, dal lato delle cerniere. {NOTA}', '40'),
        ('ANTE_2', '2 ante', f'Un\'anta per lato. {NOTA}', '70'),
        ('LIBRO', 'A libro (2+2)', f'Due ante per lato che si piegano. {NOTA}', '150'),
    ]),
    ('TIPO_SCURO', 'Tipologia dello scuro', 26, 'Antone pieno o persiana a lamelle.', [
        ('ANTONE', 'Antone', 'Pannello pieno a doghe.', None),
        ('LAMELLE_FISSE', 'Lamelle fisse', 'Persiana con lamelle ferme.', None),
        ('LAMELLE_ORIENTABILI', 'Lamelle orientabili', f'Lamelle che si aprono con il comando. {NOTA}', '80'),
    ]),
]
TUTTI_ANTE = ['ANTE_1', 'ANTE_2', 'LIBRO']
TUTTI_TIPI = ['ANTONE', 'LAMELLE_FISSE', 'LAMELLE_ORIENTABILI']
CON_SCURO = ['ALLUMINIO', 'LEGNO']
SENZA_SCURO = ['NESSUNO', None]
REGOLE = [
    ('R29', {'SCURO': SENZA_SCURO, 'ANTE_SCURO': {'in': TUTTI_ANTE}}, 'Ante e tipologia dello scuro solo con lo scuro'),
    ('R29B', {'SCURO': SENZA_SCURO, 'TIPO_SCURO': {'in': TUTTI_TIPI}}, 'Ante e tipologia dello scuro solo con lo scuro'),
    ('R30', {'SCURO': CON_SCURO, 'ANTE_SCURO': [None]}, 'Scuro: indica le ante (1, 2 o a libro)'),
    ('R30B', {'SCURO': CON_SCURO, 'TIPO_SCURO': [None]}, 'Scuro: indica la tipologia (antone o lamelle)'),
]


def _id(*parti: str) -> uuid.UUID:
    return uuid.uuid5(SPAZIO, '/'.join(parti))


def _tabella(nome: str, *colonne: str) -> sa.Table:
    return sa.table(nome, *(sa.column(c) for c in colonne), schema=S)


def upgrade() -> None:
    conn = op.get_bind()
    listino = conn.execute(sa.text(f"SELECT cfg_lis_id FROM {S}.listini WHERE cfg_lis_codice = :c"),
                           {'c': LISTINO}).scalar()
    t_opzioni = _tabella('opzioni', 'cfg_opz_id', 'cfg_opz_cfg_prd_id', 'cfg_opz_codice', 'cfg_opz_nome',
                         'cfg_opz_tipo', 'cfg_opz_obbligatoria', 'cfg_opz_predefinito_cfg_val_id', 'cfg_opz_ordine',
                         'cfg_opz_stato', 'cfg_opz_passo', 'cfg_opz_visibile', 'cfg_opz_aiuto')
    t_valori = _tabella('valori', 'cfg_val_id', 'cfg_val_cfg_opz_id', 'cfg_val_codice', 'cfg_val_nome',
                        'cfg_val_ordine', 'cfg_val_stato', 'cfg_val_descrizione')
    t_prezzi = _tabella('prezzi', 'cfg_prz_id', 'cfg_prz_cfg_lis_id', 'cfg_prz_cfg_prd_id', 'cfg_prz_cfg_val_id',
                        'cfg_prz_tipo', 'cfg_prz_importo')
    t_regole = sa.table('regole', sa.column('cfg_reg_id'), sa.column('cfg_reg_cfg_prd_id'),
                        sa.column('cfg_reg_tipo'), sa.column('cfg_reg_condizione', sa.JSON),
                        sa.column('cfg_reg_effetto', sa.JSON), sa.column('cfg_reg_gravita'),
                        sa.column('cfg_reg_messaggio'), sa.column('cfg_reg_stato'), schema=S)

    for codice in PRODOTTI:
        prd = conn.execute(sa.text(f"SELECT cfg_prd_id FROM {S}.prodotti WHERE cfg_prd_codice = :c"),
                           {'c': codice}).scalar()
        if prd is None:
            continue  # database senza i dati iniziali (es. prove)
        opzioni, valori, prezzi = [], [], []
        for cod_opz, nome, ordine, aiuto, elenco in OPZIONI:
            opz_id = _id('opzione', codice, cod_opz)
            opzioni.append(dict(
                cfg_opz_id=opz_id, cfg_opz_cfg_prd_id=prd, cfg_opz_codice=cod_opz, cfg_opz_nome=nome,
                cfg_opz_tipo='scelta_singola', cfg_opz_obbligatoria=False, cfg_opz_predefinito_cfg_val_id=None,
                cfg_opz_ordine=ordine, cfg_opz_stato='attiva', cfg_opz_passo='vetri_accessori',
                cfg_opz_visibile=True, cfg_opz_aiuto=aiuto,
            ))
            for ordine_val, (cod_val, nome_val, descr, importo) in enumerate(elenco, start=1):
                val_id = _id('valore', codice, cod_opz, cod_val)
                valori.append(dict(
                    cfg_val_id=val_id, cfg_val_cfg_opz_id=opz_id, cfg_val_codice=cod_val, cfg_val_nome=nome_val,
                    cfg_val_ordine=ordine_val, cfg_val_stato='attivo', cfg_val_descrizione=descr,
                ))
                if importo and listino is not None:
                    prezzi.append(dict(
                        cfg_prz_id=_id('prezzo', LISTINO, codice, cod_opz, cod_val), cfg_prz_cfg_lis_id=listino,
                        cfg_prz_cfg_prd_id=prd, cfg_prz_cfg_val_id=val_id, cfg_prz_tipo='pezzo',
                        cfg_prz_importo=Decimal(importo),
                    ))
        op.bulk_insert(t_opzioni, opzioni)
        op.bulk_insert(t_valori, valori)
        if prezzi:
            op.bulk_insert(t_prezzi, prezzi)
        op.bulk_insert(t_regole, [
            dict(cfg_reg_id=_id('regola', codice, cod_reg), cfg_reg_cfg_prd_id=prd, cfg_reg_tipo='incompatibilita',
                 cfg_reg_condizione=condizione, cfg_reg_effetto={}, cfg_reg_gravita='blocca',
                 cfg_reg_messaggio=messaggio, cfg_reg_stato='attiva')
            for cod_reg, condizione, messaggio in REGOLE
        ])


def downgrade() -> None:
    # Niente downgrade: i dati non si cancellano (CLAUDE.md, regola zero 5).
    raise NotImplementedError("Le migrazioni non si annullano")
