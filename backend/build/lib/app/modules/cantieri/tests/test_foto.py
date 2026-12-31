"""Foto e video: diario del cantiere o scheda del cliente, evento per Anagrafiche e Preventivi (26/12/2026)."""

import uuid

from app.core.schemas import Ruolo
from app.modules.cantieri import events

from .conftest import CON_COMMESSE, crea_cantiere_aperto, elabora_eventi

JPEG = b"\xff\xd8\xff\xe0" + b"0" * 200


def _cantiere(uff_id):
    from app.core.db import nuova_sessione

    s = nuova_sessione()
    try:
        c = crea_cantiere_aperto(s, uff_id)
        s.commit()
        return c
    finally:
        s.close()


def test_foto_nel_cantiere_e_nella_scheda_cliente(client, token_di, eventi_ricevuti):
    uff, uff_id = token_di(client, Ruolo.UFFICIO, "uff@esempio.test")
    c = _cantiere(uff_id)
    foto_id = str(uuid.uuid4())
    for _ in range(2):  # reinviata: nessun doppione
        r = client.post("/api/cantieri/foto", headers=uff, data={"id": foto_id, "can_can_id": str(c.id), "fase": "prima"},
                        files={"file": ("a.jpg", JPEG, "image/jpeg")})
        assert r.status_code == 200, r.text
    diario = client.get(f"/api/cantieri/cantieri/{c.id}/diario", headers=uff).json()
    assert len(diario) == 1 and diario[0]["fase"] == "prima" and len(diario[0]["documenti"]) == 1

    cliente = uuid.uuid4()
    r = client.post("/api/cantieri/foto", headers=uff, data={"id": str(uuid.uuid4()), "ana_sog_id": str(cliente)},
                    files={"file": ("v.mp4", b"video", "video/mp4")})
    assert r.status_code == 200, r.text
    elabora_eventi()
    foto, video = eventi_ricevuti[events.FOTO_SALVATA]
    assert foto["cantiere_id"] == str(c.id) and foto["fase"] == "prima" and foto["tipo"] == "foto"
    assert foto["documento_id"] == diario[0]["documenti"][0]
    if CON_COMMESSE:
        assert foto["preventivo_id"]
    assert video["cantiere_id"] is None and video["soggetto_id"] == str(cliente) and video["tipo"] == "video"


def test_foto_permessi(client, token_di):
    uff, uff_id = token_di(client, Ruolo.UFFICIO, "uff@esempio.test")
    tec, _ = token_di(client, Ruolo.CANTIERE, "tec@esempio.test")
    age, _ = token_di(client, Ruolo.AGENTE, "age@esempio.test")
    c = _cantiere(uff_id)
    file = {"file": ("a.jpg", JPEG, "image/jpeg")}
    assert client.post("/api/cantieri/foto", headers=tec, data={"id": str(uuid.uuid4()), "ana_sog_id": str(uuid.uuid4())}, files=file).status_code == 400
    assert client.post("/api/cantieri/foto", headers=tec, data={"id": str(uuid.uuid4()), "can_can_id": str(c.id), "fase": "dopo"}, files=file).status_code == 200
    assert client.post("/api/cantieri/foto", headers=age, data={"id": str(uuid.uuid4()), "can_can_id": str(c.id)}, files=file).status_code == 403
    r = client.post("/api/cantieri/foto", headers=uff, data={"id": str(uuid.uuid4()), "can_can_id": str(c.id)}, files={"file": ("a.txt", b"x", "text/plain")})
    assert r.status_code == 400


def test_foto_piu_tardi_poi_collegata(client, token_di, eventi_ricevuti):
    uff, uff_id = token_di(client, Ruolo.UFFICIO, "uff@esempio.test")
    tec, _ = token_di(client, Ruolo.CANTIERE, "tec@esempio.test")
    c = _cantiere(uff_id)
    file = {"file": ("a.jpg", JPEG, "image/jpeg")}
    r = client.post("/api/cantieri/foto", headers=uff, data={"id": str(uuid.uuid4()), "piu_tardi": "true", "lat": "45.1", "lng": "10.9"}, files=file)
    assert r.status_code == 200, r.text
    r = client.post("/api/cantieri/foto", headers=uff, data={"id": str(uuid.uuid4()), "piu_tardi": "true"}, files=file)
    assert client.post("/api/cantieri/foto", headers=tec, data={"id": str(uuid.uuid4()), "piu_tardi": "true"}, files=file).status_code == 400
    elenco = client.get("/api/cantieri/foto-da-collegare", headers=uff).json()
    assert len(elenco) == 2 and {e["lat"] for e in elenco} == {"45.100000", None}
    assert client.get("/api/cantieri/foto-da-collegare", headers=tec).status_code == 403
    prima, seconda = elenco
    r = client.post(f"/api/cantieri/foto-da-collegare/{prima['id']}/collega", headers=uff, json={"can_can_id": str(c.id), "fase": "dopo"})
    assert r.status_code == 200 and r.json()["stato"] == "collegata"
    assert client.post(f"/api/cantieri/foto-da-collegare/{prima['id']}/collega", headers=uff, json={"can_can_id": str(c.id)}).status_code == 400
    assert client.post(f"/api/cantieri/foto-da-collegare/{seconda['id']}/scarta", headers=uff).json()["stato"] == "scartata"
    assert client.get("/api/cantieri/foto-da-collegare", headers=uff).json() == []
    diario = client.get(f"/api/cantieri/cantieri/{c.id}/diario", headers=uff).json()
    assert diario[0]["documenti"] == [prima["documento_id"]]
    elabora_eventi()
    (evento,) = eventi_ricevuti[events.FOTO_SALVATA]
    assert evento["documento_id"] == prima["documento_id"] and evento["fase"] == "dopo"
