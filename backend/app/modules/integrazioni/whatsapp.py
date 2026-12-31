"""Collegamento con WhatsApp Business Platform (API Cloud di Meta), specifica 07 §4.3.

Solo il dialogo con Meta: invio di testi, modelli e documenti, download dei file ricevuti,
controllo della firma dei webhook. La coda e la timeline sono in coda.py.
Credenziali solo nelle variabili d'ambiente di Railway (§4.8).
"""

import hashlib
import hmac
import os
from dataclasses import dataclass

import httpx

VERSIONE_API_PREDEFINITA = "v23.0"
URL_GRAPH = "https://graph.facebook.com"
TIMEOUT_SECONDI = 60
LINGUA_MODELLI = "it"
PULSANTE_ELENCO = "Scegli"
MAX_PULSANTI = 3
MAX_TITOLO_PULSANTE = 20
MAX_TESTO_PULSANTI = 1024
MAX_TESTO_ELENCO = 4096


class ErroreWhatsApp(Exception):
    """Meta ha risposto con un errore o non risponde. `da_riprovare` dice se ha senso riprovare."""

    def __init__(self, messaggio: str, da_riprovare: bool = True):
        super().__init__(messaggio)
        self.da_riprovare = da_riprovare


@dataclass(frozen=True)
class ConfigurazioneWhatsApp:
    token: str
    numero_id: str
    app_secret: str
    verify_token: str
    versione_api: str = VERSIONE_API_PREDEFINITA

    @classmethod
    def da_ambiente(cls) -> "ConfigurazioneWhatsApp | None":
        """None se WhatsApp non è configurato (mancano token o numero)."""
        token = os.environ.get("INT_WA_TOKEN")
        numero_id = os.environ.get("INT_WA_NUMERO_ID")
        if not token or not numero_id:
            return None
        return cls(
            token=token,
            numero_id=numero_id,
            app_secret=os.environ.get("INT_WA_APP_SECRET", ""),
            verify_token=os.environ.get("INT_WA_VERIFY_TOKEN", ""),
            versione_api=os.environ.get("INT_WA_VERSIONE_API") or VERSIONE_API_PREDEFINITA,
        )


def firma_valida(app_secret: str, corpo: bytes, intestazione: str | None) -> bool:
    """Controlla `X-Hub-Signature-256` (sha256=<hmac del corpo con l'app secret>)."""
    if not app_secret or not intestazione or not intestazione.startswith("sha256="):
        return False
    atteso = hmac.new(app_secret.encode(), corpo, hashlib.sha256).hexdigest()
    return hmac.compare_digest(atteso, intestazione.removeprefix("sha256="))


def numero_meta(e164: str) -> str:
    """+390451234567 → 390451234567 (Meta vuole solo cifre)."""
    return "".join(c for c in e164 if c.isdigit())


def numero_e164(numero_meta_: str) -> str:
    return "+" + numero_meta_.lstrip("+")


