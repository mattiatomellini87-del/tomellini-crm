"""complementi: zanzariere Bettio Neoscenica, tapparelle Sera Plastica, scuri in alluminio o legno

Revision ID: 0008
Revises: 0007
Create Date: 2026-12-07

Specifica 03, Allegato G (revisione 5, approvata da Mattia il 07/12/2026).
Solo inserimenti, per ogni serramento tranne il tagliafuoco: opzioni ZANZARIERA, TAPPARELLA e SCURO
con i loro valori, righe del listino LIS-2027-01 (prezzi: stima da internet) e regole R22-R27.
L'unico aggiornamento è lo stato del valore generico "Zanzariera" dentro ACCESSORI, che passa ad
"archiviato": le configurazioni già salvate restano come sono.
"""

import uuid
from decimal import Decimal

import sqlalchemy as sa
from alembic import op

revision = '0008'
down_revision = '0007'
branch_labels = None
depends_on = None

S = 'configuratore'
SPAZIO = uuid.UUID('6f1b8c55-3a3e-4f1c-9a43-0c77c0c77c00')
LISTINO = 'LIS-2027-01'
PRODOTTI = ['ALU-C77K', 'PVC-VEKA76', 'LEG-78', 'ACC-EBE85']
NOTA = 'Prezzo: stima da internet.'


def _id(*parti: str) -> uuid.UUID:
    return uuid.uuid5(SPAZIO, '/'.join(parti))


# codice, nome, ordine, aiuto, valori: (codice, nome, descrizione, €/m², minimo m²)
OPZIONI = [
    ('ZANZARIERA', 'Zanzariera', 20, 'Zanzariera Bettio Neoscenica, nelle misure della finestra.', [
        ('NESSUNA', 'Nessuna', None, None, None),
        ('NEOSCENICA_VERTICALE', 'Bettio Neoscenica verticale', f'Rete che scende dall\'alto. {NOTA}', '95', '1.5'),
        ('NEOSCENICA_ORIZZONTALE', 'Bettio Neoscenica orizzontale (laterale)',
         f'Rete che scorre di lato, senza barriera a terra. {NOTA}', '125', '2.0'),
    ]),
    ('TAPPARELLA', 'Tapparella', 21, 'Tapparella Sera Plastica con guide e rullo, colore come l\'esterno della finestra.', [
        ('NESSUNA', 'Nessuna', None, None, None),
        ('SERA_ALLUMINIO', 'Sera Plastica alluminio coibentato', f'Stecche in alluminio con schiuma isolante. {NOTA}',
         '65', '1.7'),
        ('SERA_PVC', 'Sera Plastica PVC', f'Stecche in PVC, leggere ed economiche. {NOTA}', '45', '1.7'),
    ]),
    ('SCURO', 'Scuro', 22, 'Scuro esterno a battente, colore come l\'esterno della finestra.', [
        ('NESSUNO', 'Nessuno', None, None, None),
        ('ALLUMINIO', 'Scuro in alluminio', f'Verniciato o effetto legno. {NOTA}', '420', '1.5'),
        ('LEGNO', 'Scuro in legno', f'Legno verniciato. {NOTA}', '380', '1.5'),
    ]),
]

FORME_SPECIALI = ['ARCO_TUTTO_SESTO', 'ARCO_RIBASSATO', 'TRAPEZIO']

