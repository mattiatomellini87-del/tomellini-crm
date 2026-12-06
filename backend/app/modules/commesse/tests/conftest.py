"""Impostazioni dei test del modulo Commesse. Solo dati finti, mai dati reali di clienti."""

import uuid
from decimal import Decimal

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text

from app.core import service as core
from app.core.db import motore, nuova_sessione
from app.core.schemas import NuovoUtente, Ruolo
from app.modules.anagrafiche import service as anagrafiche
from app.modules.anagrafiche.schemas import DatiSoggetto, TipoSoggetto
from app.modules.commesse import service
from app.modules.commesse.schemas import PreventivoFirmato

TABELLE = (
    "commesse.documenti, commesse.ricavi, commesse.costi, commesse.mancanze, commesse.commesse, "
    "agenti_ia.duplicati, agenti_ia.modifiche, agenti_ia.esecuzioni, "
    "anagrafiche.contatti_documenti, anagrafiche.contatti, anagrafiche.recapiti, anagrafiche.indirizzi, "
    "anagrafiche.referenti, anagrafiche.soggetti, "
    "core.calendario, core.documenti, core.audit, core.eventi, core.utenti"
)


@pytest.fixture(autouse=True)
def pulizia():
    yield
    with motore().begin() as conn:
        conn.execute(text(f"TRUNCATE {TABELLE} CASCADE"))
        # Le impostazioni generali tornano ai valori iniziali della migrazione.
        conn.execute(
            text(
                "UPDATE commesse.impostazioni SET com_imp_tariffa_officina = 35, com_imp_tariffa_cantiere = 35, "
                "com_imp_perc_costi_generali = 10, com_imp_perc_utile_target = 20"
            )
        )


@pytest.fixture
def cliente(sessione):
    return anagrafiche.crea_soggetto(
        sessione, DatiSoggetto(tipo=TipoSoggetto.AZIENDA, ragione_sociale="Cliente Finto Srl")
    )


@pytest.fixture
def firmato(cliente):
    """Dati di un preventivo firmato finto (come l'evento preventivi.preventivo_firmato)."""

    def _firmato(**altro) -> PreventivoFirmato:
        dati = dict(
            pre_pre_id=uuid.uuid4(),
            pre_ver_id=uuid.uuid4(),
            ana_sog_id=cliente.id,
            metodo="codice_whatsapp",
            totale_imponibile=Decimal("10000.00"),
            totale=Decimal("12200.00"),
        )
        dati.update(altro)
        return PreventivoFirmato(**dati)

    return _firmato


@pytest.fixture
def commessa(sessione, firmato):
    return service.crea_da_preventivo(sessione, firmato())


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
