"""tipo di serramento per prodotto, porta AluK D77, nuovo listino LIS-2027-02 (scuri AluK T34 e 45P)

Revision ID: 0014
Revises: 0013
Create Date: 2026-12-14

Specifica 03, Allegato J (approvato da Mattia il 14/12/2026). Prezzi ricavati dai listini AluK del 15/06/2026
(profili −38%, accessori −20%), con 35 €/h di officina, +10% spese generali e +20% utile; le voci non presenti
nei listini AluK sono STIMA (vedi Allegato J).

Solo aggiunte:
- colonna cfg_prd_tipi: i tipi di serramento che il prodotto fa (FINESTRA, PORTAFINESTRA, PORTA, FISSO);
- prodotto ALU-D77 (porta AluK D77), copia di finiture, colori e posa del C77K più le sue opzioni;
- listino LIS-2027-02 in vigore dal 14/12/2026: copia di LIS-2027-01 con i prezzi nuovi dello scuro in
  alluminio (T34 antone, 45P lamelle) e della ferramenta, più la D77. LIS-2027-01 non cambia.
Aggiornamenti: solo i testi di descrizione dello scuro in alluminio e delle sue opzioni.
"""

import uuid
from datetime import date
from decimal import Decimal

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = '0014'
down_revision = '0013'
branch_labels = None
depends_on = None

S = 'configuratore'
SPAZIO = uuid.UUID('6f1b8c55-3a3e-4f1c-9a43-0c77c0c77c00')
VECCHIO = 'LIS-2027-01'
NUOVO = 'LIS-2027-02'
ORIGINE = 'ALU-C77K'
D77 = 'ALU-D77'

TIPI = {
    'ALU-C77K': ['FINESTRA', 'PORTAFINESTRA', 'FISSO'],
    'PVC-VEKA76': ['FINESTRA', 'PORTAFINESTRA', 'FISSO'],
    'LEG-78': ['FINESTRA', 'PORTAFINESTRA', 'FISSO'],
    'ACC-EBE85': ['FINESTRA', 'PORTAFINESTRA', 'FISSO'],
    'REI-ACC': ['FINESTRA', 'PORTAFINESTRA', 'FISSO'],
    D77: ['PORTA'],
}

# Opzioni del C77K che la porta D77 non ha.
TOGLI = {
    'USO', 'FORMA', 'FRECCIA_ARCO', 'LATO_ALTO', 'ALTEZZA_MINORE', 'CERNIERE', 'ESTETICA', 'SPESSORE_VETRO',
    'ACCESSORI', 'ZANZARIERA', 'TAPPARELLA', 'CASSONETTO', 'COLORE_CASSONETTO', 'SCURO', 'ANTE_SCURO', 'TIPO_SCURO',
}
# (codice valore, nome, descrizione, prezzo (tipo, importo) o None), predefinito
SOSTITUISCI = {
    'TIPOLOGIA': ([('ANTE_1', '1 anta', None, None), ('ANTE_2', '2 ante', None, None)], 'ANTE_1'),
    'APERTURA': ([('BATTENTE', 'Battente', None, None)], 'BATTENTE'),
    'VETRO': ([
        ('STRATIFICATO', 'Vetro stratificato di sicurezza', 'Vetrocamera con lastre stratificate antinfortunio.',
         None),
        ('PANNELLO', 'Pannello cieco', 'Pannello in lamiera di alluminio coibentato, stesso prezzo del vetro.',
         None),
    ], 'STRATIFICATO'),
    'MANIGLIA': ([
        ('STANDARD', 'Maniglia standard', 'Maniglia interna ed esterna.', None),
        ('MANIGLIONE', 'Maniglione esterno', 'Maniglione esterno e maniglia interna. Prezzo: STIMA.',
         ('pezzo', '180')),
    ], 'STANDARD'),
}
NUOVE = [
    ('VERSO_APERTURA', 'Verso di apertura', 'apertura', 5, 'Da che parte si apre la porta, vista da fuori.', [
        ('INTERNO', 'Verso l\'interno', None, None),
        ('ESTERNO', 'Verso l\'esterno', None, None),
    ], 'INTERNO'),
    ('SERRATURA', 'Serratura', 'vetri_accessori', 12, None, [
        ('MULTIPUNTO', 'Serratura multipunto', 'Compresa, con cilindro.', None),
        ('ELETTRICA', 'Multipunto con scontro elettrico',
         'Scontro elettrico AluK 732270 (listino accessori −20%).', ('pezzo', '190')),
    ], 'MULTIPUNTO'),
]
STIMA_PESO_D77 = {'kg_mq_vetro': {'STRATIFICATO': 25, 'PANNELLO': 15}, 'kg_m_profilo_anta': 2.6}
REGOLE_D77 = [
    ('limite_misura', {'larghezza_anta_mm': {'>': 1350}}, {}, 'fuori_standard',
     "Larghezza anta oltre 1.350 mm del sistema AluK D77: serve la validazione dell'Ufficio"),
    ('limite_misura', {'larghezza_anta_mm': {'<': 800}}, {}, 'fuori_standard',
     "Larghezza anta sotto 800 mm del sistema AluK D77: serve la validazione dell'Ufficio"),
    ('limite_peso', {'peso_anta_kg': {'>': 150}}, {'stima_peso': STIMA_PESO_D77}, 'fuori_standard',
     "Peso anta oltre 150 kg con 2 cerniere: serve la validazione dell'Ufficio"),
]
# Regole del C77K che valgono anche per la porta: solo quelle su finitura e colori.
REGOLE_COPIATE = {'FINITURA', 'COLORE_INTERNO', 'COLORE_ESTERNO'}
PREZZI_D77 = {'ANTE_1': '650', 'ANTE_2': '630'}  # €/m² solo fornitura, minimo 2 m²

