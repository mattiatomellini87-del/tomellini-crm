"""Foto e cantieri nella scheda del cliente, dagli eventi di Cantieri (spec 01 §5.6). Solo dati finti."""

import uuid

from app.core.schemas import Ruolo
from app.core.service import documenti
from app.modules.anagrafiche import ascoltatori, service
from app.modules.anagrafiche.schemas import DatiIndirizzo, DatiSoggetto, TipoIndirizzo, TipoSoggetto


def _cliente(sessione, nome="Cliente Finto"):
    return service.crea_soggetto(sessione, DatiSoggetto(tipo=TipoSoggetto.PRIVATO, nome=nome))


def _documento(sessione, nome, modulo="cantieri", riferimento=None):
    return documenti.salva(sessione, b"contenuto finto", modulo, nome, riferimento or uuid.uuid4(), None)


def test_cantiere_aperto_e_chiuso_nella_cronologia(sessione):
    s = _cliente(sessione)
    cantiere_id = uuid.uuid4()
    dati = {
        "cantiere_id": str(cantiere_id), "soggetto_id": str(s.id), "codice": "C-2026/004", "nome": "Finestre",
        "indirizzo": "Via Finta 1, Verona", "data_ora": "2026-12-26T09:00:00+01:00", "data": "2026-12-26",
    }
    ascoltatori.cantiere_aperto(sessione, dati)
    ascoltatori.cantiere_aperto(sessione, dati)  # ripetuto: nessun doppione
    ascoltatori.cantiere_chiuso(sessione, {**dati, "data_ora": "2027-01-10T17:00:00+01:00", "data": "2027-01-10"})
    ascoltatori.cantiere_aperto(sessione, {**dati, "soggetto_id": None})  # senza cliente: niente

    voci = service.timeline(sessione, s.id)
    assert [v.oggetto for v in voci] == ["Cantiere chiuso", "Cantiere aperto"]
    assert voci[1].canale == "cantiere" and voci[1].testo == "C-2026/004 · Finestre · Via Finta 1, Verona"
    assert all(v.collegamento == f"/cantieri/{cantiere_id}" for v in voci)


def test_foto_di_cantiere_nella_scheda_senza_copie(sessione):
    s = _cliente(sessione)
    cantiere_id = uuid.uuid4()
    foto = _documento(sessione, "prima.jpg")
    video = _documento(sessione, "lavoro.mp4")
    pdf = _documento(sessione, "verbale.pdf")
    scheda = service.salva_documento_soggetto(sessione, s.id, b"foto finta", "sopralluogo.png")

    base = {"soggetto_id": str(s.id), "cantiere_id": str(cantiere_id), "codice": "C-2026/004"}
    ascoltatori.foto_salvata(sessione, {**base, "documento_id": str(foto), "fase": "prima", "tipo": "foto"})
    ascoltatori.foto_salvata(sessione, {**base, "documento_id": str(foto), "fase": "prima", "tipo": "foto"})
    ascoltatori.foto_salvata(sessione, {**base, "documento_id": str(video), "fase": None, "tipo": "video"})
    ascoltatori.foto_salvata(sessione, {**base, "documento_id": str(pdf), "fase": "dopo"})
    ascoltatori.foto_salvata(sessione, {"soggetto_id": str(s.id), "documento_id": str(_documento(sessione, "x.jpg")), "cantiere_id": None})

    per_id = {f.documento.id: f for f in service.foto_e_video_soggetto(sessione, s.id)}
    assert per_id[foto].provenienza == "Cantiere C-2026/004 · prima" and per_id[foto].tipo == "foto"
    assert per_id[video].provenienza == "Cantiere C-2026/004" and per_id[video].tipo == "video"
    assert per_id[scheda.id].provenienza == "Scheda cliente"
    assert pdf not in per_id  # non è una foto, ma resta tra i documenti
    assert len(per_id) == 4
    assert [d.id for d in service.documenti_soggetto(sessione, s.id)].count(foto) == 1

    # Una sola voce in cronologia per le foto del cantiere, con il link al cantiere.
    voci = [v for v in service.timeline(sessione, s.id) if v.id_esterno == f"cantiere_foto:{cantiere_id}"]
    assert len(voci) == 1 and voci[0].collegamento == f"/cantieri/{cantiere_id}"
    assert len(voci[0].allegati) == 3


