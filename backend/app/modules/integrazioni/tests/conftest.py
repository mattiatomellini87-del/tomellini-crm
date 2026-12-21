"""Impostazioni dei test del modulo Integrazioni. Solo dati finti, mai dati reali di clienti.

Il modello IA è sostituito da un client finto: nessuna chiamata esterna.
"""

import pytest
from sqlalchemy import text

from app.core import service as core
from app.core.db import motore


@pytest.fixture(autouse=True)
def pulizia():
    servizi = dict(core._servizi)
    yield
    # I servizi registrati dai test (es. ricaricando events.py) non restano per i test degli altri moduli.
    core._servizi.clear()
    core._servizi.update(servizi)
    with motore().begin() as conn:
        conn.execute(
            text(
                "TRUNCATE integrazioni.richieste_ia, integrazioni.ricezioni, integrazioni.invii, integrazioni.interni, "
                "anagrafiche.contatti_documenti, anagrafiche.contatti, core.documenti, core.eventi, core.audit, core.utenti CASCADE"
            )
        )
