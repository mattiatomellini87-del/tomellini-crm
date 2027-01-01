"""Posta aziendale (specifica 07, §4.4): casella commerciale@tomellini.com su Zimbra (Dorella).

- **Lettura (IMAP):** ogni 2 minuti si guardano Posta in arrivo e Posta inviata degli ultimi giorni.
  La casella si apre in sola lettura: il CRM non segna niente come letto e non sposta né cancella email.
  Ogni email si salva una volta sola (id esterno = Message-ID) in `integrazioni.ricezioni`; l'email
  originale (.eml) si conserva in `core.documenti`. Poi la coda la passa alla timeline di Anagrafiche,
  con gli allegati salvati a parte.
- **Richieste dal modulo del sito:** l'email che il sito manda per "Richiedi preventivo" si riconosce,
  se ne leggono i campi (nome, email, telefono, comune, messaggio...) e va nella timeline a nome del
  cliente, non del sito. Integrazioni pubblica `integrazioni.richiesta_sito_ricevuta`: cosa farne
  (scheda, prima risposta) lo decidono gli altri moduli.
- **Invio:** con le API di Brevo se c'è INT_EMAIL_BREVO_CHIAVE (funziona con il piano Hobby di Railway),
  altrimenti con SMTP (solo dal piano Pro, che non blocca l'SMTP). Dopo l'invio si mette una copia nella
  cartella "Inviata" della casella.
- **Accesso rifiutato:** se la casella rifiuta utente o password i controlli si fermano, per non farla
  bloccare dal server.

Variabili su Railway: INT_EMAIL_IMAP_HOST, INT_EMAIL_UTENTE, INT_EMAIL_PASSWORD (lettura),
INT_EMAIL_BREVO_CHIAVE o INT_EMAIL_SMTP_HOST (invio). Facoltative: INT_EMAIL_IMAP_PORTA (993), INT_EMAIL_SMTP_PORTA (465),
INT_EMAIL_INDIRIZZO (di base l'utente), INT_EMAIL_NOME_MITTENTE, INT_EMAIL_CARTELLA_INVIATA,
INT_EMAIL_GIORNI (3), INT_EMAIL_SITO_MITTENTI, INT_EMAIL_SITO_OGGETTO, INT_EMAIL_LOGO_URL.
"""

import base64
import hashlib
import html
import imaplib
import logging
import os
import re
import smtplib
import ssl
import uuid
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from email import policy
from email.headerregistry import Address
from email.message import EmailMessage
from email.parser import BytesParser
from email.utils import format_datetime, getaddresses, parseaddr, parsedate_to_datetime
from html.parser import HTMLParser
from typing import Callable, Protocol

import httpx
from sqlalchemy.orm import Session

from app.core import service as core
from app.modules.anagrafiche import service as anagrafiche
from app.modules.anagrafiche.schemas import ESITO_AUTOMATICA, Canale, Direzione, NuovoContatto
from app.modules.integrazioni import repository
from app.modules.integrazioni.models import Invio, Ricezione

log = logging.getLogger("crm.integrazioni.email")

MODULO = "integrazioni"
CANALE_EMAIL = "email"
TIPO_EMAIL = "email"
CARTELLA_ARRIVO = "INBOX"
NOMI_CARTELLA_INVIATA = ("Sent", "INBOX.Sent", "Inviata", "Posta inviata", "INBOX.Inviata", "Sent Items")
INTERVALLO_CONTROLLO = timedelta(minutes=2)
MAX_TESTO = 50_000
RICHIESTA_SITO_RICEVUTA = "integrazioni.richiesta_sito_ricevuta"
LOGO_URL = "https://backend-production-89931af2.up.railway.app/logo-tomellini.png"
SITO_URL = "https://www.tomellini.com"
DITTA = "Tomellini Corporation Srl"
DATI_FIRMA = (
    "Sede legale e operativa:",
    "Via dei Castagni 23 - 37141 - Verona",
    "TEL: 045 8840606",
    "P.IVA / C.F. : 04906740230",
    "REA: VR-455129",
    "SDI: USAL8PV",
    "PEC: tomellinicorporation@legalmail.it",
)
FIRMA_TESTO = "\n".join((DITTA, "", *DATI_FIRMA, "", "Tomellini.com"))


