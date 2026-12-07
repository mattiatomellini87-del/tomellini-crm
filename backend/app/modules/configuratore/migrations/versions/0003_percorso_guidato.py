"""percorso guidato: passaggi delle opzioni, campioni di colore, ante della configurazione

Revision ID: 0003
Revises: 0002
Create Date: 2026-12-07

Specifica 03, Allegato C (revisione 1, approvata da Mattia il 07/12/2026).
Solo aggiunte: 7 colonne nuove, nuove opzioni e valori per i colori, nuove regole.
Le vecchie opzioni COLORE_INT e COLORE_EST e la regola R8 non si cancellano: passano in stato "archiviata",
così le configurazioni salvate prima restano leggibili.
"""

import uuid

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import JSONB

revision = '0003'
down_revision = '0002'
branch_labels = None
depends_on = None

S = 'configuratore'
SPAZIO = uuid.UUID('6f1b8c55-3a3e-4f1c-9a43-0c77c0c77c00')
PRODOTTO = 'ALU-C77K'


def _id(*parti: str) -> uuid.UUID:
    return uuid.uuid5(SPAZIO, '/'.join(parti))


# Passaggio, ordine nella schermata, visibilità e aiuto delle opzioni C77K (Allegato C, C.2 e C.3).
# TIPOLOGIA e APERTURA non si chiedono più: si ricavano dalle ante.
PASSI = {
    'USO': ('prodotto', 1, True, 'La porta-finestra ha la soglia bassa per passare.'),
    'TIPOLOGIA': ('misure', 2, False, None),
    'SOPRALUCE': ('misure', 3, True, 'Parte fissa o apribile sopra o sotto la finestra.'),
    'APERTURA': ('apertura', 4, False, None),
    'CERNIERE': ('apertura', 5, True, 'Le cerniere a scomparsa reggono ante fino a 150 kg.'),
    'FINITURA': ('colori', 6, True, None),
    'COLORE_INTERNO': ('colori', 7, True, None),
    'COLORE_ESTERNO': ('colori', 8, True, 'Diverso dal colore interno solo con la finitura bicolore.'),
    'COLORE_ALTRO': ('colori', 9, True, 'Scrivi il codice RAL se hai scelto "Altro RAL".'),
    'ESTETICA': ('colori', 10, True, 'Forma del profilo dell\'anta.'),
    'VETRO': ('vetri_accessori', 11, True, None),
    'SPESSORE_VETRO': ('vetri_accessori', 12, True, 'Da 24 a 62 mm. Lascia vuoto se non lo sai.'),
    'MANIGLIA': ('vetri_accessori', 13, True, None),
    'ACCESSORI': ('vetri_accessori', 14, True, None),
    'POSA': ('vetri_accessori', 15, True, None),
    'COLORE_INT': ('colori', 90, False, None),
    'COLORE_EST': ('colori', 91, False, None),
}

DESCRIZIONI_VALORI = {
    ('VETRO', 'DOPPIO'): 'Vetrocamera con due lastre, Ug 1,0 W/m²K: la scelta standard.',
    ('VETRO', 'TRIPLO'): 'Tre lastre, Ug 0,5 W/m²K: più isolamento termico e acustico, più peso.',
    ('VETRO', 'STRATIFICATO'): 'Lastra di sicurezza antinfortunio e anticaduta.',
    ('VETRO', 'ALTRO'): "Vetro speciale da definire con l'ufficio tecnico.",
    ('CERNIERE', 'SCOMPARSA'): 'Cerniere nascoste nel profilo, fino a 150 kg per anta.',
    ('ACCESSORI', 'KIT_PESO'): 'Serve per ante tra 130 e 180 kg.',
}

# Campioni di colore iniziali (Allegato C, C.5). I colori a schermo sono indicativi: vale il codice RAL.
COLORI = [
    ('RAL_9010', 'Bianco puro RAL 9010', '#F1ECE1'),
    ('RAL_9016', 'Bianco traffico RAL 9016', '#F1F0EA'),
    ('RAL_9001', 'Bianco crema RAL 9001', '#E9E0D2'),
    ('RAL_1013', 'Avorio chiaro RAL 1013', '#E3D9C6'),
    ('RAL_7035', 'Grigio luce RAL 7035', '#CBD0CC'),
    ('RAL_7001', 'Grigio argento RAL 7001', '#8F999F'),
    ('RAL_7016', 'Grigio antracite RAL 7016', '#383E42'),
    ('RAL_8017', 'Marrone cioccolato RAL 8017', '#44322D'),
    ('RAL_6005', 'Verde muschio RAL 6005', '#0F4336'),
    ('RAL_9005', 'Nero intenso RAL 9005', '#0A0A0D'),
    ('ANODIZZATO_ARGENTO', 'Anodizzato argento', '#C0C3C4'),
    ('ANODIZZATO_BRONZO', 'Anodizzato bronzo', '#6B5544'),
    ('LEGNO_NOCE', 'Effetto legno noce', '#6E4A2E'),
    ('LEGNO_ROVERE', 'Effetto legno rovere', '#B08A5B'),
    ('ALTRO', 'Altro RAL (da indicare)', None),
]

BICOLORE = ['VERNICIATO_BICOLORE', 'ANODIZZATO_BICOLORE']

