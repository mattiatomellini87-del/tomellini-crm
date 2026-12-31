"""materiali e nuovi prodotti: PVC VEKA 76, legno 78, acciaio Secco EBE 85, tagliafuoco EI 30 / EI 60

Revision ID: 0007
Revises: 0006
Create Date: 2026-12-07

Specifica 03, Allegato F (revisione 4, approvata da Mattia il 07/12/2026).
Solo inserimenti: 4 sottocategorie di "Serramenti" (una per materiale) e 4 prodotti.
Ogni prodotto nuovo parte da una copia delle opzioni, dei valori, delle regole e dei prezzi attivi del C77K
(così eredita il percorso, i colori, l'arco e il trapezio), con le differenze dell'Allegato F.
Il C77K non cambia. I prezzi senza fonte sono STIMA (vedi Allegato F.5).
"""

import copy
import json
import uuid
from decimal import Decimal

import sqlalchemy as sa
from alembic import op

revision = '0007'
down_revision = '0006'
branch_labels = None
depends_on = None

S = 'configuratore'
SPAZIO = uuid.UUID('6f1b8c55-3a3e-4f1c-9a43-0c77c0c77c00')
LISTINO = 'LIS-2027-01'
ORIGINE = 'ALU-C77K'


def _id(*parti: str) -> uuid.UUID:
    return uuid.uuid5(SPAZIO, '/'.join(parti))


# Sottocategorie di "Serramenti" (Allegato F.1). L'alluminio esiste già.
CATEGORIE = [
    ('SERRAMENTI_PVC', 'Serramenti in PVC', 2),
    ('SERRAMENTI_LEGNO', 'Serramenti in legno', 3),
    ('SERRAMENTI_ACCIAIO', 'Serramenti in acciaio', 4),
    ('SERRAMENTI_REI', 'Serramenti tagliafuoco (REI)', 5),
]

TIPOLOGIE = ['FISSO', 'ANTE_1', 'ANTE_2', 'ANTE_3', 'ANTE_4', 'VASISTAS']

# Opzioni che si sostituiscono (valori diversi dal C77K) o si aggiungono, per prodotto.
# (codice valore, nome, descrizione, prezzo) con prezzo = (tipo, importo) o None.
FINITURE_PVC = [
    ('BIANCO_MASSA', 'Bianco in massa', 'Profilo bianco nella massa del PVC.', None),
    ('PELLICOLATO', 'Pellicolato una faccia', 'Pellicola colorata o effetto legno sul lato esterno.',
     ('maggiorazione_percentuale', '12')),
    ('PELLICOLATO_BICOLORE', 'Pellicolato due facce (bicolore)', 'Pellicola su entrambi i lati, colori diversi.',
     ('maggiorazione_percentuale', '20')),
]
FINITURE_LEGNO = [
    ('IMPREGNATO', 'Impregnato trasparente', 'Si vede la venatura del legno.', None),
    ('LACCATO', 'Laccato RAL', 'Verniciatura coprente nel colore RAL scelto.', ('maggiorazione_percentuale', '10')),
]
FINITURE_ACCIAIO = [
    ('VERNICIATO', 'Acciaio zincato verniciato', None, None),
    ('VERNICIATO_BICOLORE', 'Acciaio zincato verniciato bicolore', None, ('maggiorazione_percentuale', '8')),
    ('INOX', 'Acciaio inox satinato', None, ('maggiorazione_percentuale', '35')),
    ('CORTEN', 'Acciaio corten', None, ('maggiorazione_percentuale', '20')),
    ('OTTONE', 'Ottone', None, ('maggiorazione_percentuale', '80')),
]
FINITURE_REI = [
    ('VERNICIATO', 'Verniciato RAL', None, None),
    ('VERNICIATO_BICOLORE', 'Verniciato bicolore', None, ('maggiorazione_percentuale', '8')),
]
MANIGLIE = [
    ('STANDARD', 'Standard', None, None),
    ('DESIGN', 'Design', None, ('pezzo', '35')),
]
CERNIERE = [
    ('VISTA', 'A vista', None, None),
    ('SCOMPARSA', 'A scomparsa', 'Cerniere nascoste nel profilo.', ('maggiorazione_importo', '60')),
]

