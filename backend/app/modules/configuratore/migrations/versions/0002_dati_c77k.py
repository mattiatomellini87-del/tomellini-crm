"""dati iniziali: finestra in alluminio AluK C77K e listino LIS-2027-01

Revision ID: 0002
Revises: 0001
Create Date: 2026-12-07

Carica i dati approvati da Mattia il 06/12/2026 (specifica 03, Allegati A e B):
categoria, prodotto, opzioni e valori, regole tecniche e primo listino di vendita.
Gli id sono fissi (uuid5), così la migrazione dà sempre gli stessi id.
La distinta resta vuota finché non ci sono i codici profilo AluK (specifica 03, Allegato A §4).

Regola: le migrazioni possono solo AGGIUNGERE colonne, tabelle e indici (qui si aggiungono solo righe).
"""

import uuid
from datetime import date
from decimal import Decimal

import sqlalchemy as sa
from alembic import op

revision = '0002'
down_revision = '0001'
branch_labels = None
depends_on = None

S = 'configuratore'
SPAZIO = uuid.UUID('6f1b8c55-3a3e-4f1c-9a43-0c77c0c77c00')


def _id(*parti: str) -> uuid.UUID:
    return uuid.uuid5(SPAZIO, '/'.join(parti))


# Stima del peso dell'anta per le regole sul peso (Allegato A §3): kg/m² del vetro e kg/m del profilo dell'anta.
# Valori indicativi da confermare con l'ufficio tecnico: si correggono aggiornando le regole.
STIMA_PESO = {
    'kg_mq_vetro': {'DOPPIO': 20, 'TRIPLO': 30, 'STRATIFICATO': 25, 'ALTRO': 30},
    'kg_m_profilo_anta': 2.5,
}

# (codice, nome, tipo, obbligatoria, predefinito, [(codice valore, nome valore)])
OPZIONI = [
    ('TIPOLOGIA', 'Tipologia', 'scelta_singola', True, 'ANTE_1', [
        ('FISSO', 'Fisso'), ('ANTE_1', '1 anta'), ('ANTE_2', '2 ante'), ('ANTE_3', '3 ante'),
        ('ANTE_4', '4 ante'), ('VASISTAS', 'Vasistas'),
    ]),
    ('APERTURA', 'Apertura', 'scelta_singola', True, 'BATTENTE', [
        ('BATTENTE', 'Battente'), ('ANTA_RIBALTA', 'Anta-ribalta'), ('VASISTAS', 'Vasistas'),
        ('NESSUNA', 'Nessuna (fisso)'),
    ]),
    ('USO', 'Uso', 'scelta_singola', True, 'FINESTRA', [
        ('FINESTRA', 'Finestra'), ('PORTAFINESTRA', 'Porta-finestra (soglia bassa)'),
    ]),
    ('ESTETICA', 'Profilo estetico', 'scelta_singola', True, 'PIANO', [
        ('PIANO', 'Piano'), ('STONDATO', 'Stondato'), ('SMUSSATO', 'Smussato'),
    ]),
    ('CERNIERE', 'Cerniere', 'scelta_singola', True, 'VISTA', [
        ('VISTA', 'A vista (AK PLUS)'), ('SCOMPARSA', 'A scomparsa (AK PLUS)'),
    ]),
    ('VETRO', 'Vetro', 'scelta_singola', True, 'DOPPIO', [
        ('DOPPIO', 'Doppio vetro Ug 1,0'), ('TRIPLO', 'Triplo vetro Ug 0,5'),
        ('STRATIFICATO', 'Vetro di sicurezza stratificato'), ('ALTRO', 'Altro su richiesta'),
    ]),
    ('SPESSORE_VETRO', 'Spessore vetro (mm)', 'numero', False, None, []),
    ('FINITURA', 'Finitura', 'scelta_singola', True, 'VERNICIATO', [
        ('VERNICIATO', 'Verniciato monocolore'), ('VERNICIATO_BICOLORE', 'Verniciato bicolore (int./est.)'),
        ('ANODIZZATO', 'Anodizzato monocolore'), ('ANODIZZATO_BICOLORE', 'Anodizzato bicolore'),
        ('EFFETTO_LEGNO', 'Effetto legno (sublimazione)'),
    ]),
    ('COLORE_INT', 'Colore interno', 'testo', False, None, []),
    ('COLORE_EST', 'Colore esterno', 'testo', False, None, []),
    ('MANIGLIA', 'Maniglia', 'scelta_singola', True, 'STANDARD', [
        ('STANDARD', 'Standard'), ('NOVAE', 'AluK NOVAE'),
    ]),
    ('SOPRALUCE', 'Sopraluce / sottoluce', 'scelta_singola', False, 'NESSUNO', [
        ('NESSUNO', 'Nessuno'), ('SOPRALUCE_FISSO', 'Sopraluce fisso'),
        ('SOPRALUCE_VASISTAS', 'Sopraluce a vasistas'), ('SOTTOLUCE_FISSO', 'Sottoluce fisso'),
    ]),
    ('ACCESSORI', 'Accessori', 'scelta_multipla', False, None, [
        ('AVVOLGIBILE', 'Predisposizione avvolgibile'), ('ZANZARIERA', 'Zanzariera'),
        ('RC2', 'Ferramenta antieffrazione RC2'), ('KIT_PESO', 'Kit peso aggiuntivo'),
    ]),
    ('POSA', 'Posa', 'scelta_singola', True, 'SOLO_FORNITURA', [
        ('SOLO_FORNITURA', 'Solo fornitura'), ('POSA', 'Fornitura e posa'),
        ('POSA_RIMOZIONE', 'Fornitura, posa e rimozione del vecchio serramento'),
    ]),
]

