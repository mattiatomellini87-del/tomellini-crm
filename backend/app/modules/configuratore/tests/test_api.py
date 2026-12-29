"""Endpoint HTTP: Ufficio e Amministratore; listini, materiali e Valida solo Amministratore (Allegato H)."""

from app.core.schemas import Ruolo


def _corpo(dati):
    return dati().model_dump(mode="json")


def test_agente_e_cantiere_non_accedono(client, token_di):
    for ruolo, email in ((Ruolo.AGENTE, "agente@prova.test"), (Ruolo.CANTIERE, "cantiere@prova.test")):
        h = token_di(client, ruolo, email)
        assert client.get("/api/configuratore/prodotti", headers=h).status_code == 403


def test_flusso_ufficio(client, token_di, dati):
    h = token_di(client, Ruolo.UFFICIO, "ufficio@prova.test")
    prodotti = client.get("/api/configuratore/prodotti", headers=h).json()
    c77k = next(p for p in prodotti if p["codice"] == "ALU-C77K")
    dettaglio = client.get(f"/api/configuratore/prodotti/{c77k['id']}", headers=h).json()
    assert any(o["codice"] == "TIPOLOGIA" for o in dettaglio["opzioni"])

    a = client.post("/api/configuratore/anteprima", json=_corpo(dati), headers=h)
    assert a.status_code == 200 and a.json()["prezzo"]["prezzo_unitario"] == "1144.08"

    r = client.post("/api/configuratore/configurazioni", json=_corpo(dati), headers=h)
    assert r.status_code == 201, r.text
    cid = r.json()["id"]
    assert client.get(f"/api/configuratore/configurazioni/{cid}", headers=h).status_code == 200
    assert client.put(f"/api/configuratore/configurazioni/{cid}", json=_corpo(dati), headers=h).status_code == 200
    v = client.post(f"/api/configuratore/configurazioni/{cid}/nuova-versione", headers=h)
    assert v.status_code == 201 and v.json()["versione"] == 2
    # Valida, listini e materiali: solo Amministratore (Allegato H, 09/12/2026).
    assert client.post(f"/api/configuratore/configurazioni/{cid}/valida", json={"nota": "ok"}, headers=h).status_code == 403
    assert client.get("/api/configuratore/listini", headers=h).status_code == 403
    assert client.get("/api/configuratore/materiali", headers=h).status_code == 403
    # Elenco delle configurazioni: solo Amministratore (Allegato AE, 29/12/2026).
    assert client.get("/api/configuratore/configurazioni", headers=h).status_code == 403
    assert client.get("/api/configuratore/configurazioni/00000000-0000-0000-0000-000000000000", headers=h).status_code == 404


def test_amministratore_accede(client, token_di, dati):
    h = token_di(client, Ruolo.AMMINISTRATORE, "admin@prova.test")
    assert client.get("/api/configuratore/listini", headers=h).status_code == 200
    cid = client.post("/api/configuratore/configurazioni", json=_corpo(dati), headers=h).json()["id"]
    assert client.get("/api/configuratore/configurazioni", headers=h).status_code == 200
    # Valida su una configurazione non fuori standard: errore 400 (non 403).
    assert client.post(f"/api/configuratore/configurazioni/{cid}/valida", json={"nota": "ok"}, headers=h).status_code == 400
