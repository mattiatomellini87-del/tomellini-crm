"""Lettura automatica degli scontrini in sottofondo (specifica 06, punto 4.4).

Ascolta l'evento interno cantieri.scontrino_caricato: la foto si legge dopo il commit
del caricamento, così l'app riceve subito la risposta anche se il modello IA è lento.
"""

import uuid

from sqlalchemy.orm import Session

from app.core.service import eventi
from app.modules.cantieri import events, service


def _al_caricamento(sessione: Session, dati: dict) -> None:
    service.leggi_scontrino(sessione, uuid.UUID(str(dati["can_sco_id"])))


eventi.ascolta(events.SCONTRINO_CARICATO, _al_caricamento)
