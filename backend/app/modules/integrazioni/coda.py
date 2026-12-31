"""Coda di Integrazioni per WhatsApp ed email (specifica 07, §4.1, §4.3 e §4.4).

- Prima si salva, poi si elabora: il webhook di Meta scrive in `ricezioni` e risponde subito.
- La coda (ricezioni e invii) si elabora in sottofondo: all'arrivo di qualcosa di nuovo
  (evento interno CODA_DA_ELABORARE) e comunque ogni ora (lavori a orario del Core).
- Tentativi con attese crescenti; dopo l'ultimo l'elemento resta in "errore". Nulla si cancella.
"""

import logging
import uuid
from datetime import UTC, datetime, timedelta

from sqlalchemy.orm import Session

from app.core import events as core_events
from app.core import service as core
from app.core.db import nuova_sessione
from app.core.schemas import CanaleMessaggio, RichiestaMessaggio, StatoMessaggio
from app.modules.anagrafiche import service as anagrafiche
from app.modules.anagrafiche.schemas import Canale, Direzione, NuovoContatto
from app.modules.integrazioni import email as posta_email
from app.modules.integrazioni import repository
from app.modules.integrazioni.models import Invio, Ricezione
from app.modules.integrazioni.whatsapp import (
    ClientWhatsApp,
    ErroreWhatsApp,
    numero_e164,
)

log = logging.getLogger("crm.integrazioni.coda")

MODULO = "integrazioni"
MODULO_ANAGRAFICHE = "anagrafiche"
CODA_DA_ELABORARE = "integrazioni.coda_da_elaborare"  # evento interno, senza dati (vedi events.py)
CANALE_WHATSAPP = "whatsapp"
CANALE_EMAIL = posta_email.CANALE_EMAIL
ATTESE = [timedelta(minutes=1), timedelta(minutes=5), timedelta(minutes=30), timedelta(hours=2)]
ATTESA_DOPO = timedelta(hours=6)
MAX_TENTATIVI = 10

TIPO_MESSAGGIO = "messaggio"
TIPO_ECO = "eco"
TIPO_STATO = "stato_messaggio"

# Stati di Meta → stati del CRM, in ordine di avanzamento.
STATI_META = {
    "sent": StatoMessaggio.INVIATO,
    "delivered": StatoMessaggio.CONSEGNATO,
    "read": StatoMessaggio.LETTO,
    "failed": StatoMessaggio.ERRORE,
}
ORDINE_STATI = {"in_coda": 0, "inviato": 1, "consegnato": 2, "letto": 3}
TIPI_CON_FILE = ("image", "document", "audio", "video", "sticker")


def _adesso() -> datetime:
    return datetime.now(UTC)


def prossima_attesa(tentativi: int) -> timedelta:
    return ATTESE[tentativi - 1] if tentativi <= len(ATTESE) else ATTESA_DOPO


# =====================================================================
# Webhook: si salva tutto com'è arrivato
# =====================================================================


def salva_webhook(sessione: Session, dati: dict) -> int:
    """Salva messaggi, echi dell'app e stati arrivati da Meta. Restituisce quanti sono nuovi."""
    nuovi = 0
    for entry in dati.get("entry") or []:
        for change in entry.get("changes") or []:
            campo = change.get("field")
            valore = change.get("value") or {}
            numero_id = (valore.get("metadata") or {}).get("phone_number_id")
            if campo == "messages":
                contatti = valore.get("contacts") or []
                for m in valore.get("messages") or []:
                    if m.get("id"):
                        nuovi += repository.aggiungi_ricezione(
                            sessione, CANALE_WHATSAPP, TIPO_MESSAGGIO, m["id"],
                            {"messaggio": m, "contatti": contatti, "numero_id": numero_id},
                        )
                for s in valore.get("statuses") or []:
                    if s.get("id") and s.get("status"):
                        nuovi += repository.aggiungi_ricezione(
                            sessione, CANALE_WHATSAPP, TIPO_STATO, f"{s['id']}:{s['status']}",
                            {"stato": s, "numero_id": numero_id},
                        )
            elif campo == "smb_message_echoes":
                for m in valore.get("message_echoes") or []:
                    if m.get("id"):
                        nuovi += repository.aggiungi_ricezione(
                            sessione, CANALE_WHATSAPP, TIPO_ECO, m["id"], {"messaggio": m, "numero_id": numero_id},
                        )
    if nuovi:
        core.eventi.pubblica(sessione, CODA_DA_ELABORARE, {})
    return nuovi