class ErroreEmail(Exception):
    def __init__(self, messaggio: str, da_riprovare: bool = True, accesso_rifiutato: bool = False):
        super().__init__(messaggio)
        self.da_riprovare = da_riprovare
        self.accesso_rifiutato = accesso_rifiutato


# =====================================================================
# Configurazione
# =====================================================================


def _lista(valore: str | None) -> tuple[str, ...]:
    return tuple(v.strip().lower() for v in (valore or "").split(",") if v.strip())


@dataclass(frozen=True)
class ConfigurazioneEmail:
    imap_host: str
    utente: str
    password: str = field(repr=False)
    imap_porta: int = 993
    smtp_host: str | None = None
    smtp_porta: int = 465
    indirizzo: str = ""
    nome_mittente: str = "Tomellini Corporation"
    cartella_inviata: str | None = None
    giorni: int = 3
    sito_mittenti: tuple[str, ...] = ()
    sito_oggetto: str | None = None
    brevo_chiave: str | None = field(default=None, repr=False)
    logo_url: str | None = LOGO_URL

    @property
    def mittente(self) -> str:
        return (self.indirizzo or self.utente).strip().lower()

    @classmethod
    def da_ambiente(cls) -> "ConfigurazioneEmail | None":
        """None se mancano i dati per leggere la casella (la posta resta spenta)."""
        host, utente, password = (os.environ.get(n) for n in ("INT_EMAIL_IMAP_HOST", "INT_EMAIL_UTENTE", "INT_EMAIL_PASSWORD"))
        if not (host and utente and password):
            return None
        return cls(
            imap_host=host,
            utente=utente,
            password=password,
            imap_porta=int(os.environ.get("INT_EMAIL_IMAP_PORTA") or 993),
            smtp_host=os.environ.get("INT_EMAIL_SMTP_HOST") or None,
            smtp_porta=int(os.environ.get("INT_EMAIL_SMTP_PORTA") or 465),
            indirizzo=os.environ.get("INT_EMAIL_INDIRIZZO") or utente,
            nome_mittente=os.environ.get("INT_EMAIL_NOME_MITTENTE") or "Tomellini Corporation",
            cartella_inviata=os.environ.get("INT_EMAIL_CARTELLA_INVIATA") or None,
            giorni=int(os.environ.get("INT_EMAIL_GIORNI") or 3),
            sito_mittenti=_lista(os.environ.get("INT_EMAIL_SITO_MITTENTI")),
            sito_oggetto=(os.environ.get("INT_EMAIL_SITO_OGGETTO") or "").strip().lower() or None,
            brevo_chiave=os.environ.get("INT_EMAIL_BREVO_CHIAVE") or None,
            logo_url=os.environ.get("INT_EMAIL_LOGO_URL") or LOGO_URL,
        )


# =====================================================================
# Collegamento alla casella (IMAP) e spedizione (SMTP)
# =====================================================================


class Spedizione(Protocol):
    """Modo di spedire un'email già pronta. Oggi SMTP di Aruba; domani, se serve, un servizio esterno."""

    def spedisci(self, messaggio: EmailMessage) -> None: ...


class SpedizioneSmtp:
    def __init__(self, cfg: ConfigurazioneEmail, fabbrica: Callable | None = None):
        if not cfg.smtp_host:
            raise ValueError("INT_EMAIL_SMTP_HOST mancante")
        self.cfg = cfg
        self._fabbrica = fabbrica or (
            lambda: smtplib.SMTP_SSL(cfg.smtp_host, cfg.smtp_porta, timeout=60, context=ssl.create_default_context())
        )

    def spedisci(self, messaggio: EmailMessage) -> None:
        try:
            with self._fabbrica() as smtp:
                smtp.login(self.cfg.utente, self.cfg.password)
                smtp.send_message(messaggio)
        except smtplib.SMTPRecipientsRefused as e:
            raise ErroreEmail(f"destinatario rifiutato dal server: {', '.join(e.recipients)}", da_riprovare=False) from e
        except smtplib.SMTPAuthenticationError as e:
            raise ErroreEmail("utente o password della posta non accettati (SMTP)") from e
        except (smtplib.SMTPException, OSError) as e:
            raise ErroreEmail(f"invio non riuscito: {type(e).__name__}") from e


