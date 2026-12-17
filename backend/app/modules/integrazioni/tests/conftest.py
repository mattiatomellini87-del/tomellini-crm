"""Impostazioni dei test del modulo Integrazioni. Solo dati finti, mai dati reali di clienti.

Il modello IA è sostituito da un client finto: nessuna chiamata esterna.
"""

import pytest
from sqlalchemy import text

from app.core.db import motore


@pytest.fixture(autouse=True)
def pulizia():
    yield
    with motore().begin() as conn:
        conn.execute(text("TRUNCATE integrazioni.richieste_ia"))
