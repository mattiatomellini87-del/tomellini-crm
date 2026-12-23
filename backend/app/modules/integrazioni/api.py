"""Endpoint HTTP del modulo Integrazioni (specifica 07, §4.3).

L'indirizzo del webhook di Meta non ha login: ogni chiamata si verifica con la firma di Meta.
"""

import json
import os
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from fastapi.responses import PlainTextResponse
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.core.db import get_sessione
from app.core.schemas import UtenteInfo
from app.core.service import richiede_ruolo
from app.modules.integrazioni import coda
from app.modules.integrazioni.whatsapp import (
    VERSIONE_API_PREDEFINITA,
    ConfigurazioneWhatsApp,
    ErroreWhatsApp,
    completa_collegamento,
    firma_valida,
)

Amministratore = Annotated[UtenteInfo, Depends(richiede_ruolo())]

router = APIRouter(prefix="/api/integrazioni", tags=["integrazioni"])


def _configurazione() -> ConfigurazioneWhatsApp:
    config = ConfigurazioneWhatsApp.da_ambiente()
    if config is None or not config.app_secret or not config.verify_token:
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, "WhatsApp non configurato")
    return config


@router.get("/whatsapp/webhook", response_class=PlainTextResponse, include_in_schema=False)
def verifica_webhook(
    modo: str = Query("", alias="hub.mode"),
    token: str = Query("", alias="hub.verify_token"),
    sfida: str = Query("", alias="hub.challenge"),
) -> str:
    """Verifica iniziale di Meta quando si imposta l'indirizzo del webhook."""
    config = _configurazione()
    if modo != "subscribe" or token != config.verify_token:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Verifica non riuscita")
    return sfida


@router.post("/whatsapp/webhook", include_in_schema=False)
async def ricevi_webhook(request: Request, sessione: Session = Depends(get_sessione)) -> dict:
    """Messaggi, echi dell'app e stati da Meta: si controlla la firma, si salva e si risponde subito."""
    config = _configurazione()
    corpo = await request.body()
    if not firma_valida(config.app_secret, corpo, request.headers.get("X-Hub-Signature-256")):
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Firma non valida")
    try:
        dati = json.loads(corpo)
    except ValueError as e:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Contenuto non valido") from e
    nuovi = coda.salva_webhook(sessione, dati if isinstance(dati, dict) else {})
    return {"ricevuti": nuovi}


# ---------------------------------------------------------------------------
# Pagina "Collega WhatsApp" (solo Amministratore, specifica 07 §4.3)
# ---------------------------------------------------------------------------


class StatoCollegamento(BaseModel):
    app_id: str | None
    config_id: str | None
    versione_api: str
    pronto_per_collegare: bool  # ci sono app, configurazione e app secret su Railway
    attivo: bool  # ci sono token e id del numero su Railway
    numero_id: str | None


class DatiCollegamento(BaseModel):
    codice: str = Field(min_length=1)
    waba_id: str = Field(min_length=1, pattern=r"^[0-9]+$")
    numero_id: str = Field(min_length=1, pattern=r"^[0-9]+$")


class EsitoCollegamentoInfo(BaseModel):
    waba_id: str
    numero_id: str
    iscrizione: bool
    sincronizzazione_contatti: bool
    errori: list[str]


def _versione_api() -> str:
    return os.environ.get("INT_WA_VERSIONE_API") or VERSIONE_API_PREDEFINITA


@router.get("/whatsapp/collegamento", response_model=StatoCollegamento)
def stato_collegamento(_utente: Amministratore) -> StatoCollegamento:
    app_id = os.environ.get("INT_WA_APP_ID") or None
    config_id = os.environ.get("INT_WA_CONFIG_ID") or None
    config = ConfigurazioneWhatsApp.da_ambiente()
    return StatoCollegamento(
        app_id=app_id,
        config_id=config_id,
        versione_api=_versione_api(),
        pronto_per_collegare=bool(app_id and config_id and os.environ.get("INT_WA_APP_SECRET")),
        attivo=config is not None,
        numero_id=config.numero_id if config else None,
    )


@router.post("/whatsapp/collegamento", response_model=EsitoCollegamentoInfo)
def collega(dati: DatiCollegamento, _utente: Amministratore) -> EsitoCollegamentoInfo:
    app_id = os.environ.get("INT_WA_APP_ID")
    app_secret = os.environ.get("INT_WA_APP_SECRET")
    if not app_id or not app_secret:
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, "Mancano INT_WA_APP_ID o INT_WA_APP_SECRET su Railway")
    try:
        esito = completa_collegamento(app_id, app_secret, dati.codice, dati.waba_id, dati.numero_id, _versione_api())
    except ErroreWhatsApp as e:
        raise HTTPException(status.HTTP_502_BAD_GATEWAY, str(e)) from e
    return EsitoCollegamentoInfo(**esito.__dict__)


# ---------------------------------------------------------------------------
# Centralino Yeastar (specifica 07, §4.2)
# ---------------------------------------------------------------------------

import hmac  # noqa: E402
import uuid  # noqa: E402

from fastapi import Header  # noqa: E402

from app.core.schemas import Ruolo  # noqa: E402
from app.core.service import utente_corrente  # noqa: E402
from app.modules.integrazioni import centralino, repository  # noqa: E402

Utente = Annotated[UtenteInfo, Depends(utente_corrente)]
Ufficio = Annotated[UtenteInfo, Depends(richiede_ruolo(Ruolo.UFFICIO, Ruolo.AGENTE))]


def ponte_autorizzato(authorization: str = Header(default="")) -> None:
    """Il ponte dell'ufficio si presenta con il token INT_YEASTAR_TOKEN_PONTE."""
    atteso = os.environ.get("INT_YEASTAR_TOKEN_PONTE")
    if not atteso:
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, "Centralino non configurato")
    dato = authorization.removeprefix("Bearer ").strip()
    if not hmac.compare_digest(dato.encode(), atteso.encode()):
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Token del ponte non valido")


