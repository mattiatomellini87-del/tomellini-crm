"""Endpoint HTTP del modulo Agenti IA (prefisso /api/agenti-ia).

Permessi:
- log delle esecuzioni: tutti i ruoli (come la scheda del soggetto); il ruolo Cantiere non vede quelle nate dai messaggi dei clienti;
- bozza di risposta: Amministratore, Ufficio e Agente;
- proposte, schede proposte, doppioni e rilancio: Amministratore, Ufficio e Agente (chi può modificare le anagrafiche);
- ricontrollo una tantum di tutte le schede: solo Amministratore;
- prima risposta: la vedono e la fermano Amministratore, Ufficio e Agente; la accende solo l'Amministratore;
- tempi di riferimento: Amministratore e Ufficio, in sola lettura.
"""

import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.core.db import get_sessione
from app.core.schemas import Ruolo, UtenteInfo
from app.core.service import ErroreCore, richiede_ruolo, utente_corrente
from app.modules.agenti_ia import service
from app.modules.agenti_ia.schemas import (
    Agente,
    BozzaRispostaInfo,
    ConfermaScheda,
    DuplicatoInfo,
    EsecuzioneInfo,
    EsitoScheda,
    ImpostazioniAgenti,
    ModificaInfo,
    PercorsoInfo,
    ProposteDaConfermare,
    RichiestaBozza,
    RispostaInviata,
    RichiestaRilancio,
    SchedaProposta,
    StimaRicontrollo,
    TempoRiferimentoInfo,
)
from app.modules.anagrafiche import service as anagrafiche

router = APIRouter(prefix="/api/agenti-ia", tags=["agenti_ia"])

Sessione = Annotated[Session, Depends(get_sessione)]
Lettura = Annotated[UtenteInfo, Depends(utente_corrente)]
Operatore = Annotated[UtenteInfo, Depends(richiede_ruolo(Ruolo.UFFICIO, Ruolo.AGENTE))]
Amministratore = Annotated[UtenteInfo, Depends(richiede_ruolo())]
Ufficio = Annotated[UtenteInfo, Depends(richiede_ruolo(Ruolo.UFFICIO))]


def _esegui(funzione, *args, **kwargs):
    """Traduce gli errori del service in risposte HTTP."""
    try:
        return funzione(*args, **kwargs)
    except (service.NonTrovato, anagrafiche.NonTrovato) as e:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(e)) from e
    except (service.ErroreAgentiIA, anagrafiche.ErroreAnagrafiche, ErroreCore) as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e)) from e


@router.get("/esecuzioni/{modulo}/{riferimento_id}", response_model=list[EsecuzioneInfo])
def esecuzioni(modulo: str, riferimento_id: uuid.UUID, sessione: Sessione, utente: Lettura):
    trovate = service.esecuzioni_di(sessione, modulo, riferimento_id)
    if utente.ruolo == Ruolo.CANTIERE:  # non vede le conversazioni con i clienti (specifica 01, sezione 10)
        trovate = [e for e in trovate if e.agente not in service.AGENTI_SUI_MESSAGGI]
    return trovate


@router.post("/bozze-risposta", response_model=BozzaRispostaInfo)
def bozza_risposta(richiesta: RichiestaBozza, sessione: Sessione, utente: Operatore):
    """Bozza per rispondere a un cliente su WhatsApp. Non invia niente."""
    return _esegui(service.bozza_risposta, sessione, richiesta, utente.id)


@router.get("/impostazioni", response_model=ImpostazioniAgenti)
def impostazioni(sessione: Sessione, _u: Operatore):
    return service.impostazioni(sessione)


@router.put("/impostazioni", response_model=ImpostazioniAgenti)
def imposta(dati: ImpostazioniAgenti, sessione: Sessione, utente: Amministratore):
    return _esegui(service.imposta_prima_risposta, sessione, dati.prima_risposta_attiva, utente.id)


@router.get("/percorsi", response_model=list[PercorsoInfo])
def percorsi(sessione: Sessione, _u: Operatore, numero: str | None = None):
    """Richieste dei clienti nuovi, dalla più recente; con `numero` solo quella di chi ha scritto da lì."""
    if numero is None:
        return service.percorsi(sessione)
    trovato = service.percorso_di(sessione, numero)
    return [trovato] if trovato else []


@router.get("/risposte-pronte", response_model=list[PercorsoInfo])
def risposte_pronte(sessione: Sessione, _u: Operatore):
    return service.risposte_da_inviare(sessione)