class ClientWhatsApp:
    def __init__(self, config: ConfigurazioneWhatsApp, http: httpx.Client | None = None):
        self.config = config
        self._http = http or httpx.Client(timeout=TIMEOUT_SECONDI)

    @property
    def _base(self) -> str:
        return f"{URL_GRAPH}/{self.config.versione_api}"

    def _intestazioni(self) -> dict:
        return {"Authorization": f"Bearer {self.config.token}"}

    def _richiesta(self, metodo: str, url: str, **kwargs) -> httpx.Response:
        try:
            r = self._http.request(metodo, url, headers=self._intestazioni(), **kwargs)
        except httpx.HTTPError as e:
            raise ErroreWhatsApp(f"Meta non risponde: {type(e).__name__}") from e
        if r.status_code >= 400:
            try:
                dettaglio = r.json().get("error", {})
                testo = f"{dettaglio.get('code', r.status_code)}: {dettaglio.get('message', '')}".strip()
            except ValueError:
                testo = str(r.status_code)
            da_riprovare = r.status_code in (408, 409, 429) or r.status_code >= 500
            raise ErroreWhatsApp(f"errore di Meta {testo}"[:1000], da_riprovare)
        return r

    # --- invio ---

    def _invia(self, destinatario: str, corpo: dict) -> str:
        dati = {"messaging_product": "whatsapp", "recipient_type": "individual", "to": numero_meta(destinatario), **corpo}
        r = self._richiesta("POST", f"{self._base}/{self.config.numero_id}/messages", json=dati)
        try:
            return r.json()["messages"][0]["id"]
        except (ValueError, KeyError, IndexError) as e:
            raise ErroreWhatsApp("risposta di Meta senza id del messaggio") from e

    def invia_testo(self, destinatario: str, testo: str) -> str:
        return self._invia(destinatario, {"type": "text", "text": {"body": testo, "preview_url": True}})

    def invia_scelte(self, destinatario: str, testo: str, voci: list[dict], pulsante: str | None = None) -> str:
        """Fino a 3 voci con titolo di al massimo 20 caratteri: pulsanti di risposta; altrimenti elenco."""
        if len(voci) <= MAX_PULSANTI and all(len(v["titolo"]) <= MAX_TITOLO_PULSANTE for v in voci):
            if len(testo) > MAX_TESTO_PULSANTI:
                raise ErroreWhatsApp("testo troppo lungo per i pulsanti", da_riprovare=False)
            azione = {"buttons": [{"type": "reply", "reply": {"id": v.get("id") or v["titolo"], "title": v["titolo"]}} for v in voci]}
            interattivo = {"type": "button", "body": {"text": testo}, "action": azione}
        else:
            if len(testo) > MAX_TESTO_ELENCO:
                raise ErroreWhatsApp("testo troppo lungo per l'elenco", da_riprovare=False)
            righe = []
            for v in voci:
                riga = {"id": v.get("id") or v["titolo"], "title": v["titolo"]}
                if v.get("descrizione"):
                    riga["description"] = v["descrizione"]
                righe.append(riga)
            azione = {"button": pulsante or PULSANTE_ELENCO, "sections": [{"rows": righe}]}
            interattivo = {"type": "list", "body": {"text": testo}, "action": azione}
        return self._invia(destinatario, {"type": "interactive", "interactive": interattivo})

    def invia_documento(self, destinatario: str, media_id: str, nome_file: str) -> str:
        return self._invia(destinatario, {"type": "document", "document": {"id": media_id, "filename": nome_file}})

    def invia_modello(
        self,
        destinatario: str,
        nome: str,
        parametri: list[str],
        documento: tuple[str, str] | None = None,
    ) -> str:
        """Modello approvato da Meta. `documento` = (media_id, nome file) per l'intestazione del modello."""
        componenti: list[dict] = []
        if documento is not None:
            componenti.append(
                {
                    "type": "header",
                    "parameters": [{"type": "document", "document": {"id": documento[0], "filename": documento[1]}}],
                }
            )
        if parametri:
            componenti.append({"type": "body", "parameters": [{"type": "text", "text": p} for p in parametri]})
        modello: dict = {"name": nome, "language": {"code": LINGUA_MODELLI}}
        if componenti:
            modello["components"] = componenti
        return self._invia(destinatario, {"type": "template", "template": modello})

    def carica_file(self, contenuto: bytes, tipo_mime: str, nome_file: str) -> str:
        """Carica un file su Meta e restituisce l'id da usare nei messaggi."""
        r = self._richiesta(
            "POST",
            f"{self._base}/{self.config.numero_id}/media",
            data={"messaging_product": "whatsapp", "type": tipo_mime},
            files={"file": (nome_file, contenuto, tipo_mime)},
        )
        try:
            return r.json()["id"]
        except (ValueError, KeyError) as e:
            raise ErroreWhatsApp("risposta di Meta senza id del file") from e

    # --- ricezione ---

    def scarica_file(self, media_id: str) -> tuple[bytes, str]:
        """Contenuto e tipo di un file ricevuto (foto, documento, audio)."""
        info = self._richiesta("GET", f"{self._base}/{media_id}").json()
        url = info.get("url")
        if not url:
            raise ErroreWhatsApp("Meta non ha dato l'indirizzo del file")
        r = self._richiesta("GET", url)
        return r.content, info.get("mime_type") or r.headers.get("content-type", "application/octet-stream")


# ---------------------------------------------------------------------------
# Collegamento del numero dell'app (coexistence) dalla pagina "Collega WhatsApp"
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class EsitoCollegamento:
    waba_id: str
    numero_id: str
    iscrizione: bool
    sincronizzazione_contatti: bool
    errori: list[str]


def completa_collegamento(
    app_id: str,
    app_secret: str,
    codice: str,
    waba_id: str,
    numero_id: str,
    versione_api: str = VERSIONE_API_PREDEFINITA,
    http: httpx.Client | None = None,
) -> EsitoCollegamento:
    """Dopo la procedura di Meta: scambia il codice con un token (solo in memoria, mai salvato),
    iscrive l'app ai messaggi dell'account WhatsApp e avvia la sincronizzazione dei contatti dell'app,
    che Meta chiede entro 24 ore dal collegamento. Lo storico delle chat non si importa (decisione 21)."""
    http = http or httpx.Client(timeout=TIMEOUT_SECONDI)
    base = f"{URL_GRAPH}/{versione_api}"
    try:
        r = http.get(
            f"{base}/oauth/access_token",
            params={"client_id": app_id, "client_secret": app_secret, "code": codice},
        )
    except httpx.HTTPError as e:
        raise ErroreWhatsApp(f"Meta non risponde: {type(e).__name__}") from e
    token = r.json().get("access_token") if r.status_code == 200 else None
    if not token:
        raise ErroreWhatsApp("Meta non ha accettato il codice del collegamento: riprova la procedura", False)
    client = ClientWhatsApp(
        ConfigurazioneWhatsApp(token=token, numero_id=numero_id, app_secret="", verify_token="", versione_api=versione_api),
        http,
    )
    errori: list[str] = []
    iscrizione = sincronizzazione = False
    try:
        client._richiesta("POST", f"{base}/{waba_id}/subscribed_apps")
        iscrizione = True
    except ErroreWhatsApp as e:
        errori.append(f"iscrizione ai messaggi: {e}")
    try:
        client._richiesta(
            "POST",
            f"{base}/{numero_id}/smb_app_data",
            json={"messaging_product": "whatsapp", "sync_type": "smb_app_state_sync"},
        )
        sincronizzazione = True
    except ErroreWhatsApp as e:
        errori.append(f"sincronizzazione dei contatti: {e}")
    return EsitoCollegamento(waba_id, numero_id, iscrizione, sincronizzazione, errori)