URL_BREVO = "https://api.brevo.com/v3/smtp/email"


class SpedizioneBrevo:
    """Invio con le API di Brevo (HTTPS): funziona anche sui piani di Railway che bloccano l'SMTP."""

    def __init__(self, cfg: ConfigurazioneEmail, http: httpx.Client | None = None):
        if not cfg.brevo_chiave:
            raise ValueError("INT_EMAIL_BREVO_CHIAVE mancante")
        self.cfg = cfg
        self._http = http or httpx.Client(timeout=60)

    def spedisci(self, messaggio: EmailMessage) -> None:
        corpo = messaggio.get_body(preferencelist=("plain",))
        testo = corpo.get_content() if corpo is not None else ""
        corpo_html = messaggio.get_body(preferencelist=("html",))
        _, mittente = parseaddr(str(messaggio["From"]))
        dati = {
            "sender": {"email": mittente, "name": self.cfg.nome_mittente},
            "to": [{"email": a} for _, a in getaddresses([str(messaggio["To"])]) if a],
            "subject": str(messaggio["Subject"] or "") or " ",
            "textContent": testo or " ",
            "htmlContent": corpo_html.get_content() if corpo_html is not None else _paragrafi(testo or " "),
            "headers": {"Idempotencykey": str(messaggio["Message-ID"])},
        }
        allegati = [
            {"name": p.get_filename() or "allegato", "content": base64.b64encode(p.get_payload(decode=True) or b"").decode()}
            for p in messaggio.iter_attachments()
        ]
        if allegati:
            dati["attachment"] = allegati
        try:
            r = self._http.post(URL_BREVO, json=dati, headers={"api-key": self.cfg.brevo_chiave, "accept": "application/json"})
        except httpx.HTTPError as e:
            raise ErroreEmail(f"Brevo non raggiungibile: {type(e).__name__}") from e
        if r.status_code in (200, 201, 202):
            return
        dettaglio = ""
        try:
            dettaglio = (r.json() or {}).get("message") or ""
        except ValueError:
            pass
        definitivo = r.status_code == 400
        raise ErroreEmail(f"Brevo {r.status_code}: {dettaglio}"[:500], da_riprovare=not definitivo)


_UID = re.compile(rb"UID (\d+)")


def _uid_e_dati(righe) -> list[tuple[bytes, bytes]]:
    """(uid, dati) da una risposta FETCH. Il numero UID può stare prima dei dati o dopo (Zimbra: ' UID 5)')."""
    risultato: list[tuple[bytes, bytes]] = []
    righe = list(righe or [])
    for n, riga in enumerate(righe):
        if not isinstance(riga, tuple):
            continue
        m = _UID.search(riga[0])
        if m is None and n + 1 < len(righe) and isinstance(righe[n + 1], bytes):
            m = _UID.search(righe[n + 1])
        if m:
            risultato.append((m.group(1), riga[1]))
    return risultato


