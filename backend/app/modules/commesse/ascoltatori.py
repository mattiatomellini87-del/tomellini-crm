"""Iscrizione di Commesse agli eventi degli altri moduli (specifica 05, sezione 7).

Si importa da events.py, che app/main.py carica all'avvio. Gli ascoltatori ricevono i dati
dell'evento in JSON (id e importi come testo) e devono poter ricevere lo stesso evento più volte.

I nomi degli eventi di Preventivi e Cantieri sono scritti qui perché quei moduli non hanno ancora
il codice: quando ci sarà, si importeranno dai loro events.py.
"""

import uuid
from datetime import date
from decimal import Decimal

from sqlalchemy.orm import Session

from app.core import service as core
from app.modules.commesse import service
from app.modules.commesse.schemas import CategoriaCosto, FonteCosto, NuovoCosto, PreventivoFirmato

# Specifica 04, sezione 7.
PREVENTIVO_FIRMATO = "preventivi.preventivo_firmato"
# Specifica 06, sezione 7: {id_evento, com_com_id, can_can_id, can_prs_id, data, ore, cor_ute_id}.
ORE_REGISTRATE = "cantieri.ore_registrate"


def preventivo_firmato(sessione: Session, dati: dict) -> None:
    service.crea_da_preventivo(sessione, PreventivoFirmato.model_validate(dati))


def ore_registrate(sessione: Session, dati: dict) -> None:
    """Ore confermate dall'ufficio in Cantieri: costo `ore_cantiere` alla tariffa cantiere della commessa.

    Una correzione arriva come nuovo evento con la differenza di ore (anche negativa).
    """
    id_evento = dati.get("id_evento")
    if not id_evento:
        raise ValueError("Evento cantieri.ore_registrate senza id_evento")
    service.registra_costo(
        sessione,
        uuid.UUID(str(dati["com_com_id"])),
        NuovoCosto(
            categoria=CategoriaCosto.ORE_CANTIERE,
            descrizione="Ore in cantiere",
            data=date.fromisoformat(str(dati["data"])[:10]),
            quantita=Decimal(str(dati["ore"])),
            fonte=FonteCosto.CANTIERI,
            id_esterno=f"{ORE_REGISTRATE}:{id_evento}",
        ),
    )


core.eventi.ascolta(PREVENTIVO_FIRMATO, preventivo_firmato)
core.eventi.ascolta(ORE_REGISTRATE, ore_registrate)
