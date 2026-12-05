"""Endpoint HTTP del modulo Cantieri (prefisso /api/cantieri).

Permessi (specifica 06):
- elenco e scheda dei cantieri: tutti i ruoli (il ruolo cantiere vede tutti i cantieri);
- gestione di cantieri, squadre, presenze, diario e scontrini: Ufficio e Amministratore;
- foto e scontrini sono visibili solo a Ufficio e Amministratore;
- l'app dei ragazzi usa solo /api/cantieri/app/... (ruolo cantiere).
"""

import uuid
from datetime import date, datetime
from typing import Annotated

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, UploadFile, status
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.core.db import get_sessione
from app.core.schemas import Ruolo, UtenteInfo
from app.core.service import ErroreCore, FileTroppoGrande, richiede_ruolo, utente_corrente
from app.modules.cantieri import service
from app.modules.cantieri.schemas import (
    CantiereApp,
    CantiereInfo,
    CommessaSenzaCantiere,
    ConfermaPresenza,
    CorrezioneOre,
    CorrezioneScontrino,
    DatiPianificazione,
    DatiSquadra,
    FiltriCantieri,
    FiltriPresenze,
    FiltriScontrini,
    ModificaCantiere,
    NuovoCantiere,
    NuovoMembro,
    OreCommessa,
    PianificazioneInfo,
    PresenzaDaApp,
    PresenzaDaUfficio,
    PresenzaInfo,
    ScontrinoInfo,
    SquadraInfo,
    StatoCantiere,
    VoceDiarioDaApp,
    VoceDiarioInfo,
)

router = APIRouter(prefix="/api/cantieri", tags=["cantieri"])

Sessione = Annotated[Session, Depends(get_sessione)]
Lettura = Annotated[UtenteInfo, Depends(utente_corrente)]
Ufficio = Annotated[UtenteInfo, Depends(richiede_ruolo(Ruolo.UFFICIO))]
App = Annotated[UtenteInfo, Depends(richiede_ruolo(Ruolo.CANTIERE))]


class Scarto(BaseModel):
    motivo: str | None = None


def _esegui(funzione, *args, **kwargs):
    """Traduce gli errori del service in risposte HTTP."""
    try:
        return funzione(*args, **kwargs)
    except service.NonTrovato as e:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(e)) from e
    except service.PermessoNegato as e:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=str(e)) from e
    except FileTroppoGrande as e:
        raise HTTPException(status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE, detail=str(e)) from e
    except (service.ErroreCantieri, ErroreCore) as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e)) from e


# ---------- Cantieri ----------


@router.get("/cantieri", response_model=list[CantiereInfo])
def elenco_cantieri(sessione: Sessione, _u: Lettura, filtri: Annotated[FiltriCantieri, Query()]):
    return service.cerca_cantieri(sessione, filtri)


@router.post("/cantieri", response_model=CantiereInfo, status_code=status.HTTP_201_CREATED)
def nuovo_cantiere(dati: NuovoCantiere, sessione: Sessione, utente: Ufficio):
    return _esegui(service.crea_cantiere, sessione, dati, utente.id)


@router.get("/commesse-senza-cantiere", response_model=list[CommessaSenzaCantiere])
def commesse_senza_cantiere(sessione: Sessione, _u: Ufficio):
    elenco = service.commesse_senza_cantiere(sessione)
    if elenco is None:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail="Modulo Commesse non ancora disponibile")
    return elenco


@router.get("/cantieri/{cantiere_id}", response_model=CantiereInfo)
def scheda_cantiere(cantiere_id: uuid.UUID, sessione: Sessione, _u: Lettura):
    c = service.get_cantiere(sessione, cantiere_id)
    if c is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Cantiere non trovato")
    return c


@router.patch("/cantieri/{cantiere_id}", response_model=CantiereInfo)
def modifica_cantiere(cantiere_id: uuid.UUID, dati: ModificaCantiere, sessione: Sessione, utente: Ufficio):
    return _esegui(service.modifica_cantiere, sessione, cantiere_id, dati, utente.id)