# =====================================================================
# Elaborazione della coda
# =====================================================================


def elabora_coda(sessione: Session, client: ClientWhatsApp | None = None) -> int:
    """Elabora ricezioni e invii arrivati al loro turno. Ognuno a sé: un errore non ferma gli altri."""
    client = client or client_whatsapp()
    adesso = _adesso()
    fatti = 0
    for r in repository.ricezioni_da_elaborare(sessione, adesso):
        _con_tentativi(sessione, r, "int_ric", lambda r=r: _elabora_ricezione(sessione, r, client))
        fatti += 1
    for i in repository.invii_da_elaborare(sessione, adesso):
        _con_tentativi(sessione, i, "int_inv", lambda i=i: _elabora_invio(sessione, i, client))
        fatti += 1
    sessione.flush()
    return fatti


def _con_tentativi(sessione: Session, riga, prefisso: str, lavoro) -> None:
    tentativi = getattr(riga, f"{prefisso}_tentativi") + 1
    try:
        with sessione.begin_nested():
            lavoro()
        setattr(riga, f"{prefisso}_tentativi", tentativi)
        setattr(riga, f"{prefisso}_errore", None)
        setattr(riga, f"{prefisso}_prossimo_tentativo_il", None)
    except Exception as errore:  # noqa: BLE001 - l'errore resta sulla riga e si riprova
        log.warning("Integrazioni: %s non riuscito (%s)", prefisso, errore)
        testo = f"{type(errore).__name__}: {errore}"[:2000]
        setattr(riga, f"{prefisso}_tentativi", tentativi)
        setattr(riga, f"{prefisso}_errore", testo)
        definitivo = getattr(errore, "da_riprovare", True) is False
        if definitivo or tentativi >= MAX_TENTATIVI:
            setattr(riga, f"{prefisso}_stato", "errore")
            setattr(riga, f"{prefisso}_prossimo_tentativo_il", None)
            if isinstance(riga, Invio):
                _pubblica_stato(sessione, riga, StatoMessaggio.ERRORE, testo)
        else:
            setattr(riga, f"{prefisso}_prossimo_tentativo_il", _adesso() + prossima_attesa(tentativi))


# --- ricezioni ---


def _elabora_ricezione(sessione: Session, r: Ricezione, client: ClientWhatsApp | None) -> None:
    if r.int_ric_canale == CANALE_EMAIL:
        posta_email.registra_email(sessione, r, _posta)
    elif r.int_ric_tipo in (TIPO_MESSAGGIO, TIPO_ECO):
        _registra_messaggio(sessione, r, client)
    elif r.int_ric_tipo == TIPO_STATO:
        _aggiorna_stato(sessione, r)
    else:
        r.int_ric_stato = "scartata"


def _data_ora(timestamp) -> datetime:
    try:
        return datetime.fromtimestamp(int(timestamp), UTC)
    except (TypeError, ValueError):
        return _adesso()