def test_api_foto_e_clienti_vicini(client, token_di):
    ufficio = token_di(client, Ruolo.UFFICIO, "ufficio@esempio.test")
    agente = token_di(client, Ruolo.AGENTE, "agente@esempio.test")
    cantiere = token_di(client, Ruolo.CANTIERE, "cantiere@esempio.test")
    sid = client.post("/api/anagrafiche/soggetti", json={"tipo": "privato", "nome": "Vicino"}, headers=ufficio).json()["id"]
    client.post(
        f"/api/anagrafiche/soggetti/{sid}/indirizzi",
        json={"tipo": "residenza", "via": "Via Finta 2", "comune": "Verona", "lat": "45.4384", "lng": "10.9916"},
        headers=ufficio,
    )
    client.post(f"/api/anagrafiche/soggetti/{sid}/indirizzi", json={"tipo": "altro", "via": "Senza coordinate"}, headers=ufficio)

    r = client.get("/api/anagrafiche/clienti-con-coordinate", headers=ufficio)
    assert r.status_code == 200
    assert [(c["soggetto_id"], c["denominazione"], c["indirizzo"]) for c in r.json()] == [(sid, "Vicino", "Via Finta 2, Verona")]
    assert client.get("/api/anagrafiche/clienti-con-coordinate", headers=agente).status_code == 403
    assert client.get("/api/anagrafiche/clienti-con-coordinate", headers=cantiere).status_code == 403

    assert client.get(f"/api/anagrafiche/soggetti/{sid}/foto", headers=ufficio).json() == []
    assert client.get(f"/api/anagrafiche/soggetti/{sid}/foto", headers=cantiere).status_code == 403

    # Le voci di cantiere non si inseriscono a mano.
    r = client.post(
        "/api/anagrafiche/contatti",
        json={"canale": "cantiere", "data_ora": "2026-12-26T10:00:00+01:00", "soggetto_id": sid},
        headers=ufficio,
    )
    assert r.status_code == 400


def test_modifica_indirizzo_tiene_le_coordinate_se_non_cambia(sessione):
    s = _cliente(sessione)
    i = service.aggiungi_indirizzo(
        sessione, s.id, DatiIndirizzo(tipo=TipoIndirizzo.RESIDENZA, via="Via Finta 3", comune="Verona", lat="45.4", lng="10.9")
    )
    # Il gestionale salva senza mandare le coordinate: cambia solo il tipo, il punto resta.
    m = service.modifica_indirizzo(sessione, i.id, DatiIndirizzo(tipo=TipoIndirizzo.ALTRO, via="Via Finta 3", comune="Verona"))
    assert (m.lat, m.lng) is not None and float(m.lat) == 45.4 and float(m.lng) == 10.9
    # Cambia la via: il punto vecchio non vale più.
    m = service.modifica_indirizzo(sessione, i.id, DatiIndirizzo(tipo=TipoIndirizzo.ALTRO, via="Via Finta 4", comune="Verona"))
    assert m.lat is None and m.lng is None
    # Coordinate mandate esplicitamente: si salvano.
    m = service.modifica_indirizzo(sessione, i.id, DatiIndirizzo(tipo=TipoIndirizzo.ALTRO, via="Via Finta 4", comune="Verona", lat="45.5", lng="11.0"))
    assert float(m.lat) == 45.5