# Scuri: prezzi nuovi in LIS-2027-02 (opzione, valore) → (tipo, importo, minimo m²).
PREZZI_SCURI = {
    ('SCURO', 'ALLUMINIO'): ('mq', '253', '1.5'),
    ('ANTE_SCURO', 'ANTE_1'): ('pezzo', '63', None),
    ('ANTE_SCURO', 'ANTE_2'): ('pezzo', '119', None),
    ('ANTE_SCURO', 'LIBRO'): ('pezzo', '158', None),
    ('TIPO_SCURO', 'LAMELLE_FISSE'): ('mq', '11', '1.5'),
    ('TIPO_SCURO', 'LAMELLE_ORIENTABILI'): ('mq', '86', '1.5'),
}
TESTI_SCURI = {
    ('SCURO', 'ALLUMINIO'): 'AluK T34 (antone) o 45P (lamelle), verniciato. Prezzo dai listini AluK.',
    ('ANTE_SCURO', 'ANTE_1'): 'Un\'anta sola, dal lato delle cerniere. Ferramenta AluK T34.',
    ('ANTE_SCURO', 'ANTE_2'): 'Un\'anta per lato. Ferramenta AluK T34.',
    ('ANTE_SCURO', 'LIBRO'): 'Due ante per lato che si piegano. Ferramenta AluK T34.',
    ('TIPO_SCURO', 'ANTONE'): 'Pannello pieno a doghe (AluK T34).',
    ('TIPO_SCURO', 'LAMELLE_FISSE'): 'Persiana con lamelle ferme (AluK 45P).',
    ('TIPO_SCURO', 'LAMELLE_ORIENTABILI'): 'Lamelle che si aprono con il comando (AluK 45P).',
}


def _id(*parti: str) -> uuid.UUID:
    return uuid.uuid5(SPAZIO, '/'.join(parti))


def _tabella(nome: str, *colonne: str) -> sa.Table:
    return sa.table(nome, *(sa.column(c) for c in colonne), schema=S)


