"""Funzioni del Core usabili dagli altri moduli (PUBBLICO).

Uso tipico da un altro modulo:

    from app.core.service import audit, calendario, documenti, eventi, utente_corrente

Tutte le funzioni che leggono o scrivono dati ricevono la `sessione` SQLAlchemy della
richiesta (da `app.core.db.get_sessione`), così ogni operazione sta nella stessa transazione.
Le firme approvate non cambiano: si aggiungono nuove funzioni (backend/app/core/CLAUDE.md).
"""

import hashlib
import json
import logging
import mimetypes
import os
import re
import secrets
import uuid
from collections.abc import Callable, Iterable
from datetime import UTC, date, datetime, timedelta
from pathlib import Path
from types import SimpleNamespace
from typing import Any, BinaryIO
from zoneinfo import ZoneInfo

from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.core import events, repository
from app.core.autenticazione import crea_token, hash_password, leggi_token, verifica_password
from app.core.config import impostazioni
from app.core.db import get_sessione, nuova_sessione
from app.core.migrazioni import ORDINE_MODULI
from app.core.models import Appuntamento, Audit, Documento, Evento, Utente
from app.core.schemas import (
    AnteprimaDocumenti,
    AppuntamentoEsterno,
    AppuntamentoInfo,
    AzioneAudit,
    CalendarioEsterno,
    Convertitore,
    DocumentoInfo,
    DatiAziendali,
    DocumentoPerBackup,
    Mappe,
    Messaggi,
    ModelloIA,
    ModificaAppuntamento,
    NuovoUtente,
    Ruolo,
    StatoConversione,
    Token,
    UtenteInfo,
)

log = logging.getLogger("crm.core")

ESTENSIONI_DA_CONVERTIRE = {"dwg", "dxf"}
_BLOCCO = 1024 * 1024


class ErroreCore(Exception):
    """Errore di validazione o di stato nelle funzioni del Core."""


class FileTroppoGrande(ErroreCore):
    pass


class ServizioNonDisponibile(ErroreCore):
    """Il servizio esterno non è ancora stato registrato da Integrazioni."""


def _adesso() -> datetime:
    return datetime.now(UTC)


def _json(valore: Any) -> Any:
    """Rende un valore salvabile in jsonb (uuid e date diventano testo)."""

    def converti(o):
        if isinstance(o, (uuid.UUID, datetime, date, Path)):
            return str(o)
        raise TypeError(f"Valore non convertibile in JSON: {type(o).__name__}")

    return json.loads(json.dumps(valore, default=converti))


def _riga(oggetto) -> dict:
    return _json({c.key: getattr(oggetto, c.key) for c in oggetto.__table__.columns})


# =====================================================================
# Audit
# =====================================================================


def _audit_registra(
    sessione: Session,
    modulo: str,
    tabella: str,
    record_id: uuid.UUID,
    azione: str | AzioneAudit,
    prima: dict | None,
    dopo: dict | None,
    utente: uuid.UUID | None,
) -> uuid.UUID:
    riga = Audit(
        cor_aud_id=uuid.uuid4(),
        cor_aud_cor_ute_id=utente,
        cor_aud_modulo=modulo,
        cor_aud_tabella=tabella,
        cor_aud_record_id=record_id,
        cor_aud_azione=str(azione),
        cor_aud_prima=_json(prima) if prima is not None else None,
        cor_aud_dopo=_json(dopo) if dopo is not None else None,
        cor_aud_data_ora=_adesso(),
        cor_aud_creato_da=utente,
        cor_aud_modificato_da=utente,
    )
    sessione.add(riga)
    sessione.flush()
    return riga.cor_aud_id


def _audit_storico(sessione: Session, record_id: uuid.UUID) -> list[dict]:
    return [
        {
            "utente_id": r.cor_aud_cor_ute_id,
            "modulo": r.cor_aud_modulo,
            "tabella": r.cor_aud_tabella,
            "azione": r.cor_aud_azione,
            "prima": r.cor_aud_prima,
            "dopo": r.cor_aud_dopo,
            "data_ora": r.cor_aud_data_ora,
        }
        for r in repository.audit_di(sessione, record_id)
    ]


audit = SimpleNamespace(registra=_audit_registra, storico=_audit_storico)


# =====================================================================
# Eventi tra moduli
# =====================================================================

Ascoltatore = Callable[[Session, dict], None]
_ascoltatori: dict[str, list[Ascoltatore]] = {}


def _eventi_pubblica(sessione: Session, nome: str, dati: dict) -> uuid.UUID:
    """Salva l'evento in core.eventi nella stessa transazione del chiamante.

    Viene consegnato agli ascoltatori dopo il commit, dall'elaborazione in sottofondo.
    """
    evento = Evento(
        cor_eve_id=uuid.uuid4(),
        cor_eve_nome=nome,
        cor_eve_dati=_json(dati),
        cor_eve_data_ora=_adesso(),
        cor_eve_stato="da_elaborare",
        cor_eve_tentativi=0,
    )
    sessione.add(evento)
    sessione.flush()
    return evento.cor_eve_id


def _eventi_ascolta(nome: str, funzione: Ascoltatore) -> None:
    """Iscrive `funzione(sessione, dati)` all'evento `nome`.

    Gli ascoltatori devono poter ricevere lo stesso evento più di una volta (in caso di errore si riprova).
    """
    lista = _ascoltatori.setdefault(nome, [])
    if funzione not in lista:
        lista.append(funzione)


