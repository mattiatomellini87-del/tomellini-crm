import io

from openpyxl import Workbook

from app.core.schemas import Ruolo


def _excel() -> bytes:
    libro = Workbook()
    libro.active.append(["Ragione sociale", "Cellulare"])
    libro.active.append(["Ditta Finta Snc", "333 4444444"])
    buffer = io.BytesIO()
    libro.save(buffer)
    return buffer.getvalue()


def test_flusso_completo_via_api(client, token_di):
    ufficio = token_di(client, Ruolo.UFFICIO, "ufficio@esempio.test")

    r = client.post(
        "/api/anagrafiche/soggetti",
        json={"tipo": "azienda", "ragione_sociale": "Api Finta Srl", "ruoli": ["cliente"]},
        headers=ufficio,
    )
    assert r.status_code == 201, r.text
    soggetto_id = r.json()["id"]

    r = client.post(
        f"/api/anagrafiche/soggetti/{soggetto_id}/recapiti",
        json={"tipo": "cellulare", "valore": "333 5555555", "whatsapp": True},
        headers=ufficio,
    )
    assert r.status_code == 201 and r.json()["valore"] == "+393335555555"

    r = client.post(
        "/api/anagrafiche/contatti",
        json={"canale": "telefono", "direzione": "uscita", "data_ora": "2026-12-03T10:00:00+01:00", "soggetto_id": soggetto_id, "durata_sec": 60},
        headers=ufficio,
    )
    assert r.status_code == 201, r.text
    assert r.json()["operatore_id"]  # chi inserisce è l'operatore

    r = client.get(f"/api/anagrafiche/soggetti/{soggetto_id}/timeline?canale=telefono", headers=ufficio)
    assert r.status_code == 200 and len(r.json()) == 1

    r = client.get("/api/anagrafiche/soggetti?testo=api finta", headers=ufficio)
    assert [s["id"] for s in r.json()] == [soggetto_id]

    r = client.patch(f"/api/anagrafiche/soggetti/{soggetto_id}", json={"note": "ok"}, headers=ufficio)
    assert r.status_code == 200 and r.json()["note"] == "ok"

    r = client.post(f"/api/anagrafiche/soggetti/{soggetto_id}/archivia", headers=ufficio)
    assert r.json()["stato"] == "archiviato"


def test_permessi(client, token_di):
    ufficio = token_di(client, Ruolo.UFFICIO, "ufficio@esempio.test")
    agente = token_di(client, Ruolo.AGENTE, "agente@esempio.test")
    cantiere = token_di(client, Ruolo.CANTIERE, "cantiere@esempio.test")

    assert client.get("/api/anagrafiche/soggetti").status_code == 401

    r = client.post("/api/anagrafiche/soggetti", json={"tipo": "privato", "nome": "Agente"}, headers=agente)
    assert r.status_code == 201
    soggetto_id = r.json()["id"]

    # Il cantiere vede solo la scheda ridotta e non modifica.
    assert client.get(f"/api/anagrafiche/soggetti/{soggetto_id}", headers=cantiere).status_code == 403
    assert client.get(f"/api/anagrafiche/cantiere/soggetti/{soggetto_id}", headers=cantiere).status_code == 200
    assert client.post("/api/anagrafiche/soggetti", json={"tipo": "privato"}, headers=cantiere).status_code == 403

    file = {"file": ("import.xlsx", _excel(), "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")}
    assert client.post("/api/anagrafiche/importa-excel", files=file, headers=agente).status_code == 403
    r = client.post("/api/anagrafiche/importa-excel", files=file, headers=ufficio)
    assert r.status_code == 200 and r.json()["creati"] == 1


