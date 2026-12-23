"""Endpoint HTTP del modulo Integrazioni (specifica 07, §4.3).

L'indirizzo del webhook di Meta non ha login: ogni chiamata si verifica con la firma di Meta.
"""

import json
import os
import uuid
from datetime import UTC, datetime, timedelta
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from fastapi.responses import PlainTextResponse
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.core.db import get_sessione
from app.core.schemas import Ruolo, UtenteInfo
from app.core.service import richiede_ruolo
from app.modules.integrazioni import coda, repository
from app.modules.integrazioni.models import Invio
from app.modules.integrazioni.whatsapp import (
    VERSIONE_API_PREDEFINITA,
    ConfigurazioneWhatsApp,
    ErroreWhatsApp,
    completa_collegamento,
    firma_valida,
)

Amministratore = Annotated[UtenteInfo, Depends(richiede_ruolo())]
Operatore = Annotated[UtenteInfo, Depends(richiede_ruolo(Ruolo.UFFICIO, Ruolo.AGENTE))]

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
# Risposte ai clienti scritte dal CRM: a che punto sono (specifica 07 §4.3)
# ---------------------------------------------------------------------------

GIORNI_RISPOSTE = 1  # dopo 24 ore Meta non accetta più il testo libero: riprovare non serve


class RispostaInviata(BaseModel):
    id: uuid.UUID
    testo: str | None
    allegati: int
    stato: str  # in_coda / inviato / consegnato / letto / errore
    errore: str | None
    creato_il: datetime


def _info_risposta(i: Invio) -> RispostaInviata:
    return RispostaInviata(
        id=i.int_inv_id,
        testo=i.int_inv_testo,
        allegati=len(i.int_inv_allegati_cor_doc_id or []),
        stato=i.int_inv_stato,
        errore=(i.int_inv_errore or "").removeprefix("ErroreWhatsApp: ") or None,
        creato_il=i.int_inv_creato_il,
    )


@router.get("/whatsapp/risposte", response_model=list[RispostaInviata])
def risposte_whatsapp(
    _utente: Operatore,
    numero: Annotated[str, Query(pattern=r"^\+[1-9][0-9]{5,14}$")],
    sessione: Session = Depends(get_sessione),
):
    """Risposte dell'ultimo giorno a un numero, dalla più recente, con lo stato di consegna."""
    dal = datetime.now(UTC) - timedelta(days=GIORNI_RISPOSTE)
    return [_info_risposta(i) for i in repository.risposte_whatsapp(sessione, numero, dal)]


@router.post("/whatsapp/risposte/{invio_id}/riprova", response_model=RispostaInviata)
def riprova_risposta(invio_id: uuid.UUID, utente: Operatore, sessione: Session = Depends(get_sessione)):
    i = repository.invio(sessione, invio_id)
    if i is None or i.int_inv_modulo_origine != coda.MODULO_ANAGRAFICHE:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Messaggio non trovato")
    if datetime.now(UTC) - i.int_inv_creato_il > timedelta(days=GIORNI_RISPOSTE):
        raise HTTPException(status.HTTP_409_CONFLICT, "Il messaggio è troppo vecchio: scrivilo di nuovo")
    if coda.riprova_invio(sessione, invio_id, utente.id) is None:
        raise HTTPException(status.HTTP_409_CONFLICT, "Questo messaggio non è da riprovare")
    return _info_risposta(i)