class CasellaImap:
    """La casella aperta sempre in sola lettura, con BODY.PEEK: niente diventa "letto"."""

    def __init__(self, cfg: ConfigurazioneEmail, fabbrica: Callable | None = None):
        self.cfg = cfg
        self._fabbrica = fabbrica or (
            lambda: imaplib.IMAP4_SSL(cfg.imap_host, cfg.imap_porta, ssl_context=ssl.create_default_context(), timeout=60)
        )
        self._cartella_inviata: str | None = cfg.cartella_inviata

    def _apri(self):
        imap = self._fabbrica()
        try:
            imap.login(self.cfg.utente, self.cfg.password)
        except imaplib.IMAP4.error as e:
            raise ErroreEmail("utente o password della posta non accettati (IMAP)", accesso_rifiutato=True) from e
        return imap

    @staticmethod
    def _nome(cartella: str) -> str:
        return '"' + cartella.replace("\\", "\\\\").replace('"', '\\"') + '"'

    def cartella_inviata(self, imap) -> str | None:
        """La cartella della posta inviata: quella con il segno \\Sent, altrimenti i nomi più comuni."""
        if self._cartella_inviata:
            return self._cartella_inviata
        stato, righe = imap.list()
        nomi: list[str] = []
        for riga in righe or [] if stato == "OK" else []:
            testo = riga.decode(errors="replace") if isinstance(riga, bytes) else str(riga)
            m = re.match(r'\((?P<segni>[^)]*)\) (?:"[^"]*"|NIL) (?P<nome>.+)$', testo)
            if not m:
                continue
            nome = m["nome"].strip().strip('"')
            if "\\sent" in m["segni"].lower():
                self._cartella_inviata = nome
                return nome
            nomi.append(nome)
        for candidato in NOMI_CARTELLA_INVIATA:
            for nome in nomi:
                if nome.lower() == candidato.lower():
                    self._cartella_inviata = nome
                    return nome
        return None

    def elenco(self, dal: datetime) -> list[tuple[str, bytes, str | None]]:
        """(cartella, uid, Message-ID) delle email arrivate o inviate da `dal`, senza scaricarle."""
        imap = self._apri()
        try:
            risultato: list[tuple[str, bytes, str | None]] = []
            cartelle = [CARTELLA_ARRIVO]
            inviata = self.cartella_inviata(imap)
            if inviata and inviata.upper() != CARTELLA_ARRIVO:
                cartelle.append(inviata)
            for cartella in cartelle:
                stato, _ = imap.select(self._nome(cartella), readonly=True)
                if stato != "OK":
                    log.warning("Posta: cartella %s non apribile", cartella)
                    continue
                stato, dati = imap.uid("SEARCH", None, "SINCE", dal.strftime("%d-%b-%Y"))
                uids = (dati[0] or b"").split() if stato == "OK" and dati else []
                for gruppo in range(0, len(uids), 200):
                    pezzo = b",".join(uids[gruppo:gruppo + 200])
                    stato, righe = imap.uid("FETCH", pezzo, "(BODY.PEEK[HEADER.FIELDS (MESSAGE-ID)])")
                    risultato += [(cartella, u, _message_id(i)) for u, i in _uid_e_dati(righe)]
            return risultato
        finally:
            _chiudi(imap)

    def scarica(self, cartella: str, uid: bytes) -> bytes | None:
        imap = self._apri()
        try:
            stato, _ = imap.select(self._nome(cartella), readonly=True)
            if stato != "OK":
                return None
            stato, righe = imap.uid("FETCH", uid, "(BODY.PEEK[])")
            for riga in righe or []:
                if isinstance(riga, tuple) and len(riga) > 1:
                    return riga[1]
            return None
        finally:
            _chiudi(imap)

    def copia_in_inviata(self, contenuto: bytes) -> bool:
        imap = self._apri()
        try:
            cartella = self.cartella_inviata(imap)
            if not cartella:
                return False
            stato, _ = imap.append(self._nome(cartella), "(\\Seen)", imaplib.Time2Internaldate(datetime.now(UTC)), contenuto)
            return stato == "OK"
        finally:
            _chiudi(imap)


def _chiudi(imap) -> None:
    try:
        imap.logout()
    except Exception:  # noqa: BLE001 - la connessione si chiude comunque
        pass


def _message_id(intestazione: bytes) -> str | None:
    m = re.search(rb"Message-ID:\s*(<[^>\r\n]+>)", intestazione or b"", re.IGNORECASE)
    return m.group(1).decode(errors="replace").strip() if m else None


@dataclass
class Posta:
    """Tutto quello che serve per la posta: casella da leggere e, se c'è, il modo di spedire."""

    cfg: ConfigurazioneEmail
    casella: CasellaImap
    spedizione: Spedizione | None
    controllata: bool = False

    @classmethod
    def da_configurazione(cls, cfg: ConfigurazioneEmail) -> "Posta":
        if cfg.brevo_chiave:
            spedizione: Spedizione | None = SpedizioneBrevo(cfg)
        elif cfg.smtp_host:
            spedizione = SpedizioneSmtp(cfg)
        else:
            spedizione = None
        return cls(cfg, CasellaImap(cfg), spedizione)


