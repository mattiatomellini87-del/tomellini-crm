import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text

from app.core import service
from app.core.db import motore, nuova_sessione
from app.core.schemas import NuovoUtente, Ruolo


@pytest.fixture(autouse=True)
def pulizia():
    servizi = dict(service._servizi)
    lavori = dict(service._lavori)
    visibili = dict(service._visibili_ai_tecnici)
    # Ogni test del Core vede solo i lavori che registra lui (non quelli degli altri moduli).
    service._lavori.clear()
    yield
    service._servizi.clear()
    service._servizi.update(servizi)
    service._lavori.clear()
    service._lavori.update(lavori)
    service._visibili_ai_tecnici.clear()
    service._visibili_ai_tecnici.update(visibili)
    with motore().begin() as conn:
        conn.execute(
            text("TRUNCATE core.calendario, core.documenti, core.audit, core.eventi, core.lavori, core.utenti CASCADE")
        )


@pytest.fixture
def client():
    from app.main import crea_app

    with TestClient(crea_app()) as c:
        yield c


def crea_utente_test(ruolo: Ruolo, email: str, password: str = "password-di-prova"):
    s = nuova_sessione()
    try:
        utente = service.crea_utente(
            s, NuovoUtente(email=email, password=password, nome="Prova", cognome="Test", ruolo=ruolo)
        )
        s.commit()
        return utente
    finally:
        s.close()


@pytest.fixture
def token_di():
    def _token(client, ruolo: Ruolo, email: str) -> dict:
        crea_utente_test(ruolo, email)
        r = client.post("/api/core/login", json={"email": email, "password": "password-di-prova"})
        assert r.status_code == 200, r.text
        return {"Authorization": f"Bearer {r.json()['access_token']}"}

    return _token