# (codice, tipo, condizione, effetto, gravità, messaggio) — Allegato A §3
REGOLE = [
    ('R1', 'limite_misura', {'larghezza_anta_mm': {'>': 1500}}, {}, 'fuori_standard',
     "Larghezza anta oltre 1.500 mm del sistema C77K: serve la validazione dell'Ufficio"),
    ('R2', 'limite_misura', {'altezza_mm': {'>': 2500}}, {}, 'fuori_standard',
     "Altezza oltre 2.500 mm del sistema C77K: serve la validazione dell'Ufficio"),
    ('R3', 'limite_peso', {'peso_anta_kg': {'>': 130}, 'ACCESSORI': {'non_contiene': 'KIT_PESO'}},
     {'stima_peso': STIMA_PESO}, 'blocca', 'Peso anta oltre 130 kg: aggiungi il kit peso aggiuntivo'),
    ('R3B', 'limite_peso', {'peso_anta_kg': {'>': 150}, 'CERNIERE': 'SCOMPARSA'},
     {'stima_peso': STIMA_PESO}, 'blocca',
     'Con cerniere a scomparsa il peso massimo è 150 kg: scegli cerniere a vista'),
    ('R4', 'limite_peso', {'peso_anta_kg': {'>': 180}}, {'stima_peso': STIMA_PESO}, 'fuori_standard',
     "Peso anta oltre 180 kg anche con il kit: serve la validazione dell'Ufficio"),
    ('R5', 'limite_misura', {'SPESSORE_VETRO': {'fuori': [24, 62]}}, {}, 'blocca',
     'Lo spessore del vetro deve essere tra 24 e 62 mm'),
    ('R6', 'incompatibilita', {'TIPOLOGIA': 'FISSO'}, {'consenti_solo': {'APERTURA': ['NESSUNA']}}, 'blocca',
     "Un fisso non ha apertura: scegli 'Nessuna'"),
    ('R6B', 'incompatibilita', {'APERTURA': 'NESSUNA', 'TIPOLOGIA': {'non_in': ['FISSO']}}, {}, 'blocca',
     "L'apertura 'Nessuna' vale solo per il fisso"),
    ('R7', 'incompatibilita', {'TIPOLOGIA': 'VASISTAS'}, {'consenti_solo': {'APERTURA': ['VASISTAS']}}, 'blocca',
     "Con la tipologia vasistas l'apertura è a vasistas"),
    ('R8', 'obbligo', {'FINITURA': ['VERNICIATO_BICOLORE', 'ANODIZZATO_BICOLORE']},
     {'obbligatorie': ['COLORE_EST']}, 'blocca', 'Con la finitura bicolore indica anche il colore esterno'),
    ('R9', 'obbligo', {'VETRO': 'TRIPLO', 'SPESSORE_VETRO': {'<': 40}}, {}, 'avviso',
     'Con il triplo vetro lo spessore indicativo è almeno 40 mm: da confermare con l\'ufficio tecnico'),
]

