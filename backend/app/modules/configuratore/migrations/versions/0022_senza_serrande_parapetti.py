"""serrande e parapetti tolti dalle varianti dei serramenti in alluminio

Revision ID: 0022
Revises: 0021
Create Date: 2026-12-17

Specifica 03, Allegato R.8 (Mattia, 17/12/2026: "nella sezione vetri e accessori togli serrande e parapetti").
Solo dati: i gruppi di varianti "Serrande" (TOM_SARACINESCE_NEW) e "Parapetti - recinzioni - Cancelli"
(TOM_PARAPE_E_RECINZ) si ARCHIVIANO come opzioni degli articoli del gruppo "Serramenti alluminio" (TOM_SERRAMENTI).
Nulla si cancella: opzioni, valori e prezzi restano nel database. Le scale tengono i parapetti; serrande e
parapetti restano vendibili come articoli a sé.
"""

from alembic import op

revision = '0022'
down_revision = '0021'
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("""
        UPDATE configuratore.opzioni SET cfg_opz_stato = 'archiviata', cfg_opz_modificato_il = now()
        WHERE cfg_opz_stato <> 'archiviata'
          AND cfg_opz_codice IN ('TOM_SARACINESCE_NEW', 'TOM_PARAPE_E_RECINZ')
          AND cfg_opz_cfg_prd_id IN (
              SELECT p.cfg_prd_id FROM configuratore.prodotti p
              JOIN configuratore.categorie c ON c.cfg_cat_id = p.cfg_prd_cfg_cat_id
              WHERE c.cfg_cat_codice = 'TOM_SERRAMENTI')
    """)


def downgrade() -> None:
    raise NotImplementedError("Le migrazioni non si annullano")