REGOLE = [
    ('R8B', 'obbligo', {'FINITURA': BICOLORE}, {'obbligatorie': ['COLORE_ESTERNO']}, 'blocca',
     'Con la finitura bicolore scegli anche il colore esterno'),
    ('R8C', 'obbligo', {'COLORE_INTERNO': 'ALTRO'}, {'obbligatorie': ['COLORE_ALTRO']}, 'blocca',
     'Hai scelto "Altro RAL": scrivi il codice del colore'),
    ('R8D', 'obbligo', {'COLORE_ESTERNO': 'ALTRO'}, {'obbligatorie': ['COLORE_ALTRO']}, 'blocca',
     'Hai scelto "Altro RAL": scrivi il codice del colore'),
]


def _tabella(nome: str, *colonne: str) -> sa.Table:
    return sa.table(nome, *(sa.column(c) for c in colonne), schema=S)


def upgrade() -> None:
    op.add_column('opzioni', sa.Column('cfg_opz_passo', sa.Text(), nullable=True), schema=S)
    op.add_column('opzioni', sa.Column('cfg_opz_aiuto', sa.Text(), nullable=True), schema=S)
    op.add_column(
        'opzioni', sa.Column('cfg_opz_visibile', sa.Boolean(), nullable=False, server_default=sa.true()), schema=S
    )
    op.add_column('valori', sa.Column('cfg_val_colore_hex', sa.Text(), nullable=True), schema=S)
    op.add_column('valori', sa.Column('cfg_val_descrizione', sa.Text(), nullable=True), schema=S)
    op.add_column('configurazioni', sa.Column('cfg_cnf_ante', JSONB(), nullable=True), schema=S)
    op.add_column('configurazioni', sa.Column('cfg_cnf_altezza_sopraluce_mm', sa.Integer(), nullable=True), schema=S)

    prodotto = _id('prodotto', PRODOTTO)

    # Nuove opzioni per i colori, con i campioni.
    nuove = [
        # Non obbligatoria: chi chiama senza colori (es. Preventivi prima della revisione) continua a funzionare;
        # il percorso guidato propone comunque il bianco RAL 9010.
        ('COLORE_INTERNO', 'Colore interno', 'scelta_singola', False, 'RAL_9010'),
        ('COLORE_ESTERNO', 'Colore esterno', 'scelta_singola', False, None),
        ('COLORE_ALTRO', 'Codice RAL (altro colore)', 'testo', False, None),
    ]
    op.bulk_insert(
        _tabella('opzioni', 'cfg_opz_id', 'cfg_opz_cfg_prd_id', 'cfg_opz_codice', 'cfg_opz_nome', 'cfg_opz_tipo',
                 'cfg_opz_obbligatoria', 'cfg_opz_predefinito_cfg_val_id', 'cfg_opz_ordine', 'cfg_opz_stato'),
        [
            dict(cfg_opz_id=_id('opzione', codice), cfg_opz_cfg_prd_id=prodotto, cfg_opz_codice=codice,
                 cfg_opz_nome=nome, cfg_opz_tipo=tipo, cfg_opz_obbligatoria=obbligatoria,
                 cfg_opz_predefinito_cfg_val_id=_id('valore', codice, predefinito) if predefinito else None,
                 cfg_opz_ordine=0, cfg_opz_stato='attiva')
            for codice, nome, tipo, obbligatoria, predefinito in nuove
        ],
    )
    op.bulk_insert(
        _tabella('valori', 'cfg_val_id', 'cfg_val_cfg_opz_id', 'cfg_val_codice', 'cfg_val_nome', 'cfg_val_ordine',
                 'cfg_val_stato', 'cfg_val_colore_hex'),
        [
            dict(cfg_val_id=_id('valore', opzione, codice), cfg_val_cfg_opz_id=_id('opzione', opzione),
                 cfg_val_codice=codice, cfg_val_nome=nome, cfg_val_ordine=ordine, cfg_val_stato='attivo',
                 cfg_val_colore_hex=colore)
            for opzione in ('COLORE_INTERNO', 'COLORE_ESTERNO')
            for ordine, (codice, nome, colore) in enumerate(COLORI, start=1)
        ],
    )

    opzioni = _tabella('opzioni', 'cfg_opz_id', 'cfg_opz_passo', 'cfg_opz_ordine', 'cfg_opz_visibile',
                       'cfg_opz_aiuto', 'cfg_opz_stato')
    for codice, (passo, ordine, visibile, aiuto) in PASSI.items():
        op.execute(
            opzioni.update()
            .where(opzioni.c.cfg_opz_id == _id('opzione', codice))
            .values(cfg_opz_passo=passo, cfg_opz_ordine=ordine, cfg_opz_visibile=visibile, cfg_opz_aiuto=aiuto)
        )
    # Le vecchie opzioni di colore a testo libero restano, archiviate.
    op.execute(
        opzioni.update()
        .where(opzioni.c.cfg_opz_id.in_([_id('opzione', 'COLORE_INT'), _id('opzione', 'COLORE_EST')]))
        .values(cfg_opz_stato='archiviata')
    )

    valori = _tabella('valori', 'cfg_val_id', 'cfg_val_descrizione')
    for (opzione, codice), testo in DESCRIZIONI_VALORI.items():
        op.execute(valori.update().where(valori.c.cfg_val_id == _id('valore', opzione, codice))
                   .values(cfg_val_descrizione=testo))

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
    # R8 controllava COLORE_EST (ora archiviata): la sostituisce R8B.
    op.execute(
        tabella_regole.update().where(tabella_regole.c.cfg_reg_id == _id('regola', 'R8'))
        .values(cfg_reg_stato='archiviata')
    )


def downgrade() -> None:
    # Niente downgrade: i dati non si cancellano (CLAUDE.md, regola zero 5).
    raise NotImplementedError("Le migrazioni non si annullano")
