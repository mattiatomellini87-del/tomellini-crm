"""Test di WhatsApp con un Meta finto (nessuna chiamata esterna, solo numeri e testi di prova)."""

import hashlib
import hmac
import json
import uuid
from datetime import UTC, datetime, timedelta

import httpx
import pytest
from fastapi.testclient import TestClient

from app.core import events as core_events
from app.core import service as core
from app.core.db import nuova_sessione
from app.core.schemas import CanaleMessaggio, NuovoUtente, RichiestaMessaggio, Ruolo, SceltaMessaggio
from app.modules.anagrafiche import service as anagrafiche
from app.modules.anagrafiche.schemas import DatiSoggetto
from app.modules.integrazioni import coda
from app.modules.integrazioni.models import Invio, Ricezione
from app.modules.integrazioni.whatsapp import (
    ClientWhatsApp,
    ConfigurazioneWhatsApp,
    ErroreWhatsApp,
    firma_valida,
)

SEGRETO = "segreto-di-prova"
CONFIG = ConfigurazioneWhatsApp(token="token-prova", numero_id="111", app_secret=SEGRETO, verify_token="verifica")
NUMERO_CLIENTE = "393330000001"


class MetaFinto:
    """Risponde come la Graph API e ricorda le richieste."""

    def __init__(self):
        self.richieste: list[httpx.Request] = []
        self.errore: int | None = None
        self.contatore = 0

    def __call__(self, richiesta: httpx.Request) -> httpx.Response:
        self.richieste.append(richiesta)
        if self.errore:
            return httpx.Response(self.errore, json={"error": {"code": self.errore, "message": "prova"}})
        percorso = richiesta.url.path
        if percorso.endswith("/messages"):
            self.contatore += 1
            return httpx.Response(200, json={"messages": [{"id": f"wamid.uscita{self.contatore}"}]})
        if percorso.endswith("/media"):
            return httpx.Response(200, json={"id": "media-caricato"})
        if percorso.endswith("/media-ricevuto"):
            return httpx.Response(200, json={"url": "https://lookaside.example/file", "mime_type": "image/jpeg"})
        if richiesta.url.host == "lookaside.example":
            return httpx.Response(200, content=b"\xff\xd8 foto di prova", headers={"content-type": "image/jpeg"})
        return httpx.Response(404)

    def inviati(self) -> list[dict]:
        return [json.loads(r.content) for r in self.richieste if r.url.path.endswith("/messages")]


@pytest.fixture
def meta():
    finto = MetaFinto()
    client = ClientWhatsApp(CONFIG, httpx.Client(transport=httpx.MockTransport(finto)))
    coda.imposta_client(client)
    yield finto
    coda.imposta_client(None)


@pytest.fixture
def eventi(monkeypatch):
    pubblicati: list[tuple[str, dict]] = []
    originale = core.eventi.pubblica

    def registra(sessione, nome, dati):
        pubblicati.append((nome, dati))
        return originale(sessione, nome, dati)

    monkeypatch.setattr(core.eventi, "pubblica", registra)
    return pubblicati


def _elabora():
    s = nuova_sessione()
    try:
        coda.elabora_coda(s)
        s.commit()
    finally:
        s.close()


def _payload_messaggio(id_: str, tipo: str = "text", **contenuto) -> dict:
    messaggio = {"from": NUMERO_CLIENTE, "id": id_, "timestamp": "1797600000", "type": tipo}
    messaggio[tipo] = contenuto or {"body": "Buongiorno, vorrei un preventivo"}
    return {
        "object": "whatsapp_business_account",
        "entry": [{"changes": [{"field": "messages", "value": {
            "metadata": {"phone_number_id": "111"},
            "contacts": [{"wa_id": NUMERO_CLIENTE, "profile": {"name": "Cliente Prova"}}],
            "messages": [messaggio],
        }}]}],
    }


def _firma(corpo: bytes) -> str:
    return "sha256=" + hmac.new(SEGRETO.encode(), corpo, hashlib.sha256).hexdigest()