@router.post("/cantieri/{cantiere_id}/stato/{nuovo}", response_model=CantiereInfo)
def cambia_stato(cantiere_id: uuid.UUID, nuovo: StatoCantiere, sessione: Sessione, utente: Ufficio):
    return _esegui(service.cambia_stato_cantiere, sessione, cantiere_id, nuovo, utente.id)


@router.get("/cantieri/{cantiere_id}/diario", response_model=list[VoceDiarioInfo])
def diario(cantiere_id: uuid.UUID, sessione: Sessione, _u: Ufficio):
    return _esegui(service.diario_cantiere, sessione, cantiere_id)


@router.get("/commesse/{com_com_id}/ore", response_model=OreCommessa)
def ore_commessa(com_com_id: uuid.UUID, sessione: Sessione, _u: Ufficio, dal: date | None = None, al: date | None = None):
    return service.ore_confermate(sessione, com_com_id, dal, al)


# ---------- Squadre e pianificazione ----------


@router.get("/squadre", response_model=list[SquadraInfo])
def elenco_squadre(sessione: Sessione, _u: Ufficio):
    return service.elenco_squadre(sessione)


@router.post("/squadre", response_model=SquadraInfo, status_code=status.HTTP_201_CREATED)
def nuova_squadra(dati: DatiSquadra, sessione: Sessione, utente: Ufficio):
    return _esegui(service.crea_squadra, sessione, dati, utente.id)


@router.post("/squadre/{squadra_id}/membri", response_model=SquadraInfo)
def nuovo_membro(squadra_id: uuid.UUID, dati: NuovoMembro, sessione: Sessione, utente: Ufficio):
    return _esegui(service.aggiungi_membro, sessione, squadra_id, dati, utente.id)


@router.delete("/squadre/{squadra_id}/membri/{membro_id}", response_model=SquadraInfo)
def togli_membro(squadra_id: uuid.UUID, membro_id: uuid.UUID, sessione: Sessione, utente: Ufficio):
    """Il membro esce dalla squadra da oggi; lo storico resta."""
    return _esegui(service.togli_membro, sessione, squadra_id, membro_id, utente.id)


@router.get("/pianificazioni", response_model=list[PianificazioneInfo])
def elenco_pianificazioni(
    sessione: Sessione,
    _u: Ufficio,
    can_can_id: uuid.UUID | None = None,
    dal: date | None = None,
    al: date | None = None,
):
    return service.elenco_pianificazioni(sessione, can_can_id, dal, al)


@router.post("/pianificazioni", response_model=PianificazioneInfo, status_code=status.HTTP_201_CREATED)
def nuova_pianificazione(dati: DatiPianificazione, sessione: Sessione, utente: Ufficio):
    return _esegui(service.pianifica, sessione, dati, utente.id)


# ---------- Presenze (ufficio) ----------


@router.get("/presenze", response_model=list[PresenzaInfo])
def elenco_presenze(sessione: Sessione, _u: Ufficio, filtri: Annotated[FiltriPresenze, Query()]):
    return service.elenco_presenze(sessione, filtri)


@router.post("/presenze", response_model=PresenzaInfo, status_code=status.HTTP_201_CREATED)
def presenza_da_ufficio(dati: PresenzaDaUfficio, sessione: Sessione, utente: Ufficio):
    return _esegui(service.registra_presenza_da_ufficio, sessione, dati, utente.id)


@router.post("/presenze/{presenza_id}/conferma", response_model=PresenzaInfo)
def conferma_presenza(presenza_id: uuid.UUID, sessione: Sessione, utente: Ufficio, dati: ConfermaPresenza | None = None):
    return _esegui(service.conferma_presenza, sessione, presenza_id, dati, utente.id)


@router.post("/presenze/{presenza_id}/correggi", response_model=PresenzaInfo)
def correggi_presenza(presenza_id: uuid.UUID, dati: CorrezioneOre, sessione: Sessione, utente: Ufficio):
    return _esegui(service.correggi_presenza, sessione, presenza_id, dati, utente.id)


# ---------- Scontrini (ufficio) ----------