def _eventi_elabora(sessione: Session, limite: int = 100) -> int:
    """Consegna gli eventi in sospeso, in ordine. Restituisce quanti ne ha elaborati."""
    elaborati = 0
    for evento in repository.eventi_da_elaborare(sessione, limite):
        try:
            with sessione.begin_nested():
                for funzione in _ascoltatori.get(evento.cor_eve_nome, []):
                    funzione(sessione, evento.cor_eve_dati)
            evento.cor_eve_stato = "elaborato"
            evento.cor_eve_errore = None
        except Exception as errore:  # noqa: BLE001 - l'errore resta registrato sull'evento
            log.exception("Errore nell'elaborazione dell'evento %s", evento.cor_eve_nome)
            evento.cor_eve_stato = "errore"
            evento.cor_eve_errore = f"{type(errore).__name__}: {errore}"[:2000]
        evento.cor_eve_tentativi += 1
        elaborati += 1
    sessione.flush()
    return elaborati


eventi = SimpleNamespace(pubblica=_eventi_pubblica, ascolta=_eventi_ascolta, elabora=_eventi_elabora)


# =====================================================================
# Interfacce dei servizi esterni (implementate da Integrazioni)
# =====================================================================

_servizi: dict[str, Any] = {}


def registra_convertitore(implementazione: Convertitore) -> None:
    _servizi["conversioni"] = implementazione


def registra_calendario_esterno(implementazione: CalendarioEsterno) -> None:
    _servizi["calendario_esterno"] = implementazione


def registra_messaggi(implementazione: Messaggi) -> None:
    _servizi["messaggi"] = implementazione


def _servizio(nome: str):
    if nome not in _servizi:
        raise ServizioNonDisponibile(f"Servizio '{nome}' non ancora disponibile")
    return _servizi[nome]


def registra_modello_ia(implementazione: ModelloIA) -> None:
    _servizi["modello_ia"] = implementazione


def registra_dati_aziendali(implementazione: DatiAziendali) -> None:
    _servizi["dati_aziendali"] = implementazione


def modello_ia() -> ModelloIA:
    return _servizio("modello_ia")


def registra_anteprima_documenti(implementazione: AnteprimaDocumenti) -> None:
    _servizi["anteprima_documenti"] = implementazione


def anteprima_documenti() -> AnteprimaDocumenti:
    return _servizio("anteprima_documenti")


def dati_aziendali() -> DatiAziendali:
    return _servizio("dati_aziendali")


def registra_mappe(implementazione: Mappe) -> None:
    _servizi["mappe"] = implementazione


def mappe() -> Mappe:
    return _servizio("mappe")


def messaggi() -> Messaggi:
    return _servizio("messaggi")


# =====================================================================
# Utenti, login e ruoli
# =====================================================================


def _info_utente(u: Utente) -> UtenteInfo:
    return UtenteInfo(
        id=u.cor_ute_id,
        email=u.cor_ute_email,
        nome=u.cor_ute_nome,
        cognome=u.cor_ute_cognome,
        ruolo=Ruolo(u.cor_ute_ruolo),
        telefono=u.cor_ute_telefono,
        attivo=u.cor_ute_attivo,
    )


def get_utente(sessione: Session, utente_id: uuid.UUID) -> UtenteInfo | None:
    u = repository.utente_per_id(sessione, utente_id)
    return _info_utente(u) if u else None


def elenco_utenti(sessione: Session) -> list[UtenteInfo]:
    return [_info_utente(u) for u in repository.elenco_utenti(sessione)]


def crea_utente(sessione: Session, dati: NuovoUtente, autore_id: uuid.UUID | None = None) -> UtenteInfo:
    email = dati.email.strip().lower()
    if repository.utente_per_email(sessione, email):
        raise ErroreCore("Esiste già un utente con questa email")
    u = Utente(
        cor_ute_id=uuid.uuid4(),
        cor_ute_email=email,
        cor_ute_password_hash=hash_password(dati.password),
        cor_ute_nome=dati.nome,
        cor_ute_cognome=dati.cognome,
        cor_ute_ruolo=dati.ruolo.value,
        cor_ute_telefono=dati.telefono,
        cor_ute_attivo=True,
        cor_ute_creato_da=autore_id,
        cor_ute_modificato_da=autore_id,
    )
    sessione.add(u)
    sessione.flush()
    dopo = _riga(u)
    dopo.pop("cor_ute_password_hash")
    _audit_registra(sessione, "core", "utenti", u.cor_ute_id, AzioneAudit.CREA, None, dopo, autore_id)
    return _info_utente(u)


UTENTI_TECNICI = {"agente_ia": ("Agente", "IA")}
_HASH_INUTILIZZABILE = "!nessun-login"  # non è un hash valido: verifica_password restituisce sempre False


def utente_tecnico(sessione: Session, codice: str) -> uuid.UUID:
    """Id dell'utente tecnico (es. "agente_ia"), creato la prima volta. Non può fare login."""
    if codice not in UTENTI_TECNICI:
        raise ErroreCore(f"Utente tecnico sconosciuto: {codice}")
    email = f"{codice.replace('_', '-')}@tecnico.crm"
    u = repository.utente_per_email(sessione, email)
    if u:
        return u.cor_ute_id
    nome, cognome = UTENTI_TECNICI[codice]
    u = Utente(
        cor_ute_id=uuid.uuid4(),
        cor_ute_email=email,
        cor_ute_password_hash=_HASH_INUTILIZZABILE,
        cor_ute_nome=nome,
        cor_ute_cognome=cognome,
        cor_ute_ruolo=Ruolo.UFFICIO.value,
        cor_ute_attivo=True,
        cor_ute_tecnico=True,
    )
    sessione.add(u)
    sessione.flush()
    dopo = _riga(u)
    dopo.pop("cor_ute_password_hash")
    _audit_registra(sessione, "core", "utenti", u.cor_ute_id, AzioneAudit.CREA, None, dopo, None)
    return u.cor_ute_id