def _registra_messaggio(sessione: Session, r: Ricezione, client: ClientWhatsApp | None) -> None:
    m = r.int_ric_dati["messaggio"]
    eco = r.int_ric_tipo == TIPO_ECO
    tipo = m.get("type") or "sconosciuto"
    righe: list[str] = []
    allegati: list[uuid.UUID] = []
    if tipo == "text":
        righe.append((m.get("text") or {}).get("body") or "")
    elif tipo in TIPI_CON_FILE:
        contenuto = m.get(tipo) or {}
        if contenuto.get("caption"):
            righe.append(contenuto["caption"])
        if contenuto.get("id"):
            if client is None:
                raise ErroreWhatsApp("WhatsApp non configurato: il file non si può scaricare")
            dati, mime = client.scarica_file(contenuto["id"])
            nome = contenuto.get("filename") or f"whatsapp-{tipo}-{contenuto['id']}{_estensione(mime)}"
            try:
                allegati.append(
                    core.documenti.salva(sessione, dati, MODULO, nome, riferimento_id=r.int_ric_id, mime=mime)
                )
            except core.FileTroppoGrande:
                righe.append(f"[allegato troppo grande: {nome}, {len(dati) // (1024 * 1024)} MB]")
    elif tipo == "location":
        posizione = m.get("location") or {}
        righe.append(f"[posizione: {posizione.get('latitude')}, {posizione.get('longitude')}]")
    else:
        righe.append(f"[messaggio WhatsApp di tipo {tipo}]")

    cliente = m.get("to") if eco else m.get("from")
    contatto = anagrafiche.registra_contatto(
        sessione,
        NuovoContatto(
            canale=Canale.WHATSAPP,
            direzione=Direzione.USCITA if eco else Direzione.ENTRATA,
            data_ora=_data_ora(m.get("timestamp")),
            mittente=numero_e164(cliente) if cliente else None,
            nome_mittente=None if eco else _nome_profilo(r.int_ric_dati.get("contatti"), cliente),
            testo="\n".join(t for t in righe if t) or None,
            id_esterno=m.get("id"),
            allegati=allegati,
        ),
    )
    r.int_ric_ana_con_id = contatto.id
    r.int_ric_stato = "elaborata"


def _nome_profilo(contatti: list[dict] | None, numero: str | None) -> str | None:
    """Nome del profilo WhatsApp di chi ha scritto, come lo manda Meta."""
    for c in contatti or []:
        if c.get("wa_id") == numero:
            return (c.get("profile") or {}).get("name")
    return None


def _estensione(mime: str) -> str:
    import mimetypes

    return mimetypes.guess_extension((mime or "").split(";")[0].strip()) or ""


def _aggiorna_stato(sessione: Session, r: Ricezione) -> None:
    s = r.int_ric_dati["stato"]
    invio = repository.invio_per_id_esterno(sessione, CANALE_WHATSAPP, s.get("id"))
    stato = STATI_META.get(s.get("status"))
    if invio is None or stato is None:
        r.int_ric_stato = "scartata"  # es. stato di un messaggio scritto dall'app
        return
    if stato == StatoMessaggio.ERRORE:
        errori = s.get("errors") or [{}]
        dettaglio = errori[0].get("title") or errori[0].get("message") or "consegna non riuscita"
        invio.int_inv_stato = "errore"
        invio.int_inv_errore = f"Meta: {dettaglio}"[:2000]
        _pubblica_stato(sessione, invio, stato, invio.int_inv_errore, _data_ora(s.get("timestamp")))
    elif ORDINE_STATI.get(stato.value, 0) > ORDINE_STATI.get(invio.int_inv_stato, -1):
        invio.int_inv_stato = stato.value
        _pubblica_stato(sessione, invio, stato, None, _data_ora(s.get("timestamp")))
    r.int_ric_stato = "elaborata"


# --- invii ---