@router.get("/scontrini", response_model=list[ScontrinoInfo])
def elenco_scontrini(sessione: Sessione, _u: Ufficio, filtri: Annotated[FiltriScontrini, Query()]):
    return service.elenco_scontrini(sessione, filtri)


@router.get("/scontrini/{scontrino_id}", response_model=ScontrinoInfo)
def scheda_scontrino(scontrino_id: uuid.UUID, sessione: Sessione, _u: Ufficio):
    s = service.get_scontrino(sessione, scontrino_id)
    if s is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Scontrino non trovato")
    return s


@router.patch("/scontrini/{scontrino_id}", response_model=ScontrinoInfo)
def correggi_scontrino(scontrino_id: uuid.UUID, dati: CorrezioneScontrino, sessione: Sessione, utente: Ufficio):
    return _esegui(service.correggi_scontrino, sessione, scontrino_id, dati, utente.id)


@router.post("/scontrini/{scontrino_id}/conferma", response_model=ScontrinoInfo)
def conferma_scontrino(scontrino_id: uuid.UUID, sessione: Sessione, utente: Ufficio):
    return _esegui(service.conferma_scontrino, sessione, scontrino_id, utente.id)


@router.post("/scontrini/{scontrino_id}/scarta", response_model=ScontrinoInfo)
def scarta_scontrino(scontrino_id: uuid.UUID, dati: Scarto, sessione: Sessione, utente: Ufficio):
    return _esegui(service.scarta_scontrino, sessione, scontrino_id, dati.motivo, utente.id)


@router.post("/scontrini/{scontrino_id}/rileggi", response_model=ScontrinoInfo)
def rileggi_scontrino(scontrino_id: uuid.UUID, sessione: Sessione, utente: Ufficio):
    return _esegui(service.rileggi_scontrino, sessione, scontrino_id, utente.id)


# ---------- App ragazzi cantiere ----------
# Le coordinate del telefono non arrivano mai qui: la distanza la calcola l'app.


@router.get("/app/cantieri-aperti", response_model=list[CantiereApp])
def app_cantieri_aperti(sessione: Sessione, utente: App):
    return service.cantieri_per_app(sessione, utente.id)


@router.post("/app/presenze", response_model=PresenzaInfo)
def app_presenza(dati: PresenzaDaApp, sessione: Sessione, utente: App):
    return _esegui(service.registra_presenza_da_app, sessione, dati, utente.id)


@router.get("/app/presenze", response_model=list[PresenzaInfo])
def app_mie_presenze(sessione: Sessione, utente: App, dal: date | None = None, al: date | None = None):
    return service.elenco_presenze(sessione, FiltriPresenze(cor_ute_id=utente.id, dal=dal, al=al))


@router.post("/app/diario", response_model=VoceDiarioInfo)
def app_voce_diario(dati: VoceDiarioDaApp, sessione: Sessione, utente: App):
    return _esegui(service.registra_voce_da_app, sessione, dati, utente.id)


@router.post("/app/diario/{voce_id}/foto/{collegamento_id}", response_model=VoceDiarioInfo)
async def app_foto_diario(
    voce_id: uuid.UUID,
    collegamento_id: uuid.UUID,
    sessione: Sessione,
    utente: App,
    file: UploadFile = File(...),
):
    contenuto = await file.read()
    return _esegui(
        service.allega_foto, sessione, voce_id, collegamento_id, contenuto, file.filename or "foto.jpg",
        file.content_type, utente.id,
    )


@router.post("/app/scontrini", response_model=ScontrinoInfo)
async def app_scontrino(
    sessione: Sessione,
    utente: App,
    id: Annotated[uuid.UUID, Form()],
    can_can_id: Annotated[uuid.UUID, Form()],
    caricato_il: Annotated[datetime | None, Form()] = None,
    file: UploadFile = File(...),
):
    contenuto = await file.read()
    return _esegui(
        service.carica_scontrino, sessione, id, can_can_id, contenuto, file.filename or "scontrino.jpg",
        file.content_type, utente.id, caricato_il,
    )
