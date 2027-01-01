"""Scrivi al cliente (sezione 5.10): email dal CRM e WhatsApp mandati dall'app. Solo dati di prova, nessun invio vero."""

import uuid

from app.core.schemas import Ruolo
from app.modules.anagrafiche.tests.test_risposte_whatsapp import messaggi  # noqa: F401

CELL, EMAIL = "+393330000009", "prova@esempio.test"


def _cliente(client, auth):
    sid = client.post("/api/anagrafiche/soggetti", json={"tipo": "privato", "nome": "Scrivi"}, headers=auth).json()["id"]
    client.post(f"/api/anagrafiche/soggetti/{sid}/recapiti", json={"tipo": "email", "valore": EMAIL}, headers=auth)
    client.post(f"/api/anagrafiche/soggetti/{sid}/recapiti", json={"tipo": "cellulare", "valore": CELL}, headers=auth)
    return sid


def test_email_al_cliente(client, token_di, messaggi):  # noqa: F811
    auth = token_di(client, Ruolo.UFFICIO, "ufficio@esempio.test")
    sid = _cliente(client, auth)
    corpo = {"soggetto_id": sid, "destinatario": "Prova@Esempio.test", "oggetto": "", "testo": " Buongiorno ", "chiave": str(uuid.uuid4())}
    r = client.post("/api/anagrafiche/email", data=corpo, files={"file": ("scheda.pdf", b"%PDF-1.4 prova")}, headers=auth)
    assert r.status_code == 202
    (richiesta,) = messaggi.richieste
    assert (richiesta.canale, richiesta.destinatario, richiesta.oggetto, richiesta.testo) == (
        "email", EMAIL, "Tomellini Corporation", "Buongiorno",
    )
    assert str(richiesta.riferimento_id) == sid and len(richiesta.allegati) == 1

    altro = {**corpo, "destinatario": "estraneo@esempio.test", "chiave": str(uuid.uuid4())}
    assert client.post("/api/anagrafiche/email", data=altro, headers=auth).status_code == 400
    vuoto = {**corpo, "testo": " ", "chiave": str(uuid.uuid4())}
    assert client.post("/api/anagrafiche/email", data=vuoto, headers=auth).status_code == 400


def test_whatsapp_dall_app_resta_nella_conversazione(client, token_di):
    auth = token_di(client, Ruolo.UFFICIO, "ufficio@esempio.test")
    cantiere = token_di(client, Ruolo.CANTIERE, "cantiere@esempio.test")
    sid = _cliente(client, auth)
    corpo = {"numero": "333 000 0009", "testo": "Buongiorno, le abbiamo inviato il preventivo", "chiave": str(uuid.uuid4())}
    url = f"/api/anagrafiche/soggetti/{sid}/whatsapp-da-app"
    r = client.post(url, json=corpo, headers=auth)
    assert r.status_code == 201
    assert (r.json()["canale"], r.json()["direzione"], r.json()["mittente"]) == ("whatsapp", "uscita", CELL)
    assert client.post(url, json=corpo, headers=auth).json()["id"] == r.json()["id"]  # doppio clic
    timeline = client.get(f"/api/anagrafiche/soggetti/{sid}/timeline", headers=auth).json()
    assert [c["testo"] for c in timeline] == [corpo["testo"]]

    assert client.post(url, json={**corpo, "numero": "+393339999999"}, headers=auth).status_code == 400
    assert client.post(url, json=corpo, headers=cantiere).status_code == 403
