"""maniglia predefinita del C77K: AluK NOVAE

Revision ID: 0010
Revises: 0009
Create Date: 2026-12-12

Decisione di Mattia del 12/12/2026 (specifica 03, Allegato A §2): sulla finestra AluK C77K la maniglia
proposta all'apertura è la AluK NOVAE. Il prezzo non cambia (+35 € a pezzo nel listino).
Cambia solo il valore predefinito dell'opzione MANIGLIA del prodotto ALU-C77K; nessuna colonna toccata.
Le configurazioni già salvate restano come sono.
"""

import sqlalchemy as sa
from alembic import op

revision = '0010'
down_revision = '0009'
branch_labels = None
depends_on = None

S = 'configuratore'


def upgrade() -> None:
    op.get_bind().execute(sa.text(f"""
        UPDATE {S}.opzioni o
        SET cfg_opz_predefinito_cfg_val_id = v.cfg_val_id
        FROM {S}.prodotti p, {S}.valori v
        WHERE o.cfg_opz_cfg_prd_id = p.cfg_prd_id
          AND p.cfg_prd_codice = 'ALU-C77K'
          AND o.cfg_opz_codice = 'MANIGLIA'
          AND v.cfg_val_cfg_opz_id = o.cfg_opz_id
          AND v.cfg_val_codice = 'NOVAE'
    """))


def downgrade() -> None:
    # Niente downgrade: le migrazioni non si annullano (CLAUDE.md).
    raise NotImplementedError("Le migrazioni non si annullano")