REGOLE = [
    ('R22', 'incompatibilita', {'FORMA': FORME_SPECIALI, 'TAPPARELLA': ['SERA_ALLUMINIO', 'SERA_PVC']}, {}, 'blocca',
     'La tapparella si monta solo su finestre rettangolari'),
    ('R23A', 'limite_misura', {'FORMA': FORME_SPECIALI, 'ZANZARIERA': ['NEOSCENICA_VERTICALE',
                                                                         'NEOSCENICA_ORIZZONTALE']},
     {}, 'fuori_standard', 'Zanzariera su finestra ad arco o a trapezio: misura da verificare con l\'ufficio tecnico'),
    ('R23B', 'limite_misura', {'FORMA': FORME_SPECIALI, 'SCURO': ['ALLUMINIO', 'LEGNO']}, {}, 'fuori_standard',
     'Scuro su finestra ad arco o a trapezio: misura da verificare con l\'ufficio tecnico'),
    ('R24A', 'limite_misura', {'ZANZARIERA': 'NEOSCENICA_VERTICALE', 'larghezza_mm': {'>': 1800}}, {},
     'fuori_standard', 'Zanzariera verticale oltre 1.800 × 2.500 mm: scegli l\'orizzontale o verifica con l\'ufficio'),
    ('R24B', 'limite_misura', {'ZANZARIERA': 'NEOSCENICA_VERTICALE', 'altezza_mm': {'>': 2500}}, {},
     'fuori_standard', 'Zanzariera verticale oltre 1.800 × 2.500 mm: scegli l\'orizzontale o verifica con l\'ufficio'),
    ('R25A', 'limite_misura', {'ZANZARIERA': 'NEOSCENICA_ORIZZONTALE', 'larghezza_mm': {'>': 2500}}, {},
     'fuori_standard', 'Zanzariera orizzontale oltre 2.500 × 3.400 mm (limite del modello)'),
    ('R25B', 'limite_misura', {'ZANZARIERA': 'NEOSCENICA_ORIZZONTALE', 'altezza_mm': {'>': 3400}}, {},
     'fuori_standard', 'Zanzariera orizzontale oltre 2.500 × 3.400 mm (limite del modello)'),
    ('R26', 'incompatibilita', {'TAPPARELLA': ['SERA_ALLUMINIO', 'SERA_PVC'], 'SCURO': ['ALLUMINIO', 'LEGNO']}, {},
     'avviso', 'Tapparella e scuro insieme: controlla che servano entrambi'),
    ('R27', 'incompatibilita', {'TAPPARELLA': ['SERA_ALLUMINIO', 'SERA_PVC'],
                                'ACCESSORI': {'non_contiene': 'AVVOLGIBILE'}}, {}, 'avviso',
     'Con la tapparella di solito serve la predisposizione avvolgibile'),
]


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
                        'cfg_prz_tipo', 'cfg_prz_importo', 'cfg_prz_minimo_mq')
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
                cfg_opz_tipo='scelta_singola', cfg_opz_obbligatoria=False,
                cfg_opz_predefinito_cfg_val_id=_id('valore', codice, cod_opz, elenco[0][0]), cfg_opz_ordine=ordine,
                cfg_opz_stato='attiva', cfg_opz_passo='vetri_accessori', cfg_opz_visibile=True, cfg_opz_aiuto=aiuto,
            ))
            for ordine_val, (cod_val, nome_val, descr, importo, minimo) in enumerate(elenco, start=1):
                val_id = _id('valore', codice, cod_opz, cod_val)
                valori.append(dict(
                    cfg_val_id=val_id, cfg_val_cfg_opz_id=opz_id, cfg_val_codice=cod_val, cfg_val_nome=nome_val,
                    cfg_val_ordine=ordine_val, cfg_val_stato='attivo', cfg_val_descrizione=descr,
                ))
                if importo and listino is not None:
                    prezzi.append(dict(
                        cfg_prz_id=_id('prezzo', LISTINO, codice, cod_opz, cod_val), cfg_prz_cfg_lis_id=listino,
                        cfg_prz_cfg_prd_id=prd, cfg_prz_cfg_val_id=val_id, cfg_prz_tipo='mq',
                        cfg_prz_importo=Decimal(importo), cfg_prz_minimo_mq=Decimal(minimo),
                    ))
        op.bulk_insert(t_opzioni, opzioni)
        op.bulk_insert(t_valori, valori)
        if prezzi:
            op.bulk_insert(t_prezzi, prezzi)
        op.bulk_insert(t_regole, [
            dict(cfg_reg_id=_id('regola', codice, cod_reg), cfg_reg_cfg_prd_id=prd, cfg_reg_tipo=tipo,
                 cfg_reg_condizione=condizione, cfg_reg_effetto=effetto, cfg_reg_gravita=gravita,
                 cfg_reg_messaggio=messaggio, cfg_reg_stato='attiva')
            for cod_reg, tipo, condizione, effetto, gravita, messaggio in REGOLE
        ])

    # La zanzariera generica degli accessori lascia il posto all'opzione ZANZARIERA (Allegato G.5).
    conn.execute(sa.text(
        f"UPDATE {S}.valori SET cfg_val_stato = 'archiviato' WHERE cfg_val_codice = 'ZANZARIERA' "
        f"AND cfg_val_cfg_opz_id IN (SELECT cfg_opz_id FROM {S}.opzioni WHERE cfg_opz_codice = 'ACCESSORI')"
    ))


def downgrade() -> None:
    # Niente downgrade: i dati non si cancellano (CLAUDE.md, regola zero 5).
    raise NotImplementedError("Le migrazioni non si annullano")