def _elabora_invio(sessione: Session, i: Invio, client: ClientWhatsApp | None) -> None:
    if i.int_inv_canale == CANALE_EMAIL:
        _dopo_invio(sessione, i, posta_email.invia_email(sessione, i, _posta), Canale.EMAIL, i.int_inv_testo)
        return
    if i.int_inv_canale != CANALE_WHATSAPP:
        raise ErroreWhatsApp(f"canale {i.int_inv_canale} non ancora attivo", da_riprovare=False)
    if client is None:
        raise ErroreWhatsApp("WhatsApp non configurato")
    file_meta: list[tuple[str, str]] = []
    for documento_id in i.int_inv_allegati_cor_doc_id or []:
        info = core.documenti.get(sessione, documento_id)
        if info is None:
            raise ErroreWhatsApp(f"allegato {documento_id} non trovato", da_riprovare=False)
        contenuto = core.documenti.leggi(sessione, documento_id)
        file_meta.append((client.carica_file(contenuto, info.mime, info.nome_originale), info.nome_originale))

    destinatario = i.int_inv_destinatario
    if i.int_inv_modello:
        id_esterno = client.invia_modello(
            destinatario, i.int_inv_modello, list(i.int_inv_modello_parametri or []),
            documento=file_meta[0] if file_meta else None,
        )
        restanti = file_meta[1:]
    else:
        if not i.int_inv_testo and not file_meta:
            raise ErroreWhatsApp("messaggio vuoto", da_riprovare=False)
        id_esterno = client.invia_testo(destinatario, i.int_inv_testo) if i.int_inv_testo else None
        restanti = file_meta
    for media_id, nome in restanti:
        id_file = client.invia_documento(destinatario, media_id, nome)
        id_esterno = id_esterno or id_file

    testo = i.int_inv_testo
    if i.int_inv_modello:
        parametri = ", ".join(i.int_inv_modello_parametri or [])
        testo = f"[modello {i.int_inv_modello}" + (f": {parametri}]" if parametri else "]")
    _dopo_invio(sessione, i, id_esterno, Canale.WHATSAPP, testo)


def _dopo_invio(sessione: Session, i: Invio, id_esterno: str | None, canale: Canale, testo: str | None) -> None:
    adesso = _adesso()
    i.int_inv_id_esterno = id_esterno
    i.int_inv_stato = StatoMessaggio.INVIATO.value
    i.int_inv_inviato_il = adesso
    _pubblica_stato(sessione, i, StatoMessaggio.INVIATO, None, adesso)
    contatto = anagrafiche.registra_contatto(
        sessione,
        NuovoContatto(
            canale=canale,
            direzione=Direzione.USCITA,
            data_ora=adesso,
            mittente=i.int_inv_destinatario,
            oggetto=i.int_inv_oggetto if canale == Canale.EMAIL else None,
            testo=testo,
            id_esterno=id_esterno,
            allegati=list(i.int_inv_allegati_cor_doc_id or []),
            operatore_id=i.int_inv_creato_da,
            # Le risposte scritte in Anagrafiche portano il soggetto: vale anche se il numero non è tra i suoi recapiti.
            soggetto_id=i.int_inv_riferimento_id if i.int_inv_modulo_origine == MODULO_ANAGRAFICHE else None,
        ),
        i.int_inv_creato_da,
    )
    i.int_inv_ana_con_id = contatto.id


def _pubblica_stato(
    sessione: Session, i: Invio, stato: StatoMessaggio, errore: str | None, data_ora: datetime | None = None
) -> None:
    core.eventi.pubblica(
        sessione,
        core_events.MESSAGGIO_AGGIORNATO,
        {
            "invio_id": str(i.int_inv_id),
            "id_esterno": i.int_inv_id_esterno,
            "canale": i.int_inv_canale,
            "stato": stato.value,
            "data_ora": (data_ora or _adesso()).isoformat(),
            "errore": errore,
            "modulo_origine": i.int_inv_modulo_origine,
            "riferimento_id": str(i.int_inv_riferimento_id) if i.int_inv_riferimento_id else None,
        },
    )