@router.post("/percorsi/{percorso_id}/inviata", response_model=PercorsoInfo)
def risposta_inviata(percorso_id: uuid.UUID, dati: RispostaInviata, sessione: Sessione, utente: Operatore):
    return _esegui(service.risposta_inviata, sessione, percorso_id, dati, utente.id)


@router.post("/percorsi/{percorso_id}/salta", response_model=PercorsoInfo)
def salta_risposta(percorso_id: uuid.UUID, sessione: Sessione, utente: Operatore):
    return _esegui(service.salta_risposta, sessione, percorso_id, utente.id)


@router.post("/percorsi/{percorso_id}/ferma", response_model=PercorsoInfo)
def ferma_percorso(percorso_id: uuid.UUID, sessione: Sessione, utente: Operatore):
    return _esegui(service.ferma_percorso, sessione, percorso_id, utente.id)


@router.post("/percorsi/{percorso_id}/bozza", response_model=PercorsoInfo)
def chiedi_bozza(percorso_id: uuid.UUID, sessione: Sessione, utente: Operatore):
    return _esegui(service.chiedi_bozza, sessione, percorso_id, utente.id)


@router.get("/proposte", response_model=ProposteDaConfermare)
def proposte(sessione: Sessione, _u: Operatore, modulo: str | None = None):
    return service.proposte_da_confermare(sessione, modulo)


@router.post("/proposte/{modifica_id}/conferma", response_model=ModificaInfo)
def conferma(modifica_id: uuid.UUID, sessione: Sessione, utente: Operatore):
    return _esegui(service.conferma_proposta, sessione, modifica_id, utente.id)


@router.post("/proposte/{modifica_id}/rifiuta", response_model=ModificaInfo)
def rifiuta(modifica_id: uuid.UUID, sessione: Sessione, utente: Operatore):
    return _esegui(service.rifiuta_proposta, sessione, modifica_id, utente.id)


@router.get("/schede-proposte", response_model=SchedaProposta | None)
def scheda_proposta(sessione: Sessione, _u: Operatore, mittente: str):
    return service.scheda_proposta(sessione, mittente)


@router.post("/schede-proposte/{esecuzione_id}/conferma", response_model=EsitoScheda)
def conferma_scheda(esecuzione_id: uuid.UUID, dati: ConfermaScheda, sessione: Sessione, utente: Operatore):
    return _esegui(service.conferma_scheda, sessione, esecuzione_id, dati, utente.id)


@router.post("/schede-proposte/{esecuzione_id}/rifiuta", status_code=status.HTTP_204_NO_CONTENT)
def rifiuta_scheda(esecuzione_id: uuid.UUID, sessione: Sessione, utente: Operatore):
    _esegui(service.rifiuta_scheda, sessione, esecuzione_id, utente.id)


@router.post("/duplicati/{duplicato_id}/conferma", response_model=DuplicatoInfo)
def conferma_doppione(duplicato_id: uuid.UUID, sessione: Sessione, utente: Operatore):
    return _esegui(service.conferma_duplicato, sessione, duplicato_id, utente.id)


@router.post("/duplicati/{duplicato_id}/escludi", response_model=DuplicatoInfo)
def escludi_doppione(duplicato_id: uuid.UUID, sessione: Sessione, utente: Operatore):
    return _esegui(service.escludi_duplicato, sessione, duplicato_id, utente.id)


@router.post("/rilancia", response_model=EsecuzioneInfo)
def rilancia(richiesta: RichiestaRilancio, sessione: Sessione, _u: Operatore):
    return _esegui(service.rilancia, sessione, richiesta.agente, richiesta.riferimento_id)


@router.get("/ricontrollo/stima", response_model=StimaRicontrollo)
def stima_ricontrollo(sessione: Sessione, _u: Amministratore, agente: Agente = Agente.DATA_QUALITY_ANAGRAFICHE):
    return _esegui(service.stima_ricontrollo, sessione, agente)


@router.post("/ricontrollo", response_model=StimaRicontrollo, status_code=status.HTTP_202_ACCEPTED)
def ricontrolla_tutti(sessione: Sessione, _u: Amministratore, agente: Agente = Agente.DATA_QUALITY_ANAGRAFICHE):
    return _esegui(service.ricontrolla_tutti, sessione, agente)


@router.get("/tempi-riferimento", response_model=list[TempoRiferimentoInfo])
def tempi_riferimento(sessione: Sessione, _u: Ufficio, categoria: str | None = None):
    return service.tempi_riferimento(sessione, categoria)
