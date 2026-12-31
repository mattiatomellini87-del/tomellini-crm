"""Impostazioni dei test del modulo Agenti IA. Solo dati finti, mai dati reali di clienti.

VIES e modello IA sono sostituiti da finti: nessuna chiamata esterna.
"""

from datetime import UTC, datetime

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text

from app.core import service as core
from app.core.db import motore, nuova_sessione
from app.core.schemas import ErroreModelloIA, EsitoPartitaIva, NuovoUtente, Ruolo

TABELLE = (
    "agenti_ia.duplicati, agenti_ia.modifiche, agenti_ia.esecuzioni, agenti_ia.percorsi, agenti_ia.impostazioni, "
    "anagrafiche.contatti_documenti, anagrafiche.contatti, anagrafiche.recapiti, anagrafiche.indirizzi, "
    "anagrafiche.referenti, anagrafiche.soggetti, "
    "core.calendario, core.documenti, core.audit, core.eventi, core.utenti"
)


@pytest.fixture(autouse=True)
def pulizia():
    yield
    with motore().begin() as conn:
        conn.execute(text(f"TRUNCATE {TABELLE} CASCADE"))


class ViesFinto:
    """Risponde con i dati preparati dal test: {partita_iva: nome} (None = P.IVA non attiva)."""

    def __init__(self):
        self.archivio: dict[str, str | None] = {}
        self.chiamate: list[str] = []

    def verifica_partita_iva(self, partita_iva: str, paese: str = "IT") -> EsitoPartitaIva:
        self.chiamate.append(partita_iva)
        nome = self.archivio.get(partita_iva)
        return EsitoPartitaIva(
            partita_iva=partita_iva, paese=paese, valida=nome is not None, nome=nome, verificata_il=datetime.now(UTC)
        )


class ModelloFinto:
    """Restituisce la risposta preparata dal test, o solleva l'errore indicato."""

    def __init__(self):
        self.risposta: dict | None = None
        self.errore: Exception | None = None
        self.chiamate: list[dict] = []

    def genera_json(self, istruzioni: str, testo: str, schema: dict) -> dict:
        self.chiamate.append({"istruzioni": istruzioni, "testo": testo, "schema": schema})
        if self.errore:
            raise self.errore
        if self.risposta is None:
            raise ErroreModelloIA("nessuna risposta preparata")
        return self.risposta


@pytest.fixture
def vies(monkeypatch):
    finto = ViesFinto()
    monkeypatch.setitem(core._servizi, "dati_aziendali", finto)
    return finto


@pytest.fixture
def modello(monkeypatch):
    finto = ModelloFinto()
    monkeypatch.setitem(core._servizi, "modello_ia", finto)
    return finto


@pytest.fixture
def senza_servizi(monkeypatch):
    monkeypatch.delitem(core._servizi, "dati_aziendali", raising=False)
    monkeypatch.delitem(core._servizi, "modello_ia", raising=False)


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