def imposta_attivo(
    sessione: Session, utente_id: uuid.UUID, attivo: bool, autore_id: uuid.UUID | None = None
) -> UtenteInfo:
    """Disattiva (o riattiva) un utente. Gli utenti non si cancellano."""
    u = repository.utente_per_id(sessione, utente_id)
    if not u:
        raise ErroreCore("Utente non trovato")
    prima = {"cor_ute_attivo": u.cor_ute_attivo}
    u.cor_ute_attivo = attivo
    u.cor_ute_modificato_da = autore_id
    sessione.flush()
    azione = AzioneAudit.MODIFICA if attivo else AzioneAudit.ARCHIVIA
    _audit_registra(
        sessione, "core", "utenti", u.cor_ute_id, azione, prima, {"cor_ute_attivo": attivo}, autore_id
    )
    return _info_utente(u)


def login(sessione: Session, email: str, password: str) -> Token | None:
    u = repository.utente_per_email(sessione, email)
    if not u or not u.cor_ute_attivo or u.cor_ute_tecnico or not verifica_password(password, u.cor_ute_password_hash):
        return None
    u.cor_ute_ultimo_accesso = _adesso()
    sessione.flush()
    return Token(access_token=crea_token(u.cor_ute_id), utente=_info_utente(u))


_bearer = HTTPBearer(auto_error=False)


def utente_corrente(
    credenziali: HTTPAuthorizationCredentials | None = Depends(_bearer),
    sessione: Session = Depends(get_sessione),
) -> UtenteInfo:
    """Dipendenza FastAPI: restituisce l'utente autenticato con il suo ruolo, altrimenti 401."""
    non_autorizzato = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Accesso non valido o scaduto",
        headers={"WWW-Authenticate": "Bearer"},
    )
    if credenziali is None:
        raise non_autorizzato
    utente_id = leggi_token(credenziali.credentials)
    if utente_id is None:
        raise non_autorizzato
    u = repository.utente_per_id(sessione, utente_id)
    if not u or not u.cor_ute_attivo or u.cor_ute_tecnico:
        raise non_autorizzato
    return _info_utente(u)


def richiede_ruolo(*ruoli: Ruolo) -> Callable[..., UtenteInfo]:
    """Dipendenza FastAPI: lascia passare solo i ruoli indicati (l'amministratore passa sempre)."""
    ammessi = set(ruoli) | {Ruolo.AMMINISTRATORE}

    def controllo(utente: UtenteInfo = Depends(utente_corrente)) -> UtenteInfo:
        if utente.ruolo not in ammessi:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Permesso negato")
        return utente

    return controllo


# =====================================================================
# Documenti
# =====================================================================


def _info_documento(d: Documento) -> DocumentoInfo:
    return DocumentoInfo(
        id=d.cor_doc_id,
        nome_originale=d.cor_doc_nome_originale,
        estensione=d.cor_doc_estensione,
        mime=d.cor_doc_mime,
        dimensione=d.cor_doc_dimensione,
        sha256=d.cor_doc_sha256,
        modulo=d.cor_doc_modulo,
        riferimento_id=d.cor_doc_riferimento_id,
        origine_id=d.cor_doc_origine_cor_doc_id,
        stato_conversione=StatoConversione(d.cor_doc_stato_conversione),
        stato=d.cor_doc_stato,
        creato_il=d.cor_doc_creato_il,
    )


def _blocchi(file: bytes | BinaryIO) -> Iterable[bytes]:
    if isinstance(file, (bytes, bytearray)):
        for i in range(0, len(file), _BLOCCO):
            yield bytes(file[i : i + _BLOCCO])
        return
    while blocco := file.read(_BLOCCO):
        yield blocco


def _salva(
    sessione: Session,
    file: bytes | BinaryIO,
    modulo: str,
    nome_originale: str,
    riferimento_id: uuid.UUID | None,
    utente_id: uuid.UUID | None,
    mime: str | None,
    origine_id: uuid.UUID | None,
) -> Documento:
    if modulo not in ORDINE_MODULI:
        raise ErroreCore(f"Modulo sconosciuto: {modulo}")
    nome_originale = Path(nome_originale or "file").name
    estensione = Path(nome_originale).suffix.lower().lstrip(".")
    documento_id = uuid.uuid4()
    adesso = _adesso()
    cartella = impostazioni().cartella_dati / "documenti" / modulo / f"{adesso:%Y}" / f"{adesso:%m}"
    cartella.mkdir(parents=True, exist_ok=True)
    percorso = cartella / (f"{documento_id}.{estensione}" if estensione else str(documento_id))
    temporaneo = percorso.with_name(percorso.name + ".parziale")

    massimo = impostazioni().dimensione_massima_file
    sha = hashlib.sha256()
    dimensione = 0
    with open(temporaneo, "xb") as destinazione:
        for blocco in _blocchi(file):
            dimensione += len(blocco)
            if dimensione > massimo:
                break
            sha.update(blocco)
            destinazione.write(blocco)
    if dimensione > massimo:
        temporaneo.unlink()  # file parziale mai registrato, non è un originale
        raise FileTroppoGrande(
            f"Il file supera la dimensione massima di {massimo // (1024 * 1024)} MB"
        )
    os.replace(temporaneo, percorso)

    if origine_id is None and estensione in ESTENSIONI_DA_CONVERTIRE:
        stato_conversione = StatoConversione.IN_CORSO
    else:
        stato_conversione = StatoConversione.NESSUNA

    d = Documento(
        cor_doc_id=documento_id,
        cor_doc_nome_originale=nome_originale,
        cor_doc_estensione=estensione,
        cor_doc_mime=mime or mimetypes.guess_type(nome_originale)[0] or "application/octet-stream",
        cor_doc_dimensione=dimensione,
        cor_doc_sha256=sha.hexdigest(),
        cor_doc_percorso=str(percorso),
        cor_doc_modulo=modulo,
        cor_doc_riferimento_id=riferimento_id,
        cor_doc_origine_cor_doc_id=origine_id,
        cor_doc_stato_conversione=stato_conversione.value,
        cor_doc_stato="attivo",
        cor_doc_creato_da=utente_id,
        cor_doc_modificato_da=utente_id,
    )
    sessione.add(d)
    sessione.flush()
    _audit_registra(sessione, "core", "documenti", d.cor_doc_id, AzioneAudit.CREA, None, _riga(d), utente_id)
    _eventi_pubblica(
        sessione,
        events.DOCUMENTO_SALVATO,
        {
            "documento_id": d.cor_doc_id,
            "modulo": modulo,
            "riferimento_id": riferimento_id,
            "estensione": estensione,
            "da_convertire": stato_conversione == StatoConversione.IN_CORSO,
        },
    )
    return d


