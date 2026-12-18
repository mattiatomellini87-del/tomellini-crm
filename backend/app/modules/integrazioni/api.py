"""Endpoint HTTP del modulo Integrazioni (specifica 07, §4.3).

L'indirizzo del webhook di Meta non ha login: ogni chiamata si verifica con la firma di Meta.
"""

import json

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from fastapi.responses import PlainTextResponse
from sqlalchemy.orm import Session

from app.core.db import get_sessione
from app.modules.integrazioni import coda
from app.modules.integrazioni.whatsapp import ConfigurazioneWhatsApp, firma_valida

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