@pytest.fixture
def api(monkeypatch):
    monkeypatch.setenv("INT_WA_TOKEN", CONFIG.token)
    monkeypatch.setenv("INT_WA_NUMERO_ID", CONFIG.numero_id)
    monkeypatch.setenv("INT_WA_APP_SECRET", SEGRETO)
    monkeypatch.setenv("INT_WA_VERIFY_TOKEN", "verifica")
    from app.main import crea_app

    with TestClient(crea_app()) as c:
        yield c


def _righe(modello):
    s = nuova_sessione()
    try:
        return list(s.query(modello))
    finally:
        s.close()


# --- webhook ---


def test_verifica_webhook(api):
    r = api.get("/api/integrazioni/whatsapp/webhook", params={
        "hub.mode": "subscribe", "hub.verify_token": "verifica", "hub.challenge": "12345"})
    assert r.status_code == 200 and r.text == "12345"
    r = api.get("/api/integrazioni/whatsapp/webhook", params={
        "hub.mode": "subscribe", "hub.verify_token": "sbagliato", "hub.challenge": "12345"})
    assert r.status_code == 403


def test_webhook_senza_firma_valida_si_rifiuta(api):
    corpo = json.dumps(_payload_messaggio("wamid.1")).encode()
    r = api.post("/api/integrazioni/whatsapp/webhook", content=corpo, headers={"X-Hub-Signature-256": "sha256=00"})
    assert r.status_code == 401
    assert _righe(Ricezione) == []


def test_webhook_salva_una_volta_sola(api):
    corpo = json.dumps(_payload_messaggio("wamid.1")).encode()
    for _ in range(2):  # Meta può rimandare lo stesso messaggio
        r = api.post("/api/integrazioni/whatsapp/webhook", content=corpo, headers={"X-Hub-Signature-256": _firma(corpo)})
        assert r.status_code == 200
    [ricezione] = _righe(Ricezione)
    assert ricezione.int_ric_stato == "da_elaborare"
    assert ricezione.int_ric_dati["messaggio"]["text"]["body"] == "Buongiorno, vorrei un preventivo"


def test_webhook_non_configurato(monkeypatch):
    for nome in ("INT_WA_TOKEN", "INT_WA_NUMERO_ID", "INT_WA_APP_SECRET", "INT_WA_VERIFY_TOKEN"):
        monkeypatch.delenv(nome, raising=False)
    from app.main import crea_app

    with TestClient(crea_app()) as c:
        assert c.post("/api/integrazioni/whatsapp/webhook", content=b"{}").status_code == 503


def test_firma():
    assert firma_valida(SEGRETO, b"abc", _firma(b"abc"))
    assert not firma_valida(SEGRETO, b"abc", _firma(b"abd"))
    assert not firma_valida("", b"abc", _firma(b"abc"))


# --- ricezione nella timeline ---


def _salva(payload: dict):
    s = nuova_sessione()
    try:
        coda.salva_webhook(s, payload)
        s.commit()
    finally:
        s.close()


def test_messaggio_in_entrata_va_nella_timeline(meta):
    _salva(_payload_messaggio("wamid.1"))
    _elabora()
    [r] = _righe(Ricezione)
    assert r.int_ric_stato == "elaborata"
    s = nuova_sessione()
    try:
        contatto = anagrafiche.get_contatto(s, r.int_ric_ana_con_id)
    finally:
        s.close()
    assert contatto.canale == "whatsapp" and contatto.direzione == "entrata"
    assert contatto.mittente == "+" + NUMERO_CLIENTE
    assert contatto.nome_mittente == "Cliente Prova"
    assert contatto.testo == "Buongiorno, vorrei un preventivo"
    assert contatto.id_esterno == "wamid.1"


def _testo_ricevuto() -> str | None:
    [r] = _righe(Ricezione)
    s = nuova_sessione()
    try:
        return anagrafiche.get_contatto(s, r.int_ric_ana_con_id).testo
    finally:
        s.close()


