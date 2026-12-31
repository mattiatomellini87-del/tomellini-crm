"""Endpoint e permessi per ruolo (specifica 04, sezione 4.7)."""

from app.core.db import nuova_sessione
from app.core.schemas import Ruolo
from app.modules.anagrafiche import service as anagrafiche
from app.modules.anagrafiche.schemas import DatiSoggetto, TipoSoggetto


def _cliente():
    s = nuova_sessione()
    try:
        c = anagrafiche.crea_soggetto(s, DatiSoggetto(tipo=TipoSoggetto.AZIENDA, ragione_sociale="Prova Srl"))
        s.commit()
        return str(c.id)
    finally:
        s.close()


RIGA = {"tipo": "libera", "descrizione": "Finestra", "quantita": "1", "prezzo_unitario": "1000", "regime_iva": "ordinaria_22"}


def test_flusso_agente(client, token_di):
    h = token_di(client, Ruolo.AGENTE)
    cliente = _cliente()
    r = client.post("/api/preventivi", json={"soggetto_id": cliente, "oggetto": "Prova"}, headers=h)
    assert r.status_code == 201, r.text
    p = r.json()
    v_id = p["versione_corrente_id"]
    r = client.put(f"/api/preventivi/versioni/{v_id}/righe", json=[RIGA], headers=h)
    assert r.status_code == 200 and r.json()["totale"] == "1220.00"
    r = client.get(f"/api/preventivi/versioni/{v_id}/anteprima-pdf", headers=h)
    assert r.status_code == 200 and r.content.startswith(b"%PDF")
    assert client.get(f"/api/preventivi/{p['id']}", headers=h).status_code == 200
    assert len(client.get(f"/api/preventivi/soggetti/{cliente}", headers=h).json()) == 1
    # Oltre il 20%: l'agente no, l'amministratore sì.
    r = client.patch(f"/api/preventivi/versioni/{v_id}", json={"sconto_percentuale": "30"}, headers=h)
    assert r.status_code == 403
    admin = token_di(client, Ruolo.AMMINISTRATORE)
    r = client.patch(f"/api/preventivi/versioni/{v_id}", json={"sconto_percentuale": "30"}, headers=admin)
    assert r.status_code == 200, r.text


def test_accettazione_multipart(client, token_di):
    h = token_di(client, Ruolo.UFFICIO)
    p = client.post("/api/preventivi", json={"soggetto_id": _cliente()}, headers=h).json()
    v_id = p["versione_corrente_id"]
    client.put(f"/api/preventivi/versioni/{v_id}/righe", json=[RIGA], headers=h)
    r = client.post(f"/api/preventivi/versioni/{v_id}/invia", json={"destinatari": [{"canale": "a_mano"}]}, headers=h)
    assert r.status_code == 200, r.text
    r = client.post(
        f"/api/preventivi/versioni/{v_id}/accettazione",
        data={"metodo": "pdf_firmato_cliente", "firmatario_nome": "Mario"},
        files={"file": ("firmato.pdf", b"%PDF-1.4 finto", "application/pdf")},
        headers=h,
    )
    assert r.status_code == 200, r.text
    assert client.get(f"/api/preventivi/{p['id']}", headers=h).json()["stato"] == "firmato"


def test_permessi(client, token_di):
    cantiere = token_di(client, Ruolo.CANTIERE)
    assert client.get("/api/preventivi", headers=cantiere).status_code == 403
    agente = token_di(client, Ruolo.AGENTE)
    testo = {"nome": "Base", "tipo": "condizioni", "testo": "Prova"}
    assert client.post("/api/preventivi/testi-modello", json=testo, headers=agente).status_code == 403
    assert client.get("/api/preventivi/testi-modello", headers=agente).status_code == 200
    ufficio = token_di(client, Ruolo.UFFICIO)
    assert client.post("/api/preventivi/testi-modello", json=testo, headers=ufficio).status_code == 201
    assert client.get("/api/preventivi/00000000-0000-0000-0000-000000000000", headers=ufficio).status_code == 404


def test_elenco_configurazioni_anche_per_agenti(client, token_di):
    h = token_di(client, Ruolo.AGENTE)
    r = client.get("/api/preventivi/configurazioni", headers=h)
    assert r.status_code == 200 and r.json() == []


