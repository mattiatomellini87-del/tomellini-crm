"""Endpoint /api/agenti-ia e permessi per ruolo. Solo dati finti."""

from app.core.db import nuova_sessione
from app.core.schemas import Ruolo
from app.modules.anagrafiche import service as anagrafiche
from app.modules.anagrafiche.schemas import DatiSoggetto, TipoSoggetto

PIVA = "01234567897"


def _soggetto() -> str:
    s = nuova_sessione()
    try:
        sog = anagrafiche.crea_soggetto(
            s, DatiSoggetto(tipo=TipoSoggetto.AZIENDA, ragione_sociale="Infissi Finti Srl", partita_iva=PIVA)
        )
        s.commit()
        return str(sog.id)
    finally:
        s.close()


def test_rilancio_e_log(client, token_di, vies, modello):
    vies.archivio[PIVA] = "Infissi Finti Srl"
    ufficio = token_di(client, Ruolo.UFFICIO, "ufficio@esempio.test")
    cantiere = token_di(client, Ruolo.CANTIERE, "cantiere@esempio.test")
    sid = _soggetto()

    r = client.post("/api/agenti-ia/rilancia", json={"riferimento_id": sid}, headers=ufficio)
    assert r.status_code == 200, r.text
    assert r.json()["esito"] == "verificato"
    assert client.post("/api/agenti-ia/rilancia", json={"riferimento_id": sid}, headers=cantiere).status_code == 403

    r = client.get(f"/api/agenti-ia/esecuzioni/anagrafiche/{sid}", headers=cantiere)
    assert r.status_code == 200 and len(r.json()) == 1
    assert "Partita IVA attiva su VIES" in r.json()[0]["log"]

    assert client.get("/api/agenti-ia/proposte", headers=cantiere).status_code == 403
    assert client.get("/api/agenti-ia/proposte", headers=ufficio).json() == {"modifiche": [], "duplicati": []}


def test_proposta_inesistente(client, token_di):
    ufficio = token_di(client, Ruolo.UFFICIO, "ufficio@esempio.test")
    r = client.post(f"/api/agenti-ia/proposte/{_soggetto()}/conferma", headers=ufficio)
    assert r.status_code == 404


def test_ricontrollo_solo_amministratore(client, token_di):
    ufficio = token_di(client, Ruolo.UFFICIO, "ufficio@esempio.test")
    admin = token_di(client, Ruolo.AMMINISTRATORE, "admin@esempio.test")
    _soggetto()
    assert client.get("/api/agenti-ia/ricontrollo/stima", headers=ufficio).status_code == 403
    assert client.post("/api/agenti-ia/ricontrollo", headers=ufficio).status_code == 403
    r = client.get("/api/agenti-ia/ricontrollo/stima", headers=admin)
    assert r.status_code == 200 and r.json()["schede"] == 1
    r = client.post("/api/agenti-ia/ricontrollo", headers=admin)
    assert r.status_code == 202 and r.json()["schede"] == 1


def test_tempi_riferimento_permessi(client, token_di):
    ufficio = token_di(client, Ruolo.UFFICIO, "ufficio@esempio.test")
    agente = token_di(client, Ruolo.AGENTE, "agente@esempio.test")
    assert client.get("/api/agenti-ia/tempi-riferimento", headers=agente).status_code == 403
    r = client.get("/api/agenti-ia/tempi-riferimento", headers=ufficio, params={"categoria": "Finestra AluK C77K"})
    assert r.status_code == 200 and len(r.json()) == 9