def _documenti_salva(
    sessione: Session,
    file: bytes | BinaryIO,
    modulo: str,
    nome_originale: str,
    riferimento_id: uuid.UUID | None = None,
    utente_id: uuid.UUID | None = None,
    mime: str | None = None,
) -> uuid.UUID:
    """Salva un file sul volume e ne registra i metadati. Restituisce cor_doc_id.

    I file DWG e DXF restano "in_corso": li converte Integrazioni dalla sua coda,
    partendo dall'evento core.documento_salvato (da_convertire = True).
    """
    return _salva(sessione, file, modulo, nome_originale, riferimento_id, utente_id, mime, None).cor_doc_id


def _documenti_get(sessione: Session, documento_id: uuid.UUID) -> DocumentoInfo | None:
    d = repository.documento_per_id(sessione, documento_id)
    return _info_documento(d) if d else None


def _documenti_scarica(sessione: Session, documento_id: uuid.UUID) -> tuple[DocumentoInfo, Path] | None:
    """Restituisce i metadati e il percorso del file da inviare all'utente."""
    d = repository.documento_per_id(sessione, documento_id)
    if not d:
        return None
    return _info_documento(d), Path(d.cor_doc_percorso)


def _documenti_di(sessione: Session, modulo: str, riferimento_id: uuid.UUID) -> list[DocumentoInfo]:
    """Documenti attivi di un oggetto, compresi i PDF convertiti (collegati tramite origine_id)."""
    return [_info_documento(d) for d in repository.documenti_di(sessione, modulo, riferimento_id)]


def _documenti_archivia(sessione: Session, documento_id: uuid.UUID, utente_id: uuid.UUID | None = None) -> None:
    """Archiviazione logica: il file resta sul volume."""
    d = repository.documento_per_id(sessione, documento_id)
    if not d:
        raise ErroreCore("Documento non trovato")
    prima = {"cor_doc_stato": d.cor_doc_stato}
    d.cor_doc_stato = "archiviato"
    d.cor_doc_modificato_da = utente_id
    sessione.flush()
    _audit_registra(
        sessione, "core", "documenti", d.cor_doc_id, AzioneAudit.ARCHIVIA, prima,
        {"cor_doc_stato": "archiviato"}, utente_id,
    )


def _documenti_leggi(sessione: Session, documento_id: uuid.UUID) -> bytes:
    """Contenuto del file. Serve a Integrazioni per convertirlo: solo il Core accede al volume."""
    d = repository.documento_per_id(sessione, documento_id)
    if not d:
        raise ErroreCore("Documento non trovato")
    return Path(d.cor_doc_percorso).read_bytes()


def _documenti_registra_conversione(
    sessione: Session,
    documento_id: uuid.UUID,
    pdf: bytes | None,
    errore: str | None = None,
    utente_id: uuid.UUID | None = None,
) -> uuid.UUID | None:
    """Esito della conversione in PDF, chiamata da Integrazioni. Restituisce il cor_doc_id del PDF.

    Con `pdf` il Core salva il PDF collegato all'originale e imposta "riuscita";
    senza `pdf` imposta "non_riuscita". Se l'esito è già registrato non fa nulla
    e restituisce il PDF esistente (o None), così Integrazioni può riprovare senza doppioni.
    """
    d = repository.documento_per_id(sessione, documento_id)
    if not d:
        raise ErroreCore("Documento non trovato")
    if d.cor_doc_stato_conversione != StatoConversione.IN_CORSO:
        esistente = repository.pdf_convertito(sessione, d.cor_doc_id)
        return esistente.cor_doc_id if esistente else None

    prima = {"cor_doc_stato_conversione": d.cor_doc_stato_conversione}
    pdf_id = None
    if pdf:
        nome_pdf = Path(d.cor_doc_nome_originale).stem + ".pdf"
        pdf_id = _salva(
            sessione, pdf, d.cor_doc_modulo, nome_pdf, d.cor_doc_riferimento_id,
            utente_id, "application/pdf", d.cor_doc_id,
        ).cor_doc_id
        esito = StatoConversione.RIUSCITA
    else:
        esito = StatoConversione.NON_RIUSCITA
    d.cor_doc_stato_conversione = esito.value
    d.cor_doc_modificato_da = utente_id
    sessione.flush()
    dopo = {"cor_doc_stato_conversione": esito.value}
    if errore:
        dopo["errore"] = errore[:2000]
    _audit_registra(sessione, "core", "documenti", d.cor_doc_id, AzioneAudit.MODIFICA, prima, dopo, utente_id)
    _eventi_pubblica(
        sessione,
        events.CONVERSIONE_COMPLETATA,
        {"documento_id": d.cor_doc_id, "pdf_id": pdf_id, "esito": esito.value},
    )
    return pdf_id


