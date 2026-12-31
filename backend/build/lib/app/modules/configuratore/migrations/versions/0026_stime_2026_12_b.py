"""stime dei prezzi consigliati, seconda tornata di dicembre 2026 (tutti gli articoli ancora senza stima)

Revision ID: 0026
Revises: 0025
Create Date: 2026-12-17

Specifica 03, Allegato P.8 (Mattia, 17/12/2026: "vedo ancora che molti prezzi non hanno le tue stime (tipo inferriate),
me la aggiungi?"). Solo dati: aggiunge righe di prezzo con la nuova stima (cfg_prz_valido_dal = 17/12/2026) per 346
articoli; il prezzo Tomellini non cambia e le righe precedenti restano.
"""

from datetime import date

from alembic import op

from app.modules.configuratore.migrations.stime import applica_tornata

revision = '0026'
down_revision = '0025'
branch_labels = None
depends_on = None


def upgrade() -> None:
    applica_tornata(op.get_bind(), '2026-12-b', date(2026, 12, 17))


def downgrade() -> None:
    raise NotImplementedError("Le migrazioni non si annullano")
