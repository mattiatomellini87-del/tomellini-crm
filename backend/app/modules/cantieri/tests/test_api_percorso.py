"""API e permessi, e la prova del percorso completo: anagrafica → commessa → cantiere → ore e scontrino.

Senza il codice di Commesse la commessa è solo un id: Cantieri la conosce solo per id.
"""

import uuid
from datetime import date

from app.core.schemas import Ruolo
from app.modules.cantieri import events

from app.core.db import nuova_sessione

from .conftest import FOTO_JPEG, crea_commessa, elabora_eventi, lettura_buona


def _commessa() -> str:
    s = nuova_sessione()
    try:
        commessa_id = crea_commessa(s)
        s.commit()
        return str(commessa_id)
    finally:
        s.close()


def test_permessi(client, token_di):
    ufficio, _ = token_di(client, Ruolo.UFFICIO, "ufficio@esempio.test")
    ragazzo, _ = token_di(client, Ruolo.CANTIERE, "ragazzo@esempio.test")
    agente, _ = token_di(client, Ruolo.AGENTE, "agente@esempio.test")
    nuovo = {"com_com_id": _commessa(), "nome": "Cantiere di prova"}

    assert client.post("/api/cantieri/cantieri", json=nuovo, headers=ragazzo).status_code == 403
    assert client.post("/api/cantieri/cantieri", json=nuovo, headers=agente).status_code == 403
    assert client.post("/api/cantieri/cantieri", json=nuovo, headers=ufficio).status_code == 201
    # Tutti vedono i cantieri; foto, scontrini e presenze solo l'ufficio.
    for intestazione in (ufficio, ragazzo, agente):
        assert client.get("/api/cantieri/cantieri", headers=intestazione).status_code == 200
    for percorso in ("/api/cantieri/scontrini", "/api/cantieri/presenze", "/api/cantieri/squadre"):
        assert client.get(percorso, headers=ragazzo).status_code == 403
        assert client.get(percorso, headers=agente).status_code == 403
    # L'app solo per il ruolo cantiere (e l'amministratore).
    assert client.get("/api/cantieri/app/cantieri-aperti", headers=agente).status_code == 403
    assert client.get("/api/cantieri/app/cantieri-aperti", headers=ragazzo).status_code == 200
    assert client.get("/api/cantieri/cantieri").status_code in (401, 403)


def test_percorso_anagrafica_commessa_ore_e_scontrino(client, token_di, modello, eventi_ricevuti):
    ufficio, _ = token_di(client, Ruolo.UFFICIO, "ufficio@esempio.test")
    ragazzo, ragazzo_id = token_di(client, Ruolo.CANTIERE, "ragazzo@esempio.test")

    # 1. Anagrafica del cliente (dati finti).
    r = client.post(
        "/api/anagrafiche/soggetti",
        json={"tipo": "privato", "ruoli": ["cliente"], "nome": "Mario", "cognome": "Prova"},
        headers=ufficio,
    )
    assert r.status_code == 201, r.text
    cliente_id = r.json()["id"]

    # 2. Commessa (vera se il codice di Commesse c'è, altrimenti solo un id) e il suo cantiere.
    commessa_id = _commessa()
    r = client.post(
        "/api/cantieri/cantieri",
        json={"com_com_id": commessa_id, "nome": "Prova – Villa Verona", "ana_sog_id": cliente_id,
              "via": "Via Finta 1", "cap": "37100", "comune": "Verona", "provincia": "VR"},
        headers=ufficio,
    )
    assert r.status_code == 201, r.text
    cantiere = r.json()
    assert client.post(f"/api/cantieri/cantieri/{cantiere['id']}/stato/aperto", headers=ufficio).status_code == 400
    r = client.patch(f"/api/cantieri/cantieri/{cantiere['id']}", json={"lat": "45.4384", "lng": "10.9916"}, headers=ufficio)
    assert r.status_code == 200, r.text
    r = client.post(f"/api/cantieri/cantieri/{cantiere['id']}/stato/aperto", headers=ufficio)
    assert r.status_code == 200 and r.json()["stato"] == "aperto"

    # 3. L'app scarica i cantieri aperti (niente posizione del ragazzo verso il server).
    r = client.get("/api/cantieri/app/cantieri-aperti", headers=ragazzo)
    assert [c["id"] for c in r.json()] == [cantiere["id"]]

    # 4. "Sono arrivato" e, a fine giornata, le ore (stesso id: nessun doppione).
    presenza_id = str(uuid.uuid4())
    arrivo = {"id": presenza_id, "can_can_id": cantiere["id"], "data": str(date.today()), "distanza_m": 35}
    assert client.post("/api/cantieri/app/presenze", json=arrivo, headers=ragazzo).status_code == 200
    r = client.post("/api/cantieri/app/presenze", json={**arrivo, "ore": "8"}, headers=ragazzo)
    assert r.status_code == 200 and r.json()["ore"] == "8.00"
    assert len(client.get("/api/cantieri/app/presenze", headers=ragazzo).json()) == 1

    # 5. Scontrino dalla fotocamera: solo foto e cantiere.
    scontrino_id = str(uuid.uuid4())
    modello.risposta = lettura_buona()
    r = client.post(
        "/api/cantieri/app/scontrini",
        data={"id": scontrino_id, "can_can_id": cantiere["id"]},
        files={"file": ("scontrino.jpg", FOTO_JPEG, "image/jpeg")},
        headers=ragazzo,
    )
    assert r.status_code == 200, r.text
    assert r.json()["stato"] == "da_leggere" and r.json()["com_com_id"] == commessa_id

    # 6. L'ufficio conferma le ore.
    r = client.post(f"/api/cantieri/presenze/{presenza_id}/conferma", headers=ufficio)
    assert r.status_code == 200 and r.json()["stato"] == "confermata"

    # 7. Elaborazione in sottofondo: lettura dello scontrino, poi gli eventi verso Commesse.
    elabora_eventi()
    elabora_eventi()
    r = client.get(f"/api/cantieri/scontrini/{scontrino_id}", headers=ufficio)
    assert r.json()["stato"] == "confermato" and r.json()["imponibile"] == "100.00"

    (ore,) = eventi_ricevuti[events.ORE_REGISTRATE]
    assert ore["com_com_id"] == commessa_id and ore["ore"] == "8.00" and ore["cor_ute_id"] == str(ragazzo_id)
    (spesa,) = eventi_ricevuti[events.SCONTRINO_REGISTRATO]
    assert spesa["com_com_id"] == commessa_id and spesa["imponibile"] == "100.00"
    assert eventi_ricevuti[events.CANTIERE_APERTO][0]["can_can_id"] == cantiere["id"]
    dati_apertura = eventi_ricevuti[events.CANTIERE_APERTO][0]
    assert dati_apertura["cantiere_id"] == dati_apertura["can_can_id"] and dati_apertura["codice"] and dati_apertura["data"]

    r = client.get(f"/api/cantieri/commesse/{commessa_id}/ore", headers=ufficio)
    assert r.json()["ore"] == "8.00"