def upgrade() -> None:
    op.add_column('prodotti', sa.Column('cfg_prd_tipi', postgresql.ARRAY(sa.Text())), schema=S)
    conn = op.get_bind()
    for codice, tipi in TIPI.items():
        conn.execute(sa.text(f"UPDATE {S}.prodotti SET cfg_prd_tipi = :t WHERE cfg_prd_codice = :c"),
                     {'t': tipi, 'c': codice})

    origine = conn.execute(sa.text(f"SELECT * FROM {S}.prodotti WHERE cfg_prd_codice = :c"),
                           {'c': ORIGINE}).mappings().first()
    vecchio = conn.execute(sa.text(f"SELECT cfg_lis_id FROM {S}.listini WHERE cfg_lis_codice = :c"),
                           {'c': VECCHIO}).scalar()
    if origine is None or vecchio is None:
        return  # database senza i dati iniziali (es. prove)

    # 1. Porta D77, copiata dal C77K.
    prd = _id('prodotto', D77)
    _tabella_prodotti = _tabella(
        'prodotti', 'cfg_prd_id', 'cfg_prd_cfg_cat_id', 'cfg_prd_codice', 'cfg_prd_nome', 'cfg_prd_descrizione',
        'cfg_prd_materiale', 'cfg_prd_sistema', 'cfg_prd_unita_misura',
        'cfg_prd_altezza_min_mm', 'cfg_prd_altezza_max_mm', 'cfg_prd_peso_anta_max_kg', 'cfg_prd_stato',
        'cfg_prd_tipi')
    op.bulk_insert(_tabella_prodotti, [dict(
        cfg_prd_id=prd, cfg_prd_cfg_cat_id=origine['cfg_prd_cfg_cat_id'], cfg_prd_codice=D77,
        cfg_prd_nome='Porta AluK D77',
        cfg_prd_descrizione=('Porta in alluminio a taglio termico AluK D77, a una o due ante, con soglia '
                             'ribassata, serratura multipunto e vetro stratificato o pannello cieco.'),
        cfg_prd_materiale=origine['cfg_prd_materiale'], cfg_prd_sistema='AluK D77', cfg_prd_unita_misura='pz',
        cfg_prd_altezza_min_mm=2000, cfg_prd_altezza_max_mm=2550,
        cfg_prd_peso_anta_max_kg=Decimal('150'), cfg_prd_stato='attivo', cfg_prd_tipi=TIPI[D77],
    )])

    opzioni = conn.execute(sa.text(
        f"SELECT * FROM {S}.opzioni WHERE cfg_opz_cfg_prd_id = :p AND cfg_opz_stato = 'attiva' "
        "ORDER BY cfg_opz_ordine, cfg_opz_codice"), {'p': origine['cfg_prd_id']}).mappings().all()
    valori = conn.execute(sa.text(
        f"SELECT * FROM {S}.valori WHERE cfg_val_cfg_opz_id = ANY(:o) AND cfg_val_stato = 'attivo' "
        "ORDER BY cfg_val_ordine"), {'o': [o['cfg_opz_id'] for o in opzioni]}).mappings().all()
    valore_per_id = {v['cfg_val_id']: v for v in valori}
    codice_opzione = {o['cfg_opz_id']: o['cfg_opz_codice'] for o in opzioni}

    righe_opz, righe_val, prezzi_d77 = [], [], []
    nuovi: dict[tuple[str, str], uuid.UUID] = {}

    def aggiungi(cod, nome, tipo, obbligatoria, predefinito, ordine, passo, visibile, aiuto, elenco):
        opz_id = _id('opzione', D77, cod)
        righe_opz.append(dict(
            cfg_opz_id=opz_id, cfg_opz_cfg_prd_id=prd, cfg_opz_codice=cod, cfg_opz_nome=nome, cfg_opz_tipo=tipo,
            cfg_opz_obbligatoria=obbligatoria,
            cfg_opz_predefinito_cfg_val_id=_id('valore', D77, cod, predefinito) if predefinito else None,
            cfg_opz_ordine=ordine, cfg_opz_stato='attiva', cfg_opz_passo=passo, cfg_opz_visibile=visibile,
            cfg_opz_aiuto=aiuto,
        ))
        for n, (cod_val, nome_val, descr, colore, prezzo) in enumerate(elenco, start=1):
            val_id = _id('valore', D77, cod, cod_val)
            nuovi[(cod, cod_val)] = val_id
            righe_val.append(dict(
                cfg_val_id=val_id, cfg_val_cfg_opz_id=opz_id, cfg_val_codice=cod_val, cfg_val_nome=nome_val,
                cfg_val_ordine=n, cfg_val_stato='attivo', cfg_val_colore_hex=colore, cfg_val_descrizione=descr,
            ))
            if prezzo:
                prezzi_d77.append((val_id, prezzo[0], Decimal(prezzo[1]), None))

    for o in opzioni:
        cod = o['cfg_opz_codice']
        if cod in TOGLI:
            continue
        if cod in SOSTITUISCI:
            elenco, predefinito = SOSTITUISCI[cod]
            elenco = [(c, n, d, None, p) for c, n, d, p in elenco]
        else:
            elenco = [(v['cfg_val_codice'], v['cfg_val_nome'], v['cfg_val_descrizione'], v['cfg_val_colore_hex'],
                       None) for v in valori if v['cfg_val_cfg_opz_id'] == o['cfg_opz_id']]
            vecchio_pred = valore_per_id.get(o['cfg_opz_predefinito_cfg_val_id'])
            predefinito = vecchio_pred['cfg_val_codice'] if vecchio_pred else None
        aggiungi(cod, o['cfg_opz_nome'], o['cfg_opz_tipo'], o['cfg_opz_obbligatoria'], predefinito,
                 o['cfg_opz_ordine'], o['cfg_opz_passo'], o['cfg_opz_visibile'], o['cfg_opz_aiuto'], elenco)
    for cod, nome, passo, ordine, aiuto, elenco, predefinito in NUOVE:
        aggiungi(cod, nome, 'scelta_singola', True, predefinito, ordine, passo, True, aiuto,
                 [(c, n, d, None, p) for c, n, d, p in elenco])
    op.bulk_insert(_tabella('opzioni', *righe_opz[0].keys()), righe_opz)
    op.bulk_insert(_tabella('valori', *righe_val[0].keys()), righe_val)

    t_regole = sa.table('regole', sa.column('cfg_reg_id'), sa.column('cfg_reg_cfg_prd_id'),
                        sa.column('cfg_reg_tipo'), sa.column('cfg_reg_condizione', sa.JSON),
                        sa.column('cfg_reg_effetto', sa.JSON), sa.column('cfg_reg_gravita'),
                        sa.column('cfg_reg_messaggio'), sa.column('cfg_reg_stato'), schema=S)
    regole = list(REGOLE_D77)
    for r in conn.execute(sa.text(
            f"SELECT * FROM {S}.regole WHERE cfg_reg_cfg_prd_id = :p AND cfg_reg_stato = 'attiva'"),
            {'p': origine['cfg_prd_id']}).mappings():
        if set(r['cfg_reg_condizione']) <= REGOLE_COPIATE:
            regole.append((r['cfg_reg_tipo'], r['cfg_reg_condizione'], r['cfg_reg_effetto'], r['cfg_reg_gravita'],
                           r['cfg_reg_messaggio']))
    op.bulk_insert(t_regole, [
        dict(cfg_reg_id=_id('regola', D77, str(i)), cfg_reg_cfg_prd_id=prd, cfg_reg_tipo=t, cfg_reg_condizione=c,
             cfg_reg_effetto=e, cfg_reg_gravita=g, cfg_reg_messaggio=m, cfg_reg_stato='attiva')
        for i, (t, c, e, g, m) in enumerate(regole, start=1)
    ])

    # 2. Listino LIS-2027-02: copia di LIS-2027-01 con i prezzi nuovi degli scuri, più la D77.
    nuovo = _id('listino', NUOVO)
    op.bulk_insert(_tabella('listini', 'cfg_lis_id', 'cfg_lis_codice', 'cfg_lis_nome', 'cfg_lis_valido_dal',
                            'cfg_lis_valido_al', 'cfg_lis_stato'), [dict(
        cfg_lis_id=nuovo, cfg_lis_codice=NUOVO,
        cfg_lis_nome='Listino con porta AluK D77 e scuri AluK T34/45P (listini AluK 15/06/2026, 14/12/2026)',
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
    sostituiti = set()
    for z in righe:
        riga = {c: z[c] for c in colonne}
        nuovo_prezzo = PREZZI_SCURI.get((z['cfg_opz_codice'], z['cfg_val_codice']))
        if nuovo_prezzo:
            sostituiti.add((z['cfg_prz_cfg_prd_id'], z['cfg_opz_codice'], z['cfg_val_codice']))
            riga['cfg_prz_tipo'] = nuovo_prezzo[0]
            riga['cfg_prz_importo'] = Decimal(nuovo_prezzo[1])
            riga['cfg_prz_minimo_mq'] = Decimal(nuovo_prezzo[2]) if nuovo_prezzo[2] else None
        riga['cfg_prz_id'] = _id('prezzo', NUOVO, str(z['cfg_prz_id']))
        riga['cfg_prz_cfg_lis_id'] = nuovo
        copiati.append(riga)
        # Prezzi del C77K da copiare sulla D77: le maggiorazioni dei valori rimasti uguali (finiture, posa…).
        if z['cfg_prz_cfg_prd_id'] == origine['cfg_prd_id'] and z['cfg_opz_codice'] not in SOSTITUISCI:
            val = nuovi.get((z['cfg_opz_codice'], z['cfg_val_codice']))
            if val is not None:
                prezzi_d77.append((val, z['cfg_prz_tipo'], z['cfg_prz_importo'], z['cfg_prz_minimo_mq']))
    # Valori degli scuri che in LIS-2027-01 non avevano prezzo (es. lamelle fisse): riga nuova.
    for v in conn.execute(sa.text(
            f"SELECT o.cfg_opz_cfg_prd_id, o.cfg_opz_codice, v.cfg_val_codice, v.cfg_val_id FROM {S}.valori v "
            f"JOIN {S}.opzioni o ON o.cfg_opz_id = v.cfg_val_cfg_opz_id "
            "WHERE o.cfg_opz_codice IN ('SCURO', 'ANTE_SCURO', 'TIPO_SCURO')")).mappings():
        nuovo_prezzo = PREZZI_SCURI.get((v['cfg_opz_codice'], v['cfg_val_codice']))
        if nuovo_prezzo and (v['cfg_opz_cfg_prd_id'], v['cfg_opz_codice'], v['cfg_val_codice']) not in sostituiti:
            copiati.append(dict(
                cfg_prz_id=_id('prezzo', NUOVO, str(v['cfg_val_id'])), cfg_prz_cfg_lis_id=nuovo,
                cfg_prz_cfg_prd_id=v['cfg_opz_cfg_prd_id'], cfg_prz_cfg_val_id=v['cfg_val_id'],
                cfg_prz_tipo=nuovo_prezzo[0], cfg_prz_importo=Decimal(nuovo_prezzo[1]),
                cfg_prz_larghezza_fino_mm=None, cfg_prz_altezza_fino_mm=None,
                cfg_prz_minimo_mq=Decimal(nuovo_prezzo[2]) if nuovo_prezzo[2] else None, cfg_prz_minimo_ml=None,
            ))
    for tip, importo in PREZZI_D77.items():
        prezzi_d77.append((nuovi[('TIPOLOGIA', tip)], 'mq', Decimal(importo), Decimal('2.0')))
    for val, tipo, importo, minimo in prezzi_d77:
        copiati.append(dict(
            cfg_prz_id=_id('prezzo', NUOVO, D77, str(val)), cfg_prz_cfg_lis_id=nuovo, cfg_prz_cfg_prd_id=prd,
            cfg_prz_cfg_val_id=val, cfg_prz_tipo=tipo, cfg_prz_importo=importo, cfg_prz_larghezza_fino_mm=None,
            cfg_prz_altezza_fino_mm=None, cfg_prz_minimo_mq=minimo, cfg_prz_minimo_ml=None,
        ))
    op.bulk_insert(_tabella('prezzi', *copiati[0].keys()), copiati)

    # 3. Testi degli scuri: ora i prezzi vengono dai listini AluK.
    for (cod_opz, cod_val), testo in TESTI_SCURI.items():
        conn.execute(sa.text(
            f"UPDATE {S}.valori SET cfg_val_descrizione = :t, cfg_val_modificato_il = now() "
            f"WHERE cfg_val_codice = :v AND cfg_val_cfg_opz_id IN "
            f"(SELECT cfg_opz_id FROM {S}.opzioni WHERE cfg_opz_codice = :o)"),
            {'t': testo, 'v': cod_val, 'o': cod_opz})


def downgrade() -> None:
    # Niente downgrade: i dati non si cancellano (CLAUDE.md, regola zero 5).
    raise NotImplementedError("Le migrazioni non si annullano")
