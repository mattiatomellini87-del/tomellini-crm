"""Iscrizione del modulo agli eventi del Core e lavori a orario (specifica 04, sezioni 4.7 e 7).

Si importa da events.py, che app/main.py carica all'avvio. Le funzioni qui sotto chiamano il service
solo quando arriva l'evento: service importa events, quindi qui il service può essere ancora a metà caricamento.
"""

import logging

from sqlalchemy.orm import Session

from app.core import events as core_events
from app.core import service as core
from app.modules.preventivi import events, foto, sequenza, service

log = logging.getLogger("crm.preventivi.ascoltatori")

FOTO_SALVATA = "cantieri.foto_salvata"  # solo il nome: Preventivi non può importare Cantieri
LAVORO_SCADENZE = "preventivi.scadenze"
ORARIO_SCADENZE = "02:00"
LAVORO_MESSAGGI = "preventivi.messaggi"
ORARIO_MESSAGGI = "10:00"


def messaggio_aggiornato(sessione: Session, dati: dict) -> None:
    service.messaggio_aggiornato(sessione, dati)


def foto_salvata(sessione: Session, dati: dict) -> None:
    foto.foto_salvata(sessione, dati)


def controlla_scadenze(sessione: Session) -> None:
    service.controlla_scadenze(sessione)


def invia_messaggi(sessione: Session) -> None:
    sequenza.invia_messaggi(sessione)


def preventivo_firmato(sessione: Session, dati: dict) -> None:
    """Un errore qui annullerebbe anche la nascita della commessa, che ascolta lo stesso evento: resta nel log."""
    try:
        with sessione.begin_nested():
            sequenza.ringrazia(sessione, dati)
    except Exception:  # noqa: BLE001
        log.exception("Ringraziamento non inviato")


core.eventi.ascolta(core_events.MESSAGGIO_AGGIORNATO, messaggio_aggiornato)
core.eventi.ascolta(FOTO_SALVATA, foto_salvata)
core.eventi.ascolta(events.PREVENTIVO_FIRMATO, preventivo_firmato)
core.lavori.pianifica(LAVORO_MESSAGGI, ORARIO_MESSAGGI, invia_messaggi)
core.lavori.pianifica(LAVORO_SCADENZE, ORARIO_SCADENZE, controlla_scadenze)
