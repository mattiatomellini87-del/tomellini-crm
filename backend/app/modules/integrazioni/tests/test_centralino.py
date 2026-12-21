"""Test del centralino con un ponte finto (nessuna chiamata esterna, solo numeri e nomi di prova)."""

import uuid
from datetime import UTC, datetime, timedelta

import pytest
from fastapi.testclient import TestClient

from app.core import service as core
from app.core.db import nuova_sessione
from app.core.schemas import NuovoUtente, Ruolo
from app.modules.anagrafiche import service as anagrafiche
from app.modules.anagrafiche.schemas import DatiRecapito, DatiSoggetto, TipoRecapito, TipoSoggetto
from app.modules.integrazioni import centralino, coda, service
from app.modules.integrazioni.models import Invio, Ricezione

TOKEN = "token-ponte-di-prova"
PONTE = {"Authorization": f"Bearer {TOKEN}"}
NUMERO = "3330000099"  # numero di prova
E164 = "+393330000099"


@pytest.fixture(autouse=True)
def pulizia_anagrafiche():
    yield
    from sqlalchemy import text

    from app.core.db import motore

    with motore().begin() as conn:
        conn.execute(text("TRUNCATE anagrafiche.recapiti, anagrafiche.soggetti CASCADE"))


@pytest.fixture
def api(monkeypatch):
    monkeypatch.setenv("INT_YEASTAR_TOKEN_PONTE", TOKEN)
    from app.main import crea_app

    with TestClient(crea_app()) as c:
        yield c


@pytest.fixture
def eventi(monkeypatch):
    pubblicati: list[tuple[str, dict]] = []
    originale = core.eventi.pubblica

    def registra(sessione, nome, dati):
        pubblicati.append((nome, dati))
        return originale(sessione, nome, dati)

    monkeypatch.setattr(core.eventi, "pubblica", registra)
    return pubblicati


def _utente(email: str, ruolo=Ruolo.UFFICIO) -> uuid.UUID:
    s = nuova_sessione()
    try:
        u = core.crea_utente(s, NuovoUtente(email=email, password="password-di-prova", nome="P", cognome="T", ruolo=ruolo))
        s.commit()
        return u.id
    finally:
        s.close()


def _token(api, email: str) -> dict:
    r = api.post("/api/core/login", json={"email": email, "password": "password-di-prova"})
    return {"Authorization": f"Bearer {r.json()['access_token']}"}


def _prepara_ufficio(api) -> tuple[dict, dict, dict]:
    """Admin, due persone d'ufficio (201, 202) e la produzione (203, senza finestra)."""
    _utente("admin@prova.it", Ruolo.AMMINISTRATORE)
    anna, bruno, prod = _utente("anna@prova.it"), _utente("bruno@prova.it"), _utente("prod@prova.it")
    admin = _token(api, "admin@prova.it")
    for numero, utente, avvisi in (("201", anna, True), ("202", bruno, True), ("203", prod, False)):
        r = api.post("/api/integrazioni/centralino/interni", headers=admin,
                     json={"numero": numero, "utente_id": str(utente), "avvisi": avvisi})
        assert r.status_code == 201, r.text
    return _token(api, "anna@prova.it"), _token(api, "bruno@prova.it"), _token(api, "prod@prova.it")


def _stato(callid: str, inbound: str, *interni: tuple[str, str]) -> dict:
    membri = [{"inbound": {"from": NUMERO, "to": "0450000000", "trunkname": "linea", "memberstatus": inbound}}]
    membri += [{"ext": {"number": n, "memberstatus": s}} for n, s in interni]
    return {"tipo": "CallStatus", "dati": {"event": "CallStatus", "callid": callid, "members": membri}}


def _cdr(callid: str, tipo="Inbound", status="ANSWERED", callfrom=NUMERO, callto="6300", durata=42) -> dict:
    return {"tipo": "NewCdr", "dati": {
        "event": "NewCdr", "callid": callid, "timestart": "2026-12-21 10:15:00", "callfrom": callfrom,
        "callto": callto, "callduraction": durata + 5, "talkduraction": durata, "status": status, "type": tipo,
        "recording": f"{callid}.wav",
    }}


def _elabora():
    s = nuova_sessione()
    try:
        coda.elabora_coda(s, client=None)
        s.commit()
    finally:
        s.close()


def _righe(modello):
    s = nuova_sessione()
    try:
        return list(s.query(modello))
    finally:
        s.close()


def test_token_del_ponte(api):
    corpo = {"eventi": []}
    assert api.post("/api/integrazioni/centralino/eventi", json=corpo).status_code == 401
    assert api.post("/api/integrazioni/centralino/eventi", json=corpo, headers={"Authorization": "Bearer no"}).status_code == 401
    assert api.post("/api/integrazioni/centralino/eventi", json=corpo, headers=PONTE).status_code == 200


