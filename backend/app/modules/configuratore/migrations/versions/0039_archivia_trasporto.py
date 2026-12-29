"""via la voce trasporto da serramenti e persiane

Revision ID: 0039
Revises: 0038
Create Date: 2026-12-29

Specifica 03, Allegato P.17 (Mattia, 29/12/2026: "Elimina la voce trasporto dai preventivi"). Il trasporto è compreso nelle
ore di "trasporto e montaggio". Solo dati: l'opzione TOM_TRASPORTO si ARCHIVIA su tutti gli articoli. Nulla si cancella:
opzioni, valori, prezzi e configurazioni salvate restano nel database. Lo smaltimento resta.
"""

from alembic import op

revision = '0039'
down_revision = '0038'
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("""
        UPDATE configuratore.opzioni SET cfg_opz_stato = 'archiviata', cfg_opz_modificato_il = now()
        WHERE cfg_opz_codice = 'TOM_TRASPORTO' AND cfg_opz_stato <> 'archiviata'
    """)


def downgrade() -> None:
    raise NotImplementedError("Le migrazioni non si annullano")