Ponte = Annotated[None, Depends(ponte_autorizzato)]


def _errore_centralino(e: centralino.ErroreCentralino) -> HTTPException:
    return HTTPException(e.codice, str(e))


class EventiPonte(BaseModel):
    eventi: list[dict] = Field(max_length=500)


class EsitoRichiesta(BaseModel):
    riuscita: bool
    errore: str | None = None


@router.post("/centralino/eventi", include_in_schema=False)
def eventi_dal_ponte(dati: EventiPonte, _ponte: Ponte, sessione: Session = Depends(get_sessione)) -> dict:
    """Eventi del centralino (CallStatus, NewCdr) e trascrizioni, mandati dal ponte dell'ufficio."""
    try:
        return {"usati": centralino.ricevi_eventi(sessione, dati.eventi)}
    except centralino.ErroreCentralino as e:
        raise _errore_centralino(e) from e


@router.get("/centralino/richieste", include_in_schema=False)
def richieste_per_il_ponte(_ponte: Ponte, sessione: Session = Depends(get_sessione)) -> list[dict]:
    """Richieste "chiama dal CRM" da eseguire. Il ponte le chiede ogni 1-2 secondi."""
    return centralino.richieste_per_il_ponte(sessione)


@router.post("/centralino/richieste/{invio_id}/esito", include_in_schema=False)
def esito_richiesta(
    invio_id: uuid.UUID, dati: EsitoRichiesta, _ponte: Ponte, sessione: Session = Depends(get_sessione)
) -> dict:
    try:
        centralino.esito_richiesta(sessione, invio_id, dati.riuscita, dati.errore)
    except centralino.ErroreCentralino as e:
        raise _errore_centralino(e) from e
    return {"ok": True}


class ChiamataInArrivo(BaseModel):
    callid: str
    numero: str | None
    stato: str  # squilla / in_corso / finita
    interno: str | None
    inizio: str | None
    soggetto_id: uuid.UUID | None
    soggetto_nome: str | None
    contatto_id: uuid.UUID | None


class RichiestaChiama(BaseModel):
    numero: str = Field(min_length=3, max_length=40)


@router.get("/centralino/in-arrivo", response_model=list[ChiamataInArrivo])
def in_arrivo(utente: Utente, sessione: Session = Depends(get_sessione)) -> list[dict]:
    """Chiamate per la finestra del gestionale (letta ogni 2 secondi). Mai il testo trascritto."""
    return centralino.chiamate_in_arrivo(sessione, utente.id)


@router.post("/centralino/chiama", status_code=status.HTTP_202_ACCEPTED)
def chiama(dati: RichiestaChiama, utente: Ufficio, sessione: Session = Depends(get_sessione)) -> dict:
    """Fa squillare il telefono dell'utente e poi chiama il numero (lo esegue il ponte)."""
    try:
        invio = centralino.richiedi_chiamata(sessione, utente.id, dati.numero)
    except centralino.ErroreCentralino as e:
        raise _errore_centralino(e) from e
    return {"id": str(invio.int_inv_id), "numero": invio.int_inv_destinatario}


class InternoInfo(BaseModel):
    id: uuid.UUID
    numero: str
    descrizione: str | None
    utente_id: uuid.UUID | None
    avvisi: bool
    attivo: bool


class NuovoInterno(BaseModel):
    numero: str = Field(min_length=1, max_length=20, pattern=r"^[0-9]+$")
    descrizione: str | None = None
    utente_id: uuid.UUID | None = None
    avvisi: bool = True


class ModificaInterno(BaseModel):
    descrizione: str | None = None
    utente_id: uuid.UUID | None = None
    avvisi: bool | None = None
    attivo: bool | None = None


def _info_interno(i) -> InternoInfo:
    return InternoInfo(
        id=i.int_itr_id, numero=i.int_itr_numero, descrizione=i.int_itr_descrizione,
        utente_id=i.int_itr_cor_ute_id, avvisi=i.int_itr_avvisi, attivo=i.int_itr_attivo,
    )


@router.get("/centralino/interni", response_model=list[InternoInfo])
def elenco_interni(_utente: Amministratore, sessione: Session = Depends(get_sessione)) -> list[InternoInfo]:
    return [_info_interno(i) for i in repository.interni(sessione)]


@router.get("/centralino/miei-interni", response_model=list[InternoInfo])
def miei_interni(utente: Utente, sessione: Session = Depends(get_sessione)) -> list[InternoInfo]:
    """Gli interni dell'utente collegato: servono al gestionale per sapere se mostrare la finestra e "chiama"."""
    return [_info_interno(i) for i in repository.interni_di(sessione, utente.id)]


@router.post("/centralino/interni", response_model=InternoInfo, status_code=status.HTTP_201_CREATED)
def nuovo_interno(dati: NuovoInterno, utente: Amministratore, sessione: Session = Depends(get_sessione)) -> InternoInfo:
    try:
        return _info_interno(centralino.salva_interno(sessione, dati.model_dump(), utente.id))
    except centralino.ErroreCentralino as e:
        raise _errore_centralino(e) from e


@router.patch("/centralino/interni/{interno_id}", response_model=InternoInfo)
def modifica_interno(
    interno_id: uuid.UUID, dati: ModificaInterno, utente: Amministratore, sessione: Session = Depends(get_sessione)
) -> InternoInfo:
    try:
        return _info_interno(
            centralino.salva_interno(sessione, dati.model_dump(exclude_unset=True), utente.id, interno_id)
        )
    except centralino.ErroreCentralino as e:
        raise _errore_centralino(e) from e