# =====================================================================
# Lettura della casella
# =====================================================================


def _id_ripiego(contenuto: bytes) -> str:
    return f"<senza-id-{hashlib.sha256(contenuto).hexdigest()[:40]}@crm>"


def controlla_casella(sessione: Session, posta: Posta, adesso: datetime | None = None) -> int:
    """Salva le email nuove di Posta in arrivo e Posta inviata. Restituisce quante sono nuove."""
    adesso = adesso or datetime.now(UTC)
    elenco = posta.casella.elenco(adesso - timedelta(days=posta.cfg.giorni))
    note = repository.ricezioni_esistenti(sessione, CANALE_EMAIL, TIPO_EMAIL, [m for _, _, m in elenco if m])
    nuove = 0
    for cartella, uid, message_id in elenco:
        if message_id and message_id in note:
            continue
        contenuto = posta.casella.scarica(cartella, uid)
        if contenuto is None:
            continue
        id_esterno = message_id or _id_ripiego(contenuto)
        if id_esterno in note:
            continue
        note.add(id_esterno)
        msg = BytesParser(policy=policy.default).parsebytes(contenuto)
        inviata = cartella != CARTELLA_ARRIVO
        _, da = parseaddr(str(msg.get("From") or ""))
        if not inviata and da.lower() == posta.cfg.mittente:
            continue  # scritta da noi: si registra dalla Posta inviata
        r = repository.nuova_ricezione(
            sessione, CANALE_EMAIL, TIPO_EMAIL, id_esterno,
            {"cartella": cartella, "direzione": "uscita" if inviata else "entrata", "intestazioni": _intestazioni(msg)},
        )
        if r is None:
            continue
        try:
            documento_id = core.documenti.salva(
                sessione, contenuto, MODULO, f"email-{r.int_ric_id}.eml", riferimento_id=r.int_ric_id, mime="message/rfc822"
            )
            r.int_ric_dati = {**r.int_ric_dati, "eml_cor_doc_id": str(documento_id)}
        except core.FileTroppoGrande:
            r.int_ric_dati = {**r.int_ric_dati, "testo": _testo_email(msg)[:MAX_TESTO], "troppo_grande": len(contenuto)}
        nuove += 1
    sessione.flush()
    if nuove or not posta.controllata:
        log.warning("Posta: %d email degli ultimi %d giorni, %d nuove", len(elenco), posta.cfg.giorni, nuove)
        posta.controllata = True
    return nuove


def _intestazioni(msg: EmailMessage) -> dict:
    nomi = ("From", "Reply-To", "To", "Cc", "Subject", "Date", "Message-ID",
            "List-Unsubscribe", "List-Id", "Auto-Submitted", "Precedence")
    return {nome: str(msg.get(nome)) for nome in nomi if msg.get(nome)}


_MITTENTI_AUTOMATICI = re.compile(
    r"^(?:no[-_.]?reply|do[-_.]?not[-_.]?reply|non[-_.]?rispondere|newsletter|mailer-daemon|postmaster|bounces?|"
    r"notifications?|notifich?[ea])(?:[-_.+\d][^@]*)?@",
    re.IGNORECASE,
)


def email_automatica(msg_o_intestazioni, indirizzo: str) -> bool:
    """Newsletter, avvisi e risposte automatiche: da qui non nasce nessuna scheda in anagrafica."""
    def valore(nome: str) -> str:
        return str(msg_o_intestazioni.get(nome) or "").strip().lower()

    return bool(
        _MITTENTI_AUTOMATICI.match(indirizzo or "")
        or valore("List-Unsubscribe")
        or valore("List-Id")
        or valore("Auto-Submitted") not in ("", "no")
        or valore("Precedence") in ("bulk", "list", "junk")
    )


def _data(msg_o_intestazioni) -> datetime:
    try:
        d = parsedate_to_datetime(str(msg_o_intestazioni.get("Date")))
        return d if d.tzinfo else d.replace(tzinfo=UTC)
    except (TypeError, ValueError):
        return datetime.now(UTC)


