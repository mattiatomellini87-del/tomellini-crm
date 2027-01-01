"""Endpoint HTTP del modulo Anagrafiche (prefisso /api/anagrafiche).

Permessi (specifica 01, sezione 10): Amministratore, Ufficio e Agente vedono tutti i soggetti per intero.
Il ruolo Cantiere usa solo gli endpoint /cantiere/..., con la scheda ridotta (nome, telefoni,
referenti e foto; niente indirizzi del cliente); gli altri endpoint di lettura gli rispondono 403.
Possono modificare Amministratore, Ufficio e Agente; l'import da Excel è riservato a Amministratore e Ufficio.
"""

import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, UploadFile, status
from sqlalchemy.orm import Session

from app.core.db import get_sessione
from app.core.schemas import DocumentoInfo, Ruolo, UtenteInfo
from app.core.service import ErroreCore, FileTroppoGrande, ServizioNonDisponibile, richiede_ruolo, utente_corrente
from app.modules.anagrafiche import service
from app.modules.anagrafiche.schemas import (
    Abbinamento,
    Canale,
    ClienteConCoordinate,
    ContattoInfo,
    ConteggiViste,
    ConversazioneInfo,
    DatiAppuntamento,
    DatiIndirizzo,
    DatiMessaggi,
    DatiRecapito,
    DatiReferente,
    DatiSoggetto,
    DatiValidazione,
    FiltriConversazioni,
    FiltriSoggetti,
    FiltriSoggettiCantiere,
    FiltriTimeline,
    FotoSoggetto,
    FinestraWhatsApp,
    IndirizzoInfo,
    ModificaSoggetto,
    NuovaEmail,
    NuovaRisposta,
    NuovoContatto,
    PossibileDuplicato,
    RecapitoInfo,
    ReferenteInfo,
    RisultatoImport,
    SoggettoCantiere,
    SoggettoCantiereDettaglio,
    SoggettoDettaglio,
    SoggettoInfo,
    WhatsAppDaApp,
)

router = APIRouter(prefix="/api/anagrafiche", tags=["anagrafiche"])

Sessione = Annotated[Session, Depends(get_sessione)]
Lettura = Annotated[UtenteInfo, Depends(richiede_ruolo(Ruolo.UFFICIO, Ruolo.AGENTE))]
LetturaRidotta = Annotated[UtenteInfo, Depends(utente_corrente)]  # tutti i ruoli, Cantiere compreso
Scrittura = Annotated[UtenteInfo, Depends(richiede_ruolo(Ruolo.UFFICIO, Ruolo.AGENTE))]
Import = Annotated[UtenteInfo, Depends(richiede_ruolo(Ruolo.UFFICIO))]
SoloUfficio = Import  # Ufficio e Amministratore


def _esegui(funzione, *args, **kwargs):
    """Traduce gli errori del service in risposte HTTP."""
    try:
        return funzione(*args, **kwargs)
    except service.NonTrovato as e:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(e)) from e
    except FileTroppoGrande as e:
        raise HTTPException(status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE, detail=str(e)) from e
    except ServizioNonDisponibile as e:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=str(e)) from e
    except (service.ErroreAnagrafiche, ErroreCore) as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e)) from e


def _dettaglio(sessione: Session, soggetto_id: uuid.UUID) -> SoggettoDettaglio:
    s = service.get_soggetto(sessione, soggetto_id)
    if s is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Soggetto non trovato")
    return s


# ---------- Soggetti ----------


@router.get("/soggetti", response_model=list[SoggettoInfo])
def elenco_soggetti(sessione: Sessione, _u: Lettura, filtri: Annotated[FiltriSoggetti, Query()]):
    return service.cerca_soggetti(sessione, filtri)


@router.post("/soggetti", response_model=SoggettoDettaglio, status_code=status.HTTP_201_CREATED)
def nuovo_soggetto(dati: DatiSoggetto, sessione: Sessione, utente: Scrittura):
    s = _esegui(service.crea_soggetto, sessione, dati, utente.id)
    return _dettaglio(sessione, s.id)


@router.get("/soggetti/{soggetto_id}", response_model=SoggettoDettaglio)
def scheda_soggetto(soggetto_id: uuid.UUID, sessione: Sessione, _u: Lettura):
    return _dettaglio(sessione, soggetto_id)