def test_modifica_misure_anche_per_agenti(client, token_di):
    """Decisione 09/12/2026: "Modifica misure" per tutti i ruoli. Configurazione inesistente: 404, non 403."""
    import uuid

    h = token_di(client, Ruolo.AGENTE)
    r = client.post(f"/api/preventivi/configurazioni/{uuid.uuid4()}/misure", json={"larghezza_mm": 1000, "altezza_mm": 1200}, headers=h)
    assert r.status_code == 404


def test_costi_solo_per_amministratore_e_ufficio(client, token_di):
    agente, ufficio = token_di(client, Ruolo.AGENTE), token_di(client, Ruolo.UFFICIO)
    p = client.post("/api/preventivi", json={"soggetto_id": _cliente()}, headers=ufficio).json()
    vid = p["versione_corrente"]["id"]
    riga = {"tipo": "libera", "descrizione": "Montaggio extra", "quantita": 1, "prezzo_unitario": 200,
            "regime_iva": "ordinaria_22", "costo_materiale": 50, "ore_montaggio": 2}
    r = client.put(f"/api/preventivi/versioni/{vid}/righe", json=[riga], headers=ufficio).json()
    assert (r["righe"][0]["costo_materiale"], r["righe"][0]["ore_montaggio"]) == ("50.00", "2.00")
    assert "conti" not in r["righe"][0]  # niente generali, utile e margine (Mattia, 10/12/2026)
    vista = client.get(f"/api/preventivi/versioni/{vid}", headers=agente).json()["righe"][0]
    assert vista["costo_materiale"] is None and vista["ore_montaggio"] is None
    # L'agente cambia il prezzo: i costi salvati dall'ufficio restano.
    client.put(f"/api/preventivi/versioni/{vid}/righe", json=[{**riga, "prezzo_unitario": 210, "costo_materiale": None,
               "ore_montaggio": None}], headers=agente)
    r = client.get(f"/api/preventivi/versioni/{vid}", headers=ufficio).json()["righe"][0]
    assert r["costo_materiale"] == "50.00" and r["prezzo_unitario"] == "210.00"


def test_numero_manuale_e_archivio(client, token_di):
    ufficio = token_di(client, Ruolo.UFFICIO)
    p = client.post("/api/preventivi", json={"soggetto_id": _cliente(), "numero": "M-42"}, headers=ufficio).json()
    assert p["numero"] == "M-42"
    assert client.patch(f"/api/preventivi/{p['id']}", json={"numero": "M-43"}, headers=ufficio).json()["numero"] == "M-43"
    r = client.post(f"/api/preventivi/{p['id']}/metti-in-archivio", headers=ufficio).json()
    assert r["archiviato_il"] is not None
    assert client.get("/api/preventivi", headers=ufficio).json() == []
    assert [x["id"] for x in client.get("/api/preventivi?archiviati=true", headers=ufficio).json()] == [p["id"]]
    assert client.post(f"/api/preventivi/{p['id']}/ripristina", headers=ufficio).json()["archiviato_il"] is None


def test_trasforma_in_commessa_senza_firma_ne_invio(client, token_di):
    h = token_di(client, Ruolo.UFFICIO)
    p = client.post("/api/preventivi", json={"soggetto_id": _cliente()}, headers=h).json()
    v_id = p["versione_corrente_id"]
    client.put(f"/api/preventivi/versioni/{v_id}/righe", json=[RIGA], headers=h)
    agente = token_di(client, Ruolo.AGENTE)
    assert client.post(f"/api/preventivi/versioni/{v_id}/trasforma-in-commessa", json={}, headers=agente).status_code == 403
    r = client.post(f"/api/preventivi/versioni/{v_id}/trasforma-in-commessa", json={}, headers=h)
    assert r.status_code == 200, r.text
    assert r.json()["stato"] == "firmata"
    assert client.get(f"/api/preventivi/{p['id']}", headers=h).json()["stato"] == "firmato"
    assert client.post(f"/api/preventivi/versioni/{v_id}/trasforma-in-commessa", json={}, headers=h).status_code == 400
