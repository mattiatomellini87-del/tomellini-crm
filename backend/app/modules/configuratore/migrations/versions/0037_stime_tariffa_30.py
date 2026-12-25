"""prezzi consigliati con la tariffa oraria a 30 euro

Revision ID: 0037
Revises: 0036
Create Date: 2026-12-23

Specifica 03, Allegato P.14 (Mattia, 23/12/2026: "imposta di base per tutti i nostri listini tariffa oraria 30" e "si fai
30 anche per i consigliati"). Solo dati: per i 93 articoli la cui stima nasce da materiale e ore aggiunge una riga di
prezzo con la stima ricalcolata a 30 euro l'ora. Il prezzo Tomellini non cambia e le righe precedenti restano.
"""

from datetime import date

from alembic import op

from app.modules.configuratore.migrations.stime import applica_tornata

revision = '0037'
down_revision = '0036'
branch_labels = None
depends_on = None


def upgrade() -> None:
    applica_tornata(op.get_bind(), '2026-12-d', date(2026, 12, 23))


def downgrade() -> None:
    raise NotImplementedError("Le migrazioni non si annullano")
