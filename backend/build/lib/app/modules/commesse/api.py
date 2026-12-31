"""Endpoint HTTP del modulo Commesse (prefisso /api/commesse).

Permessi (specifica 05, sezione 4.6): Amministratore, Ufficio e Agente vedono tutto, economia compresa,
e possono modificare. Tariffe e percentuali le cambia solo l'Amministratore. Il ruolo Cantiere non accede.
Le commesse non si creano a mano: nascono dal preventivo firmato.
"""

import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, UploadFile, status
from sqlalchemy.orm import Session

from app.core.db import get_sessione
from app.core.schemas import Ruolo, UtenteInfo
from app.core.service import ErroreCore, FileTroppoGrande, richiede_ruolo
from app.modules.commesse import service
from app.modules.commesse.schemas import (
    CategoriaDocumento,
    CommessaChiusa,
    CommessaDettaglio,
    CommessaInfo,
    CostoInfo,
    DocumentoCommessaInfo,
    FiltriCommesse,
    FiltriStorico,
    FonteCosto,
    MancanzaInfo,
    ModificaCommessa,
    ModificaParametri,
    NuovaMancanza,
    NuovoCosto,
    ParametriEconomici,
    RicavoInfo,
    RiepilogoEconomico,
    VisibileTecnici,
)

router = APIRouter(prefix="/api/commesse", tags=["commesse"])

Sessione = Annotated[Session, Depends(get_sessione)]
# L'amministratore passa sempre (core.richiede_ruolo).
Ufficio = Annotated[UtenteInfo, Depends(richiede_ruolo(Ruolo.UFFICIO, Ruolo.AGENTE))]
Amministratore = Annotated[UtenteInfo, Depends(richiede_ruolo())]


def _esegui(funzione, *args, **kwargs):
    """Traduce gli errori del service in risposte HTTP."""
    try:
        return funzione(*args, **kwargs)
    except service.NonTrovato as e:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(e)) from e
    except FileTroppoGrande as e:
        raise HTTPException(status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE, detail=str(e)) from e
    except (service.ErroreCommesse, ErroreCore) as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e)) from e


# ---------- Impostazioni generali ----------


@router.get("/impostazioni", response_model=ParametriEconomici)
def impostazioni(sessione: Sessione, _u: Ufficio):
    return service.parametri_economici(sessione)


@router.put("/impostazioni", response_model=ParametriEconomici)
def modifica_impostazioni(dati: ModificaParametri, sessione: Sessione, utente: Amministratore):
    return _esegui(service.modifica_impostazioni, sessione, dati, utente.id)


# ---------- Commesse ----------


@router.get("/commesse", response_model=list[CommessaInfo])
def elenco(sessione: Sessione, _u: Ufficio, filtri: Annotated[FiltriCommesse, Query()]):
    return service.cerca_commesse(sessione, filtri)


@router.get("/commesse/aperte", response_model=list[CommessaInfo])
def aperte(sessione: Sessione, _u: Ufficio):
    return service.elenco_commesse_aperte(sessione)


@router.get("/commesse/chiuse", response_model=list[CommessaChiusa])
def chiuse(sessione: Sessione, _u: Ufficio, filtri: Annotated[FiltriStorico, Query()]):
    return service.storico_commesse_chiuse(sessione, filtri)


@router.get("/commesse/{commessa_id}", response_model=CommessaDettaglio)
def scheda(commessa_id: uuid.UUID, sessione: Sessione, _u: Ufficio):
    return _esegui(service.dettaglio_commessa, sessione, commessa_id)


@router.patch("/commesse/{commessa_id}", response_model=CommessaInfo)
def modifica(commessa_id: uuid.UUID, dati: ModificaCommessa, sessione: Sessione, utente: Ufficio):
    return _esegui(service.modifica_commessa, sessione, commessa_id, dati, utente.id)


@router.post("/commesse/{commessa_id}/chiudi", response_model=CommessaInfo)
def chiudi(commessa_id: uuid.UUID, sessione: Sessione, utente: Ufficio):
    return _esegui(service.chiudi_commessa, sessione, commessa_id, utente.id)


@router.post("/commesse/{commessa_id}/pronta", response_model=CommessaInfo)
def pronta(commessa_id: uuid.UUID, sessione: Sessione, utente: Ufficio):
    return _esegui(service.segna_pronta, sessione, commessa_id, utente.id)


