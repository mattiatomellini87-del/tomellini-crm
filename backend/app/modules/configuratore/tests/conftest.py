"""Impostazioni dei test del modulo Configuratore. Solo dati finti, mai dati reali di clienti.

Il catalogo C77K e il listino LIS-2027-01 vengono dalla migrazione 0002 e restano tra un test e l'altro:
si puliscono solo le configurazioni e le tabelle di core usate dai test.
"""

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text

from app.core import service as core
from app.core.db import motore, nuova_sessione
from app.core.schemas import NuovoUtente, Ruolo
from app.modules.configuratore import service
from app.modules.configuratore.schemas import DatiConfigurazione, Scelta

TABELLE = (
    "configuratore.configurazioni_distinte, configuratore.configurazioni_righe, configuratore.configurazioni, "
    "core.audit, core.eventi, core.utenti"
)

# Scelte standard di una finestra C77K: i test cambiano solo quello che serve.
SCELTE_BASE = {
    "TIPOLOGIA": ["ANTE_2"],
    "APERTURA": ["BATTENTE"],
    "USO": ["FINESTRA"],
    "ESTETICA": ["PIANO"],
    "CERNIERE": ["VISTA"],
    "VETRO": ["DOPPIO"],
    "FINITURA": ["VERNICIATO"],
    "COLORE_INTERNO": ["RAL_9010"],
    "MANIGLIA": ["STANDARD"],
    "POSA": ["SOLO_FORNITURA"],
}


@pytest.fixture(autouse=True)
def pulizia():
    yield
    with motore().begin() as conn:
        conn.execute(text(f"TRUNCATE {TABELLE} CASCADE"))


@pytest.fixture
def c77k(sessione):
    """Id del prodotto AluK C77K caricato dalla migrazione."""
    return next(p.id for p in service.elenca_prodotti(sessione) if p.codice == "ALU-C77K")


@pytest.fixture
def dati(c77k):
    """Costruisce i dati di una configurazione: scelte=dict codice → lista di valori, testi=dict codice → testo."""

    def _dati(larghezza=1200, altezza=1400, scelte=None, testi=None, quantita=1, ante=None,
              sopraluce_mm=None) -> DatiConfigurazione:
        tutte = dict(SCELTE_BASE)
        tutte.update(scelte or {})
        elenco = [Scelta(opzione=k, valori=v) for k, v in tutte.items()]
        elenco += [Scelta(opzione=k, testo=t) for k, t in (testi or {}).items()]
        return DatiConfigurazione(
            prodotto_id=c77k, larghezza_mm=larghezza, altezza_mm=altezza, quantita=quantita, scelte=elenco,
            ante=ante or [], altezza_sopraluce_mm=sopraluce_mm,
        )

    return _dati


@pytest.fixture
def client():
    from app.main import crea_app

    with TestClient(crea_app()) as c:
        yield c


@pytest.fixture
def token_di():
    def _token(client, ruolo: Ruolo, email: str) -> dict:
        s = nuova_sessione()
        try:
            core.crea_utente(s, NuovoUtente(email=email, password="password-di-prova", ruolo=ruolo))
            s.commit()
        finally:
            s.close()
        r = client.post("/api/core/login", json={"email": email, "password": "password-di-prova"})
        assert r.status_code == 200, r.text
        return {"Authorization": f"Bearer {r.json()['access_token']}"}

    return _token
