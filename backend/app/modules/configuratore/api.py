"""Endpoint HTTP del modulo Configuratore (prefisso /api/configuratore).

Permessi (specifica 03, decisione del 06/12/2026): solo Ufficio e Amministratore. Agente e Cantiere non accedono.
Dal 09/12/2026 (Allegato H) listini, materiali e validazione dei fuori standard sono solo dell'Amministratore.
Gli altri moduli (es. Preventivi) non passano dalle API: usano le funzioni di service.py.
"""

import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from sqlalchemy.orm import Session

from app.core.db import get_sessione
from app.core.schemas import Ruolo, UtenteInfo
from app.core.service import richiede_ruolo
from app.modules.configuratore import service
from app.modules.configuratore.schemas import (
    AnteprimaConfigurazione,
    CategoriaInfo,
    ConfigurazionePrezzata,
    DatiConfigurazione,
    DistintaConfigurazione,
    FiltriConfigurazioni,
    ListinoInfo,
    MaterialeInfo,
    ProdottoDettaglio,
    ProdottoInfo,
    Validazione,
)

router = APIRouter(prefix="/api/configuratore", tags=["configuratore"])

Sessione = Annotated[Session, Depends(get_sessione)]
# L'amministratore passa sempre (core.richiede_ruolo).
Ufficio = Annotated[UtenteInfo, Depends(richiede_ruolo(Ruolo.UFFICIO))]
Amministratore = Annotated[UtenteInfo, Depends(richiede_ruolo(Ruolo.AMMINISTRATORE))]


def _esegui(funzione, *args, **kwargs):
    """Traduce gli errori del service in risposte HTTP."""
    try:
        return funzione(*args, **kwargs)
    except service.NonTrovato as e:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(e)) from e
    except service.ConfigurazioneBloccata as e:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(e)) from e
    except service.ErroreConfiguratore as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e)) from e


def _trovato(oggetto, messaggio: str):
    if oggetto is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=messaggio)
    return oggetto


# ---------- Catalogo ----------


@router.get("/categorie", response_model=list[CategoriaInfo])
def categorie(sessione: Sessione, _u: Ufficio):
    return service.elenca_categorie(sessione)


@router.get("/prodotti", response_model=list[ProdottoInfo])
def prodotti(sessione: Sessione, _u: Ufficio, categoria_id: uuid.UUID | None = None):
    return service.elenca_prodotti(sessione, categoria_id)


@router.get("/prodotti/{prodotto_id}", response_model=ProdottoDettaglio)
def prodotto(prodotto_id: uuid.UUID, sessione: Sessione, _u: Ufficio):
    return _trovato(service.get_prodotto(sessione, prodotto_id), "Prodotto non trovato")


@router.get("/listini", response_model=list[ListinoInfo])
def listini(sessione: Sessione, _u: Amministratore):
    return service.elenca_listini(sessione)


@router.get("/materiali", response_model=list[MaterialeInfo])
def materiali(sessione: Sessione, _u: Amministratore, testo: str | None = None):
    return service.elenca_materiali(sessione, testo)


# ---------- Configurazioni ----------


@router.post("/anteprima", response_model=AnteprimaConfigurazione)
def anteprima(dati: DatiConfigurazione, sessione: Sessione, _u: Ufficio):
    """Controllo delle regole e prezzo mentre si configura, senza salvare."""
    return _esegui(service.anteprima, sessione, dati)


@router.get("/configurazioni", response_model=list[ConfigurazionePrezzata])
def elenco(sessione: Sessione, _u: Ufficio, filtri: Annotated[FiltriConfigurazioni, Query()]):
    return service.cerca_configurazioni(sessione, filtri)


@router.post("/configurazioni", response_model=ConfigurazionePrezzata, status_code=status.HTTP_201_CREATED)
def crea(dati: DatiConfigurazione, sessione: Sessione, utente: Ufficio):
    return _esegui(service.salva_configurazione, sessione, dati, None, utente.id)


@router.get("/configurazioni/{cfg_cnf_id}", response_model=ConfigurazionePrezzata)
def dettaglio(cfg_cnf_id: uuid.UUID, sessione: Sessione, _u: Ufficio):
    return _trovato(service.get_configurazione(sessione, cfg_cnf_id), "Configurazione non trovata")


@router.put("/configurazioni/{cfg_cnf_id}", response_model=ConfigurazionePrezzata)
def modifica(cfg_cnf_id: uuid.UUID, dati: DatiConfigurazione, sessione: Sessione, utente: Ufficio):
    """Solo in bozza: una configurazione già usata in un preventivo risponde 409."""
    return _esegui(service.salva_configurazione, sessione, dati, cfg_cnf_id, utente.id)


@router.post("/configurazioni/{cfg_cnf_id}/nuova-versione", response_model=ConfigurazionePrezzata,
             status_code=status.HTTP_201_CREATED)
def nuova_versione(cfg_cnf_id: uuid.UUID, sessione: Sessione, utente: Ufficio):
    return _esegui(service.nuova_versione, sessione, cfg_cnf_id, utente.id)


@router.post("/configurazioni/{cfg_cnf_id}/valida", response_model=ConfigurazionePrezzata)
def valida(cfg_cnf_id: uuid.UUID, dati: Validazione, sessione: Sessione, utente: Amministratore):
    """Validazione di un fuori standard, con nota obbligatoria."""
    return _esegui(service.valida_fuori_standard, sessione, cfg_cnf_id, dati.nota, utente.id)


@router.get("/configurazioni/{cfg_cnf_id}/distinta", response_model=DistintaConfigurazione)
def distinta(cfg_cnf_id: uuid.UUID, sessione: Sessione, _u: Ufficio):
    return _trovato(service.distinta_configurazione(sessione, cfg_cnf_id), "Configurazione non trovata")


@router.get("/configurazioni/{cfg_cnf_id}/disegno", response_class=Response)
def disegno(cfg_cnf_id: uuid.UUID, sessione: Sessione, _u: Ufficio, lato: str = Query("interno", pattern="^(interno|esterno)$")):
    """Disegno SVG della finestra salvata, vista interna o esterna."""
    svg = _trovato(service.disegno_configurazione(sessione, cfg_cnf_id, lato), "Configurazione non trovata")
    return Response(content=svg, media_type="image/svg+xml")