def test_pulsante_di_modello_va_nella_timeline(meta):
    _salva(_payload_messaggio("wamid.b", "button", text="Ci sto pensando", payload="pensando"))
    _elabora()
    assert _testo_ricevuto() == "Ci sto pensando"


def test_scelta_da_elenco_va_nella_timeline(meta):
    _salva(_payload_messaggio("wamid.l", "interactive", type="list_reply",
                              list_reply={"id": "finestre", "title": "Finestre e porte"}))
    _elabora()
    assert _testo_ricevuto() == "Finestre e porte"


def test_pulsante_interattivo_va_nella_timeline(meta):
    _salva(_payload_messaggio("wamid.i", "interactive", type="button_reply",
                              button_reply={"id": "g1", "title": "Lunedì 12"}))
    _elabora()
    assert _testo_ricevuto() == "Lunedì 12"


def test_foto_ricevuta_salvata_nei_documenti(meta):
    _salva(_payload_messaggio("wamid.2", "image", id="media-ricevuto", caption="Il vecchio infisso", mime_type="image/jpeg"))
    _elabora()
    [r] = _righe(Ricezione)
    s = nuova_sessione()
    try:
        contatto = anagrafiche.get_contatto(s, r.int_ric_ana_con_id)
        [allegato] = contatto.allegati
        assert core.documenti.leggi(s, allegato.documento_id) == b"\xff\xd8 foto di prova"
    finally:
        s.close()
    assert contatto.testo == "Il vecchio infisso"


def test_eco_dell_app_registrato_in_uscita(meta):
    eco = {"entry": [{"changes": [{"field": "smb_message_echoes", "value": {"message_echoes": [
        {"from": "390450000000", "to": NUMERO_CLIENTE, "id": "wamid.eco", "timestamp": "1797600000",
         "type": "text", "text": {"body": "Le mando il preventivo"}}]}}]}]}
    _salva(eco)
    _elabora()
    [r] = _righe(Ricezione)
    s = nuova_sessione()
    try:
        contatto = anagrafiche.get_contatto(s, r.int_ric_ana_con_id)
    finally:
        s.close()
    assert contatto.direzione == "uscita" and contatto.mittente == "+" + NUMERO_CLIENTE


def test_errore_di_meta_si_riprova_piu_tardi(meta):
    meta.errore = 500
    _salva(_payload_messaggio("wamid.3", "image", id="media-ricevuto", mime_type="image/jpeg"))
    _elabora()
    [r] = _righe(Ricezione)
    assert r.int_ric_stato == "da_elaborare" and r.int_ric_tentativi == 1
    assert r.int_ric_prossimo_tentativo_il is not None and "500" in r.int_ric_errore
    _elabora()  # non è ancora il suo turno
    assert _righe(Ricezione)[0].int_ric_tentativi == 1


# --- invio ---


def _richiesta(**campi) -> RichiestaMessaggio:
    base = dict(
        canale=CanaleMessaggio.WHATSAPP, destinatario="+" + NUMERO_CLIENTE, testo="Ecco il preventivo",
        modulo_origine="preventivi", riferimento_id=uuid.uuid4(), chiave_idempotenza=str(uuid.uuid4()),
    )
    return RichiestaMessaggio(**(base | campi))


