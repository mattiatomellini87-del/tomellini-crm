"""colore della tapparella sugli articoli del listino Tomellini

Revision ID: 0023
Revises: 0022
Create Date: 2026-12-17

Specifica 03, Allegato P.7 (approvato da Mattia il 17/12/2026: "devo poter selezionare il colore della
tapparella quando scelta"). Solo inserimenti: a ogni articolo che ha il gruppo di varianti "Tapparelle in
alluminio e pvc" (TOM_TAPPARELLE) si aggiungono l'opzione COLORE_TAPPARELLA (facoltativa, senza sovrapprezzo)
con i suoi colori e l'opzione di testo COLORE_TAPPARELLA_RAL per "Altro RAL". Nessun prezzo.
Gli id sono deterministici (uuid5), come nella migrazione 0020.
"""

import uuid

import sqlalchemy as sa
from alembic import op

revision = '0023'
down_revision = '0022'
branch_labels = None
depends_on = None

S = 'configuratore'
SPAZIO = uuid.UUID('2f0c7a51-6c1e-4b2a-9d3f-70a1c5e00023')

COLORI = [
    ('BIANCO_9010', 'Bianco RAL 9010', '#F1ECE1'),
    ('AVORIO_1013', 'Avorio RAL 1013', '#E3D9C6'),
    ('GRIGIO_7035', 'Grigio RAL 7035', '#C5C7C4'),
    ('ARGENTO_9006', 'Argento RAL 9006', '#A1A1A0'),
    ('MARRONE_8017', 'Marrone RAL 8017', '#45322E'),
    ('VERDE_6005', 'Verde RAL 6005', '#114232'),
    ('EFFETTO_LEGNO', 'Effetto legno', '#8B5A2B'),
    ('ALTRO', 'Altro RAL', None),
]


def _id(*parti: str) -> uuid.UUID:
    return uuid.uuid5(SPAZIO, '/'.join(parti))


def _tabella(nome: str, *colonne: str) -> sa.Table:
    return sa.table(nome, *(sa.column(c) for c in colonne), schema=S)


def upgrade() -> None:
    conn = op.get_bind()
    prodotti = conn.execute(sa.text(f"""
        SELECT o.cfg_opz_cfg_prd_id, o.cfg_opz_ordine FROM {S}.opzioni o
        WHERE o.cfg_opz_codice = 'TOM_TAPPARELLE' AND o.cfg_opz_stato <> 'archiviata'
          AND NOT EXISTS (SELECT 1 FROM {S}.opzioni x
                          WHERE x.cfg_opz_cfg_prd_id = o.cfg_opz_cfg_prd_id AND x.cfg_opz_codice = 'COLORE_TAPPARELLA')
    """)).all()
    if not prodotti:
        return
    t_opzioni = _tabella('opzioni', 'cfg_opz_id', 'cfg_opz_cfg_prd_id', 'cfg_opz_codice', 'cfg_opz_nome', 'cfg_opz_tipo',
                         'cfg_opz_obbligatoria', 'cfg_opz_ordine', 'cfg_opz_stato', 'cfg_opz_passo', 'cfg_opz_aiuto',
                         'cfg_opz_visibile')
    t_valori = _tabella('valori', 'cfg_val_id', 'cfg_val_cfg_opz_id', 'cfg_val_codice', 'cfg_val_nome', 'cfg_val_ordine',
                        'cfg_val_stato', 'cfg_val_colore_hex', 'cfg_val_descrizione')
    opzioni, valori = [], []
    for prodotto, ordine in prodotti:
        p = str(prodotto)
        colore = _id('opzione', p, 'COLORE_TAPPARELLA')
        opzioni.append(dict(cfg_opz_id=colore, cfg_opz_cfg_prd_id=prodotto, cfg_opz_codice='COLORE_TAPPARELLA',
                            cfg_opz_nome='Colore tapparella', cfg_opz_tipo='scelta_singola', cfg_opz_obbligatoria=False,
                            cfg_opz_ordine=ordine, cfg_opz_stato='attiva', cfg_opz_passo='vetri_accessori',
                            cfg_opz_aiuto='Senza sovrapprezzo', cfg_opz_visibile=True))
        opzioni.append(dict(cfg_opz_id=_id('opzione', p, 'COLORE_TAPPARELLA_RAL'), cfg_opz_cfg_prd_id=prodotto,
                            cfg_opz_codice='COLORE_TAPPARELLA_RAL', cfg_opz_nome='Codice RAL tapparella',
                            cfg_opz_tipo='testo', cfg_opz_obbligatoria=False, cfg_opz_ordine=ordine,
                            cfg_opz_stato='attiva', cfg_opz_passo='vetri_accessori', cfg_opz_aiuto=None,
                            cfg_opz_visibile=True))
        for i, (codice, nome, hex_) in enumerate(COLORI):
            valori.append(dict(cfg_val_id=_id('valore', p, 'COLORE_TAPPARELLA', codice), cfg_val_cfg_opz_id=colore,
                               cfg_val_codice=codice, cfg_val_nome=nome, cfg_val_ordine=i + 1, cfg_val_stato='attivo',
                               cfg_val_colore_hex=hex_, cfg_val_descrizione=f'Colore tapparella: {nome}'))
    op.bulk_insert(t_opzioni, opzioni)
    for i in range(0, len(valori), 1000):
        op.bulk_insert(t_valori, valori[i:i + 1000])


def downgrade() -> None:
    raise NotImplementedError("Le migrazioni non si annullano")