def test_regola_foto_visibili_ai_tecnici(sessione):
    s = _cliente(sessione)
    foto_scheda = service.salva_documento_soggetto(sessione, s.id, b"foto finta", "sopralluogo.jpg")
    pdf_scheda = service.salva_documento_soggetto(sessione, s.id, b"pdf finto", "contratto.pdf")
    foto_cantiere = _documento(sessione, "prima.jpg")
    ascoltatori.foto_salvata(sessione, {"soggetto_id": str(s.id), "documento_id": str(foto_cantiere), "cantiere_id": str(uuid.uuid4()), "codice": "C-1"})
    estranea = documenti.get(sessione, _documento(sessione, "altra.jpg"))

    assert service.visibile_ai_tecnici(sessione, foto_scheda)
    assert service.visibile_ai_tecnici(sessione, documenti.get(sessione, foto_cantiere))
    assert not service.visibile_ai_tecnici(sessione, pdf_scheda)
    assert not service.visibile_ai_tecnici(sessione, estranea)


# ---------- Posizione degli indirizzi (core.mappe, spec 01 §5.7) ----------

from decimal import Decimal  # noqa: E402
from types import SimpleNamespace  # noqa: E402

from app.core import service as core_service  # noqa: E402


class MappeFinte:
    def __init__(self):
        self.chiamate = []

    def trova_posizione(self, via, cap, comune, provincia=None, nazione=None):
        self.chiamate.append((via, cap, comune, provincia, nazione))
        if "Rotta" in (via or ""):
            raise RuntimeError("servizio non raggiungibile")
        if "Solo via" in (via or ""):
            return SimpleNamespace(lat=Decimal("45.1"), lng=Decimal("10.1"), precisione="via")
        return SimpleNamespace(lat=Decimal("45.438400"), lng=Decimal("10.991600"), precisione="civico")


def test_posizione_cercata_solo_con_civico_e_mai_sopra_un_punto_manuale(sessione, monkeypatch):
    finte = MappeFinte()
    monkeypatch.setattr(core_service, "mappe", lambda: finte, raising=False)
    s = _cliente(sessione)
    nuovo = lambda via, **altri: service.aggiungi_indirizzo(  # noqa: E731
        sessione, s.id, DatiIndirizzo(tipo=TipoIndirizzo.RESIDENZA, via=via, cap="37100", comune="Verona", **altri)
    )
    civico = nuovo("Via Finta 10")
    solo_via = nuovo("Solo via Finta")
    rotta = nuovo("Via Rotta 1")
    manuale = nuovo("Via Finta 11", lat="45.2", lng="10.2")

    assert service.cerca_posizione(sessione, civico.id)
    assert not service.cerca_posizione(sessione, solo_via.id)
    assert not service.cerca_posizione(sessione, rotta.id)
    assert not service.cerca_posizione(sessione, manuale.id)
    per_id = {i.id: i for i in service.get_soggetto(sessione, s.id).indirizzi}
    assert per_id[civico.id].posizione_origine == "automatica" and float(per_id[civico.id].lat) == 45.4384
    assert per_id[solo_via.id].lat is None and per_id[solo_via.id].posizione_cercata_il is not None
    assert per_id[rotta.id].posizione_cercata_il is None  # da riprovare di notte
    assert per_id[manuale.id].posizione_origine == "manuale" and float(per_id[manuale.id].lat) == 45.2
    # Al servizio va solo l'indirizzo, niente nome.
    assert ("Via Finta 10", "37100", "Verona", None, None) in finte.chiamate and all("Cliente" not in str(c) for c in finte.chiamate)

    # Di notte: si riprova solo quello non riuscito per errore (quello "solo via" è appena stato cercato).
    finte.chiamate.clear()
    assert service.cerca_posizioni_mancanti(sessione) == 0
    assert [c[0] for c in finte.chiamate] == ["Via Rotta 1"]


def test_senza_servizio_mappe_non_succede_niente(sessione, monkeypatch):
    monkeypatch.delattr(core_service, "mappe", raising=False)
    s = _cliente(sessione)
    i = service.aggiungi_indirizzo(sessione, s.id, DatiIndirizzo(tipo=TipoIndirizzo.RESIDENZA, via="Via Finta 5", comune="Verona"))
    assert not service.cerca_posizione(sessione, i.id)
    assert service.cerca_posizioni_mancanti(sessione) == 0