def test_invio_testo_e_stati(meta, eventi):
    messaggi = coda.MessaggiIntegrazioni()
    richiesta = _richiesta()
    invio_id = messaggi.invia_messaggio(richiesta)
    assert messaggi.invia_messaggio(richiesta) == invio_id  # stessa chiave: nessun secondo invio
    _elabora()
    [inviato] = meta.inviati()
    assert inviato["to"] == NUMERO_CLIENTE and inviato["text"]["body"] == "Ecco il preventivo"
    [invio] = _righe(Invio)
    assert invio.int_inv_stato == "inviato" and invio.int_inv_id_esterno == "wamid.uscita1"
    assert invio.int_inv_ana_con_id is not None

    stati = {"entry": [{"changes": [{"field": "messages", "value": {"statuses": [
        {"id": "wamid.uscita1", "status": "read", "timestamp": "1797600100"},
        {"id": "wamid.uscita1", "status": "delivered", "timestamp": "1797600050"},
    ]}}]}]}
    _salva(stati)
    _elabora()
    assert _righe(Invio)[0].int_inv_stato == "letto"  # il "consegnato" arrivato dopo non torna indietro
    aggiornati = [d for n, d in eventi if n == core_events.MESSAGGIO_AGGIORNATO]
    stati_pubblicati = [d["stato"] for d in aggiornati]
    assert stati_pubblicati[0] == "inviato" and stati_pubblicati[-1] == "letto"  # mai all'indietro
    assert aggiornati[0]["modulo_origine"] == "preventivi"
    assert aggiornati[0]["riferimento_id"] == str(richiesta.riferimento_id)


def test_invio_modello_con_pdf_in_intestazione(meta):
    s = nuova_sessione()
    try:
        pdf_id = core.documenti.salva(s, b"%PDF-1.4 prova", "preventivi", "preventivo.pdf", mime="application/pdf")
        s.commit()
    finally:
        s.close()
    coda.MessaggiIntegrazioni().invia_messaggio(
        _richiesta(modello_meta="invio_preventivo", parametri_modello=["P-1", "1", "31/12/2026"], allegati=[pdf_id])
    )
    _elabora()
    [inviato] = meta.inviati()
    modello = inviato["template"]
    assert modello["name"] == "invio_preventivo" and modello["language"]["code"] == "it"
    intestazione, corpo = modello["components"]
    assert intestazione["parameters"][0]["document"] == {"id": "media-caricato", "filename": "preventivo.pdf"}
    assert [p["text"] for p in corpo["parameters"]] == ["P-1", "1", "31/12/2026"]


def test_invio_con_pulsanti(meta):
    coda.MessaggiIntegrazioni().invia_messaggio(_richiesta(
        testo="Le va bene il sopralluogo?",
        scelte=[SceltaMessaggio(titolo="Sì", id="si"), SceltaMessaggio(titolo="No")],
    ))
    _elabora()
    [inviato] = meta.inviati()
    interattivo = inviato["interactive"]
    assert interattivo["type"] == "button" and interattivo["body"]["text"] == "Le va bene il sopralluogo?"
    assert [b["reply"] for b in interattivo["action"]["buttons"]] == [{"id": "si", "title": "Sì"}, {"id": "No", "title": "No"}]
    [invio] = _righe(Invio)
    assert invio.int_inv_stato == "inviato"


def test_invio_con_elenco(meta):
    voci = [SceltaMessaggio(titolo=f"Giorno {n}", descrizione="mattina") for n in range(1, 5)]
    coda.MessaggiIntegrazioni().invia_messaggio(_richiesta(testo="Quando passiamo?", scelte=voci))
    _elabora()
    [inviato] = meta.inviati()
    interattivo = inviato["interactive"]
    assert interattivo["type"] == "list" and interattivo["action"]["button"] == "Scegli"
    righe = interattivo["action"]["sections"][0]["rows"]
    assert righe[0] == {"id": "Giorno 1", "title": "Giorno 1", "description": "mattina"} and len(righe) == 4


def test_scelte_ignorate_con_modello(meta):
    coda.MessaggiIntegrazioni().invia_messaggio(_richiesta(
        modello_meta="invio_preventivo", parametri_modello=["P-1"], scelte=[SceltaMessaggio(titolo="Sì")],
    ))
    _elabora()
    [inviato] = meta.inviati()
    assert inviato["type"] == "template"
    assert _righe(Invio)[0].int_inv_scelte is None


def test_errore_definitivo_di_meta(meta, eventi):
    meta.errore = 400
    coda.MessaggiIntegrazioni().invia_messaggio(_richiesta())
    _elabora()
    [invio] = _righe(Invio)
    assert invio.int_inv_stato == "errore"
    assert [d["stato"] for n, d in eventi if n == core_events.MESSAGGIO_AGGIORNATO] == ["errore"]


