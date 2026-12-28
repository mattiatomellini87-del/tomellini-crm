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
from app.modules.preventivi import service as preventivi
from app.modules.commesse.schemas import CategoriaCosto, FonteCosto, FontePrezzo, NuovoCosto, PreventivoFirmato

# Specifica 04, sezione 7.
PREVENTIVO_FIRMATO = "preventivi.preventivo_firmato"
# Specifica 06, sezione 7: {id_evento, com_com_id, can_can_id, can_prs_id, data, ore, cor_ute_id}.
ORE_REGISTRATE = "cantieri.ore_registrate"
# Specifica 06: {id_evento, can_sco_id, com_com_id, can_can_id, data, categoria, descrizione, fornitore,
# fornitore_partita_iva, fornitore_ana_sog_id, imponibile, cor_doc_id}.
SCONTRINO_REGISTRATO = "cantieri.scontrino_registrato"
CATEGORIE_SCONTRINO = {
    CategoriaCosto.MATERIALI, CategoriaCosto.TRASPORTI, CategoriaCosto.NOLEGGI, CategoriaCosto.ALTRO,
}


# Nomi dei campi pubblicati da Preventivi (preventivi/events.py) → nomi di PreventivoFirmato.
CAMPI_PREVENTIVO_FIRMATO = {
    "preventivo_id": "pre_pre_id",
    "versione_id": "pre_ver_id",
    "soggetto_id": "ana_sog_id",
    "agente_id": "age_age_id",
    "variante_di_id": "variante_di_pre_pre_id",
    "documento_id": "cor_doc_id",
    "indirizzo_id": "ana_ind_id",
}


def preventivo_firmato(sessione: Session, dati: dict) -> None:
    dati = {CAMPI_PREVENTIVO_FIRMATO.get(k, k): v for k, v in dati.items()}
    if not dati.get("data_accettazione"):
        versione = preventivi.get_versione_firmata(sessione, uuid.UUID(str(dati["pre_pre_id"])))
        if versione and versione.firmata_il:
            dati["data_accettazione"] = versione.firmata_il.astimezone(service.FUSO_ITALIA).date()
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


def _uuid(valore) -> uuid.UUID | None:
    return uuid.UUID(str(valore)) if valore else None


def scontrino_registrato(sessione: Session, dati: dict) -> None:
    """Scontrino confermato in Cantieri: costo all'imponibile (senza IVA), con la foto come giustificativo.

    Una correzione o uno scarto arriva come nuovo evento con la differenza di imponibile (negativa se scartato).
    """
    id_evento = dati.get("id_evento")
    if not id_evento:
        raise ValueError("Evento cantieri.scontrino_registrato senza id_evento")
    try:
        categoria = CategoriaCosto(dati.get("categoria") or CategoriaCosto.ALTRO)
    except ValueError:
        categoria = CategoriaCosto.ALTRO
    if categoria not in CATEGORIE_SCONTRINO:
        categoria = CategoriaCosto.ALTRO
    fornitore = " ".join(
        p for p in (dati.get("fornitore"), f"P.IVA {dati['fornitore_partita_iva']}" if dati.get("fornitore_partita_iva") else None) if p
    )
    service.registra_costo(
        sessione,
        uuid.UUID(str(dati["com_com_id"])),
        NuovoCosto(
            categoria=categoria,
            descrizione=dati.get("descrizione") or "Scontrino dal cantiere",
            data=date.fromisoformat(str(dati["data"])[:10]),
            importo=Decimal(str(dati["imponibile"])),
            fonte_prezzo=FontePrezzo.MANUALE,
            riferimento_prezzo=f"Scontrino {fornitore}".strip(),
            fornitore_id=_uuid(dati.get("fornitore_ana_sog_id")),
            documento_id=_uuid(dati.get("cor_doc_id")),
            fonte=FonteCosto.CANTIERI,
            id_esterno=f"{SCONTRINO_REGISTRATO}:{id_evento}",
        ),
    )


core.eventi.ascolta(PREVENTIVO_FIRMATO, preventivo_firmato)
core.eventi.ascolta(ORE_REGISTRATE, ore_registrate)
core.eventi.ascolta(SCONTRINO_REGISTRATO, scontrino_registrato)