class _HtmlInTesto(HTMLParser):
    ACAPO = {"br", "p", "div", "tr", "li", "h1", "h2", "h3", "h4", "table"}

    def __init__(self):
        super().__init__()
        self.parti: list[str] = []
        self._salta = 0

    def handle_starttag(self, tag, attrs):
        if tag in ("style", "script", "head"):
            self._salta += 1
        elif tag in self.ACAPO:
            self.parti.append("\n")

    def handle_endtag(self, tag):
        if tag in ("style", "script", "head"):
            self._salta = max(0, self._salta - 1)
        elif tag in ("td", "th"):
            self.parti.append("\t")
        elif tag in self.ACAPO:
            self.parti.append("\n")

    def handle_data(self, data):
        if not self._salta:
            self.parti.append(data)


def html_in_testo(html: str) -> str:
    p = _HtmlInTesto()
    p.feed(html)
    righe = [re.sub(r"[ \xa0]+", " ", r).strip(" ") for r in "".join(p.parti).splitlines()]
    testo = "\n".join(r.strip("\t ").replace("\t\t", "\t") for r in righe)
    return re.sub(r"\n{3,}", "\n\n", testo).strip()


def _testo_email(msg: EmailMessage) -> str:
    corpo = msg.get_body(preferencelist=("plain", "html"))
    if corpo is None:
        return ""
    try:
        contenuto = corpo.get_content()
    except (LookupError, ValueError):
        contenuto = (corpo.get_payload(decode=True) or b"").decode("utf-8", errors="replace")
    return html_in_testo(contenuto) if corpo.get_content_type() == "text/html" else contenuto.strip()


def _allegati(msg: EmailMessage):
    for parte in msg.iter_attachments():
        dati = parte.get_payload(decode=True)
        if not dati:
            continue
        yield parte.get_filename() or f"allegato{_estensione(parte.get_content_type())}", dati, parte.get_content_type()


def _estensione(mime: str) -> str:
    import mimetypes

    return mimetypes.guess_extension(mime or "") or ""


def registra_email(sessione: Session, r: Ricezione, posta: Posta | None) -> None:
    """Passa l'email alla timeline di Anagrafiche (lo chiama la coda)."""
    dati = r.int_ric_dati
    allegati: list[uuid.UUID] = []
    if dati.get("eml_cor_doc_id"):
        contenuto = core.documenti.leggi(sessione, uuid.UUID(dati["eml_cor_doc_id"]))
        msg = BytesParser(policy=policy.default).parsebytes(contenuto)
        testo = _testo_email(msg)
        for nome, file, mime in _allegati(msg):
            try:
                allegati.append(core.documenti.salva(sessione, file, MODULO, nome, riferimento_id=r.int_ric_id, mime=mime))
            except core.FileTroppoGrande:
                testo += f"\n[allegato troppo grande: {nome}, {len(file) // (1024 * 1024)} MB]"
    else:
        msg = dati.get("intestazioni") or {}
        testo = dati.get("testo") or ""
        if dati.get("troppo_grande"):
            testo += "\n[email oltre 50 MB: allegati non salvati, restano nella casella]"

    uscita = dati.get("direzione") == "uscita"
    oggetto = str(msg.get("Subject") or "") or None
    nome, indirizzo = parseaddr(str(msg.get("From") or ""))
    if uscita:
        destinatari = getaddresses([str(msg.get("To") or "")])
        nome, indirizzo = destinatari[0] if destinatari else ("", "")

    richiesta = None if uscita else richiesta_dal_sito(posta.cfg if posta else None, indirizzo, oggetto, testo)
    if richiesta is not None:
        _, risposta_a = parseaddr(str(msg.get("Reply-To") or ""))
        indirizzo = richiesta.get("email") or (risposta_a if risposta_a.lower() != indirizzo.lower() else "") or ""
        nome = " ".join(v for v in (richiesta.get("nome"), richiesta.get("cognome")) if v)
        r.int_ric_dati = {**dati, "richiesta_sito": richiesta}

    automatica = not uscita and richiesta is None and email_automatica(msg, indirizzo)
    contatto = anagrafiche.registra_contatto(
        sessione,
        NuovoContatto(
            canale=Canale.EMAIL,
            direzione=Direzione.USCITA if uscita else Direzione.ENTRATA,
            data_ora=_data(msg),
            mittente=indirizzo or None,
            nome_mittente=nome or None,
            oggetto=("Richiesta dal sito" + (f": {oggetto}" if oggetto else "")) if richiesta is not None else oggetto,
            testo=testo[:MAX_TESTO] or None,
            esito=ESITO_AUTOMATICA if automatica else None,
            id_esterno=r.int_ric_id_esterno,
            allegati=allegati,
        ),
    )
    r.int_ric_ana_con_id = contatto.id
    r.int_ric_stato = "elaborata"
    if richiesta is not None:
        core.eventi.pubblica(
            sessione,
            RICHIESTA_SITO_RICEVUTA,
            {"ricezione_id": str(r.int_ric_id), "contatto_id": str(contatto.id),
             "soggetto_id": str(contatto.soggetto_id) if getattr(contatto, "soggetto_id", None) else None, **richiesta},
        )


