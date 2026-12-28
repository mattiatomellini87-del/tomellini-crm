"""Il cantiere si apre da solo quando nasce la commessa (Mattia, 28/12/2026: "Commesse" unica nel gestionale)."""

import uuid

from sqlalchemy.orm import Session

from app.core.service import eventi
from app.modules.cantieri import service

COMMESSA_CREATA = "commesse.commessa_creata"


def _alla_commessa_creata(sessione: Session, dati: dict) -> None:
    service.apri_cantiere_di_commessa(sessione, uuid.UUID(str(dati["com_com_id"])))


eventi.ascolta(COMMESSA_CREATA, _alla_commessa_creata)