def test_email_non_ancora_attiva():
    with pytest.raises(core.ServizioNonDisponibile, match="non ancora attivo"):
        coda.MessaggiIntegrazioni().invia_messaggio(_richiesta(canale=CanaleMessaggio.EMAIL, destinatario="a@b.it"))


def test_attese_crescenti():
    assert [coda.prossima_attesa(n).total_seconds() / 60 for n in range(1, 6)] == [1, 5, 30, 120, 360]


def test_errore_whatsapp_da_riprovare():
    assert ErroreWhatsApp("x").da_riprovare
    assert not ErroreWhatsApp("x", da_riprovare=False).da_riprovare


# --- pagina "Collega WhatsApp" ---


def test_completa_collegamento_non_salva_il_token():
    from app.modules.integrazioni.whatsapp import completa_collegamento

    richieste: list[httpx.Request] = []

    def meta(r: httpx.Request) -> httpx.Response:
        richieste.append(r)
        if r.url.path.endswith("/oauth/access_token"):
            return httpx.Response(200, json={"access_token": "token-temporaneo"})
        return httpx.Response(200, json={"success": True})

    esito = completa_collegamento("app", "segreto", "codice", "222", "111", http=httpx.Client(transport=httpx.MockTransport(meta)))
    assert esito.iscrizione and esito.sincronizzazione_contatti and esito.errori == []
    percorsi = [r.url.path for r in richieste]
    assert percorsi[1].endswith("/222/subscribed_apps") and percorsi[2].endswith("/111/smb_app_data")
    assert richieste[1].headers["Authorization"] == "Bearer token-temporaneo"
    assert json.loads(richieste[2].content)["sync_type"] == "smb_app_state_sync"


def test_codice_rifiutato():
    from app.modules.integrazioni.whatsapp import completa_collegamento

    meta = httpx.MockTransport(lambda r: httpx.Response(400, json={"error": {"message": "codice scaduto"}}))
    with pytest.raises(ErroreWhatsApp, match="non ha accettato"):
        completa_collegamento("app", "segreto", "codice", "222", "111", http=httpx.Client(transport=meta))


def test_pagina_solo_amministratore(api, monkeypatch):
    from app.core.schemas import NuovoUtente, Ruolo

    monkeypatch.setenv("INT_WA_APP_ID", "123")
    monkeypatch.setenv("INT_WA_CONFIG_ID", "456")
    s = nuova_sessione()
    try:
        for ruolo, email in ((Ruolo.AMMINISTRATORE, "admin@prova.it"), (Ruolo.UFFICIO, "ufficio@prova.it")):
            core.crea_utente(s, NuovoUtente(email=email, password="password-di-prova", nome="P", cognome="T", ruolo=ruolo))
        s.commit()
    finally:
        s.close()

    def token(email):
        r = api.post("/api/core/login", json={"email": email, "password": "password-di-prova"})
        return {"Authorization": f"Bearer {r.json()['access_token']}"}

    assert api.get("/api/integrazioni/whatsapp/collegamento", headers=token("ufficio@prova.it")).status_code == 403
    r = api.get("/api/integrazioni/whatsapp/collegamento", headers=token("admin@prova.it"))
    assert r.status_code == 200
    assert r.json() | {} == {
        "app_id": "123", "config_id": "456", "versione_api": "v23.0", "pronto_per_collegare": True,
        "attivo": True, "numero_id": "111",
    }


# --- risposte scritte dal CRM (decisione 26) ---


def _utente_e_token(client, ruolo, email):
    s = nuova_sessione()
    try:
        u = core.crea_utente(s, NuovoUtente(email=email, password="password-di-prova", ruolo=ruolo))
        s.commit()
    finally:
        s.close()
    r = client.post("/api/core/login", json={"email": email, "password": "password-di-prova"})
    return u.id, {"Authorization": f"Bearer {r.json()['access_token']}"}