def test_finestra_a_tutti_poi_solo_a_chi_risponde(api):
    anna, bruno, prod = _prepara_ufficio(api)
    invia = lambda *e: api.post("/api/integrazioni/centralino/eventi", json={"eventi": list(e)}, headers=PONTE)  # noqa: E731
    leggi = lambda h: api.get("/api/integrazioni/centralino/in-arrivo", headers=h).json()  # noqa: E731

    invia(_stato("c1", "ALERT", ("201", "RING"), ("202", "RING")))
    assert [c["stato"] for c in leggi(anna)] == ["squilla"]
    assert [c["numero"] for c in leggi(bruno)] == [E164]
    assert leggi(prod) == []  # la produzione non riceve la finestra
    assert leggi(anna)[0]["soggetto_id"] is None  # numero nuovo: caselle Nome, Cognome, Ditta

    invia(_stato("c1", "ANSWERED", ("201", "BYE"), ("202", "ANSWER")))
    assert leggi(anna) == []
    assert [(c["stato"], c["interno"]) for c in leggi(bruno)] == [("in_corso", "202")]

    invia(_stato("c1", "BYE", ("202", "BYE")))
    assert [c["stato"] for c in leggi(bruno)] == ["finita"]  # resta per la nota di esito


def test_nessuno_risponde(api):
    anna, _bruno, _prod = _prepara_ufficio(api)
    api.post("/api/integrazioni/centralino/eventi", headers=PONTE,
             json={"eventi": [_stato("c2", "ALERT", ("201", "RING")), _stato("c2", "BYE", ("201", "BYE"))]})
    assert api.get("/api/integrazioni/centralino/in-arrivo", headers=anna).json() == []


def test_cliente_conosciuto_e_chiamata_in_timeline(api):
    anna, bruno, _prod = _prepara_ufficio(api)
    s = nuova_sessione()
    try:
        sog = anagrafiche.crea_soggetto(s, DatiSoggetto(tipo=TipoSoggetto.AZIENDA, ragione_sociale="Prova Srl"))
        anagrafiche.aggiungi_recapito(s, sog.id, DatiRecapito(tipo=TipoRecapito.CELLULARE, valore=NUMERO))
        s.commit()
    finally:
        s.close()

    api.post("/api/integrazioni/centralino/eventi", headers=PONTE,
             json={"eventi": [_stato("c3", "ANSWERED", ("201", "ANSWER"))]})
    assert api.get("/api/integrazioni/centralino/in-arrivo", headers=anna).json()[0]["soggetto_nome"] == "Prova Srl"

    # Il CDR indica il gruppo di chiamata (6300): l'operatore si prende da chi ha risposto.
    api.post("/api/integrazioni/centralino/eventi", headers=PONTE, json={"eventi": [_cdr("c3")]})
    api.post("/api/integrazioni/centralino/eventi", headers=PONTE, json={"eventi": [_cdr("c3")]})  # rimandato
    _elabora()
    s = nuova_sessione()
    try:
        tl = anagrafiche.timeline(s, sog.id)
        utente_anna = core.elenco_utenti(s)
    finally:
        s.close()
    assert len(tl) == 1
    assert tl[0].durata_sec == 42 and tl[0].direzione == "entrata" and tl[0].esito is None
    anna_id = next(u.id for u in utente_anna if u.email == "anna@prova.it")
    assert tl[0].operatore_id == anna_id
    assert api.get("/api/integrazioni/centralino/in-arrivo", headers=anna).json()[0]["contatto_id"] == str(tl[0].id)


def test_persa_e_numero_nuovo_da_abbinare(api):
    _prepara_ufficio(api)
    api.post("/api/integrazioni/centralino/eventi", headers=PONTE, json={"eventi": [
        _cdr("c4", status="NO ANSWER", durata=0),
        _cdr("c5", tipo="Internal", callfrom="201", callto="202"),
    ]})
    _elabora()
    s = nuova_sessione()
    try:
        coda_da_abbinare = anagrafiche.coda_da_abbinare(s)
    finally:
        s.close()
    assert [(c.mittente, c.esito) for c in coda_da_abbinare] == [(E164, "persa")]
    stati = {r.int_ric_id_esterno: r.int_ric_stato for r in _righe(Ricezione)}
    assert stati == {"c4": "elaborata", "c5": "scartata"}  # le chiamate tra colleghi non si registrano