# (opzione, valore, tipo, importo, minimo_mq) — Allegato B §2. None come opzione = prezzo base del prodotto.
PREZZI = [
    ('TIPOLOGIA', 'FISSO', 'mq', '330', '1.5'),
    ('TIPOLOGIA', 'ANTE_1', 'mq', '540', '1.5'),
    ('TIPOLOGIA', 'ANTE_2', 'mq', '520', '1.5'),
    ('TIPOLOGIA', 'ANTE_3', 'mq', '500', '1.5'),
    ('TIPOLOGIA', 'ANTE_4', 'mq', '490', '1.5'),
    ('TIPOLOGIA', 'VASISTAS', 'mq', '540', '1.5'),
    ('USO', 'PORTAFINESTRA', 'mq', '-30', None),
    ('APERTURA', 'ANTA_RIBALTA', 'mq', '30', None),
    ('VETRO', 'TRIPLO', 'mq', '45', None),
    ('VETRO', 'STRATIFICATO', 'mq', '35', None),
    ('FINITURA', 'VERNICIATO_BICOLORE', 'maggiorazione_percentuale', '8', None),
    ('FINITURA', 'ANODIZZATO', 'maggiorazione_percentuale', '5', None),
    ('FINITURA', 'ANODIZZATO_BICOLORE', 'maggiorazione_percentuale', '13', None),
    ('CERNIERE', 'SCOMPARSA', 'maggiorazione_importo', '60', None),
    ('MANIGLIA', 'NOVAE', 'pezzo', '35', None),
    ('ACCESSORI', 'AVVOLGIBILE', 'mq', '56', None),
    ('ACCESSORI', 'ZANZARIERA', 'mq', '45', None),
    ('ACCESSORI', 'RC2', 'maggiorazione_percentuale', '12', None),
    ('ACCESSORI', 'KIT_PESO', 'maggiorazione_importo', '90', None),
    ('POSA', 'POSA', 'mq', '53.04', None),
    ('POSA', 'POSA_RIMOZIONE', 'mq', '69.64', None),
]


def _tabella(nome: str, *colonne: str) -> sa.Table:
    return sa.table(nome, *(sa.column(c) for c in colonne), schema=S)


