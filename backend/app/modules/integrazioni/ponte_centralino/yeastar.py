"""Chiamate alle API del centralino Yeastar serie S (versione 2.0.0), solo dentro la rete dell'ufficio.

Documentazione: https://help.yeastar.com/en/s-series-developer-v2/api-v2/api-interfaces-overview.html
Solo libreria standard di Python.
"""

import hashlib
import json
import logging
import ssl
import threading
import time
import urllib.parse
import urllib.request

log = logging.getLogger("ponte.yeastar")

PERCORSO = "/api/v2.0.0"
RINNOVO_TOKEN_SECONDI = 5 * 60  # il token scade dopo 30 minuti senza heartbeat


class ErroreYeastar(Exception):
    pass


def numero_da_comporre(numero: str, prefisso_paese: str = "+39") -> str:
    """Il CRM usa E.164 (+39045...); il centralino compone i numeri italiani senza +39 e gli esteri con 00."""
    numero = "".join(c for c in numero if c.isdigit() or c == "+")
    if numero.startswith(prefisso_paese):
        return numero[len(prefisso_paese):]
    if numero.startswith("+"):
        return "00" + numero[1:]
    return numero


class ClientYeastar:
    def __init__(self, url: str, utente: str, password: str, porta_eventi: int, verifica_certificato: bool = False):
        self.url = url.rstrip("/")
        self.utente = utente
        self.password_md5 = hashlib.md5(password.encode()).hexdigest()  # richiesto così dal centralino
        self.porta_eventi = porta_eventi
        self._ssl = ssl.create_default_context()
        if not verifica_certificato:
            # Il centralino in ufficio ha di solito un certificato autofirmato: si accetta solo in rete locale.
            self._ssl.check_hostname = False
            self._ssl.verify_mode = ssl.CERT_NONE
        self._token: str | None = None
        self._lock = threading.Lock()

    # --- richieste ---

    def _richiesta(self, metodo: str, nome: str, corpo: dict | None = None, query: dict | None = None,
                   con_token: bool = True, grezzo: bool = False):
        parametri = dict(query or {})
        if con_token:
            parametri["token"] = self.token()
        url = f"{self.url}{PERCORSO}/{nome}"
        if parametri:
            url += "?" + urllib.parse.urlencode(parametri)
        dati = json.dumps(corpo).encode() if corpo is not None else None
        req = urllib.request.Request(url, data=dati, method=metodo, headers={"Content-Type": "application/json"})
        with urllib.request.urlopen(req, timeout=30, context=self._ssl) as risposta:
            contenuto = risposta.read()
        if grezzo:
            return contenuto
        esito = json.loads(contenuto or b"{}")
        if str(esito.get("status", "")).lower() != "success":
            if str(esito.get("errno")) in ("10004", "10005", "10006"):  # token non valido o scaduto
                self._token = None
            raise ErroreYeastar(f"{nome}: {esito}")
        return esito

    def login(self) -> str:
        esito = self._richiesta(
            "POST", "login",
            {"username": self.utente, "password": self.password_md5, "port": str(self.porta_eventi), "version": "2.0.0"},
            con_token=False,
        )
        self._token = esito["token"]
        log.info("Login sul centralino riuscito")
        return self._token

    def token(self) -> str:
        with self._lock:
            return self._token or self.login()

    def heartbeat(self) -> None:
        try:
            self._richiesta("POST", "heartbeat", {})
        except Exception:  # noqa: BLE001 - si rifà il login
            with self._lock:
                self._token = None
                self.login()

    def mantieni_vivo(self, fermati: threading.Event) -> None:
        while not fermati.is_set():
            try:
                if self._token is None:
                    self.token()
                else:
                    self.heartbeat()
            except Exception as e:  # noqa: BLE001
                log.warning("Centralino non raggiungibile: %s", e)
            fermati.wait(RINNOVO_TOKEN_SECONDI if self._token else 30)

    # --- operazioni ---

    def chiama(self, interno: str, numero: str) -> None:
        """Fa squillare l'interno e, alla risposta, chiama il numero."""
        self._richiesta("POST", "call/dial", {"caller": interno, "callee": numero_da_comporre(numero)})

    def scarica_registrazione(self, nome_file: str) -> bytes:
        esito = self._richiesta("POST", "recording/get_random", {"recording": nome_file})
        return self._richiesta(
            "GET", "recording/download",
            query={"recording": esito.get("recording", nome_file), "random": esito["random"]},
            grezzo=True,
        )


def attendi(secondi: float) -> None:
    time.sleep(secondi)
