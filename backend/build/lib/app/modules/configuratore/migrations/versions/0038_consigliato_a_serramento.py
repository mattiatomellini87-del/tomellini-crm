"""prezzi consigliati con materiale, ore di officina e montaggio a parte

Revision ID: 0038
Revises: 0037
Create Date: 2026-12-29

Specifica 03, Allegato P.17 (Mattia, 29/12/2026: "il consigliato lo facciamo con costi materiale, ore officina, 10% costi
generali e 20% margine, il montaggio in cantiere lo calcoli tu come da allegato"). Solo dati: per gli articoli con una stima
aggiunge una riga di prezzo senza il +20% sul materiale e senza le ore di cantiere, che si contano sull'intero preventivo.
I profili dei serramenti hanno il costo del materiale al m² vero e le ore di officina a serramento intero.
Il prezzo Tomellini non cambia e le righe precedenti restano.
"""

from datetime import date

from alembic import op

from app.modules.configuratore.migrations.stime import applica_tornata

revision = '0038'
down_revision = '0037'
branch_labels = None
depends_on = None


def upgrade() -> None:
    applica_tornata(op.get_bind(), '2026-12-e', date(2026, 12, 29))


def downgrade() -> None:
    raise NotImplementedError("Le migrazioni non si annullano")
