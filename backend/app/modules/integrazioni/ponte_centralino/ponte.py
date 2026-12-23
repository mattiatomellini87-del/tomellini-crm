"""Ponte tra il centralino Yeastar S20 e il CRM (specifica 07, §4.2).

Gira sul server sempre acceso dell'ufficio. Non ha database e non apre porte verso internet:
- riceve gli eventi del centralino nella rete dell'ufficio (CallStatus, NewCdr) e li manda al CRM in HTTPS;
- se il CRM non risponde li tiene in una coda su disco e riprova (nessuna chiamata va persa);
- chiede al CRM le richieste "chiama dal CRM" e le passa al centralino;
- solo se REGISTRAZIONE_ATTIVA=si: scarica la registrazione delle chiamate in ENTRATA, la trascrive qui
  in ufficio e manda al CRM solo il testo. Audio e testi in attesa si cancellano dopo 3 giorni.

Avvio:  python ponte.py ponte.env      (vedi LEGGIMI.md e config.esempio.env)
Solo libreria standard di Python; per la trascrizione serve anche faster-whisper.
"""

import json
import logging
import os
import queue
import socket
import sys
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from trascrizione import trascrivi  # noqa: E402
from yeastar import ClientYeastar  # noqa: E402

log = logging.getLogger("ponte")

EVENTI_INOLTRATI = {"CallStatus", "NewCdr"}
CONSERVAZIONE_SECONDI = 3 * 24 * 3600
INTERVALLO_RICHIESTE = 1.5
LOTTO_MASSIMO = 100


# =====================================================================
# Configurazione
# =====================================================================


def leggi_configurazione(percorso: str) -> dict:
    """File KEY=VALORE (vedi config.esempio.env). Le variabili d'ambiente hanno la precedenza."""
    config: dict[str, str] = {}
    for riga in Path(percorso).read_text(encoding="utf-8").splitlines():
        riga = riga.strip()
        if riga and not riga.startswith("#") and "=" in riga:
            chiave, valore = riga.split("=", 1)
            config[chiave.strip()] = valore.strip()
    config.update({k: v for k, v in os.environ.items() if k in config})
    return config


def si(valore: str | None) -> bool:
    return str(valore or "").strip().lower() in ("si", "sì", "yes", "true", "1")


# =====================================================================
# Coda su disco
# =====================================================================


class CodaSuDisco:
    """Un file JSON per evento, in ordine di arrivo. Si cancella solo quando il CRM l'ha ricevuto."""

    def __init__(self, cartella: Path):
        self.cartella = cartella
        self.cartella.mkdir(parents=True, exist_ok=True)
        self._contatore = 0
        self._lock = threading.Lock()

    def aggiungi(self, evento: dict) -> None:
        with self._lock:
            self._contatore += 1
            nome = f"{time.time_ns():020d}-{self._contatore:06d}-{evento['tipo']}.json"
        temporaneo = self.cartella / (nome + ".tmp")
        temporaneo.write_text(json.dumps(evento), encoding="utf-8")
        temporaneo.rename(self.cartella / nome)

    def elenco(self) -> list[Path]:
        return sorted(self.cartella.glob("*.json"))


# =====================================================================
# CRM
# =====================================================================


class ClientCrm:
    def __init__(self, url: str, token: str):
        self.url = url.rstrip("/") + "/api/integrazioni/centralino"
        self.token = token

    def _richiesta(self, metodo: str, percorso: str, corpo: dict | None = None):
        dati = json.dumps(corpo).encode() if corpo is not None else None
        req = urllib.request.Request(
            self.url + percorso, data=dati, method=metodo,
            headers={"Content-Type": "application/json", "Authorization": f"Bearer {self.token}"},
        )
        with urllib.request.urlopen(req, timeout=20) as risposta:
            return json.loads(risposta.read() or b"null")

    def invia_eventi(self, eventi: list[dict]) -> None:
        self._richiesta("POST", "/eventi", {"eventi": eventi})

    def richieste(self) -> list[dict]:
        return self._richiesta("GET", "/richieste") or []

    def esito(self, richiesta_id: str, riuscita: bool, errore: str | None = None) -> None:
        self._richiesta("POST", f"/richieste/{urllib.parse.quote(richiesta_id)}/esito",
                        {"riuscita": riuscita, "errore": errore})


