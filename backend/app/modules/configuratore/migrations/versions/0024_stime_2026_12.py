"""stime dei prezzi consigliati, tornata di dicembre 2026 (serramenti e scuri AluK, smontaggio)

Revision ID: 0024
Revises: 0023
Create Date: 2026-12-17

Specifica 03, Allegato P.8 (Mattia, 17/12/2026: "se trovi un listino caricato da me i prezzi li carichi da listino,
altrimenti cerca su internet" e "la posa inseriscila tu come stima"). Solo dati: aggiunge righe di prezzo con la
nuova stima (cfg_prz_valido_dal = 17/12/2026); il prezzo Tomellini non cambia e le righe precedenti restano.
"""

from datetime import date

from alembic import op

from app.modules.configuratore.migrations.stime import applica_tornata

revision = '0024'
down_revision = '0023'
branch_labels = None
depends_on = None


def upgrade() -> None:
    applica_tornata(op.get_bind(), '2026-12', date(2026, 12, 17))


def downgrade() -> None:
    raise NotImplementedError("Le migrazioni non si annullano")