@router.patch("/soggetti/{soggetto_id}", response_model=SoggettoDettaglio)
def cambia_soggetto(soggetto_id: uuid.UUID, modifica: ModificaSoggetto, sessione: Sessione, utente: Scrittura):
    _esegui(service.modifica_soggetto, sessione, soggetto_id, modifica, utente.id)
    return _dettaglio(sessione, soggetto_id)


@router.post("/soggetti/{soggetto_id}/archivia", response_model=SoggettoInfo)
def archivia(soggetto_id: uuid.UUID, sessione: Sessione, utente: Scrittura):
    return _esegui(service.archivia_soggetto, sessione, soggetto_id, utente.id)


@router.post("/soggetti/{soggetto_id}/ripristina", response_model=SoggettoInfo)
def ripristina(soggetto_id: uuid.UUID, sessione: Sessione, utente: Scrittura):
    return _esegui(service.ripristina_soggetto, sessione, soggetto_id, utente.id)


# ---------- Validazione dei dati ----------


@router.post("/soggetti/{soggetto_id}/validazione", response_model=SoggettoInfo)
def validazione(soggetto_id: uuid.UUID, dati: DatiValidazione, sessione: Sessione, utente: Scrittura):
    """L'operatore imposta lo stato di validazione a mano."""
    return _esegui(service.imposta_validazione, sessione, soggetto_id, dati, utente.id)


@router.post("/soggetti/{soggetto_id}/messaggi", response_model=SoggettoInfo)
def messaggi(soggetto_id: uuid.UUID, dati: DatiMessaggi, sessione: Sessione, utente: Scrittura):
    """Consenso e stop ai messaggi automatici (solo clienti privati)."""
    return _esegui(service.imposta_messaggi, sessione, soggetto_id, dati.consenso, dati.stop, utente.id)


@router.get("/soggetti/{soggetto_id}/possibili-duplicati", response_model=list[PossibileDuplicato])
def possibili_duplicati(soggetto_id: uuid.UUID, sessione: Sessione, _u: Lettura):
    return _esegui(service.cerca_possibili_duplicati, sessione, soggetto_id)


# ---------- Referenti, indirizzi, recapiti ----------


@router.post("/soggetti/{soggetto_id}/referenti", response_model=ReferenteInfo, status_code=201)
def nuovo_referente(soggetto_id: uuid.UUID, dati: DatiReferente, sessione: Sessione, utente: Scrittura):
    return _esegui(service.aggiungi_referente, sessione, soggetto_id, dati, utente.id)


@router.put("/referenti/{referente_id}", response_model=ReferenteInfo)
def cambia_referente(referente_id: uuid.UUID, dati: DatiReferente, sessione: Sessione, utente: Scrittura):
    return _esegui(service.modifica_referente, sessione, referente_id, dati, utente.id)


@router.post("/soggetti/{soggetto_id}/indirizzi", response_model=IndirizzoInfo, status_code=201)
def nuovo_indirizzo(soggetto_id: uuid.UUID, dati: DatiIndirizzo, sessione: Sessione, utente: Scrittura):
    return _esegui(service.aggiungi_indirizzo, sessione, soggetto_id, dati, utente.id)


@router.put("/indirizzi/{indirizzo_id}", response_model=IndirizzoInfo)
def cambia_indirizzo(indirizzo_id: uuid.UUID, dati: DatiIndirizzo, sessione: Sessione, utente: Scrittura):
    return _esegui(service.modifica_indirizzo, sessione, indirizzo_id, dati, utente.id)


@router.post("/soggetti/{soggetto_id}/recapiti", response_model=RecapitoInfo, status_code=201)
def nuovo_recapito(soggetto_id: uuid.UUID, dati: DatiRecapito, sessione: Sessione, utente: Scrittura):
    return _esegui(service.aggiungi_recapito, sessione, soggetto_id, dati, utente.id)


@router.put("/recapiti/{recapito_id}", response_model=RecapitoInfo)
def cambia_recapito(recapito_id: uuid.UUID, dati: DatiRecapito, sessione: Sessione, utente: Scrittura):
    return _esegui(service.modifica_recapito, sessione, recapito_id, dati, utente.id)


# ---------- Timeline e contatti ----------


