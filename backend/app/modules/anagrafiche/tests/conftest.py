"""Impostazioni dei test del modulo Anagrafiche. Solo dati finti, mai dati reali di clienti."""

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text

from app.core import service as core
from app.core.db import motore, nuova_sessione
from app.core.schemas import NuovoUtente, Ruolo

TABELLE = (
    "anagrafiche.contatti_documenti, anagrafiche.contatti, anagrafiche.recapiti, anagrafiche.indirizzi, "
    "anagrafiche.referenti, anagrafiche.soggetti, "
    "core.calendario, core.documenti, core.audit, core.eventi, core.utenti"
)


@pytest.fixture(autouse=True)
def pulizia():
    yield
    with motore().begin() as conn:
        conn.execute(text(f"TRUNCATE {TABELLE} CASCADE"))


@pytest.fixture
def client():
    from app.main import crea_app

    with TestClient(crea_app()) as c:
        yield c


@pytest.fixture
def utente():
    s = nuova_sessione()
    try:
        u = core.crea_utente(
            s, NuovoUtente(email="operatore@esempio.test", password="password-di-prova", ruolo=Ruolo.UFFICIO)
        )
        s.commit()
        return u
    finally:
        s.close()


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
