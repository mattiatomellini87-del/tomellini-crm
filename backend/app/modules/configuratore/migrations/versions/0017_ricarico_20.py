"""ricarico del 20% su tutti i prezzi di materiale, nuovo listino LIS-2027-05

Revision ID: 0017
Revises: 0016
Create Date: 2026-12-14

Specifica 03, Allegato M (Mattia, 14/12/2026: "di tutti i prezzi dei fornitori, fai 20% in più", e scelta
"Anche prezzari e stime"). Solo dati: listino LIS-2027-05 in vigore dal 14/12/2026, copia di LIS-2027-04 con
- le righe dei fornitori (listini AluK, fatture tapparelle/veneziane, fattura Alpac) ricalcolate:
  costo × 1,20 × 1,10 × 1,20, con le ore di officina (35 €/h) senza ricarico (valori in PREZZI_FORNITORI);
- tutte le altre righe in euro (prezzari regionali, stime) × 1,20;
- uguali: le percentuali e la posa (opzione POSA, è lavoro nostro).
LIS-2027-04 non cambia.
"""

import uuid
from datetime import date
from decimal import ROUND_HALF_UP, Decimal

import sqlalchemy as sa
from alembic import op

revision = '0017'
down_revision = '0016'
branch_labels = None
depends_on = None

S = 'configuratore'
SPAZIO = uuid.UUID('6f1b8c55-3a3e-4f1c-9a43-0c77c0c77c00')
VECCHIO = 'LIS-2027-04'
NUOVO = 'LIS-2027-05'
RICARICO = Decimal('1.20')
UGUALI = {'POSA'}  # opzioni il cui prezzo è lavoro nostro, senza ricarico

# (prodotto o None = tutti, opzione, valore, tipo, rinforzo) → nuovo importo (Allegato M, tabella)
PREZZI_FORNITORI = {
    ('ALU-D77', 'TIPOLOGIA', 'ANTE_1', 'mq', False): '750',
    ('ALU-D77', 'TIPOLOGIA', 'ANTE_2', 'mq', False): '730',
    ('ALU-D77', 'SERRATURA', 'ELETTRICA', 'pezzo', False): '230',
    ('ALU-D77', 'MANIGLIA', 'MANIGLIONE', 'pezzo', False): '216',
    (None, 'SCURO', 'ALLUMINIO', 'mq', False): '293',
    (None, 'TIPO_SCURO', 'LAMELLE_FISSE', 'mq', False): '13',
    (None, 'TIPO_SCURO', 'LAMELLE_ORIENTABILI', 'mq', False): '103',
    (None, 'ANTE_SCURO', 'ANTE_1', 'pezzo', False): '76',
    (None, 'ANTE_SCURO', 'ANTE_2', 'pezzo', False): '143',
    (None, 'ANTE_SCURO', 'LIBRO', 'pezzo', False): '190',
    (None, 'TAPPARELLA', 'SERA_ALLUMINIO', 'mq', False): '53',
    (None, 'TAPPARELLA', 'SERA_PVC', 'mq', False): '44',
    (None, 'TAPPARELLA', 'SERA_PVC', 'mq', True): '6',
    (None, 'ACCESSORI', 'VENEZIANA_25', 'mq', False): '45',
    (None, 'CASSONETTO', 'MONOBLOCCO', 'pezzo', False): '402',
    (None, 'CASSONETTO', 'MONOBLOCCO', 'ml_larghezza', False): '156',
    (None, 'POSA_MONOBLOCCO', 'ALPAC', 'pezzo', False): '271',
}


def _id(*parti: str) -> uuid.UUID:
    return uuid.uuid5(SPAZIO, '/'.join(parti))


def _tabella(nome: str, *colonne: str) -> sa.Table:
    return sa.table(nome, *(sa.column(c) for c in colonne), schema=S)


def nuovo_importo(prodotto: str, opzione: str | None, valore: str | None, tipo: str, rinforzo: bool,
                  importo: Decimal) -> Decimal:
    """Importo della riga nel listino LIS-2027-05 (Allegato M)."""
    for chiave in ((prodotto, opzione, valore, tipo, rinforzo), (None, opzione, valore, tipo, rinforzo)):
        if chiave in PREZZI_FORNITORI:
            return Decimal(PREZZI_FORNITORI[chiave])
    if tipo == 'maggiorazione_percentuale' or opzione in UGUALI:
        return importo
    return (importo * RICARICO).quantize(Decimal('0.01'), rounding=ROUND_HALF_UP)


def upgrade() -> None:
    conn = op.get_bind()
    vecchio = conn.execute(sa.text(f"SELECT cfg_lis_id FROM {S}.listini WHERE cfg_lis_codice = :c"),
                           {'c': VECCHIO}).scalar()
    if vecchio is None:
        return  # database senza i dati iniziali (es. prove)
    nuovo = _id('listino', NUOVO)
    op.bulk_insert(_tabella('listini', 'cfg_lis_id', 'cfg_lis_codice', 'cfg_lis_nome', 'cfg_lis_valido_dal',
                            'cfg_lis_valido_al', 'cfg_lis_stato'), [dict(
        cfg_lis_id=nuovo, cfg_lis_codice=NUOVO,
        cfg_lis_nome='Listino con ricarico del 20% sui materiali (14/12/2026)',
        cfg_lis_valido_dal=date(2026, 12, 14), cfg_lis_valido_al=None, cfg_lis_stato='pubblicato',
    )])
    colonne = ['cfg_prz_cfg_prd_id', 'cfg_prz_cfg_val_id', 'cfg_prz_tipo', 'cfg_prz_importo',
               'cfg_prz_larghezza_fino_mm', 'cfg_prz_altezza_fino_mm', 'cfg_prz_minimo_mq', 'cfg_prz_minimo_ml',
               'cfg_prz_larghezza_da_mm']
    righe = conn.execute(sa.text(
        f"SELECT z.*, p.cfg_prd_codice, o.cfg_opz_codice, v.cfg_val_codice FROM {S}.prezzi z "
        f"JOIN {S}.prodotti p ON p.cfg_prd_id = z.cfg_prz_cfg_prd_id "
        f"LEFT JOIN {S}.valori v ON v.cfg_val_id = z.cfg_prz_cfg_val_id "
        f"LEFT JOIN {S}.opzioni o ON o.cfg_opz_id = v.cfg_val_cfg_opz_id "
        "WHERE z.cfg_prz_cfg_lis_id = :l"), {'l': vecchio}).mappings().all()
    copiati = []
    for z in righe:
        riga = {c: z[c] for c in colonne}
        riga['cfg_prz_importo'] = nuovo_importo(
            z['cfg_prd_codice'], z['cfg_opz_codice'], z['cfg_val_codice'], z['cfg_prz_tipo'],
            z['cfg_prz_larghezza_da_mm'] is not None, z['cfg_prz_importo'])
        riga['cfg_prz_id'] = _id('prezzo', NUOVO, str(z['cfg_prz_id']))
        riga['cfg_prz_cfg_lis_id'] = nuovo
        copiati.append(riga)
    if copiati:
        op.bulk_insert(_tabella('prezzi', *copiati[0].keys()), copiati)


def downgrade() -> None:
    # Niente downgrade: i dati non si cancellano (CLAUDE.md, regola zero 5).
    raise NotImplementedError("Le migrazioni non si annullano")
