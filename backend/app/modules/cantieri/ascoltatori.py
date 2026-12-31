"""Il cantiere si apre da solo quando nasce la commessa (Mattia, 28/12/2026: "Commesse" unica nel gestionale).
Lavoro pronto e risposte del cliente: giorno di montaggio (31/12/2026, spec 06 §4.1-quinquies)."""

import uuid

from sqlalchemy.orm import Session

from app.core.service import eventi
from app.modules.cantieri import posa, service

COMMESSA_CREATA = "commesse.commessa_creata"
COMMESSA_PRONTA = "commesse.commessa_pronta"
CONTATTO_REGISTRATO = "anagrafiche.contatto_registrato"


def _alla_commessa_creata(sessione: Session, dati: dict) -> None:
    service.apri_cantiere_di_commessa(sessione, uuid.UUID(str(dati["com_com_id"])))


eventi.ascolta(COMMESSA_CREATA, _alla_commessa_creata)


def _alla_commessa_pronta(sessione: Session, dati: dict) -> None:
    posa.alla_commessa_pronta(sessione, uuid.UUID(str(dati["com_com_id"])))


def _al_contatto(sessione: Session, dati: dict) -> None:
    if dati.get("soggetto_id") and dati.get("direzione") == "entrata":
        posa.alla_risposta_del_cliente(sessione, uuid.UUID(str(dati["soggetto_id"])), uuid.UUID(str(dati["contatto_id"])))


eventi.ascolta(COMMESSA_PRONTA, _alla_commessa_pronta)
eventi.ascolta(CONTATTO_REGISTRATO, _al_contatto)
