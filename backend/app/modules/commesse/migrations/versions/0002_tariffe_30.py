"""tariffe officina e cantiere a 30 €/h (Mattia, 25/12/2026)

Revision ID: 0002
Revises: 0001
Create Date: 2026-12-25

Solo dati: nessuna colonna aggiunta, rinominata o cancellata.
"""

from alembic import op

revision = '0002'
down_revision = '0001'
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute(
        "UPDATE commesse.impostazioni SET com_imp_tariffa_officina = 30, com_imp_tariffa_cantiere = 30, "
        "com_imp_modificato_il = now()"
    )
    op.execute(
        "UPDATE commesse.commesse SET com_com_tariffa_officina = 30, com_com_modificato_il = now() "
        "WHERE com_com_tariffa_officina IS NOT NULL"
    )
    op.execute(
        "UPDATE commesse.commesse SET com_com_tariffa_cantiere = 30, com_com_modificato_il = now() "
        "WHERE com_com_tariffa_cantiere IS NOT NULL"
    )
    op.execute(
        "UPDATE commesse.costi SET com_cos_prezzo_unitario = 30, "
        "com_cos_importo = round(com_cos_quantita * 30, 2), com_cos_modificato_il = now() "
        "WHERE com_cos_categoria IN ('ore_officina', 'ore_cantiere') "
        "AND com_cos_fonte_prezzo = 'tariffa_oraria' AND com_cos_quantita IS NOT NULL "
        "AND com_cos_prezzo_unitario <> 30"
    )


def downgrade() -> None:
    raise NotImplementedError("Le migrazioni non si annullano")
