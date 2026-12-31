"""sezione Articoli: descrizione interna, nascondi nel PDF, importo compreso, prezzi con data

Revision ID: 0021
Revises: 0020
Create Date: 2026-12-16

Specifica 03, Allegato R (approvato da Mattia il 16/12/2026). Solo colonne nuove:
- prodotti.cfg_prd_descrizione_interna: descrizione per l'ufficio, mai nel PDF;
- prodotti.cfg_prd_nascondi_pdf e cfg_prd_importo_compreso: bandierine proposte alla riga del preventivo;
- prezzi.cfg_prz_valido_dal: data da cui vale una riga di prezzo aggiunta dopo (vuota = da inizio listino),
  così un prezzo cambiato non sovrascrive quello vecchio.
"""

import sqlalchemy as sa
from alembic import op

revision = '0021'
down_revision = '0020'
branch_labels = None
depends_on = None

S = 'configuratore'


def upgrade() -> None:
    op.add_column('prodotti', sa.Column('cfg_prd_descrizione_interna', sa.Text()), schema=S)
    op.add_column('prodotti', sa.Column('cfg_prd_nascondi_pdf', sa.Boolean(), nullable=False,
                                        server_default=sa.false()), schema=S)
    op.add_column('prodotti', sa.Column('cfg_prd_importo_compreso', sa.Boolean(), nullable=False,
                                        server_default=sa.false()), schema=S)
    op.add_column('prezzi', sa.Column('cfg_prz_valido_dal', sa.Date()), schema=S)


def downgrade() -> None:
    # Niente downgrade: le colonne non si cancellano (CLAUDE.md, sezione 5-bis).
    raise NotImplementedError("Le migrazioni non si annullano")
