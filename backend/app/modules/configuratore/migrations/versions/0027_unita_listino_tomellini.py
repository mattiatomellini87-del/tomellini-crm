"""unità di misura corrette per 57 articoli del listino Tomellini (LIS-TOM-2026)

Revision ID: 0027
Revises: 0026
Create Date: 2026-12-17

Specifica 03, Allegato P.10 (Mattia, 17/12/2026: "hai importato i prezzi delle porte interne al mq, invece sono
cadauno"; "imbotte metro perimetro, per il resto procedi"; la scala monotrave resta in sospeso).
L'import aveva seguito la formula di quantità del programma invece dell'unità di misura (TARUM). Solo dati: per ogni
articolo dell'elenco si AGGIUNGE, accanto alla riga di prezzo in vigore (come voce e come variante), una riga uguale
con il tipo giusto, valida dal 17/12/2026. Le righe vecchie restano nel database. Il prezzo consigliato di queste
righe si azzera ("= listino"): le stime si rifanno con l'unità giusta (Allegato P.8).
- "pezzo": unità "pz" (porte interne, REI e multiuso, blindate, Bandalux, attuatori REI);
- "ml": unità "ml", al metro di larghezza (formula L / 1000: battiscopa, parapetti in vetro);
- "mq": unità "mq" (pannello policarbonato 10 mm, profilo 67CL TEST con minimo 2 m²).
Restano come sono: tapparelle (m² con H + 150), imbotte legno (metro di perimetro), scala monotrave (in sospeso).
"""

import uuid
from datetime import UTC, date, datetime
from decimal import Decimal

import sqlalchemy as sa
from alembic import op

revision = '0027'
down_revision = '0026'
branch_labels = None
depends_on = None

S = 'configuratore'
LISTINO = 'LIS-TOM-2026'
VALIDO_DAL = date(2026, 12, 17)

UNITA = {
    'BATTISCOPA': 'ml',
    'BATTISCOPA LEGNO 75': 'ml',
    'PAR VETR COR LED': 'ml',
    'PAR VETR CORRI': 'ml',
    'PARAP VETRO': 'ml',
    '67CL TEST': 'mq',
    'PAN POLI 10 MM': 'mq',
    'ATT WAS REI 1500': 'pezzo',
    'ATTUATORE VASIS REI': 'pezzo',
    'BANDALUX 0 %': 'pezzo',
    'BANDALUX 10 %': 'pezzo',
    'PO IN 2A LAVOR': 'pezzo',
    'PO SCO 2 A RIDOSSO': 'pezzo',
    'POR BLIN 1 ANT VETR': 'pezzo',
    'POR IN ALL SCOR LAMI': 'pezzo',
    'POR IN LAV SC RID 1A': 'pezzo',
    'POR IN SCO LAVO 2 A': 'pezzo',
    'POR INT CON VETRO': 'pezzo',
    'POR INT TEL ALLUM': 'pezzo',
    'POR REI 2A ABBR': 'pezzo',
    'POR SCO RID 2 ANTE': 'pezzo',
    'POR SCOR 2 ANTE': 'pezzo',
    'PORT BLIND 1 ANTA': 'pezzo',
    'PORT CER ANUBA SERR': 'pezzo',
    'PORT IN DA SCORR': 'pezzo',
    'PORT INT STD 2 ANT V': 'pezzo',
    'PORTA BAGNO TURCO 1A': 'pezzo',
    'PORTA INT ALL 1 ANTA': 'pezzo',
    'PORTA INT ALL 1A ROT': 'pezzo',
    'PORTA INT ALL 2ANTE': 'pezzo',
    'PORTA INT FILO MURO': 'pezzo',
    'PORTA INT LAVORATA': 'pezzo',
    'PORTA INT LIBRO LISC': 'pezzo',
    'PORTA INT STAND 2ANT': 'pezzo',
    'PORTA INT STD': 'pezzo',
    'PORTA INTERNA LIBRO': 'pezzo',
    'PORTA MULTI 1A': 'pezzo',
    'PORTA MULTI 2A': 'pezzo',
    'PORTA REI 1 ANT': 'pezzo',
    'PORTA REI 120 1A OBL': 'pezzo',
    'PORTA REI 120 2 ANTE': 'pezzo',
    'PORTA REI 160 1 ANTA': 'pezzo',
    'PORTA REI 1A CART': 'pezzo',
    'PORTA REI 30 ACUSTIC': 'pezzo',
    'PORTA REI 60 1A OBLO': 'pezzo',
    'PORTA REI 60 2 ANTE': 'pezzo',
    'PORTA REI 60 2A OBLO': 'pezzo',
    'PORTA SCO 1 ANTA ALL': 'pezzo',
    'PORTA SCOR RIDOSSO': 'pezzo',
    'PORTA SCOR VETRO': 'pezzo',
    'PORTA SCORR LAVORATA': 'pezzo',
    'PORTA SCORR STD': 'pezzo',
    'PORTA SEVEN': 'pezzo',
    'PORTA SOFF PVC': 'pezzo',
    'PORTE REI 120 1 ANTA': 'pezzo',
    'PORTONE SCORR REI': 'pezzo',
    'REI 120 ABBRACCIO': 'pezzo',
}
MINIMO_MQ = {'67CL TEST': Decimal('2')}