def upgrade() -> None:
    cat_serramenti = _id('categoria', 'SERRAMENTI')
    cat_alluminio = _id('categoria', 'SERRAMENTI_ALLUMINIO')
    op.bulk_insert(
        _tabella('categorie', 'cfg_cat_id', 'cfg_cat_padre_cfg_cat_id', 'cfg_cat_codice', 'cfg_cat_nome',
                 'cfg_cat_ordine', 'cfg_cat_stato'),
        [
            dict(cfg_cat_id=cat_serramenti, cfg_cat_padre_cfg_cat_id=None, cfg_cat_codice='SERRAMENTI',
                 cfg_cat_nome='Serramenti', cfg_cat_ordine=1, cfg_cat_stato='attiva'),
            dict(cfg_cat_id=cat_alluminio, cfg_cat_padre_cfg_cat_id=cat_serramenti,
                 cfg_cat_codice='SERRAMENTI_ALLUMINIO', cfg_cat_nome='Serramenti in alluminio',
                 cfg_cat_ordine=1, cfg_cat_stato='attiva'),
        ],
    )

    prodotto = _id('prodotto', 'ALU-C77K')
    op.bulk_insert(
        _tabella('prodotti', 'cfg_prd_id', 'cfg_prd_cfg_cat_id', 'cfg_prd_codice', 'cfg_prd_nome',
                 'cfg_prd_descrizione', 'cfg_prd_materiale', 'cfg_prd_sistema', 'cfg_prd_unita_misura',
                 'cfg_prd_larghezza_min_mm', 'cfg_prd_larghezza_max_mm', 'cfg_prd_altezza_min_mm',
                 'cfg_prd_altezza_max_mm', 'cfg_prd_peso_anta_max_kg', 'cfg_prd_stato'),
        [dict(
            cfg_prd_id=prodotto, cfg_prd_cfg_cat_id=cat_alluminio, cfg_prd_codice='ALU-C77K',
            cfg_prd_nome='Finestra alluminio AluK C77K',
            cfg_prd_descrizione=(
                'Serramento in alluminio a taglio termico sistema AluK C77K, telaio 77 mm, anta 87 mm, '
                "tenuta a giunto aperto, permeabilità all'aria classe 4, tenuta all'acqua E1500, "
                'resistenza al vento C5.'
            ),
            cfg_prd_materiale='alluminio', cfg_prd_sistema='AluK C77K', cfg_prd_unita_misura='pz',
            # La larghezza massima (1.500 mm) è per anta: la controlla la regola R1.
            cfg_prd_larghezza_min_mm=None, cfg_prd_larghezza_max_mm=None,
            cfg_prd_altezza_min_mm=None, cfg_prd_altezza_max_mm=2500,
            cfg_prd_peso_anta_max_kg=Decimal(130), cfg_prd_stato='attivo',
        )],
    )

    righe_opzioni, righe_valori, valori = [], [], {}
    for ordine, (codice, nome, tipo, obbligatoria, predefinito, elenco) in enumerate(OPZIONI, start=1):
        opz_id = _id('opzione', codice)
        righe_opzioni.append(dict(
            cfg_opz_id=opz_id, cfg_opz_cfg_prd_id=prodotto, cfg_opz_codice=codice, cfg_opz_nome=nome,
            cfg_opz_tipo=tipo, cfg_opz_obbligatoria=obbligatoria,
            cfg_opz_predefinito_cfg_val_id=_id('valore', codice, predefinito) if predefinito else None,
            cfg_opz_ordine=ordine, cfg_opz_stato='attiva',
        ))
        for ordine_val, (cod_val, nome_val) in enumerate(elenco, start=1):
            val_id = _id('valore', codice, cod_val)
            valori[(codice, cod_val)] = val_id
            righe_valori.append(dict(
                cfg_val_id=val_id, cfg_val_cfg_opz_id=opz_id, cfg_val_codice=cod_val, cfg_val_nome=nome_val,
                cfg_val_ordine=ordine_val, cfg_val_stato='attivo',
            ))
    op.bulk_insert(
        _tabella('opzioni', 'cfg_opz_id', 'cfg_opz_cfg_prd_id', 'cfg_opz_codice', 'cfg_opz_nome', 'cfg_opz_tipo',
                 'cfg_opz_obbligatoria', 'cfg_opz_predefinito_cfg_val_id', 'cfg_opz_ordine', 'cfg_opz_stato'),
        righe_opzioni,
    )
    op.bulk_insert(
        _tabella('valori', 'cfg_val_id', 'cfg_val_cfg_opz_id', 'cfg_val_codice', 'cfg_val_nome', 'cfg_val_ordine',
                 'cfg_val_stato'),
        righe_valori,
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

    listino = _id('listino', 'LIS-2027-01')
    op.bulk_insert(
        _tabella('listini', 'cfg_lis_id', 'cfg_lis_codice', 'cfg_lis_nome', 'cfg_lis_valido_dal',
                 'cfg_lis_valido_al', 'cfg_lis_stato'),
        [dict(cfg_lis_id=listino, cfg_lis_codice='LIS-2027-01',
              cfg_lis_nome='Primo listino (prezzari regionali 2026, approvato il 06/12/2026)',
              cfg_lis_valido_dal=date(2026, 12, 1), cfg_lis_valido_al=None, cfg_lis_stato='pubblicato')],
    )
    op.bulk_insert(
        _tabella('prezzi', 'cfg_prz_id', 'cfg_prz_cfg_lis_id', 'cfg_prz_cfg_prd_id', 'cfg_prz_cfg_val_id',
                 'cfg_prz_tipo', 'cfg_prz_importo', 'cfg_prz_minimo_mq'),
        [
            dict(cfg_prz_id=_id('prezzo', 'LIS-2027-01', opzione, valore), cfg_prz_cfg_lis_id=listino,
                 cfg_prz_cfg_prd_id=prodotto, cfg_prz_cfg_val_id=valori[(opzione, valore)], cfg_prz_tipo=tipo,
                 cfg_prz_importo=Decimal(importo), cfg_prz_minimo_mq=Decimal(minimo) if minimo else None)
            for opzione, valore, tipo, importo, minimo in PREZZI
        ],
    )


def downgrade() -> None:
    # Niente downgrade: i dati non si cancellano (CLAUDE.md, regola zero 5).
    raise NotImplementedError("Le migrazioni non si annullano")
