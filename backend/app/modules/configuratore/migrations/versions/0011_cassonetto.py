"""cassonetto in legno per la tapparella, con il suo colore

Revision ID: 0011
Revises: 0010
Create Date: 2026-12-14

Specifica 03, Allegato G (Mattia, 14/12/2026). Per ogni serramento con la tapparella (tutti tranne il tagliafuoco):
- opzione CASSONETTO (Nessuno / Cassonetto in legno) e opzione COLORE_CASSONETTO (predefinito "Come il
  serramento", poi gli stessi colori del colore esterno, senza "Altro");
- riga del listino LIS-2027-01: cassonetto in legno 100 € al metro sulla larghezza della finestra, minimo 1 m,
  nuovo tipo di riga "ml_larghezza" con la nuova colonna cfg_prz_minimo_ml; il colore non cambia il prezzo;
- regola R28 (blocca): cassonetto senza tapparella.
L'unico aggiornamento è l'ordine dello SCURO, che passa dopo il cassonetto.
"""

import uuid
from decimal import Decimal

import sqlalchemy as sa
from alembic import op

revision = '0011'
down_revision = '0010'
branch_labels = None
depends_on = None

S = 'configuratore'
SPAZIO = uuid.UUID('6f1b8c55-3a3e-4f1c-9a43-0c77c0c77c00')
LISTINO = 'LIS-2027-01'
PRODOTTI = ['ALU-C77K', 'PVC-VEKA76', 'LEG-78', 'ACC-EBE85']
AIUTO_CASSONETTO = "Cassonetto in legno sopra la finestra, per il rullo della tapparella."
AIUTO_COLORE = "Di base verniciato come il serramento; se serve scegli un altro colore."


def _id(*parti: str) -> uuid.UUID:
    return uuid.uuid5(SPAZIO, '/'.join(parti))


def _tabella(nome: str, *colonne: str) -> sa.Table:
    return sa.table(nome, *(sa.column(c) for c in colonne), schema=S)