@router.get("/soggetti/{soggetto_id}/timeline", response_model=list[ContattoInfo])
def timeline(soggetto_id: uuid.UUID, sessione: Sessione, _u: Lettura, filtri: Annotated[FiltriTimeline, Query()]):
    return _esegui(service.timeline, sessione, soggetto_id, filtri)


@router.get("/conversazioni", response_model=list[ConversazioneInfo])
def conversazioni(sessione: Sessione, _u: Lettura, filtri: Annotated[FiltriConversazioni, Query()]):
    return service.conversazioni(sessione, filtri)


@router.get("/viste", response_model=ConteggiViste)
def viste(sessione: Sessione, _u: Lettura):
    return service.conteggi_viste(sessione)


@router.post("/contatti", response_model=ContattoInfo, status_code=201)
def nuovo_contatto(dati: NuovoContatto, sessione: Sessione, utente: Scrittura):
    """Inserimento manuale di una telefonata, una nota o un altro contatto. L'operatore è chi lo inserisce."""
    if dati.canale == Canale.CANTIERE:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Le voci di cantiere arrivano da Cantieri")
    if dati.operatore_id is None:
        dati = dati.model_copy(update={"operatore_id": utente.id})
    return _esegui(service.registra_contatto, sessione, dati, utente.id)


@router.get("/contatti/da-abbinare", response_model=list[ContattoInfo])
def da_abbinare(
    sessione: Sessione,
    _u: Lettura,
    limite: Annotated[int, Query(ge=1, le=1000)] = 100,
    salta: Annotated[int, Query(ge=0)] = 0,
):
    return service.coda_da_abbinare(sessione, limite, salta)


@router.get("/contatti/{contatto_id}", response_model=ContattoInfo)
def contatto(contatto_id: uuid.UUID, sessione: Sessione, _u: Lettura):
    c = service.get_contatto(sessione, contatto_id)
    if c is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Contatto non trovato")
    return c


@router.post("/contatti/{contatto_id}/abbina", response_model=ContattoInfo)
def abbina(contatto_id: uuid.UUID, abbinamento: Abbinamento, sessione: Sessione, utente: Scrittura):
    return _esegui(service.abbina_contatto, sessione, contatto_id, abbinamento, utente.id)


@router.post("/contatti/{contatto_id}/appuntamento", response_model=ContattoInfo)
def appuntamento(contatto_id: uuid.UUID, dati: DatiAppuntamento, sessione: Sessione, utente: Scrittura):
    return _esegui(service.fissa_appuntamento, sessione, contatto_id, dati, utente.id)


@router.post("/contatti/{contatto_id}/allegati", response_model=ContattoInfo, status_code=201)
def allega(contatto_id: uuid.UUID, sessione: Sessione, utente: Scrittura, file: UploadFile = File(...)):
    return _esegui(service.allega_documento, sessione, contatto_id, file.file, file.filename or "file", utente.id)


# ---------- Risposte WhatsApp ----------


@router.get("/whatsapp/finestre", response_model=list[FinestraWhatsApp])
def finestre_whatsapp(
    sessione: Sessione, _u: Lettura, soggetto_id: uuid.UUID | None = None, numero: str | None = None
):
    return _esegui(service.finestre_whatsapp, sessione, soggetto_id, numero)


@router.post("/whatsapp/risposte", status_code=status.HTTP_202_ACCEPTED)
def rispondi(
    sessione: Sessione,
    utente: Scrittura,
    numero: Annotated[str, Form()],
    chiave: Annotated[str, Form(min_length=8, max_length=100)],
    testo: Annotated[str, Form()] = "",
    soggetto_id: Annotated[uuid.UUID | None, Form()] = None,
    file: Annotated[UploadFile | None, File()] = None,
) -> dict:
    """Invia al cliente il messaggio scritto da chi ha premuto Invia. Parte entro pochi secondi."""
    dati = NuovaRisposta(numero=numero, testo=testo, soggetto_id=soggetto_id, chiave=chiave)
    richiesta = _esegui(
        service.prepara_risposta, sessione, dati, utente.id, file.file if file else None, file.filename if file else None
    )
    sessione.commit()  # l'allegato deve essere già salvato quando parte la coda
    return {"invio_id": _esegui(service.invia_risposta, richiesta)}