def test_trascrizione_nascosta_evento_e_cancellazione(api, eventi):
    _prepara_ufficio(api)
    invia = lambda *e: api.post("/api/integrazioni/centralino/eventi", json={"eventi": list(e)}, headers=PONTE)  # noqa: E731

    assert invia({"tipo": "trascrizione", "callid": "c6", "testo": "prova"}).status_code == 409  # CDR non ancora
    invia(_cdr("c6"))
    assert invia({"tipo": "trascrizione", "callid": "c6", "testo": "Buongiorno, sono un cliente di prova"}).status_code == 200
    assert not [n for n, _ in eventi if n == centralino.CHIAMATA_TRASCRITTA]  # manca ancora il contatto
    _elabora()
    trascritte = [d for n, d in eventi if n == centralino.CHIAMATA_TRASCRITTA]
    assert len(trascritte) == 1
    assert "testo" not in trascritte[0] and trascritte[0]["numero"] == E164

    # Nessuna API restituisce il testo.
    assert "cliente di prova" not in api.get("/api/integrazioni/centralino/in-arrivo", headers=_token(api, "anna@prova.it")).text

    s = nuova_sessione()
    try:
        rid = uuid.UUID(trascritte[0]["ricezione_id"])
        assert service.trascrizione(s, rid) == "Buongiorno, sono un cliente di prova"
        assert service.cancella_trascrizione(s, rid) is True
        assert service.trascrizione(s, rid) is None
        s.commit()
    finally:
        s.close()
    # Rimandata dal ponte dopo la cancellazione: non torna.
    invia({"tipo": "trascrizione", "callid": "c6", "testo": "di nuovo"})
    r = next(r for r in _righe(Ricezione) if r.int_ric_id_esterno == "c6")
    assert r.int_ric_trascrizione is None and r.int_ric_trascrizione_cancellata_il is not None


def test_solo_chiamate_in_entrata_si_trascrivono(api):
    api.post("/api/integrazioni/centralino/eventi", headers=PONTE,
             json={"eventi": [_cdr("c7", tipo="Outbound", callfrom="201", callto=NUMERO)]})
    r = api.post("/api/integrazioni/centralino/eventi", headers=PONTE,
                 json={"eventi": [{"tipo": "trascrizione", "callid": "c7", "testo": "no"}]})
    assert r.status_code == 422


def test_testi_cancellati_dopo_3_giorni(api):
    api.post("/api/integrazioni/centralino/eventi", headers=PONTE, json={"eventi": [_cdr("c8")]})
    api.post("/api/integrazioni/centralino/eventi", headers=PONTE,
             json={"eventi": [{"tipo": "trascrizione", "callid": "c8", "testo": "testo di prova"}]})
    s = nuova_sessione()
    try:
        assert centralino.cancella_trascrizioni_scadute(s) == 0
        assert centralino.cancella_trascrizioni_scadute(s, datetime.now(UTC) + timedelta(days=3, minutes=1)) == 1
        s.commit()
    finally:
        s.close()
    r = _righe(Ricezione)[0]
    assert r.int_ric_trascrizione is None and r.int_ric_trascrizione_cancellata_il is not None


def test_chiama_dal_crm(api):
    anna, _bruno, _prod = _prepara_ufficio(api)
    _utente("senza@prova.it")
    assert api.post("/api/integrazioni/centralino/chiama", json={"numero": NUMERO},
                    headers=_token(api, "senza@prova.it")).status_code == 409

    r = api.post("/api/integrazioni/centralino/chiama", json={"numero": "333 000 0099"}, headers=anna)
    assert r.status_code == 202 and r.json()["numero"] == E164
    richieste = api.get("/api/integrazioni/centralino/richieste", headers=PONTE).json()
    assert [(x["interno"], x["numero"]) for x in richieste] == [("201", E164)]
    assert api.get("/api/integrazioni/centralino/richieste", headers=PONTE).json() == []  # non si ripete

    # La coda di WhatsApp non tocca le richieste del centralino.
    _elabora()
    assert _righe(Invio)[0].int_inv_stato == "inviato"

    esito = api.post(f"/api/integrazioni/centralino/richieste/{richieste[0]['id']}/esito", headers=PONTE,
                     json={"riuscita": False, "errore": "interno occupato"})
    assert esito.status_code == 200
    assert _righe(Invio)[0].int_inv_stato == "errore"


def test_richiesta_scaduta(api):
    anna, _bruno, _prod = _prepara_ufficio(api)
    api.post("/api/integrazioni/centralino/chiama", json={"numero": NUMERO}, headers=anna)
    s = nuova_sessione()
    try:
        s.query(Invio).update({Invio.int_inv_creato_il: datetime.now(UTC) - timedelta(minutes=5)})
        s.commit()
    finally:
        s.close()
    assert api.get("/api/integrazioni/centralino/richieste", headers=PONTE).json() == []
    assert _righe(Invio)[0].int_inv_stato == "errore"


def test_interni_solo_amministratore(api):
    _utente("ufficio@prova.it")
    _utente("admin@prova.it", Ruolo.AMMINISTRATORE)
    ufficio, admin = _token(api, "ufficio@prova.it"), _token(api, "admin@prova.it")
    assert api.get("/api/integrazioni/centralino/interni", headers=ufficio).status_code == 403
    assert api.post("/api/integrazioni/centralino/interni", json={"numero": "201"}, headers=admin).status_code == 201
    assert api.post("/api/integrazioni/centralino/interni", json={"numero": "201"}, headers=admin).status_code == 409
    interno = api.get("/api/integrazioni/centralino/interni", headers=admin).json()[0]
    r = api.patch(f"/api/integrazioni/centralino/interni/{interno['id']}", json={"attivo": False}, headers=admin)
    assert r.json()["attivo"] is False and r.json()["numero"] == "201"
    assert api.get("/api/integrazioni/centralino/miei-interni", headers=ufficio).json() == []