@router.post("/commesse/{commessa_id}/archivia", response_model=CommessaInfo)
def archivia(commessa_id: uuid.UUID, sessione: Sessione, utente: Ufficio):
    return _esegui(service.archivia_commessa, sessione, commessa_id, utente.id)


# ---------- Cose da finire ----------


@router.post("/commesse/{commessa_id}/mancanze", response_model=MancanzaInfo, status_code=201)
def nuova_mancanza(commessa_id: uuid.UUID, dati: NuovaMancanza, sessione: Sessione, utente: Ufficio):
    return _esegui(service.aggiungi_mancanza, sessione, commessa_id, dati, utente.id)


@router.post("/mancanze/{mancanza_id}/fatta", response_model=MancanzaInfo)
def mancanza_fatta(mancanza_id: uuid.UUID, sessione: Sessione, utente: Ufficio):
    return _esegui(service.segna_mancanza_fatta, sessione, mancanza_id, utente.id)


@router.post("/mancanze/{mancanza_id}/annulla", response_model=MancanzaInfo)
def mancanza_annullata(mancanza_id: uuid.UUID, sessione: Sessione, utente: Ufficio):
    return _esegui(service.annulla_mancanza, sessione, mancanza_id, utente.id)


# ---------- Economia ----------


@router.get("/commesse/{commessa_id}/riepilogo", response_model=RiepilogoEconomico)
def riepilogo(commessa_id: uuid.UUID, sessione: Sessione, _u: Ufficio):
    return _esegui(service.riepilogo_economico, sessione, commessa_id)


@router.get("/commesse/{commessa_id}/parametri", response_model=ParametriEconomici)
def parametri(commessa_id: uuid.UUID, sessione: Sessione, _u: Ufficio):
    return _esegui(service.parametri_economici, sessione, commessa_id)


@router.put("/commesse/{commessa_id}/parametri", response_model=ParametriEconomici)
def modifica_parametri(commessa_id: uuid.UUID, dati: ModificaParametri, sessione: Sessione, utente: Amministratore):
    return _esegui(service.modifica_parametri_commessa, sessione, commessa_id, dati, utente.id)


@router.post("/commesse/{commessa_id}/costi", response_model=CostoInfo, status_code=201)
def nuovo_costo(commessa_id: uuid.UUID, dati: NuovoCosto, sessione: Sessione, utente: Ufficio):
    # Dal gestionale si inseriscono solo costi manuali: quelli dei cantieri arrivano dagli eventi.
    dati = dati.model_copy(update={"fonte": FonteCosto.MANUALE, "id_esterno": None})
    return _esegui(service.registra_costo, sessione, commessa_id, dati, utente.id)


@router.post("/costi/{costo_id}/annulla", response_model=CostoInfo)
def annulla_costo(costo_id: uuid.UUID, sessione: Sessione, utente: Ufficio):
    return _esegui(service.annulla_costo, sessione, costo_id, utente.id)


@router.post("/ricavi/{ricavo_id}/annulla", response_model=RicavoInfo)
def annulla_ricavo(ricavo_id: uuid.UUID, sessione: Sessione, utente: Ufficio):
    return _esegui(service.annulla_ricavo, sessione, ricavo_id, utente.id)


# ---------- Documenti ----------


@router.get("/commesse/{commessa_id}/documenti", response_model=list[DocumentoCommessaInfo])
def documenti(commessa_id: uuid.UUID, sessione: Sessione, _u: Ufficio, categoria: CategoriaDocumento | None = None):
    return _esegui(service.documenti_commessa, sessione, commessa_id, categoria)


@router.put("/documenti/{documento_commessa_id}/visibile-tecnici", response_model=DocumentoCommessaInfo)
def visibile_tecnici(documento_commessa_id: uuid.UUID, dati: VisibileTecnici, sessione: Sessione, utente: Ufficio):
    return _esegui(service.imposta_visibile_tecnici, sessione, documento_commessa_id, dati.visibile, utente.id)


@router.post("/commesse/{commessa_id}/documenti", response_model=DocumentoCommessaInfo, status_code=201)
def carica_documento(
    commessa_id: uuid.UUID,
    sessione: Sessione,
    utente: Ufficio,
    file: UploadFile = File(...),
    categoria: CategoriaDocumento = Form(CategoriaDocumento.ALTRO),
):
    return _esegui(
        service.carica_documento, sessione, commessa_id, file.file, file.filename or "file", categoria, utente.id
    )