PRODOTTI = [
    dict(
        codice='PVC-VEKA76', categoria='SERRAMENTI_PVC', nome='Finestra PVC VEKA Softline 76',
        sistema='VEKA Softline 76', materiale='pvc',
        descrizione=(
            'Serramento in PVC sistema VEKA Softline 76, profilo multicamera da 76 mm con rinforzi in acciaio, '
            'guarnizioni in TPE o EPDM, vetrocamera da 24 a 54 mm.'
        ),
        altezza_max=2400, peso_max=130, larghezza_anta_max=1300, vetro=(24, 54), kg_m_profilo=3.0,
        prezzi={'FISSO': 250, 'ANTE_1': 400, 'ANTE_2': 380, 'ANTE_3': 365, 'ANTE_4': 355, 'VASISTAS': 400},
        sostituisci={'FINITURA': (FINITURE_PVC, 'BIANCO_MASSA'), 'MANIGLIA': (MANIGLIE, 'STANDARD'),
                     'CERNIERE': (CERNIERE, 'VISTA')},
        togli={'ESTETICA'},
    ),
    dict(
        codice='LEG-78', categoria='SERRAMENTI_LEGNO', nome='Finestra in legno lamellare 78 mm',
        sistema='Legno lamellare 78 mm', materiale='legno',
        descrizione=(
            'Serramento in legno lamellare a tre strati, sezione 78 mm, in abete o hemlock, '
            'doppia guarnizione, gocciolatoio in alluminio, vetrocamera da 24 a 48 mm.'
        ),
        altezza_max=2400, peso_max=130, larghezza_anta_max=1300, vetro=(24, 48), kg_m_profilo=3.5,
        prezzi={'FISSO': 320, 'ANTE_1': 520, 'ANTE_2': 500, 'ANTE_3': 485, 'ANTE_4': 470, 'VASISTAS': 520},
        sostituisci={'FINITURA': (FINITURE_LEGNO, 'IMPREGNATO'), 'MANIGLIA': (MANIGLIE, 'STANDARD'),
                     'CERNIERE': (CERNIERE, 'VISTA')},
        togli={'ESTETICA'},
        nuove=[
            ('ESSENZA', 'Essenza del legno', 'prodotto', 2, True, 'ABETE', 'Il legno del serramento.', [
                ('ABETE', 'Abete', 'Legno chiaro, leggero, il più usato.', None),
                ('HEMLOCK', 'Hemlock', 'Legno senza nodi, venatura fine e regolare.',
                 ('maggiorazione_percentuale', '10')),
            ]),
        ],
    ),
    dict(
        codice='ACC-EBE85', categoria='SERRAMENTI_ACCIAIO', nome='Finestra acciaio Secco Sistemi EBE 85',
        sistema='Secco Sistemi EBE 85', materiale='acciaio',
        descrizione=(
            'Serramento in acciaio a taglio termico sistema Secco Sistemi EBE 85, profondità 85 mm, '
            "vetro fino a 68 mm, in acciaio zincato verniciato, inox, corten o ottone."
        ),
        altezza_max=2500, peso_max=150, larghezza_anta_max=1200, vetro=(24, 68), kg_m_profilo=6.0,
        prezzi={'FISSO': 610, 'ANTE_1': 1000, 'ANTE_2': 960, 'ANTE_3': 925, 'ANTE_4': 905, 'VASISTAS': 1000},
        sostituisci={'FINITURA': (FINITURE_ACCIAIO, 'VERNICIATO'), 'MANIGLIA': (MANIGLIE, 'STANDARD'),
                     'CERNIERE': (CERNIERE, 'VISTA')},
        togli={'ESTETICA'},
    ),
    dict(
        # Mattia ha indicato il sistema di profili: il nome del produttore non si scrive (07/12/2026).
        codice='REI-ACC', categoria='SERRAMENTI_REI', nome='Serramento vetrato tagliafuoco EI 30 / EI 60',
        sistema='Profili in acciaio tagliafuoco', materiale='acciaio',
        descrizione=(
            'Serramento vetrato tagliafuoco con profili in acciaio, classe EI 30 o EI 60 secondo il '
            'certificato di prova del sistema, vetro tagliafuoco certificato.'
        ),
        altezza_max=2400, peso_max=200, larghezza_anta_max=1200, vetro=None, kg_m_profilo=9.0,
        prezzi={'FISSO': 1100, 'ANTE_1': 1500, 'ANTE_2': 1450},
        tipologie=['FISSO', 'ANTE_1', 'ANTE_2'],
        sostituisci={
            'FINITURA': (FINITURE_REI, 'VERNICIATO'), 'MANIGLIA': (MANIGLIE, 'STANDARD'),
            'VETRO': ([('TAGLIAFUOCO', 'Vetro tagliafuoco certificato',
                        'Vetro stratificato con intercalari intumescenti, della classe del serramento.', None)],
                      'TAGLIAFUOCO'),
            'SOPRALUCE': ([('NESSUNO', 'Nessuno', None, None), ('SOPRALUCE_FISSO', 'Sopraluce fisso', None, None),
                           ('SOTTOLUCE_FISSO', 'Sottoluce fisso', None, None)], 'NESSUNO'),
        },
        togli={'ESTETICA', 'CERNIERE', 'ACCESSORI', 'SPESSORE_VETRO', 'FORMA', 'FRECCIA_ARCO', 'LATO_ALTO',
               'ALTEZZA_MINORE'},
        nuove=[
            ('CLASSE_FUOCO', 'Classe di resistenza al fuoco', 'prodotto', 2, True, 'EI30',
             'Vale la classe del certificato di prova del sistema.', [
                 ('EI30', 'EI 30', 'Tenuta e isolamento al fuoco per 30 minuti.', None),
                 ('EI60', 'EI 60', 'Tenuta e isolamento al fuoco per 60 minuti.',
                  ('maggiorazione_percentuale', '25')),
             ]),
        ],
        regole_extra=[
            ('RF1', 'incompatibilita', {'ante_ribalta': {'>': 0}}, {}, 'blocca',
             'Il serramento tagliafuoco si apre solo a battente'),
            ('RF2', 'limite_misura', {'larghezza_mm': {'>': 0}}, {}, 'fuori_standard',
             "Serramento tagliafuoco: l'Ufficio controlla misure e vetro sul certificato del sistema"),
        ],
    ),
]


