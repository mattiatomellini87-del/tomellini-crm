"""prezzi consigliati: tornata di gennaio 2027

Revision ID: 0041
Revises: 0040
Create Date: 2027-01-01

Specifica 03, Allegati P.8, P.13 e P.17. Solo dati: aggiunge le righe di prezzo con le stime di
`migrations/dati/stime/2027-01.csv`, valide dal 01/01/2027. Il prezzo Tomellini non cambia e le righe precedenti restano.
"""

from datetime import date

from alembic import op

from app.modules.configuratore.migrations.stime import applica_tornata

revision = '0041'
down_revision = '0040'
branch_labels = None
depends_on = None


def upgrade() -> None:
    applica_tornata(op.get_bind(), '2027-01', date(2027, 1, 1))


def downgrade() -> None:
    raise NotImplementedError("Le migrazioni non si annullano")
