"""colonne per il listino Tomellini: codice esterno, prezzo consigliato, quantità da formula

Revision ID: 0019
Revises: 0018
Create Date: 2026-12-16

Specifica 03, Allegato P (approvato da Mattia il 16/12/2026). Solo colonne nuove, facoltative:
- prodotti.cfg_prd_codice_esterno, valori.cfg_val_codice_esterno: codice dell'articolo nel programma preventivi;
- prezzi.cfg_prz_importo_consigliato e cfg_prz_fonte_consigliato: prezzo consigliato (stima) e da dove viene;
- prezzi.cfg_prz_formula_quantita e cfg_prz_minimo_quantita: quantità calcolata da una formula su L e H (mm)
  per le righe di tipo "formula", con il minimo fatturato.
"""

import sqlalchemy as sa
from alembic import op

revision = '0019'
down_revision = '0018'
branch_labels = None
depends_on = None

S = 'configuratore'


def upgrade() -> None:
    op.add_column('prodotti', sa.Column('cfg_prd_codice_esterno', sa.Text()), schema=S)
    op.add_column('valori', sa.Column('cfg_val_codice_esterno', sa.Text()), schema=S)
    op.add_column('prezzi', sa.Column('cfg_prz_importo_consigliato', sa.Numeric(12, 2)), schema=S)
    op.add_column('prezzi', sa.Column('cfg_prz_fonte_consigliato', sa.Text()), schema=S)
    op.add_column('prezzi', sa.Column('cfg_prz_formula_quantita', sa.Text()), schema=S)
    op.add_column('prezzi', sa.Column('cfg_prz_minimo_quantita', sa.Numeric(12, 3)), schema=S)


def downgrade() -> None:
    # Niente downgrade: le colonne non si cancellano (CLAUDE.md, sezione 5-bis).
    raise NotImplementedError("Le migrazioni non si annullano")
