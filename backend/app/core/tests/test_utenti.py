import pytest

from app.core import service
from app.core.schemas import NuovoUtente, Ruolo
from app.core.tests.conftest import crea_utente_test


def test_login_corretto_e_sbagliato(sessione):
    crea_utente_test(Ruolo.UFFICIO, "ufficio@esempio.test")
    assert service.login(sessione, "UFFICIO@esempio.test", "password-di-prova") is not None
    assert service.login(sessione, "ufficio@esempio.test", "sbagliata") is None
    assert service.login(sessione, "nessuno@esempio.test", "password-di-prova") is None


def test_password_salvata_solo_come_hash(sessione):
    utente = crea_utente_test(Ruolo.AGENTE, "agente@esempio.test")
    from app.core import repository

    riga = repository.utente_per_id(sessione, utente.id)
    assert riga.cor_ute_password_hash != "password-di-prova"
    assert riga.cor_ute_password_hash.startswith("$argon2")


def test_email_doppia_rifiutata(sessione):
    dati = NuovoUtente(email="doppio@esempio.test", password="password-di-prova", ruolo=Ruolo.UFFICIO)
    service.crea_utente(sessione, dati)
    with pytest.raises(service.ErroreCore):
        service.crea_utente(sessione, dati)


def test_utente_disattivato_non_entra(sessione):
    utente = crea_utente_test(Ruolo.CANTIERE, "cantiere@esempio.test")
    service.imposta_attivo(sessione, utente.id, False)
    assert service.login(sessione, "cantiere@esempio.test", "password-di-prova") is None


def test_creazione_utente_registrata_in_audit(sessione):
    utente = service.crea_utente(
        sessione, NuovoUtente(email="audit@esempio.test", password="password-di-prova", ruolo=Ruolo.UFFICIO)
    )
    storico = service.audit.storico(sessione, utente.id)
    assert [r["azione"] for r in storico] == ["crea"]
    assert "cor_ute_password_hash" not in storico[0]["dopo"]


def test_api_me_richiede_login(client):
    assert client.get("/api/core/me").status_code == 401
    assert client.get("/api/core/me", headers={"Authorization": "Bearer falso"}).status_code == 401


def test_api_login_e_me(client, token_di):
    intestazioni = token_di(client, Ruolo.UFFICIO, "me@esempio.test")
    r = client.get("/api/core/me", headers=intestazioni)
    assert r.status_code == 200
    assert r.json()["ruolo"] == "ufficio"


def test_solo_amministratore_crea_utenti(client, token_di):
    ufficio = token_di(client, Ruolo.UFFICIO, "u1@esempio.test")
    admin = token_di(client, Ruolo.AMMINISTRATORE, "admin@esempio.test")
    nuovo = {"email": "nuovo@esempio.test", "password": "password-di-prova", "ruolo": "agente"}
    assert client.post("/api/core/utenti", json=nuovo, headers=ufficio).status_code == 403
    r = client.post("/api/core/utenti", json=nuovo, headers=admin)
    assert r.status_code == 201, r.text
    assert r.json()["ruolo"] == "agente"
