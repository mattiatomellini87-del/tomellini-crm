"""agenti_ia: colonne del decisore nel formato <mod>_<tab>_cor_ute_id

Revision ID: 0002
Revises: 0001
Create Date: 2026-12-05

Aggiunge aia_mod_decisore_cor_ute_id e aia_dup_decisore_cor_ute_id e ci copia i valori di
aia_mod_deciso_da e aia_dup_deciso_da, che restano nel database come DEPRECATE (specifica 08, decisione 15).
Regola: le migrazioni possono solo AGGIUNGERE colonne, tabelle e indici.
"""

import sqlalchemy as sa
from alembic import op

revision = '0002'
down_revision = '0001'
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column('modifiche', sa.Column('aia_mod_decisore_cor_ute_id', sa.Uuid(), nullable=True), schema='agenti_ia')
    op.add_column('duplicati', sa.Column('aia_dup_decisore_cor_ute_id', sa.Uuid(), nullable=True), schema='agenti_ia')
    op.execute(
        "UPDATE agenti_ia.modifiche SET aia_mod_decisore_cor_ute_id = aia_mod_deciso_da "
        "WHERE aia_mod_decisore_cor_ute_id IS NULL AND aia_mod_deciso_da IS NOT NULL"
    )
    op.execute(
        "UPDATE agenti_ia.duplicati SET aia_dup_decisore_cor_ute_id = aia_dup_deciso_da "
        "WHERE aia_dup_decisore_cor_ute_id IS NULL AND aia_dup_deciso_da IS NOT NULL"
    )


def downgrade() -> None:
    raise NotImplementedError("Le migrazioni non si annullano: si aggiunge solo.")