def _documenti_converti_in_sospeso(sessione: Session, limite: int = 10) -> int:
    """DEPRECATA il 04/12/2026: la conversione passa dalla coda di Integrazioni
    (documenti.leggi e documenti.registra_conversione). Il Core non la chiama più.

    Converte in PDF i documenti in attesa, se è registrato un convertitore.
    """
    if "conversioni" not in _servizi:
        return 0
    convertitore: Convertitore = _servizi["conversioni"]
    fatti = 0
    for d in repository.documenti_da_convertire(sessione, limite):
        pdf_id = None
        try:
            with sessione.begin_nested():
                contenuto = Path(d.cor_doc_percorso).read_bytes()
                pdf = convertitore.converti_in_pdf(contenuto, d.cor_doc_estensione)
                nome_pdf = Path(d.cor_doc_nome_originale).stem + ".pdf"
                pdf_id = _salva(
                    sessione, pdf, d.cor_doc_modulo, nome_pdf, d.cor_doc_riferimento_id,
                    None, "application/pdf", d.cor_doc_id,
                ).cor_doc_id
            esito = StatoConversione.RIUSCITA
        except Exception:  # noqa: BLE001 - l'originale resta scaricabile
            log.exception("Conversione non riuscita per il documento %s", d.cor_doc_id)
            esito = StatoConversione.NON_RIUSCITA
        d.cor_doc_stato_conversione = esito.value
        sessione.flush()
        _eventi_pubblica(
            sessione,
            events.CONVERSIONE_COMPLETATA,
            {"documento_id": d.cor_doc_id, "pdf_id": pdf_id, "esito": esito.value},
        )
        fatti += 1
    return fatti


def _documenti_per_backup(sessione: Session, dal: datetime, limite: int = 1000) -> list[DocumentoPerBackup]:
    """Documenti creati da `dal` in poi (tutti, anche archiviati), per la copia sul server dell'ufficio."""
    radice = impostazioni().cartella_dati
    risultato = []
    for d in repository.documenti_creati_dal(sessione, dal, limite):
        percorso = Path(d.cor_doc_percorso)
        relativo = percorso.relative_to(radice) if percorso.is_relative_to(radice) else Path(percorso.name)
        risultato.append(
            DocumentoPerBackup(
                id=d.cor_doc_id,
                nome_originale=d.cor_doc_nome_originale,
                percorso_relativo=relativo.as_posix(),
                sha256=d.cor_doc_sha256,
                dimensione=d.cor_doc_dimensione,
                creato_il=d.cor_doc_creato_il,
            )
        )
    return risultato


_visibili_ai_tecnici: dict[str, Callable[[Session, DocumentoInfo], bool]] = {}


def _documenti_registra_visibile_ai_tecnici(
    modulo: str, funzione: Callable[[Session, DocumentoInfo], bool]
) -> None:
    """Un modulo dice quali file il ruolo Cantiere può aprire dal Core (anche file caricati da altri moduli)."""
    _visibili_ai_tecnici[modulo] = funzione


def _documenti_visibile_a(sessione: Session, documento: DocumentoInfo, utente: UtenteInfo) -> bool:
    if utente.ruolo != Ruolo.CANTIERE:
        return True
    return any(funzione(sessione, documento) for funzione in _visibili_ai_tecnici.values())


documenti = SimpleNamespace(
    registra_visibile_ai_tecnici=_documenti_registra_visibile_ai_tecnici,
    visibile_a=_documenti_visibile_a,
    per_backup=_documenti_per_backup,
    salva=_documenti_salva,
    get=_documenti_get,
    scarica=_documenti_scarica,
    di=_documenti_di,
    archivia=_documenti_archivia,
    leggi=_documenti_leggi,
    registra_conversione=_documenti_registra_conversione,
    converti_in_sospeso=_documenti_converti_in_sospeso,
)


# =====================================================================
# Calendario
# =====================================================================


def _info_appuntamento(a: Appuntamento) -> AppuntamentoInfo:
    return AppuntamentoInfo(
        id=a.cor_cal_id,
        titolo=a.cor_cal_titolo,
        inizio=a.cor_cal_inizio,
        fine=a.cor_cal_fine,
        luogo=a.cor_cal_luogo,
        descrizione=a.cor_cal_descrizione,
        organizzatore_id=a.cor_cal_cor_ute_id,
        partecipanti=list(a.cor_cal_partecipanti or []),
        modulo=a.cor_cal_modulo,
        riferimento_id=a.cor_cal_riferimento_id,
        stato=a.cor_cal_stato,
        origine=a.cor_cal_origine,
        id_esterno=a.cor_cal_id_esterno,
    )


def _controlla_orari(inizio: datetime, fine: datetime) -> None:
    if inizio.tzinfo is None or fine.tzinfo is None:
        raise ErroreCore("Data e ora devono avere il fuso orario")
    if fine < inizio:
        raise ErroreCore("La fine dell'appuntamento è prima dell'inizio")