# =====================================================================
# Modulo "Richiedi preventivo" del sito
# =====================================================================

# Etichette dei campi, dalla più lunga alla più corta (es. "nome e cognome" prima di "nome").
ETICHETTE = [
    ("nome e cognome", "nome"), ("nominativo", "nome"), ("cognome", "cognome"), ("nome", "nome"),
    ("ragione sociale", "ditta"), ("azienda", "ditta"), ("ditta", "ditta"),
    ("indirizzo e-mail", "email"), ("indirizzo email", "email"), ("e-mail", "email"), ("email", "email"), ("mail", "email"),
    ("telefono", "telefono"), ("cellulare", "telefono"), ("cell", "telefono"), ("tel", "telefono"),
    ("comune", "comune"), ("città", "comune"), ("citta", "comune"), ("località", "comune"), ("localita", "comune"),
    ("provincia", "provincia"), ("cap", "cap"), ("indirizzo", "indirizzo"),
    ("di cosa hai bisogno", "prodotto"), ("prodotto", "prodotto"), ("prodotti", "prodotto"), ("interesse", "prodotto"),
    ("tipologia", "prodotto"), ("servizio", "prodotto"),
    ("messaggio", "messaggio"), ("richiesta", "messaggio"), ("descrizione", "messaggio"), ("note", "messaggio"),
]
_RIGA_CAMPO = re.compile(r"^\s*[*\-•]?\s*([A-Za-zÀ-ÿ' \-]{2,40}?)\s*(?::|\t)\s*(.*)$")


def _campo(etichetta: str) -> str | None:
    e = etichetta.strip().lower().rstrip("*").strip()
    for testo, campo in ETICHETTE:
        if e == testo:
            return campo
    return None


def leggi_campi(testo: str) -> dict[str, str]:
    """Campi "Etichetta: valore" (o etichetta e valore in due celle di una tabella HTML)."""
    campi: dict[str, str] = {}
    ultimo: str | None = None
    for riga in (testo or "").splitlines():
        m = _RIGA_CAMPO.match(riga)
        campo = _campo(m.group(1)) if m else None
        if campo:
            valore = m.group(2).strip()
            if campo not in campi or not campi[campo]:
                campi[campo] = valore
            ultimo = campo
        elif ultimo == "messaggio" and riga.strip():
            campi["messaggio"] = (campi["messaggio"] + "\n" + riga.strip()).strip()
        elif not riga.strip():
            ultimo = ultimo if ultimo == "messaggio" else None
    if "email" in campi:
        _, indirizzo = parseaddr(campi["email"])
        campi["email"] = indirizzo.lower() if "@" in indirizzo else ""
    return {k: v for k, v in campi.items() if v}


