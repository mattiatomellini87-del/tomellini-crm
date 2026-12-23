"""fonte e composizione dei prezzi consigliati

Revision ID: 0036
Revises: 0035
Create Date: 2026-12-23

Specifica 03, Allegato P.13 (Mattia, 23/12/2026: "dobbiamo sapere tu da dove hai ricavato quel prezzo" e "costo materiale,
ore officina, ore montaggio, 10% costi generali e 20% utile"). Aggiunge sei colonne vuote a configuratore.prezzi e le
compila per le righe che hanno ancora la stima e la fonte delle tornate del 2026 (file dati/fonti_composizioni.csv).
Prezzo nostro, prezzo consigliato e testo della fonte non cambiano. Le righe con una stima diversa restano vuote:
a schermo si legge "Fonte non indicata".
"""

import csv
from decimal import Decimal

import sqlalchemy as sa
from alembic import op

from app.modules.configuratore.migrations.stime import CARTELLA, leggi_file

revision = '0036'
down_revision = '0035'
branch_labels = None
depends_on = None

S = 'configuratore'
# In ordine di applicazione: per ogni articolo vale l'ultima stima.
FILE_STIME = [CARTELLA.parent / 'stime_consigliate.csv',
              *(CARTELLA / f'{n}.csv' for n in ('2026-12', '2026-12-b', '2026-12-c'))]


def _righe() -> list[dict]:
    stime = {}
    for percorso in FILE_STIME:
        stime.update(leggi_file(percorso))
    righe = []
    with (CARTELLA.parent / 'fonti_composizioni.csv').open(encoding='utf-8', newline='') as f:
        for r in csv.DictReader(f, delimiter=';'):
            stima = stime[r['codice_articolo']]
            if stima.importo != Decimal(r['importo']):
                raise ValueError(f"Stima diversa per {r['codice_articolo']}")
            composta = bool(r['composizione'])
            righe.append({
                'codice': r['codice_articolo'], 'importo': stima.importo, 'fonte': stima.fonte,
                'tipo': r['tipo_fonte'], 'breve': r['fonte_breve'],
                'materiale': Decimal(r['costo_materiale']) if composta else None,
                'officina': Decimal(r['ore_officina']) if composta else None,
                'montaggio': Decimal(r['ore_montaggio']) if composta else None,
                'composizione': r['composizione'] or None,
            })
    return righe


def upgrade() -> None:
    op.add_column('prezzi', sa.Column('cfg_prz_tipo_fonte_consigliato', sa.Text()), schema=S)
    op.add_column('prezzi', sa.Column('cfg_prz_fonte_breve_consigliato', sa.Text()), schema=S)
    op.add_column('prezzi', sa.Column('cfg_prz_costo_materiale_consigliato', sa.Numeric(12, 2)), schema=S)
    op.add_column('prezzi', sa.Column('cfg_prz_ore_officina_consigliato', sa.Numeric(8, 2)), schema=S)
    op.add_column('prezzi', sa.Column('cfg_prz_ore_montaggio_consigliato', sa.Numeric(8, 2)), schema=S)
    op.add_column('prezzi', sa.Column('cfg_prz_composizione_consigliato', sa.Text()), schema=S)

    conn = op.get_bind()
    conn.execute(sa.text("""
        CREATE TEMPORARY TABLE tmp_fonti (codice text PRIMARY KEY, importo numeric, fonte text, tipo text, breve text,
            materiale numeric, officina numeric, montaggio numeric, composizione text) ON COMMIT DROP
    """))
    conn.execute(sa.text("""
        INSERT INTO tmp_fonti VALUES (:codice, :importo, :fonte, :tipo, :breve, :materiale, :officina, :montaggio,
                                      :composizione)
    """), _righe())
    # Il codice è quello della variante, o della voce se la riga non ha variante.
    conn.execute(sa.text(f"""
        UPDATE {S}.prezzi z SET
            cfg_prz_tipo_fonte_consigliato = t.tipo, cfg_prz_fonte_breve_consigliato = t.breve,
            cfg_prz_costo_materiale_consigliato = t.materiale, cfg_prz_ore_officina_consigliato = t.officina,
            cfg_prz_ore_montaggio_consigliato = t.montaggio, cfg_prz_composizione_consigliato = t.composizione
        FROM (SELECT z2.cfg_prz_id AS id, COALESCE(v.cfg_val_codice_esterno, p.cfg_prd_codice_esterno) AS codice
              FROM {S}.prezzi z2
              JOIN {S}.prodotti p ON p.cfg_prd_id = z2.cfg_prz_cfg_prd_id
              LEFT JOIN {S}.valori v ON v.cfg_val_id = z2.cfg_prz_cfg_val_id
              WHERE z2.cfg_prz_importo_consigliato IS NOT NULL
                AND (z2.cfg_prz_cfg_val_id IS NULL OR v.cfg_val_codice_esterno IS NOT NULL)) c
        JOIN tmp_fonti t ON t.codice = c.codice
        WHERE z.cfg_prz_id = c.id AND z.cfg_prz_importo_consigliato = t.importo
          AND z.cfg_prz_fonte_consigliato = t.fonte
    """))


def downgrade() -> None:
    raise NotImplementedError("Le migrazioni non si annullano")