def _calendario_crea_evento(
    sessione: Session,
    *,
    titolo: str,
    inizio: datetime,
    fine: datetime,
    luogo: str | None = None,
    descrizione: str | None = None,
    partecipanti: Iterable[uuid.UUID] = (),
    modulo: str | None = None,
    riferimento_id: uuid.UUID | None = None,
    utente_id: uuid.UUID | None = None,
) -> uuid.UUID:
    """Crea un appuntamento e restituisce cor_cal_id. La sincronizzazione con Outlook parte dopo il commit."""
    _controlla_orari(inizio, fine)
    a = Appuntamento(
        cor_cal_id=uuid.uuid4(),
        cor_cal_titolo=titolo,
        cor_cal_inizio=inizio,
        cor_cal_fine=fine,
        cor_cal_luogo=luogo,
        cor_cal_descrizione=descrizione,
        cor_cal_cor_ute_id=utente_id,
        cor_cal_partecipanti=list(partecipanti),
        cor_cal_modulo=modulo,
        cor_cal_riferimento_id=riferimento_id,
        cor_cal_stato="confermato",
        cor_cal_origine="crm",
        cor_cal_creato_da=utente_id,
        cor_cal_modificato_da=utente_id,
    )
    sessione.add(a)
    sessione.flush()
    _audit_registra(sessione, "core", "calendario", a.cor_cal_id, AzioneAudit.CREA, None, _riga(a), utente_id)
    _eventi_pubblica(sessione, events.APPUNTAMENTO_CREATO, {"appuntamento_id": a.cor_cal_id})
    return a.cor_cal_id


_CAMPI_APPUNTAMENTO = {
    "titolo": "cor_cal_titolo",
    "inizio": "cor_cal_inizio",
    "fine": "cor_cal_fine",
    "luogo": "cor_cal_luogo",
    "descrizione": "cor_cal_descrizione",
    "partecipanti": "cor_cal_partecipanti",
}


def _calendario_modifica_evento(
    sessione: Session,
    appuntamento_id: uuid.UUID,
    modifiche: ModificaAppuntamento,
    utente_id: uuid.UUID | None = None,
) -> AppuntamentoInfo:
    a = repository.appuntamento_per_id(sessione, appuntamento_id)
    if not a:
        raise ErroreCore("Appuntamento non trovato")
    prima = _riga(a)
    for campo, valore in modifiche.model_dump(exclude_unset=True).items():
        setattr(a, _CAMPI_APPUNTAMENTO[campo], valore)
    _controlla_orari(a.cor_cal_inizio, a.cor_cal_fine)
    a.cor_cal_modificato_da = utente_id
    sessione.flush()
    _audit_registra(sessione, "core", "calendario", a.cor_cal_id, AzioneAudit.MODIFICA, prima, _riga(a), utente_id)
    _eventi_pubblica(sessione, events.APPUNTAMENTO_MODIFICATO, {"appuntamento_id": a.cor_cal_id})
    return _info_appuntamento(a)


def _calendario_annulla_evento(
    sessione: Session, appuntamento_id: uuid.UUID, utente_id: uuid.UUID | None = None
) -> None:
    a = repository.appuntamento_per_id(sessione, appuntamento_id)
    if not a:
        raise ErroreCore("Appuntamento non trovato")
    prima = {"cor_cal_stato": a.cor_cal_stato}
    a.cor_cal_stato = "annullato"
    a.cor_cal_modificato_da = utente_id
    sessione.flush()
    _audit_registra(
        sessione, "core", "calendario", a.cor_cal_id, AzioneAudit.ARCHIVIA, prima,
        {"cor_cal_stato": "annullato"}, utente_id,
    )
    _eventi_pubblica(sessione, events.APPUNTAMENTO_ANNULLATO, {"appuntamento_id": a.cor_cal_id})


def _calendario_get_evento(sessione: Session, appuntamento_id: uuid.UUID) -> AppuntamentoInfo | None:
    a = repository.appuntamento_per_id(sessione, appuntamento_id)
    return _info_appuntamento(a) if a else None


def _calendario_eventi_di(sessione: Session, modulo: str, riferimento_id: uuid.UUID) -> list[AppuntamentoInfo]:
    return [_info_appuntamento(a) for a in repository.appuntamenti_di(sessione, modulo, riferimento_id)]


MODULO_CANTIERI = "cantieri"


def _solo_modulo_per(ruolo: str) -> str | None:
    """Il ruolo Cantiere vede nel Calendario e nel link .ics solo le uscite di cantiere."""
    return MODULO_CANTIERI if ruolo == Ruolo.CANTIERE else None


def _calendario_eventi_utente(
    sessione: Session, utente_id: uuid.UUID, dal: datetime, al: datetime
) -> list[AppuntamentoInfo]:
    u = repository.utente_per_id(sessione, utente_id)
    solo = _solo_modulo_per(u.cor_ute_ruolo) if u else None
    return [_info_appuntamento(a) for a in repository.appuntamenti_utente(sessione, utente_id, dal, al, solo)]


def _calendario_puo_creare(utente: UtenteInfo) -> bool:
    return utente.ruolo != Ruolo.CANTIERE


def _calendario_puo_modificare(appuntamento: AppuntamentoInfo, utente: UtenteInfo) -> bool:
    """Dal Calendario: chi l'ha creato, gli invitati dell'ufficio e l'amministratore.
    Le uscite di cantiere si cambiano solo da Cantieri; il ruolo Cantiere non modifica."""
    if appuntamento.modulo == MODULO_CANTIERI or utente.ruolo == Ruolo.CANTIERE:
        return False
    if utente.ruolo == Ruolo.AMMINISTRATORE or appuntamento.organizzatore_id == utente.id:
        return True
    return utente.ruolo == Ruolo.UFFICIO and utente.id in appuntamento.partecipanti