def _risposta(operatore_id=None, riferimento_id=None, chiave="risposta-1"):
    return coda.MessaggiIntegrazioni().invia_messaggio(
        RichiestaMessaggio(
            canale=CanaleMessaggio.WHATSAPP, destinatario=f"+{NUMERO_CLIENTE}", testo="Buongiorno, grazie",
            modulo_origine="anagrafiche", riferimento_id=riferimento_id, operatore_id=operatore_id,
            chiave_idempotenza=chiave,
        )
    )


def test_risposta_porta_operatore_e_soggetto_nella_timeline(meta):
    s = nuova_sessione()
    operatore = core.crea_utente(
        s, NuovoUtente(email="op@esempio.test", password="password-di-prova", ruolo=Ruolo.UFFICIO)
    )
    # Il numero non è tra i recapiti del soggetto: il messaggio finisce comunque nella sua conversazione.
    soggetto = anagrafiche.crea_soggetto(s, DatiSoggetto(tipo="privato", nome="Prova"))
    s.commit()
    _risposta(operatore.id, soggetto.id)
    _elabora()
    [c] = anagrafiche.timeline(s, soggetto.id)
    assert (c.direzione, c.testo, c.operatore_id) == ("uscita", "Buongiorno, grazie", operatore.id)
    s.close()


def test_risposta_non_riuscita_si_vede_e_si_riprova(meta, api):
    coda.imposta_client(ClientWhatsApp(CONFIG, httpx.Client(transport=httpx.MockTransport(meta))))
    _, ufficio = _utente_e_token(api, Ruolo.UFFICIO, "ufficio@esempio.test")
    _, cantiere = _utente_e_token(api, Ruolo.CANTIERE, "cantiere@esempio.test")
    meta.errore = 400
    id_ = _risposta()
    _elabora()
    url = "/api/integrazioni/whatsapp/risposte"
    parametri = {"numero": f"+{NUMERO_CLIENTE}"}
    [r] = api.get(url, params=parametri, headers=ufficio).json()
    assert (r["id"], r["stato"], r["testo"]) == (id_, "errore", "Buongiorno, grazie")
    assert "prova" in r["errore"]
    assert api.get(url, params=parametri, headers=cantiere).status_code == 403
    assert api.post(f"{url}/{id_}/riprova", headers=cantiere).status_code == 403

    meta.errore = None
    assert api.post(f"{url}/{id_}/riprova", headers=ufficio).json()["stato"] == "in_coda"
    _elabora()
    [r] = api.get(url, params=parametri, headers=ufficio).json()
    assert (r["stato"], r["errore"]) == ("inviato", None)
    # Già partito: non si manda due volte.
    assert api.post(f"{url}/{id_}/riprova", headers=ufficio).status_code == 409


def test_riprova_solo_le_risposte_di_anagrafiche_e_recenti(meta, api):
    _, ufficio = _utente_e_token(api, Ruolo.UFFICIO, "ufficio@esempio.test")
    s = nuova_sessione()
    altro = Invio(
        int_inv_canale="whatsapp", int_inv_destinatario=f"+{NUMERO_CLIENTE}", int_inv_testo="x",
        int_inv_modulo_origine="preventivi", int_inv_chiave_idempotenza="p", int_inv_stato="errore",
    )
    vecchio = Invio(
        int_inv_canale="whatsapp", int_inv_destinatario=f"+{NUMERO_CLIENTE}", int_inv_testo="y",
        int_inv_modulo_origine="anagrafiche", int_inv_chiave_idempotenza="v", int_inv_stato="errore",
        int_inv_creato_il=datetime.now(UTC) - timedelta(days=2),
    )
    s.add_all([altro, vecchio])
    s.commit()
    url = "/api/integrazioni/whatsapp/risposte"
    assert api.get(url, params={"numero": f"+{NUMERO_CLIENTE}"}, headers=ufficio).json() == []
    assert api.post(f"{url}/{altro.int_inv_id}/riprova", headers=ufficio).status_code == 404
    assert api.post(f"{url}/{vecchio.int_inv_id}/riprova", headers=ufficio).status_code == 409
    s.close()
