"""condizioni generali di vendita senza il punto 1 (condizioni di pagamento)

Revision ID: 0003
Revises: 0002
Create Date: 2026-12-09

Decisione di Mattia del 09/12/2026 (specifica 04): il pagamento si sceglie dal menu a tendina in cima al
preventivo, quindi nelle condizioni generali predefinite si toglie il punto 1 e si rinumerano gli altri (12 punti).
Si aggiorna solo il testo modello predefinito, e solo se è ancora quello della migrazione 0002 (non toccato a mano).
I preventivi già fatti tengono il testo copiato nella loro versione.

Regola: le migrazioni possono solo AGGIUNGERE colonne, tabelle e indici (qui cambia solo il testo di un modello).
"""

import importlib.util
import re
from pathlib import Path

import sqlalchemy as sa
from alembic import op

revision = '0003'
down_revision = '0002'
branch_labels = None
depends_on = None


def _migrazione_0002():
    percorso = Path(__file__).with_name("0002_testi_predefiniti.py")
    spec = importlib.util.spec_from_file_location("preventivi_0002_testi", percorso)
    modulo = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(modulo)
    return modulo


def senza_pagamento(testo: str) -> str:
    """Toglie il blocco "1. CONDIZIONI DI PAGAMENTO" e rinumera i punti successivi."""
    resto = testo.split("\n\n2. ", 1)[1]
    return re.sub(r"(?m)^(\d+)\. ", lambda m: f"{int(m.group(1)) - 1}. ", "2. " + resto)


def upgrade() -> None:
    m = _migrazione_0002()
    op.get_bind().execute(
        sa.text(
            "UPDATE preventivi.testi_modello SET pre_tmo_testo = :nuovo, pre_tmo_modificato_il = now() "
            "WHERE pre_tmo_id = :id AND pre_tmo_testo = :vecchio"
        ),
        {"id": m.ID_CONDIZIONI, "vecchio": m.CONDIZIONI, "nuovo": senza_pagamento(m.CONDIZIONI)},
    )


def downgrade() -> None:
    raise NotImplementedError("Le migrazioni non si annullano: i dati non si cancellano")