def _calendario_registra_da_esterno(sessione: Session, dati: AppuntamentoEsterno) -> uuid.UUID:
    """Usata solo da Integrazioni: registra un evento arrivato da Outlook. Idempotente su id_esterno.

    Non pubblica eventi di calendario, per non rimandare a Outlook la stessa modifica.
    """
    _controlla_orari(dati.inizio, dati.fine)
    a = repository.appuntamento_per_id_esterno(sessione, dati.id_esterno)
    prima = _riga(a) if a else None
    if a is None:
        a = Appuntamento(
            cor_cal_id=uuid.uuid4(),
            cor_cal_origine="outlook",
            cor_cal_id_esterno=dati.id_esterno,
            cor_cal_cor_ute_id=dati.organizzatore_id,
        )
        sessione.add(a)
    a.cor_cal_titolo = dati.titolo
    a.cor_cal_inizio = dati.inizio
    a.cor_cal_fine = dati.fine
    a.cor_cal_luogo = dati.luogo
    a.cor_cal_descrizione = dati.descrizione
    a.cor_cal_partecipanti = list(dati.partecipanti)
    a.cor_cal_stato = "annullato" if dati.annullato else "confermato"
    a.cor_cal_sincronizzato_il = _adesso()
    sessione.flush()
    azione = AzioneAudit.CREA if prima is None else AzioneAudit.MODIFICA
    _audit_registra(sessione, "core", "calendario", a.cor_cal_id, azione, prima, _riga(a), None)
    return a.cor_cal_id


GIORNI_ICS_PASSATO = 90
GIORNI_ICS_FUTURO = 365


def _imposta_token_calendario(sessione: Session, u: Utente, autore_id: uuid.UUID | None) -> str:
    token = secrets.token_urlsafe(32)
    u.cor_ute_calendario_token = token
    u.cor_ute_modificato_da = autore_id
    sessione.flush()
    # Il codice segreto non si scrive nell'audit: si registra solo che è cambiato.
    _audit_registra(
        sessione, "core", "utenti", u.cor_ute_id, AzioneAudit.MODIFICA, None,
        {"cor_ute_calendario_token": "rigenerato"}, autore_id,
    )
    return token


def _calendario_link_personale(sessione: Session, utente_id: uuid.UUID) -> str:
    """Restituisce il codice del link personale al calendario, creandolo se manca."""
    u = repository.utente_per_id(sessione, utente_id)
    if not u:
        raise ErroreCore("Utente non trovato")
    return u.cor_ute_calendario_token or _imposta_token_calendario(sessione, u, utente_id)


def _calendario_rigenera_link(sessione: Session, utente_id: uuid.UUID, autore_id: uuid.UUID | None = None) -> str:
    """Crea un nuovo codice: il link precedente smette di funzionare."""
    u = repository.utente_per_id(sessione, utente_id)
    if not u:
        raise ErroreCore("Utente non trovato")
    return _imposta_token_calendario(sessione, u, autore_id or utente_id)


def _ics_testo(valore: str) -> str:
    return (
        valore.replace("\\", "\\\\").replace(";", "\\;").replace(",", "\\,")
        .replace("\r\n", "\\n").replace("\n", "\\n")
    )


def _ics_data(valore: datetime) -> str:
    return valore.astimezone(UTC).strftime("%Y%m%dT%H%M%SZ")


def _ics_piega(riga: str) -> list[str]:
    """Righe al massimo di 75 byte (RFC 5545), continuate con uno spazio."""
    parti, corrente = [], ""
    for carattere in riga:
        limite = 75 if not parti else 74
        if len((corrente + carattere).encode("utf-8")) > limite:
            parti.append(corrente)
            corrente = ""
        corrente += carattere
    parti.append(corrente)
    return [parti[0]] + [" " + p for p in parti[1:]]


def _calendario_ics_per_token(sessione: Session, token: str) -> str | None:
    """Calendario personale in formato .ics, oppure None se il codice non è valido."""
    if not token:
        return None
    u = repository.utente_per_token_calendario(sessione, token)
    if not u or not u.cor_ute_attivo:
        return None
    adesso = _adesso()
    appuntamenti = repository.appuntamenti_utente(
        sessione, u.cor_ute_id,
        adesso - timedelta(days=GIORNI_ICS_PASSATO), adesso + timedelta(days=GIORNI_ICS_FUTURO),
        _solo_modulo_per(u.cor_ute_ruolo),
    )
    righe = [
        "BEGIN:VCALENDAR",
        "VERSION:2.0",
        "PRODID:-//Tomellini Corp//CRM//IT",
        "CALSCALE:GREGORIAN",
        "METHOD:PUBLISH",
        "X-WR-CALNAME:CRM Tomellini",
        "X-WR-TIMEZONE:Europe/Rome",
    ]
    for a in appuntamenti:
        righe += [
            "BEGIN:VEVENT",
            f"UID:{a.cor_cal_id}@crm.tomellini",
            f"DTSTAMP:{_ics_data(a.cor_cal_modificato_il or adesso)}",
            f"LAST-MODIFIED:{_ics_data(a.cor_cal_modificato_il or adesso)}",
            f"DTSTART:{_ics_data(a.cor_cal_inizio)}",
            f"DTEND:{_ics_data(a.cor_cal_fine)}",
            f"SUMMARY:{_ics_testo(a.cor_cal_titolo)}",
        ]
        if a.cor_cal_luogo:
            righe.append(f"LOCATION:{_ics_testo(a.cor_cal_luogo)}")
        if a.cor_cal_descrizione:
            righe.append(f"DESCRIPTION:{_ics_testo(a.cor_cal_descrizione)}")
        righe += [
            f"STATUS:{'CANCELLED' if a.cor_cal_stato == 'annullato' else 'CONFIRMED'}",
            "END:VEVENT",
        ]
    righe.append("END:VCALENDAR")
    return "".join(parte + "\r\n" for riga in righe for parte in _ics_piega(riga))


calendario = SimpleNamespace(
    crea_evento=_calendario_crea_evento,
    modifica_evento=_calendario_modifica_evento,
    annulla_evento=_calendario_annulla_evento,
    get_evento=_calendario_get_evento,
    eventi_di=_calendario_eventi_di,
    eventi_utente=_calendario_eventi_utente,
    puo_creare=_calendario_puo_creare,
    puo_modificare=_calendario_puo_modificare,
    registra_da_esterno=_calendario_registra_da_esterno,
    link_personale=_calendario_link_personale,
    rigenera_link=_calendario_rigenera_link,
    ics_per_token=_calendario_ics_per_token,
)