def test_errori(client, token_di):
    ufficio = token_di(client, Ruolo.UFFICIO, "ufficio@esempio.test")
    inesistente = "00000000-0000-0000-0000-000000000000"
    assert client.get(f"/api/anagrafiche/soggetti/{inesistente}", headers=ufficio).status_code == 404
    r = client.post("/api/anagrafiche/soggetti", json={"tipo": "privato"}, headers=ufficio)
    r = client.post(
        f"/api/anagrafiche/soggetti/{r.json()['id']}/recapiti",
        json={"tipo": "telefono", "valore": "abc"},
        headers=ufficio,
    )
    assert r.status_code == 400


def test_coda_e_allegato(client, token_di):
    ufficio = token_di(client, Ruolo.UFFICIO, "ufficio@esempio.test")
    r = client.post(
        "/api/anagrafiche/contatti",
        json={"canale": "telefono", "direzione": "entrata", "data_ora": "2026-12-03T10:00:00Z", "mittente": "3401230000", "esito": "persa"},
        headers=ufficio,
    )
    contatto_id = r.json()["id"]
    coda = client.get("/api/anagrafiche/contatti/da-abbinare", headers=ufficio).json()
    assert [c["id"] for c in coda] == [contatto_id]

    s = client.post("/api/anagrafiche/soggetti", json={"tipo": "privato", "nome": "Chiamante"}, headers=ufficio).json()
    r = client.post(
        f"/api/anagrafiche/contatti/{contatto_id}/abbina", json={"soggetto_id": s["id"], "salva_recapito": True}, headers=ufficio
    )
    assert r.status_code == 200 and r.json()["soggetto_id"] == s["id"]

    r = client.post(
        f"/api/anagrafiche/contatti/{contatto_id}/allegati",
        files={"file": ("foto.jpg", b"jpeg finto", "image/jpeg")},
        headers=ufficio,
    )
    assert r.status_code == 201 and r.json()["allegati"][0]["nome_originale"] == "foto.jpg"
    docs = client.get(f"/api/anagrafiche/soggetti/{s['id']}/documenti", headers=ufficio).json()
    assert len(docs) == 1


def test_validazione_via_api(client, token_di):
    ufficio = token_di(client, Ruolo.UFFICIO, "ufficio@esempio.test")
    cantiere = token_di(client, Ruolo.CANTIERE, "cantiere@esempio.test")
    a = client.post("/api/anagrafiche/soggetti", json={"tipo": "azienda", "ragione_sociale": "Doppia Finta Srl"}, headers=ufficio).json()
    b = client.post("/api/anagrafiche/soggetti", json={"tipo": "azienda", "ragione_sociale": "Doppia Finta S.r.l."}, headers=ufficio).json()

    assert client.get(f"/api/anagrafiche/soggetti/{b['id']}/possibili-duplicati", headers=cantiere).status_code == 403
    r = client.get(f"/api/anagrafiche/soggetti/{b['id']}/possibili-duplicati", headers=ufficio)
    assert r.status_code == 200 and [d["soggetto"]["id"] for d in r.json()] == [a["id"]]

    corpo = {"stato": "duplicato_rilevato", "nota": "stessa ditta", "duplicato_di_id": a["id"]}
    assert client.post(f"/api/anagrafiche/soggetti/{b['id']}/validazione", json=corpo, headers=cantiere).status_code == 403
    r = client.post(f"/api/anagrafiche/soggetti/{b['id']}/validazione", json=corpo, headers=ufficio)
    assert r.status_code == 200 and r.json()["duplicato_di_id"] == a["id"]
    r = client.post(f"/api/anagrafiche/soggetti/{b['id']}/validazione", json={"stato": "duplicato_rilevato"}, headers=ufficio)
    assert r.status_code == 400