def richiesta_dal_sito(cfg: ConfigurazioneEmail | None, mittente: str, oggetto: str | None, testo: str) -> dict | None:
    """I campi della richiesta se l'email arriva dal modulo del sito, altrimenti None.

    Se su Railway ci sono INT_EMAIL_SITO_MITTENTI o INT_EMAIL_SITO_OGGETTO vale quella regola. Altrimenti
    si riconosce da sola: oggetto con "preventivo", "contatt", "modulo" o "richiesta", e nel testo almeno
    il nome e un'email o un telefono scritti come campi.
    """
    mittente = (mittente or "").lower()
    ogg = (oggetto or "").lower()
    if cfg is not None and (cfg.sito_mittenti or cfg.sito_oggetto):
        dal_sito = (mittente in cfg.sito_mittenti) or bool(cfg.sito_oggetto and cfg.sito_oggetto in ogg)
        return leggi_campi(testo) if dal_sito else None
    if not any(p in ogg for p in ("preventivo", "contatt", "modulo", "richiesta")):
        return None
    campi = leggi_campi(testo)
    if campi.get("nome") and (campi.get("email") or campi.get("telefono")):
        return campi
    return None


# =====================================================================
# Invio
# =====================================================================


def _paragrafi(testo: str) -> str:
    return "<p>" + html.escape(testo).replace("\n", "<br>") + "</p>"


def firma_html(logo_url: str | None) -> str:
    logo = (
        f'<img src="{html.escape(logo_url)}" alt="Tomellini" width="173" height="48" style="display:block;margin:6px 0">'
        if logo_url else ""
    )
    dati = "<br>".join(html.escape(r) for r in DATI_FIRMA)
    return (
        '<div style="font-family:Arial,sans-serif;font-size:12px;color:#444;margin-top:24px">'
        f"<strong>{html.escape(DITTA)}</strong>{logo}<p style=\"margin:8px 0\">{dati}</p>"
        f'<a href="{SITO_URL}">Tomellini.com</a></div>'
    )


def prepara_email(sessione: Session, cfg: ConfigurazioneEmail, i: Invio) -> EmailMessage:
    msg = EmailMessage()
    dominio = cfg.mittente.partition("@")[2]
    msg["From"] = Address(cfg.nome_mittente, addr_spec=cfg.mittente) if cfg.nome_mittente else cfg.mittente
    msg["To"] = i.int_inv_destinatario
    msg["Subject"] = i.int_inv_oggetto or ""
    msg["Date"] = format_datetime(datetime.now(UTC))
    msg["Message-ID"] = f"<crm-{i.int_inv_id}@{dominio or 'crm'}>"
    testo = (i.int_inv_testo or "").rstrip()
    msg.set_content(f"{testo}\n\n-- \n{FIRMA_TESTO}\n")
    msg.add_alternative(
        f'<html><body><div style="font-family:Arial,sans-serif;font-size:14px">{_paragrafi(testo)}</div>'
        f"{firma_html(cfg.logo_url)}</body></html>",
        subtype="html",
    )
    for documento_id in i.int_inv_allegati_cor_doc_id or []:
        info = core.documenti.get(sessione, documento_id)
        if info is None:
            raise ErroreEmail(f"allegato {documento_id} non trovato", da_riprovare=False)
        principale, _, secondario = (info.mime or "application/octet-stream").partition("/")
        msg.add_attachment(
            core.documenti.leggi(sessione, documento_id), maintype=principale, subtype=secondario or "octet-stream",
            filename=info.nome_originale,
        )
    return msg


def invia_email(sessione: Session, i: Invio, posta: Posta | None) -> str:
    """Spedisce l'email e ne mette una copia in "Inviata". Restituisce il Message-ID."""
    if posta is None or posta.spedizione is None:
        raise ErroreEmail("invio email non configurato (manca INT_EMAIL_BREVO_CHIAVE o INT_EMAIL_SMTP_HOST)")
    if "@" not in (i.int_inv_destinatario or ""):
        raise ErroreEmail(f"indirizzo email non valido: {i.int_inv_destinatario}", da_riprovare=False)
    msg = prepara_email(sessione, posta.cfg, i)
    posta.spedizione.spedisci(msg)
    try:
        if not posta.casella.copia_in_inviata(msg.as_bytes()):
            log.warning("Posta: copia in Inviata non riuscita (cartella non trovata)")
    except Exception as e:  # noqa: BLE001 - l'email è già partita: non si rimanda per la copia
        log.warning("Posta: copia in Inviata non riuscita (%s)", type(e).__name__)
    return str(msg["Message-ID"])