def invia_coda(coda: CodaSuDisco, crm: ClientCrm) -> int:
    """Manda al CRM quello che c'è in coda. Le trascrizioni vanno una alla volta (il CRM può dire "riprova")."""
    inviati = 0
    file = coda.elenco()
    lotto = [f for f in file if not f.name.endswith("-trascrizione.json")][:LOTTO_MASSIMO]
    if lotto:
        crm.invia_eventi([json.loads(f.read_text(encoding="utf-8")) for f in lotto])
        for f in lotto:
            f.unlink(missing_ok=True)
        inviati += len(lotto)
    for f in file:
        if not f.name.endswith("-trascrizione.json"):
            continue
        try:
            crm.invia_eventi([json.loads(f.read_text(encoding="utf-8"))])
        except urllib.error.HTTPError as e:
            if e.code == 409:
                continue  # il CRM non ha ancora la fine della chiamata: si riprova dopo
            if 400 <= e.code < 500 and e.code != 401:
                log.warning("Trascrizione rifiutata dal CRM (%s): la cancello", e.code)
                f.unlink(missing_ok=True)
                continue
            raise
        f.unlink(missing_ok=True)
        inviati += 1
    return inviati


# =====================================================================
# Ponte
# =====================================================================


class Ponte:
    def __init__(self, config: dict):
        self.config = config
        dati = Path(config.get("CARTELLA_DATI") or Path(__file__).resolve().parent / "dati")
        self.coda = CodaSuDisco(dati / "coda")
        self.audio = dati / "registrazioni"
        self.audio.mkdir(parents=True, exist_ok=True)
        self.porta = int(config.get("PORTA_EVENTI") or 8260)
        self.yeastar = ClientYeastar(
            config["YEASTAR_URL"], config["YEASTAR_UTENTE"], config["YEASTAR_PASSWORD"], self.porta,
            verifica_certificato=si(config.get("YEASTAR_VERIFICA_CERTIFICATO")),
        )
        self.crm = ClientCrm(config["CRM_URL"], config["CRM_TOKEN"])
        self.registrazione_attiva = si(config.get("REGISTRAZIONE_ATTIVA"))
        self.modello_whisper = config.get("WHISPER_MODELLO") or "small"
        self.sorgenti = self._sorgenti_ammesse()
        self.da_trascrivere: queue.Queue[tuple[str, str]] = queue.Queue()
        self.fermati = threading.Event()

    def _sorgenti_ammesse(self) -> set[str]:
        """Accetta eventi solo dal centralino (o dagli indirizzi indicati in SORGENTI_EVENTI)."""
        indicate = {s.strip() for s in (self.config.get("SORGENTI_EVENTI") or "").split(",") if s.strip()}
        if indicate:
            return indicate
        host = urllib.parse.urlparse(self.config["YEASTAR_URL"]).hostname or ""
        try:
            return {socket.gethostbyname(host)}
        except OSError:
            return {host}

    # --- eventi dal centralino ---

    def evento_ricevuto(self, evento: dict) -> None:
        nome = evento.get("event")
        if nome not in EVENTI_INOLTRATI:
            return
        self.coda.aggiungi({"tipo": nome, "dati": evento})
        if nome == "NewCdr" and self.registrazione_attiva:
            entrata = str(evento.get("type") or "").lower() == "inbound"
            if entrata and evento.get("recording"):  # mai le chiamate in uscita o tra colleghi
                self.da_trascrivere.put((str(evento.get("callid")), str(evento["recording"])))

    def server_eventi(self) -> ThreadingHTTPServer:
        ponte = self

        class Gestore(BaseHTTPRequestHandler):
            def do_POST(self):  # noqa: N802 - nome imposto da http.server
                if self.client_address[0] not in ponte.sorgenti:
                    self.send_response(403)
                    self.end_headers()
                    return
                lunghezza = int(self.headers.get("Content-Length") or 0)
                try:
                    evento = json.loads(self.rfile.read(lunghezza) or b"{}")
                    ponte.evento_ricevuto(evento if isinstance(evento, dict) else {})
                except ValueError:
                    log.warning("Evento non leggibile dal centralino")
                # 200 solo dopo averlo salvato su disco: se il ponte cade prima, il centralino lo rimanda.
                self.send_response(200)
                self.end_headers()

            def log_message(self, *_args):
                pass

        return ThreadingHTTPServer(("0.0.0.0", self.porta), Gestore)

    # --- cicli in sottofondo ---

    def ciclo_invio(self) -> None:
        while not self.fermati.is_set():
            try:
                if invia_coda(self.coda, self.crm):
                    continue
            except Exception as e:  # noqa: BLE001 - CRM non raggiungibile: si riprova
                log.warning("CRM non raggiungibile: %s", e)
                self.fermati.wait(10)
            self.fermati.wait(1)

    def ciclo_richieste(self) -> None:
        while not self.fermati.is_set():
            try:
                for r in self.crm.richieste():
                    try:
                        self.yeastar.chiama(str(r["interno"]), str(r["numero"]))
                        self.crm.esito(r["id"], True)
                    except Exception as e:  # noqa: BLE001
                        log.warning("Chiamata dal CRM non partita: %s", e)
                        self.crm.esito(r["id"], False, str(e)[:500])
            except Exception as e:  # noqa: BLE001
                log.debug("Richieste non lette: %s", e)
                self.fermati.wait(10)
            self.fermati.wait(INTERVALLO_RICHIESTE)

    def ciclo_trascrizioni(self) -> None:
        while not self.fermati.is_set():
            try:
                callid, registrazione = self.da_trascrivere.get(timeout=5)
            except queue.Empty:
                continue
            for tentativo in range(5):
                try:
                    file = self.audio / f"{callid.replace('/', '_')}.wav"
                    if not file.exists():
                        file.write_bytes(self.yeastar.scarica_registrazione(registrazione))
                    testo = trascrivi(str(file), self.modello_whisper)
                    if testo:
                        self.coda.aggiungi({"tipo": "trascrizione", "callid": callid, "testo": testo})
                    break
                except Exception as e:  # noqa: BLE001
                    log.warning("Trascrizione di %s non riuscita (tentativo %s): %s", callid, tentativo + 1, e)
                    self.fermati.wait(30 * (tentativo + 1))

    def ciclo_pulizia(self) -> None:
        """Audio e testi in attesa più vecchi di 3 giorni si cancellano."""
        while not self.fermati.is_set():
            limite = time.time() - CONSERVAZIONE_SECONDI
            for f in list(self.audio.glob("*")) + list(self.coda.cartella.glob("*-trascrizione.json")):
                try:
                    if f.stat().st_mtime < limite:
                        f.unlink()
                except OSError:
                    pass
            self.fermati.wait(3600)

    def avvia(self) -> None:
        log.info("Ponte avviato. Registrazione %s.", "ATTIVA" if self.registrazione_attiva else "spenta")
        cicli = [self.ciclo_invio, self.ciclo_richieste, self.ciclo_pulizia,
                 lambda: self.yeastar.mantieni_vivo(self.fermati)]
        if self.registrazione_attiva:
            cicli.append(self.ciclo_trascrizioni)
        for ciclo in cicli:
            threading.Thread(target=ciclo, daemon=True).start()
        server = self.server_eventi()
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass
        finally:
            self.fermati.set()
            server.server_close()


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    percorso = sys.argv[1] if len(sys.argv) > 1 else str(Path(__file__).resolve().parent / "ponte.env")
    Ponte(leggi_configurazione(percorso)).avvia()


if __name__ == "__main__":
    main()
