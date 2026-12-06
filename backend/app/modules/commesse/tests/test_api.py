"""Permessi e indirizzi HTTP del modulo Commesse (specifica 05, sezione 4.6)."""

from app.core.db import nuova_sessione
from app.core.schemas import Ruolo
from app.modules.commesse import service


def _commessa_salvata(firmato):
    s = nuova_sessione()
    try:
        c = service.crea_da_preventivo(s, firmato())
        s.commit()
        return c
    finally:
        s.close()


def test_cantiere_non_accede(client, token_di, firmato):
    c = _commessa_salvata(firmato)
    h = token_di(client, Ruolo.CANTIERE, "ragazzo@esempio.test")
    assert client.get("/api/commesse/commesse", headers=h).status_code == 403
    assert client.get(f"/api/commesse/commesse/{c.id}", headers=h).status_code == 403


def test_agente_vede_e_modifica(client, token_di, firmato):
    c = _commessa_salvata(firmato)
    h = token_di(client, Ruolo.AGENTE, "agente@esempio.test")
    r = client.get(f"/api/commesse/commesse/{c.id}", headers=h)
    assert r.status_code == 200, r.text
    assert r.json()["riepilogo"]["ricavi_totali"] == "10000.00"
    assert r.json()["parametri"]["tariffa_cantiere"] == "35.00"

    r = client.post(f"/api/commesse/commesse/{c.id}/mancanze", json={"descrizione": "Manca la soglia"}, headers=h)
    assert r.status_code == 201, r.text
    assert client.get(f"/api/commesse/commesse/{c.id}", headers=h).json()["stato"] == "da_finire"
    r = client.post(
        f"/api/commesse/commesse/{c.id}/costi",
        json={"categoria": "ore_officina", "data": "2026-12-05", "quantita": "4", "id_esterno": "non-ammesso"},
        headers=h,
    )
    assert r.status_code == 201, r.text
    assert r.json()["importo"] == "140.00" and r.json()["fonte"] == "manuale" and r.json()["id_esterno"] is None
    assert client.get("/api/commesse/commesse/aperte", headers=h).json()[0]["id"] == str(c.id)


def test_tariffe_solo_amministratore(client, token_di, firmato):
    c = _commessa_salvata(firmato)
    ufficio = token_di(client, Ruolo.UFFICIO, "ufficio@esempio.test")
    admin = token_di(client, Ruolo.AMMINISTRATORE, "admin@esempio.test")
    nuove = {"tariffa_officina": "38"}
    assert client.put("/api/commesse/impostazioni", json=nuove, headers=ufficio).status_code == 403
    assert client.put(f"/api/commesse/commesse/{c.id}/parametri", json=nuove, headers=ufficio).status_code == 403
    r = client.put("/api/commesse/impostazioni", json=nuove, headers=admin)
    assert r.status_code == 200 and r.json()["tariffa_officina"] == "38.00"
    r = client.put(f"/api/commesse/commesse/{c.id}/parametri", json={"perc_utile_target": "25"}, headers=admin)
    assert r.status_code == 200 and r.json()["perc_utile_target"] == "25.00" and r.json()["personalizzati"]


def test_documenti_e_errori(client, token_di, firmato):
    c = _commessa_salvata(firmato)
    h = token_di(client, Ruolo.UFFICIO, "ufficio2@esempio.test")
    r = client.post(
        f"/api/commesse/commesse/{c.id}/documenti",
        files={"file": ("verbale.pdf", b"%PDF-1.4 finto", "application/pdf")},
        data={"categoria": "verbale"},
        headers=h,
    )
    assert r.status_code == 201, r.text
    assert r.json()["categoria"] == "verbale" and r.json()["nome_originale"] == "verbale.pdf"
    r = client.get(f"/api/commesse/commesse/{c.id}/documenti?categoria=verbale", headers=h)
    assert len(r.json()) == 1
    assert client.get(f"/api/commesse/commesse/{c.id}/riepilogo", headers=h).status_code == 200
    assert client.post(f"/api/commesse/commesse/{c.id}/chiudi", headers=h).status_code == 200
    assert client.post(f"/api/commesse/commesse/{c.id}/chiudi", headers=h).status_code == 400
    assert client.get("/api/commesse/commesse/00000000-0000-0000-0000-000000000000", headers=h).status_code == 404