def riprova_invio(sessione: Session, invio_id: uuid.UUID, utente_id: uuid.UUID | None = None) -> Invio | None:
    """Rimette in coda un messaggio non riuscito. None se non esiste o non è in errore."""
    i = repository.invio(sessione, invio_id, blocca=True)
    if i is None or i.int_inv_stato != StatoMessaggio.ERRORE.value:
        return None
    i.int_inv_stato = "in_coda"
    i.int_inv_tentativi = 0
    i.int_inv_prossimo_tentativo_il = None
    i.int_inv_errore = None
    i.int_inv_modificato_da = utente_id
    sessione.flush()
    core.eventi.pubblica(sessione, CODA_DA_ELABORARE, {})
    return i


# =====================================================================
# core.messaggi
# =====================================================================


_client: ClientWhatsApp | None = None
_posta: posta_email.Posta | None = None


def imposta_client(client: ClientWhatsApp | None) -> None:
    global _client
    _client = client


def imposta_posta(posta: posta_email.Posta | None) -> None:
    global _posta
    _posta = posta


def controlla_posta() -> int:
    """Un controllo della casella (ogni 2 minuti, da events.py). Le email nuove passano poi dalla coda."""
    if _posta is None:
        return 0
    sessione = nuova_sessione()
    try:
        nuove = posta_email.controlla_casella(sessione, _posta)
        if nuove:
            core.eventi.pubblica(sessione, CODA_DA_ELABORARE, {})
        sessione.commit()
        return nuove
    finally:
        sessione.close()


def client_whatsapp() -> ClientWhatsApp | None:
    return _client


class MessaggiIntegrazioni:
    """core.messaggi: WhatsApp e, se la posta è collegata, email."""

    def invia_messaggio(self, richiesta: RichiestaMessaggio) -> str:
        attivo = {
            CanaleMessaggio.WHATSAPP: _client is not None,
            CanaleMessaggio.EMAIL: _posta is not None and _posta.spedizione is not None,
        }
        if not attivo.get(richiesta.canale):
            raise core.ServizioNonDisponibile(f"Canale {richiesta.canale.value} non ancora attivo")
        chiave = richiesta.chiave_idempotenza or str(uuid.uuid4())
        sessione = nuova_sessione()
        try:
            esistente = repository.invio_per_chiave(sessione, chiave)
            if esistente is not None:
                return str(esistente.int_inv_id)
            invio = Invio(
                int_inv_canale=richiesta.canale.value,
                int_inv_destinatario=richiesta.destinatario,
                int_inv_oggetto=richiesta.oggetto,
                int_inv_testo=richiesta.testo or None,
                int_inv_modello=richiesta.modello_meta,
                int_inv_modello_parametri=list(richiesta.parametri_modello) or None,
                int_inv_allegati_cor_doc_id=list(richiesta.allegati) or None,
                int_inv_modulo_origine=richiesta.modulo_origine,
                int_inv_riferimento_id=richiesta.riferimento_id,
                int_inv_chiave_idempotenza=chiave,
                int_inv_stato="in_coda",
                int_inv_tentativi=0,
                int_inv_creato_da=richiesta.operatore_id,
                int_inv_modificato_da=richiesta.operatore_id,
            )
            sessione.add(invio)
            sessione.flush()
            core.eventi.pubblica(sessione, CODA_DA_ELABORARE, {})
            sessione.commit()
            return str(invio.int_inv_id)
        finally:
            sessione.close()

    def invia(
        self, canale: str, destinatario: str, oggetto: str | None, testo: str, allegati: list[uuid.UUID] | None = None
    ) -> str:
        """Vecchia firma, mantenuta dal Core: passa a invia_messaggio."""
        from app.modules.integrazioni.modello_ia import modulo_chiamante

        return self.invia_messaggio(
            RichiestaMessaggio(
                canale=CanaleMessaggio(canale), destinatario=destinatario, oggetto=oggetto, testo=testo,
                allegati=allegati or [], modulo_origine=modulo_chiamante(),
            )
        )