@router.post("/email", status_code=status.HTTP_202_ACCEPTED)
def scrivi_email(
    sessione: Sessione,
    utente: Scrittura,
    soggetto_id: Annotated[uuid.UUID, Form()],
    destinatario: Annotated[str, Form()],
    chiave: Annotated[str, Form(min_length=8, max_length=100)],
    oggetto: Annotated[str, Form()] = "",
    testo: Annotated[str, Form()] = "",
    file: Annotated[UploadFile | None, File()] = None,
) -> dict:
    """Email al cliente scritta da chi preme Invia; parte dal CRM e resta nella conversazione."""
    dati = NuovaEmail(soggetto_id=soggetto_id, destinatario=destinatario, oggetto=oggetto, testo=testo, chiave=chiave)
    richiesta = _esegui(
        service.prepara_email, sessione, dati, utente.id, file.file if file else None, file.filename if file else None
    )
    sessione.commit()
    return {"invio_id": _esegui(service.invia_risposta, richiesta)}


@router.post("/soggetti/{soggetto_id}/whatsapp-da-app", response_model=ContattoInfo, status_code=status.HTTP_201_CREATED)
def whatsapp_da_app(soggetto_id: uuid.UUID, dati: WhatsAppDaApp, sessione: Sessione, utente: Scrittura):
    """Salva un WhatsApp mandato dall'app del telefono (fuori dalle 24 ore)."""
    return _esegui(service.registra_whatsapp_da_app, sessione, soggetto_id, dati, utente.id)


# ---------- Documenti del soggetto ----------


@router.get("/soggetti/{soggetto_id}/documenti", response_model=list[DocumentoInfo])
def documenti_soggetto(soggetto_id: uuid.UUID, sessione: Sessione, _u: Lettura):
    return _esegui(service.documenti_soggetto, sessione, soggetto_id)


@router.post("/soggetti/{soggetto_id}/documenti", response_model=DocumentoInfo, status_code=201)
def carica_documento(soggetto_id: uuid.UUID, sessione: Sessione, utente: Scrittura, file: UploadFile = File(...)):
    return _esegui(
        service.salva_documento_soggetto, sessione, soggetto_id, file.file, file.filename or "file", utente.id
    )


# ---------- Scheda ridotta (tutti i ruoli; è l'unica vista del ruolo Cantiere) ----------


@router.get("/cantiere/soggetti", response_model=list[SoggettoCantiere])
def elenco_cantiere(sessione: Sessione, _u: LetturaRidotta, filtri: Annotated[FiltriSoggettiCantiere, Query()]):
    return service.cerca_soggetti_cantiere(sessione, filtri)


@router.get("/cantiere/soggetti/{soggetto_id}", response_model=SoggettoCantiereDettaglio)
def scheda_cantiere(soggetto_id: uuid.UUID, sessione: Sessione, _u: LetturaRidotta):
    s = service.scheda_cantiere(sessione, soggetto_id)
    if s is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Soggetto non trovato")
    return s


@router.get("/cantiere/soggetti/{soggetto_id}/foto", response_model=list[DocumentoInfo])
def foto_cantiere(soggetto_id: uuid.UUID, sessione: Sessione, _u: LetturaRidotta):
    return _esegui(service.foto_soggetto, sessione, soggetto_id)


# ---------- Foto e video del soggetto, clienti vicini ----------


@router.get("/soggetti/{soggetto_id}/foto", response_model=list[FotoSoggetto])
def foto_e_video(soggetto_id: uuid.UUID, sessione: Sessione, _u: Lettura):
    """Tutte le foto e i video del soggetto con la provenienza (uso interno, mai al cliente)."""
    return _esegui(service.foto_e_video_soggetto, sessione, soggetto_id)


@router.get("/clienti-con-coordinate", response_model=list[ClienteConCoordinate])
def clienti_con_coordinate(sessione: Sessione, _u: SoloUfficio):
    """Indirizzi con coordinate dei soggetti attivi, per il cliente vicino sul telefono. Solo Ufficio e Amministratore."""
    return service.clienti_con_coordinate(sessione)


# ---------- Import da Excel ----------


@router.post("/importa-excel", response_model=RisultatoImport)
def importa_excel(sessione: Sessione, utente: Import, file: UploadFile = File(...)):
    contenuto = file.file.read()
    return _esegui(service.importa_excel, sessione, contenuto, file.filename or "import.xlsx", utente.id)
