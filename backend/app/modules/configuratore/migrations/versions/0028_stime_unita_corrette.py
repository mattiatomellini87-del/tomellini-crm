"""stime dei prezzi consigliati con l'unità di misura corretta (54 articoli della migrazione 0027)

Revision ID: 0028
Revises: 0027
Create Date: 2026-12-17

Specifica 03, Allegato P.8 punto 10. La 0027 (Allegato P.10) ha portato a pezzo porte interne, REI, multiuso e
blindate, al metro battiscopa e parapetti in vetro, al m² 67CL TEST e PAN POLI 10 MM, azzerando il consigliato.
Qui si rimettono le stime nell'unità giusta (porte a pezzo). Solo dati, nessuna riga cancellata.
"""

from datetime import date

from alembic import op

from app.modules.configuratore.migrations.stime import applica_tornata

revision = '0028'
down_revision = '0027'
branch_labels = None
depends_on = None


def upgrade() -> None:
    applica_tornata(op.get_bind(), '2026-12-c', date(2026, 12, 17))


def downgrade() -> None:
    raise NotImplementedError("Le migrazioni non si annullano")
