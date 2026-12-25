"""Iscrizione del modulo agli eventi del Core e lavoro notturno (specifica 04, sezioni 4.7 e 7).

Si importa da events.py, che app/main.py carica all'avvio. Le funzioni qui sotto chiamano il service
solo quando arriva l'evento: service importa events, quindi qui il service può essere ancora a metà caricamento.
"""

from sqlalchemy.orm import Session

from app.core import events as core_events
from app.core import service as core
from app.modules.preventivi import service

LAVORO_SCADENZE = "preventivi.scadenze"
ORARIO_SCADENZE = "02:00"


def messaggio_aggiornato(sessione: Session, dati: dict) -> None:
    service.messaggio_aggiornato(sessione, dati)


def controlla_scadenze(sessione: Session) -> None:
    service.controlla_scadenze(sessione)


core.eventi.ascolta(core_events.MESSAGGIO_AGGIORNATO, messaggio_aggiornato)
core.lavori.pianifica(LAVORO_SCADENZE, ORARIO_SCADENZE, controlla_scadenze)