def _sincronizza_con_outlook(sessione: Session, dati: dict) -> None:
    """Ascoltatore interno: manda a Outlook gli appuntamenti creati o modificati nel CRM."""
    if "calendario_esterno" not in _servizi:
        return
    a = repository.appuntamento_per_id(sessione, uuid.UUID(dati["appuntamento_id"]))
    if a is None:
        return
    a.cor_cal_id_esterno = _servizi["calendario_esterno"].sincronizza(_info_appuntamento(a))
    a.cor_cal_sincronizzato_il = _adesso()
    sessione.flush()


for _nome in (events.APPUNTAMENTO_CREATO, events.APPUNTAMENTO_MODIFICATO, events.APPUNTAMENTO_ANNULLATO):
    _eventi_ascolta(_nome, _sincronizza_con_outlook)


# =====================================================================
# Lavori a orario
# =====================================================================

FUSO_ITALIA = ZoneInfo("Europe/Rome")
MAX_TENTATIVI_LAVORO = 3
ATTESA_TRA_TENTATIVI = timedelta(minutes=5)
_ORARIO = re.compile(r"^([01][0-9]|2[0-3]):[0-5][0-9]$")

FunzioneLavoro = Callable[[Session], None]
_lavori: dict[str, tuple[str, FunzioneLavoro]] = {}


def _lavori_pianifica(nome: str, orario: str, funzione: FunzioneLavoro) -> None:
    """Registra un lavoro da eseguire una volta al giorno dopo `orario` ("HH:MM", ora italiana).

    Da chiamare all'avvio del modulo (es. in events.py). `funzione(sessione)` deve poter
    essere ripetuta senza danni: in caso di errore si riprova.
    """
    if not _ORARIO.match(orario):
        raise ErroreCore(f"Orario non valido: {orario} (formato HH:MM)")
    _lavori[nome] = (orario, funzione)


def _lavoro_da_eseguire(lavoro, oggi: date, ora: str, adesso: datetime) -> bool:
    if ora < lavoro.cor_lav_orario:
        return False
    if lavoro.cor_lav_giorno != oggi:
        return True
    if lavoro.cor_lav_esito != "errore" or lavoro.cor_lav_tentativi >= MAX_TENTATIVI_LAVORO:
        return False
    ultima = lavoro.cor_lav_ultima_esecuzione_il
    return ultima is None or adesso - ultima >= ATTESA_TRA_TENTATIVI


def _lavori_elabora(sessione: Session, adesso: datetime | None = None) -> int:
    """Esegue i lavori arrivati all'orario. Ognuno nella sua transazione. Restituisce quanti ne ha eseguiti."""
    adesso = adesso or _adesso()
    locale = adesso.astimezone(FUSO_ITALIA)
    oggi, ora = locale.date(), locale.strftime("%H:%M")
    eseguiti = 0
    for nome, (orario, funzione) in sorted(_lavori.items()):
        repository.crea_lavoro_se_manca(sessione, nome, orario)
        sessione.commit()
        lavoro = repository.lavoro_bloccato(sessione, nome)
        if lavoro is not None and lavoro.cor_lav_orario != orario:
            lavoro.cor_lav_orario = orario  # orario cambiato nel codice
        if lavoro is None or not _lavoro_da_eseguire(lavoro, oggi, ora, adesso):
            sessione.commit()  # rilascia il blocco (e salva un eventuale nuovo orario)
            continue
        if lavoro.cor_lav_giorno != oggi:
            lavoro.cor_lav_giorno = oggi
            lavoro.cor_lav_tentativi = 0
        lavoro.cor_lav_tentativi += 1
        lavoro.cor_lav_ultima_esecuzione_il = adesso
        try:
            with sessione.begin_nested():
                funzione(sessione)
            lavoro.cor_lav_esito = "riuscito"
            lavoro.cor_lav_errore = None
        except Exception as errore:  # noqa: BLE001 - l'errore resta registrato sul lavoro
            log.exception("Errore nel lavoro a orario %s", nome)
            lavoro.cor_lav_esito = "errore"
            lavoro.cor_lav_errore = f"{type(errore).__name__}: {errore}"[:2000]
        sessione.commit()
        eseguiti += 1
    return eseguiti


def _lavori_stato(sessione: Session) -> list[dict]:
    return [
        {
            "nome": l.cor_lav_nome,
            "orario": l.cor_lav_orario,
            "giorno": l.cor_lav_giorno,
            "ultima_esecuzione_il": l.cor_lav_ultima_esecuzione_il,
            "esito": l.cor_lav_esito,
            "errore": l.cor_lav_errore,
            "tentativi": l.cor_lav_tentativi,
        }
        for l in repository.elenco_lavori(sessione)
    ]


lavori = SimpleNamespace(pianifica=_lavori_pianifica, elabora=_lavori_elabora, stato=_lavori_stato)


# =====================================================================
# Elaborazione in sottofondo (eventi e lavori a orario)
# =====================================================================


def elabora_in_sottofondo() -> int:
    """Un giro di elaborazione: eventi in sospeso e lavori a orario. Usata dall'app all'avvio.

    Le conversioni non si fanno più qui: le gestisce Integrazioni dalla sua coda.
    """
    sessione = nuova_sessione()
    try:
        fatti = _eventi_elabora(sessione)
        sessione.commit()
        fatti += _lavori_elabora(sessione)
        return fatti
    except Exception:
        sessione.rollback()
        raise
    finally:
        sessione.close()