def _riga(r) -> dict:
    return dict(r._mapping)


def _codici_regola(condizione: dict, effetto: dict) -> set[str]:
    """Codici delle opzioni (maiuscoli) usati da una regola."""
    codici = {k for k in condizione if k.isupper()}
    for nome, valore in (effetto or {}).items():
        if nome in ('consenti_solo', 'vieta') and isinstance(valore, dict):
            codici |= set(valore)
        elif nome == 'obbligatorie':
            codici |= set(valore)
    return codici


def upgrade() -> None:
    conn = op.get_bind()
    origine = conn.execute(sa.text(f"SELECT * FROM {S}.prodotti WHERE cfg_prd_codice = :c"), {'c': ORIGINE}).first()
    if origine is None:
        return  # database senza i dati iniziali (es. prove): niente da copiare
    origine = _riga(origine)
    opzioni = [_riga(r) for r in conn.execute(sa.text(
        f"SELECT * FROM {S}.opzioni WHERE cfg_opz_cfg_prd_id = :p AND cfg_opz_stato = 'attiva' "
        "ORDER BY cfg_opz_ordine, cfg_opz_codice"), {'p': origine['cfg_prd_id']})]
    valori = [_riga(r) for r in conn.execute(sa.text(
        f"SELECT * FROM {S}.valori WHERE cfg_val_cfg_opz_id = ANY(:o) AND cfg_val_stato = 'attivo' "
        "ORDER BY cfg_val_ordine"), {'o': [o['cfg_opz_id'] for o in opzioni]})]
    regole = [_riga(r) for r in conn.execute(sa.text(
        f"SELECT * FROM {S}.regole WHERE cfg_reg_cfg_prd_id = :p AND cfg_reg_stato = 'attiva'"),
        {'p': origine['cfg_prd_id']})]
    listino = conn.execute(sa.text(f"SELECT cfg_lis_id FROM {S}.listini WHERE cfg_lis_codice = :c"),
                           {'c': LISTINO}).scalar()
    prezzi = [_riga(r) for r in conn.execute(sa.text(
        f"SELECT * FROM {S}.prezzi WHERE cfg_prz_cfg_prd_id = :p AND cfg_prz_cfg_lis_id = :l"),
        {'p': origine['cfg_prd_id'], 'l': listino})]
    codice_opzione = {o['cfg_opz_id']: o['cfg_opz_codice'] for o in opzioni}
    valore_per_id = {v['cfg_val_id']: v for v in valori}

    cat_padre = _id('categoria', 'SERRAMENTI')
    op.bulk_insert(
        sa.table('categorie', *(sa.column(c) for c in (
            'cfg_cat_id', 'cfg_cat_padre_cfg_cat_id', 'cfg_cat_codice', 'cfg_cat_nome', 'cfg_cat_ordine',
            'cfg_cat_stato')), schema=S),
        [dict(cfg_cat_id=_id('categoria', c), cfg_cat_padre_cfg_cat_id=cat_padre, cfg_cat_codice=c,
              cfg_cat_nome=n, cfg_cat_ordine=o, cfg_cat_stato='attiva') for c, n, o in CATEGORIE],
    )

    t_prodotti = sa.table('prodotti', *(sa.column(c) for c in (
        'cfg_prd_id', 'cfg_prd_cfg_cat_id', 'cfg_prd_codice', 'cfg_prd_nome', 'cfg_prd_descrizione',
        'cfg_prd_materiale', 'cfg_prd_sistema', 'cfg_prd_unita_misura', 'cfg_prd_altezza_max_mm',
        'cfg_prd_peso_anta_max_kg', 'cfg_prd_stato')), schema=S)
    t_opzioni = sa.table('opzioni', *(sa.column(c) for c in (
        'cfg_opz_id', 'cfg_opz_cfg_prd_id', 'cfg_opz_codice', 'cfg_opz_nome', 'cfg_opz_tipo', 'cfg_opz_obbligatoria',
        'cfg_opz_predefinito_cfg_val_id', 'cfg_opz_ordine', 'cfg_opz_stato', 'cfg_opz_passo', 'cfg_opz_visibile',
        'cfg_opz_aiuto')), schema=S)
    t_valori = sa.table('valori', *(sa.column(c) for c in (
        'cfg_val_id', 'cfg_val_cfg_opz_id', 'cfg_val_codice', 'cfg_val_nome', 'cfg_val_ordine', 'cfg_val_stato',
        'cfg_val_colore_hex', 'cfg_val_descrizione')), schema=S)
    t_regole = sa.table('regole', sa.column('cfg_reg_id'), sa.column('cfg_reg_cfg_prd_id'), sa.column('cfg_reg_tipo'),
                        sa.column('cfg_reg_condizione', sa.JSON), sa.column('cfg_reg_effetto', sa.JSON),
                        sa.column('cfg_reg_gravita'), sa.column('cfg_reg_messaggio'), sa.column('cfg_reg_stato'),
                        schema=S)
    t_prezzi = sa.table('prezzi', *(sa.column(c) for c in (
        'cfg_prz_id', 'cfg_prz_cfg_lis_id', 'cfg_prz_cfg_prd_id', 'cfg_prz_cfg_val_id', 'cfg_prz_tipo',
        'cfg_prz_importo', 'cfg_prz_minimo_mq')), schema=S)

    for p in PRODOTTI:
        codice = p['codice']
        prd = _id('prodotto', codice)
        op.bulk_insert(t_prodotti, [dict(
            cfg_prd_id=prd, cfg_prd_cfg_cat_id=_id('categoria', p['categoria']), cfg_prd_codice=codice,
            cfg_prd_nome=p['nome'], cfg_prd_descrizione=p['descrizione'], cfg_prd_materiale=p['materiale'],
            cfg_prd_sistema=p['sistema'], cfg_prd_unita_misura='pz', cfg_prd_altezza_max_mm=p['altezza_max'],
            cfg_prd_peso_anta_max_kg=Decimal(p['peso_max']), cfg_prd_stato='attivo',
        )])

        righe_opz, righe_val, righe_prz = [], [], []
        nuovi_valori: dict[tuple[str, str], uuid.UUID] = {}
        tipologie = p.get('tipologie', TIPOLOGIE)

        def aggiungi_opzione(cod, nome, tipo, obbligatoria, predefinito, ordine, passo, visibile, aiuto, elenco):
            opz_id = _id('opzione', codice, cod)
            righe_opz.append(dict(
                cfg_opz_id=opz_id, cfg_opz_cfg_prd_id=prd, cfg_opz_codice=cod, cfg_opz_nome=nome, cfg_opz_tipo=tipo,
                cfg_opz_obbligatoria=obbligatoria,
                cfg_opz_predefinito_cfg_val_id=_id('valore', codice, cod, predefinito) if predefinito else None,
                cfg_opz_ordine=ordine, cfg_opz_stato='attiva', cfg_opz_passo=passo, cfg_opz_visibile=visibile,
                cfg_opz_aiuto=aiuto,
            ))
            for ordine_val, (cod_val, nome_val, descr, colore, prezzo) in enumerate(elenco, start=1):
                val_id = _id('valore', codice, cod, cod_val)
                nuovi_valori[(cod, cod_val)] = val_id
                righe_val.append(dict(
                    cfg_val_id=val_id, cfg_val_cfg_opz_id=opz_id, cfg_val_codice=cod_val, cfg_val_nome=nome_val,
                    cfg_val_ordine=ordine_val, cfg_val_stato='attivo', cfg_val_colore_hex=colore,
                    cfg_val_descrizione=descr,
                ))
                if prezzo:
                    righe_prz.append((cod, cod_val, prezzo[0], prezzo[1], None))

        for o in opzioni:
            cod = o['cfg_opz_codice']
            if cod in p['togli']:
                continue
            if cod in p['sostituisci']:
                elenco, predefinito = p['sostituisci'][cod]
                elenco = [(c, n, d, None, prz) for c, n, d, prz in elenco]
            else:
                elenco = [
                    (v['cfg_val_codice'], v['cfg_val_nome'], v['cfg_val_descrizione'], v['cfg_val_colore_hex'], None)
                    for v in valori if v['cfg_val_cfg_opz_id'] == o['cfg_opz_id']
                ]
                if cod == 'TIPOLOGIA':
                    elenco = [e for e in elenco if e[0] in tipologie]
                vecchio = valore_per_id.get(o['cfg_opz_predefinito_cfg_val_id'])
                predefinito = vecchio['cfg_val_codice'] if vecchio else None
            aggiungi_opzione(cod, o['cfg_opz_nome'], o['cfg_opz_tipo'], o['cfg_opz_obbligatoria'], predefinito,
                             o['cfg_opz_ordine'], o['cfg_opz_passo'], o['cfg_opz_visibile'], o['cfg_opz_aiuto'],
                             elenco)
        for cod, nome, passo, ordine, obbligatoria, predefinito, aiuto, elenco in p.get('nuove', []):
            aggiungi_opzione(cod, nome, 'scelta_singola', obbligatoria, predefinito, ordine, passo, True, aiuto,
                             [(c, n, d, None, prz) for c, n, d, prz in elenco])
        op.bulk_insert(t_opzioni, righe_opz)
        op.bulk_insert(t_valori, righe_val)

        # Regole: quelle del C77K che usano solo opzioni presenti, con i limiti del prodotto.
        presenti = {r['cfg_opz_codice'] for r in righe_opz}
        bicolori = [c for (o, c) in nuovi_valori if o == 'FINITURA' and c.endswith('_BICOLORE')]
        righe_reg = []
        for r in regole:
            condizione, effetto = copy.deepcopy(r['cfg_reg_condizione']), copy.deepcopy(r['cfg_reg_effetto'])
            if not _codici_regola(condizione, effetto) <= presenti:
                continue
            messaggio = r['cfg_reg_messaggio'].replace('sistema C77K', f"sistema {p['sistema']}")
            if 'FINITURA' in condizione:  # finitura bicolore → colore esterno obbligatorio
                if not bicolori:
                    continue
                condizione['FINITURA'] = bicolori
            if 'larghezza_anta_mm' in condizione:
                condizione['larghezza_anta_mm'] = {'>': p['larghezza_anta_max']}
                messaggio = (f"Larghezza anta oltre {p['larghezza_anta_max']:,} mm del sistema {p['sistema']}: "
                             "serve la validazione dell'Ufficio").replace(',', '.')
            if 'altezza_mm' in condizione and list(condizione['altezza_mm']) == ['>']:
                condizione['altezza_mm'] = {'>': p['altezza_max']}
                messaggio = (f"Altezza oltre {p['altezza_max']:,} mm del sistema {p['sistema']}: "
                             "serve la validazione dell'Ufficio").replace(',', '.')
            if 'SPESSORE_VETRO' in condizione and 'fuori' in condizione['SPESSORE_VETRO']:
                condizione['SPESSORE_VETRO'] = {'fuori': list(p['vetro'])}
                messaggio = f"Lo spessore del vetro deve essere tra {p['vetro'][0]} e {p['vetro'][1]} mm"
            if 'stima_peso' in effetto:
                effetto['stima_peso']['kg_m_profilo_anta'] = p['kg_m_profilo']
                effetto['stima_peso']['kg_mq_vetro']['TAGLIAFUOCO'] = 40
            if 'peso_anta_kg' in condizione and condizione['peso_anta_kg'] == {'>': 180}:
                condizione['peso_anta_kg'] = {'>': max(180, p['peso_max'])}
                messaggio = f"Peso anta oltre {max(180, p['peso_max'])} kg: serve la validazione dell'Ufficio"
            righe_reg.append((r['cfg_reg_tipo'], condizione, effetto, r['cfg_reg_gravita'], messaggio))
        for codice_r, tipo, condizione, effetto, gravita, messaggio in p.get('regole_extra', []):
            righe_reg.append((tipo, condizione, effetto, gravita, messaggio))
        op.bulk_insert(t_regole, [
            dict(cfg_reg_id=_id('regola', codice, str(i), json.dumps(c, sort_keys=True)), cfg_reg_cfg_prd_id=prd,
                 cfg_reg_tipo=t, cfg_reg_condizione=c, cfg_reg_effetto=e, cfg_reg_gravita=g, cfg_reg_messaggio=m,
                 cfg_reg_stato='attiva')
            for i, (t, c, e, g, m) in enumerate(righe_reg)
        ])

        # Prezzi: base per tipologia del prodotto, poi le maggiorazioni del C77K sui valori rimasti uguali.
        for tip, importo in p['prezzi'].items():
            righe_prz.append(('TIPOLOGIA', tip, 'mq', str(importo), '1.5'))
        sostituite = set(p['sostituisci'])
        for z in prezzi:
            v = valore_per_id.get(z['cfg_prz_cfg_val_id'])
            if v is None:
                continue
            cod = codice_opzione.get(v['cfg_val_cfg_opz_id'])
            if cod in ('TIPOLOGIA',) or cod in sostituite or (cod, v['cfg_val_codice']) not in nuovi_valori:
                continue
            righe_prz.append((cod, v['cfg_val_codice'], z['cfg_prz_tipo'], str(z['cfg_prz_importo']),
                              str(z['cfg_prz_minimo_mq']) if z['cfg_prz_minimo_mq'] is not None else None))
        op.bulk_insert(t_prezzi, [
            dict(cfg_prz_id=_id('prezzo', LISTINO, codice, cod, val), cfg_prz_cfg_lis_id=listino,
                 cfg_prz_cfg_prd_id=prd, cfg_prz_cfg_val_id=nuovi_valori[(cod, val)], cfg_prz_tipo=tipo,
                 cfg_prz_importo=Decimal(importo), cfg_prz_minimo_mq=Decimal(minimo) if minimo else None)
            for cod, val, tipo, importo, minimo in righe_prz if (cod, val) in nuovi_valori
        ])


def downgrade() -> None:
    # Niente downgrade: i dati non si cancellano (CLAUDE.md, regola zero 5).
    raise NotImplementedError("Le migrazioni non si annullano")