def test_scheda_ridotta_cantiere(client, token_di):
    """Specifica 01 §10: il Cantiere vede nome, telefoni, referenti e foto; nient'altro (niente indirizzi dal 26/12)."""
    ufficio = token_di(client, Ruolo.UFFICIO, "ufficio@esempio.test")
    cantiere = token_di(client, Ruolo.CANTIERE, "cantiere@esempio.test")

    r = client.post(
        "/api/anagrafiche/soggetti",
        json={"tipo": "privato", "nome": "Mario", "cognome": "Finto", "codice_fiscale": "FNTMRA80A01L781X", "note": "riservato"},
        headers=ufficio,
    )
    sid = r.json()["id"]
    base = f"/api/anagrafiche/soggetti/{sid}"
    rif = client.post(f"{base}/referenti", json={"nome": "Anna", "cognome": "Finta", "ruolo": "tecnico", "note": "riservato"}, headers=ufficio).json()
    client.post(f"{base}/indirizzi", json={"tipo": "altro", "via": "Via Finta 1", "comune": "Verona", "lat": "45.43", "lng": "10.99"}, headers=ufficio)
    client.post(f"{base}/recapiti", json={"tipo": "cellulare", "valore": "333 1111111", "whatsapp": True}, headers=ufficio)
    client.post(f"{base}/recapiti", json={"tipo": "telefono", "valore": "045 1234567", "referente_id": rif["id"]}, headers=ufficio)
    client.post(f"{base}/recapiti", json={"tipo": "email", "valore": "mario@esempio.test"}, headers=ufficio)
    client.post(f"{base}/documenti", files={"file": ("foto.jpg", b"\xff\xd8\xff\xe0finta", "image/jpeg")}, headers=ufficio)
    client.post(f"{base}/documenti", files={"file": ("contratto.pdf", b"%PDF-1.4 finto", "application/pdf")}, headers=ufficio)
    r = client.post(
        "/api/anagrafiche/contatti",
        json={"canale": "whatsapp", "direzione": "entrata", "data_ora": "2026-12-18T10:00:00+01:00", "soggetto_id": sid, "testo": "messaggio riservato"},
        headers=ufficio,
    )
    contatto_id = r.json()["id"]
    r = client.post(f"/api/anagrafiche/contatti/{contatto_id}/allegati", files={"file": ("wa.png", b"\x89PNGfinta", "image/png")}, headers=ufficio)
    assert r.status_code == 201, r.text

    # Elenco e scheda ridotti.
    r = client.get("/api/anagrafiche/cantiere/soggetti?testo=finto", headers=cantiere)
    assert r.status_code == 200
    assert r.json() == [{"id": sid, "tipo": "privato", "denominazione": "Mario Finto", "ragione_sociale": None, "nome": "Mario", "cognome": "Finto"}]

    scheda = client.get(f"/api/anagrafiche/cantiere/soggetti/{sid}", headers=cantiere).json()
    assert set(scheda) == {"id", "tipo", "denominazione", "ragione_sociale", "nome", "cognome", "telefoni", "referenti"}
    assert sorted(t["valore"] for t in scheda["telefoni"]) == ["+390451234567", "+393331111111"]
    assert scheda["referenti"] == [{"id": rif["id"], "nome": "Anna", "cognome": "Finta", "ruolo": "tecnico"}]
    assert "Verona" not in str(scheda)  # gli indirizzi del cliente no: solo quello del cantiere, in Cantieri
    assert "riservato" not in str(scheda) and "esempio.test" not in str(scheda)

    # Foto: quelle della scheda e quelle arrivate su WhatsApp, niente PDF.
    foto = client.get(f"/api/anagrafiche/cantiere/soggetti/{sid}/foto", headers=cantiere).json()
    assert sorted(d["nome_originale"] for d in foto) == ["foto.jpg", "wa.png"]

    # Tutto il resto è negato al Cantiere.
    for url in (
        "/api/anagrafiche/soggetti",
        base,
        f"{base}/timeline",
        f"{base}/documenti",
        f"{base}/possibili-duplicati",
        "/api/anagrafiche/contatti/da-abbinare",
        f"/api/anagrafiche/contatti/{contatto_id}",
    ):
        assert client.get(url, headers=cantiere).status_code == 403, url

    # Gli altri ruoli continuano a vedere tutto.
    assert client.get(f"{base}/timeline", headers=ufficio).status_code == 200