def upgrade() -> None:
    op.add_column('prezzi', sa.Column('cfg_prz_minimo_ml', sa.Numeric(10, 3)), schema=S)

    conn = op.get_bind()
    listino = conn.execute(sa.text(f"SELECT cfg_lis_id FROM {S}.listini WHERE cfg_lis_codice = :c"),
                           {'c': LISTINO}).scalar()
    t_opzioni = _tabella('opzioni', 'cfg_opz_id', 'cfg_opz_cfg_prd_id', 'cfg_opz_codice', 'cfg_opz_nome',
                         'cfg_opz_tipo', 'cfg_opz_obbligatoria', 'cfg_opz_predefinito_cfg_val_id', 'cfg_opz_ordine',
                         'cfg_opz_stato', 'cfg_opz_passo', 'cfg_opz_visibile', 'cfg_opz_aiuto')
    t_valori = _tabella('valori', 'cfg_val_id', 'cfg_val_cfg_opz_id', 'cfg_val_codice', 'cfg_val_nome',
                        'cfg_val_ordine', 'cfg_val_stato', 'cfg_val_descrizione', 'cfg_val_colore_hex')
    t_prezzi = _tabella('prezzi', 'cfg_prz_id', 'cfg_prz_cfg_lis_id', 'cfg_prz_cfg_prd_id', 'cfg_prz_cfg_val_id',
                        'cfg_prz_tipo', 'cfg_prz_importo', 'cfg_prz_minimo_ml')
    t_regole = sa.table('regole', sa.column('cfg_reg_id'), sa.column('cfg_reg_cfg_prd_id'),
                        sa.column('cfg_reg_tipo'), sa.column('cfg_reg_condizione', sa.JSON),
                        sa.column('cfg_reg_effetto', sa.JSON), sa.column('cfg_reg_gravita'),
                        sa.column('cfg_reg_messaggio'), sa.column('cfg_reg_stato'), schema=S)

    for codice in PRODOTTI:
        prd = conn.execute(sa.text(f"SELECT cfg_prd_id FROM {S}.prodotti WHERE cfg_prd_codice = :c"),
                           {'c': codice}).scalar()
        if prd is None:
            continue  # database senza i dati iniziali (es. prove)
        colori = conn.execute(sa.text(
            f"SELECT v.cfg_val_codice, v.cfg_val_nome, v.cfg_val_colore_hex FROM {S}.valori v "
            f"JOIN {S}.opzioni o ON o.cfg_opz_id = v.cfg_val_cfg_opz_id "
            f"WHERE o.cfg_opz_cfg_prd_id = :p AND o.cfg_opz_codice = 'COLORE_ESTERNO' AND o.cfg_opz_stato = 'attiva' "
            f"AND v.cfg_val_stato = 'attivo' AND v.cfg_val_codice <> 'ALTRO' ORDER BY v.cfg_val_ordine"),
            {'p': prd}).all()

        cas = _id('opzione', codice, 'CASSONETTO')
        col = _id('opzione', codice, 'COLORE_CASSONETTO')
        nessuno = _id('valore', codice, 'CASSONETTO', 'NESSUNO')
        legno = _id('valore', codice, 'CASSONETTO', 'LEGNO')
        come = _id('valore', codice, 'COLORE_CASSONETTO', 'COME_SERRAMENTO')
        op.bulk_insert(t_opzioni, [
            dict(cfg_opz_id=cas, cfg_opz_cfg_prd_id=prd, cfg_opz_codice='CASSONETTO', cfg_opz_nome='Cassonetto',
                 cfg_opz_tipo='scelta_singola', cfg_opz_obbligatoria=False, cfg_opz_predefinito_cfg_val_id=nessuno,
                 cfg_opz_ordine=22, cfg_opz_stato='attiva', cfg_opz_passo='vetri_accessori', cfg_opz_visibile=True,
                 cfg_opz_aiuto=AIUTO_CASSONETTO),
            dict(cfg_opz_id=col, cfg_opz_cfg_prd_id=prd, cfg_opz_codice='COLORE_CASSONETTO',
                 cfg_opz_nome='Colore cassonetto', cfg_opz_tipo='scelta_singola', cfg_opz_obbligatoria=False,
                 cfg_opz_predefinito_cfg_val_id=come, cfg_opz_ordine=23, cfg_opz_stato='attiva',
                 cfg_opz_passo='vetri_accessori', cfg_opz_visibile=True, cfg_opz_aiuto=AIUTO_COLORE),
        ])
        valori = [
            dict(cfg_val_id=nessuno, cfg_val_cfg_opz_id=cas, cfg_val_codice='NESSUNO', cfg_val_nome='Nessuno',
                 cfg_val_ordine=1, cfg_val_stato='attivo', cfg_val_descrizione=None, cfg_val_colore_hex=None),
            dict(cfg_val_id=legno, cfg_val_cfg_opz_id=cas, cfg_val_codice='LEGNO', cfg_val_nome='Cassonetto in legno',
                 cfg_val_ordine=2, cfg_val_stato='attivo',
                 cfg_val_descrizione='100 € al metro sulla larghezza della finestra, minimo 1 metro.',
                 cfg_val_colore_hex=None),
            dict(cfg_val_id=come, cfg_val_cfg_opz_id=col, cfg_val_codice='COME_SERRAMENTO',
                 cfg_val_nome='Come il serramento', cfg_val_ordine=1, cfg_val_stato='attivo',
                 cfg_val_descrizione='Stesso colore esterno della finestra.', cfg_val_colore_hex=None),
        ]
        for ordine, (cod_val, nome_val, hex_) in enumerate(colori, start=2):
            valori.append(dict(
                cfg_val_id=_id('valore', codice, 'COLORE_CASSONETTO', cod_val), cfg_val_cfg_opz_id=col,
                cfg_val_codice=cod_val, cfg_val_nome=nome_val, cfg_val_ordine=ordine, cfg_val_stato='attivo',
                cfg_val_descrizione=None, cfg_val_colore_hex=hex_,
            ))
        op.bulk_insert(t_valori, valori)
        if listino is not None:
            op.bulk_insert(t_prezzi, [dict(
                cfg_prz_id=_id('prezzo', LISTINO, codice, 'CASSONETTO', 'LEGNO'), cfg_prz_cfg_lis_id=listino,
                cfg_prz_cfg_prd_id=prd, cfg_prz_cfg_val_id=legno, cfg_prz_tipo='ml_larghezza',
                cfg_prz_importo=Decimal('100'), cfg_prz_minimo_ml=Decimal('1'),
            )])
        op.bulk_insert(t_regole, [dict(
            cfg_reg_id=_id('regola', codice, 'R28'), cfg_reg_cfg_prd_id=prd, cfg_reg_tipo='incompatibilita',
            cfg_reg_condizione={'CASSONETTO': 'LEGNO', 'TAPPARELLA': ['NESSUNA', None]}, cfg_reg_effetto={},
            cfg_reg_gravita='blocca', cfg_reg_messaggio='Il cassonetto si sceglie solo con la tapparella',
            cfg_reg_stato='attiva',
        )])
        conn.execute(sa.text(
            f"UPDATE {S}.opzioni SET cfg_opz_ordine = 24, cfg_opz_modificato_il = now() "
            f"WHERE cfg_opz_cfg_prd_id = :p AND cfg_opz_codice = 'SCURO'"), {'p': prd})


def downgrade() -> None:
    # Niente downgrade: i dati non si cancellano (CLAUDE.md, regola zero 5).
    raise NotImplementedError("Le migrazioni non si annullano")