COLONNE = (
    'cfg_prz_cfg_lis_id', 'cfg_prz_cfg_prd_id', 'cfg_prz_cfg_val_id', 'cfg_prz_tipo', 'cfg_prz_importo',
    'cfg_prz_larghezza_fino_mm', 'cfg_prz_altezza_fino_mm', 'cfg_prz_minimo_mq', 'cfg_prz_minimo_ml',
    'cfg_prz_larghezza_da_mm', 'cfg_prz_importo_consigliato', 'cfg_prz_fonte_consigliato',
    'cfg_prz_formula_quantita', 'cfg_prz_minimo_quantita', 'cfg_prz_valido_dal',
)


def _ordine(r) -> tuple:
    return (r.cfg_prz_valido_dal or date.min, r.cfg_prz_creato_il or datetime.min.replace(tzinfo=UTC))


def upgrade() -> None:
    conn = op.get_bind()
    listino = conn.execute(sa.text(f"SELECT cfg_lis_id FROM {S}.listini WHERE cfg_lis_codice = :c"), {'c': LISTINO}).scalar()
    if listino is None:
        return
    righe = conn.execute(sa.text(f"""
        SELECT z.*, p.cfg_prd_codice_esterno AS codice_voce, v.cfg_val_codice_esterno AS codice_variante
        FROM {S}.prezzi z
        JOIN {S}.prodotti p ON p.cfg_prd_id = z.cfg_prz_cfg_prd_id
        LEFT JOIN {S}.valori v ON v.cfg_val_id = z.cfg_prz_cfg_val_id
        WHERE z.cfg_prz_cfg_lis_id = :lis
          AND ((z.cfg_prz_cfg_val_id IS NULL AND p.cfg_prd_codice_esterno = ANY(:codici))
               OR v.cfg_val_codice_esterno = ANY(:codici))
    """), {'lis': listino, 'codici': list(UNITA)}).all()
    # Per ogni chiave (voce o variante, misure) vale la riga più recente, come in repository.prezzi.
    in_vigore: dict[tuple, object] = {}
    for r in righe:
        k = (r.cfg_prz_cfg_prd_id, r.cfg_prz_cfg_val_id, r.cfg_prz_larghezza_fino_mm,
             r.cfg_prz_altezza_fino_mm, r.cfg_prz_larghezza_da_mm)
        if k not in in_vigore or _ordine(r) >= _ordine(in_vigore[k]):
            in_vigore[k] = r
    # Ora esplicita: a parità di data vince la riga inserita per ultima (stessa transazione delle stime 0026).
    adesso = datetime.now(UTC)
    nuove = []
    for r in in_vigore.values():
        if r.cfg_prz_tipo == 'tabella':
            continue
        codice = r.codice_variante if r.cfg_prz_cfg_val_id is not None else r.codice_voce
        unita = UNITA[codice]
        riga = {c: getattr(r, c) for c in COLONNE}
        riga.update(cfg_prz_id=uuid.uuid4(), cfg_prz_valido_dal=VALIDO_DAL, cfg_prz_creato_il=adesso,
                    cfg_prz_modificato_il=adesso, cfg_prz_importo_consigliato=None, cfg_prz_fonte_consigliato=None,
                    cfg_prz_minimo_mq=None, cfg_prz_formula_quantita=None, cfg_prz_minimo_quantita=None)
        if unita == 'pezzo':
            riga['cfg_prz_tipo'] = 'pezzo'
        elif unita == 'mq':
            riga.update(cfg_prz_tipo='mq', cfg_prz_minimo_mq=MINIMO_MQ.get(codice))
        else:
            riga.update(cfg_prz_tipo='formula', cfg_prz_formula_quantita='L / 1000')
        nuove.append(riga)
    if nuove:
        t = sa.table('prezzi', *(sa.column(c) for c in ('cfg_prz_id', 'cfg_prz_creato_il', 'cfg_prz_modificato_il', *COLONNE)),
                     schema=S)
        conn.execute(sa.insert(t), nuove)


def downgrade() -> None:
    raise NotImplementedError("Le migrazioni non si annullano")
