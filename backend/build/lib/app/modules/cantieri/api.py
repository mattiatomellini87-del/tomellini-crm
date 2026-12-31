"""Endpoint HTTP del modulo Cantieri (prefisso /api/cantieri).

Permessi (specifica 06):
- elenco e scheda dei cantieri: tutti i ruoli (il ruolo cantiere vede tutti i cantieri);
- gestione di cantieri, squadre, presenze, diario e scontrini: Ufficio e Amministratore;
- foto e scontrini sono visibili solo a Ufficio e Amministratore;
- l'app dei ragazzi usa solo /api/cantieri/app/... (ruolo cantiere).
"""

import uuid
from datetime import date, datetime
from decimal import Decimal
from typing import Annotated

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, UploadFile, status
from fastapi.responses import FileResponse, Response
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.core.db import get_sessione
from app.core.schemas import Ruolo, UtenteInfo
from app.core.service import ErroreCore, FileTroppoGrande, richiede_ruolo, utente_corrente
from app.modules.cantieri import posa, service
from app.modules.cantieri.schemas import (
    CollegaFoto,
    FotoDaCollegareInfo,
    FaseFoto,
    FotoDaSalvare,
    FotoSalvata,
    AppuntamentoDaNota,
    CantiereApp,
    CollegaDocumento,
    CollegaLavoro,
    CosaMancaDaNota,
    DocumentoCantiere,
    GiornoMancante,
    LavoroManualeDaApp,
    LavoroManualeInfo,
    ModificaPianificazione,
    ModificaSquadra,
    NonLavorato,
    NotaDaFare,
    RisultatoRicerca,
    StatoLavoroManuale,
    TipoNota,
    VisibilitaDocumento,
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
    ConfermaPosa,
    GiorniPosa,
    GiornoLibero,
    InvioPosa,
    PosaInfo,
    RispostaPosa,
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
    except service.ServizioMancante as e:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=str(e)) from e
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


@router.post("/commesse/{com_com_id}/apri-cantiere", response_model=CantiereInfo, status_code=status.HTTP_201_CREATED)
def apri_cantiere_di_commessa(com_com_id: uuid.UUID, sessione: Sessione, _u: Ufficio):
    """Per le commesse nate prima del 28/12/2026: apre il cantiere con i dati della commessa."""
    c = service.apri_cantiere_di_commessa(sessione, com_com_id)
    if c is None:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="La commessa ha già il cantiere o non esiste")
    return c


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


@router.get("/pianificazioni/{pianificazione_id}", response_model=PianificazioneInfo)
def scheda_pianificazione(pianificazione_id: uuid.UUID, sessione: Sessione, _u: Ufficio):
    p = service.get_pianificazione(sessione, pianificazione_id)
    if p is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Uscita non trovata")
    return p


@router.patch("/pianificazioni/{pianificazione_id}", response_model=PianificazioneInfo)
def modifica_pianificazione(pianificazione_id: uuid.UUID, dati: ModificaPianificazione, sessione: Sessione, utente: Ufficio):
    return _esegui(service.modifica_pianificazione, sessione, pianificazione_id, dati, utente.id)


@router.post("/pianificazioni/{pianificazione_id}/annulla", response_model=PianificazioneInfo)
def annulla_pianificazione(pianificazione_id: uuid.UUID, sessione: Sessione, utente: Ufficio):
    """Toglie l'uscita (non si cancella) e annulla l'appuntamento nel Calendario."""
    return _esegui(service.annulla_pianificazione, sessione, pianificazione_id, utente.id)


@router.patch("/squadre/{squadra_id}", response_model=SquadraInfo)
def modifica_squadra(squadra_id: uuid.UUID, dati: ModificaSquadra, sessione: Sessione, utente: Ufficio):
    return _esegui(service.modifica_squadra, sessione, squadra_id, dati, utente.id)


# ---------- Ricerca, ore mancanti, note da fare, lavori non in elenco (ufficio) ----------


@router.get("/cerca", response_model=list[RisultatoRicerca])
def cerca(sessione: Sessione, _u: Ufficio, testo: str, can_can_id: uuid.UUID | None = None):
    return service.cerca(sessione, testo, can_can_id)


@router.get("/ore-mancanti", response_model=list[GiornoMancante])
def ore_mancanti(sessione: Sessione, _u: Ufficio):
    return service.giorni_mancanti(sessione)


@router.get("/note-da-fare", response_model=list[NotaDaFare])
def note_da_fare(sessione: Sessione, _u: Ufficio):
    return service.note_da_fare(sessione)


@router.post("/note/{tipo}/{nota_id}/fatta", status_code=status.HTTP_204_NO_CONTENT)
def nota_fatta(tipo: TipoNota, nota_id: uuid.UUID, sessione: Sessione, utente: Ufficio):
    _esegui(service.segna_nota_fatta, sessione, tipo, nota_id, utente.id)


@router.post("/note/{tipo}/{nota_id}/appuntamento", response_model=NotaDaFare)
def nota_appuntamento(tipo: TipoNota, nota_id: uuid.UUID, dati: AppuntamentoDaNota, sessione: Sessione, utente: Ufficio):
    return _esegui(service.appuntamento_da_nota, sessione, tipo, nota_id, dati, utente.id)


@router.post("/note/{tipo}/{nota_id}/cosa-manca", response_model=NotaDaFare)
def nota_cosa_manca(tipo: TipoNota, nota_id: uuid.UUID, dati: CosaMancaDaNota, sessione: Sessione, utente: Ufficio):
    return _esegui(service.cosa_manca_da_nota, sessione, tipo, nota_id, dati, utente.id)


@router.get("/lavori-manuali", response_model=list[LavoroManualeInfo])
def lavori_manuali(
    sessione: Sessione, _u: Ufficio, stato: StatoLavoroManuale | None = None, dal: date | None = None, al: date | None = None
):
    return service.elenco_lavori_manuali(sessione, None, stato, dal, al)


@router.post("/lavori-manuali/{lavoro_id}/collega", response_model=LavoroManualeInfo)
def collega_lavoro(lavoro_id: uuid.UUID, dati: CollegaLavoro, sessione: Sessione, utente: Ufficio):
    return _esegui(service.collega_lavoro, sessione, lavoro_id, dati, utente.id)


@router.post("/lavori-manuali/{lavoro_id}/a-se", response_model=LavoroManualeInfo)
def lavoro_a_se(lavoro_id: uuid.UUID, sessione: Sessione, utente: Ufficio):
    return _esegui(service.lavoro_a_se, sessione, lavoro_id, utente.id)


@router.post("/lavori-manuali/{lavoro_id}/scarta", response_model=LavoroManualeInfo)
def scarta_lavoro(lavoro_id: uuid.UUID, dati: Scarto, sessione: Sessione, utente: Ufficio):
    return _esegui(service.scarta_lavoro, sessione, lavoro_id, dati.motivo, utente.id)


# ---------- Lavoro da fare e documenti (dalla commessa, tramite Commesse) ----------


@router.get("/cantieri/{cantiere_id}/lavoro")
def lavoro_da_fare(cantiere_id: uuid.UUID, sessione: Sessione, _u: Lettura) -> list[dict]:
    """Preventivo firmato senza prezzi: per Ufficio e Cantiere."""
    return _esegui(service.scheda_lavoro, sessione, cantiere_id)


@router.get("/cantieri/{cantiere_id}/lavoro.pdf")
def lavoro_da_fare_pdf(cantiere_id: uuid.UUID, sessione: Sessione, _u: Lettura):
    pdf = _esegui(service.scheda_lavoro_pdf, sessione, cantiere_id)
    return Response(pdf, media_type="application/pdf", headers={"Content-Disposition": 'inline; filename="scheda-lavoro.pdf"'})


@router.get("/cantieri/{cantiere_id}/documenti", response_model=list[DocumentoCantiere])
def documenti_cantiere(cantiere_id: uuid.UUID, sessione: Sessione, _u: Ufficio):
    return _esegui(service.documenti_cantiere, sessione, cantiere_id)


@router.post("/cantieri/{cantiere_id}/documenti", response_model=DocumentoCantiere, status_code=status.HTTP_201_CREATED)
async def carica_documento(
    cantiere_id: uuid.UUID,
    sessione: Sessione,
    utente: Ufficio,
    categoria: Annotated[str, Form()] = "progetto",
    file: UploadFile = File(...),
):
    contenuto = await file.read()
    return _esegui(
        service.carica_documento_cantiere, sessione, cantiere_id, contenuto, file.filename or "documento", categoria, utente.id
    )


@router.post("/cantieri/{cantiere_id}/documenti/collega", response_model=DocumentoCantiere, status_code=status.HTTP_201_CREATED)
def collega_documento(cantiere_id: uuid.UUID, dati: CollegaDocumento, sessione: Sessione, utente: Ufficio):
    return _esegui(service.collega_documento_cantiere, sessione, cantiere_id, dati.documento_id, dati.categoria, utente.id)


@router.put("/cantieri/{cantiere_id}/documenti/{collegamento_id}/visibile-tecnici", response_model=DocumentoCantiere)
def visibile_tecnici(
    cantiere_id: uuid.UUID, collegamento_id: uuid.UUID, dati: VisibilitaDocumento, sessione: Sessione, utente: Ufficio
):
    return _esegui(service.imposta_visibile_tecnici, sessione, cantiere_id, collegamento_id, dati.visibile, utente.id)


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


@router.post("/scontrini", response_model=ScontrinoInfo, status_code=status.HTTP_201_CREATED)
async def scontrino_da_ufficio(
    sessione: Sessione,
    utente: Ufficio,
    can_can_id: Annotated[uuid.UUID, Form()],
    file: UploadFile = File(...),
):
    contenuto = await file.read()
    return _esegui(
        service.carica_scontrino, sessione, uuid.uuid4(), can_can_id, contenuto, file.filename or "scontrino.jpg",
        file.content_type, utente.id,
    )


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


@router.post("/foto", response_model=FotoSalvata)
async def foto_e_video(
    sessione: Sessione,
    utente: Lettura,
    id: Annotated[uuid.UUID, Form()],
    file: UploadFile = File(...),
    can_can_id: Annotated[uuid.UUID | None, Form()] = None,
    ana_sog_id: Annotated[uuid.UUID | None, Form()] = None,
    fase: Annotated[FaseFoto | None, Form()] = None,
    scattata_il: Annotated[datetime | None, Form()] = None,
    testo: Annotated[str | None, Form()] = None,
    piu_tardi: Annotated[bool, Form()] = False,
    lat: Annotated[Decimal | None, Form()] = None,
    lng: Annotated[Decimal | None, Form()] = None,
):
    """Foto e video dal telefono: ufficio e amministratore scelgono cantiere o cliente; i tecnici solo il cantiere."""
    if utente.ruolo == Ruolo.AGENTE:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Non hai i permessi per caricare foto di cantiere")
    if utente.ruolo == Ruolo.CANTIERE and can_can_id is None:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Scegli il cantiere")
    if utente.ruolo == Ruolo.CANTIERE:  # dei tecnici non si salva mai il luogo (Statuto dei lavoratori)
        piu_tardi, lat, lng = False, None, None
    dati = FotoDaSalvare(
        id=id,
        can_can_id=can_can_id,
        ana_sog_id=ana_sog_id if utente.ruolo != Ruolo.CANTIERE else None,
        fase=fase,
        scattata_il=scattata_il,
        testo=testo,
        piu_tardi=piu_tardi,
        lat=lat if piu_tardi else None,
        lng=lng if piu_tardi else None,
    )
    contenuto = await file.read()
    return _esegui(service.salva_foto, sessione, dati, contenuto, file.filename or "foto.jpg", file.content_type, utente.id)


@router.get("/foto-da-collegare", response_model=list[FotoDaCollegareInfo])
def elenco_foto_da_collegare(sessione: Sessione, _u: Ufficio):
    return service.foto_da_collegare(sessione)


@router.post("/foto-da-collegare/{foto_id}/collega", response_model=FotoDaCollegareInfo)
def collega_foto(foto_id: uuid.UUID, dati: CollegaFoto, sessione: Sessione, utente: Ufficio):
    return _esegui(service.collega_foto, sessione, foto_id, dati, utente.id)


@router.post("/foto-da-collegare/{foto_id}/scarta", response_model=FotoDaCollegareInfo)
def scarta_foto(foto_id: uuid.UUID, sessione: Sessione, utente: Ufficio):
    return _esegui(service.scarta_foto, sessione, foto_id, utente.id)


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


@router.get("/app/oggi", response_model=list[PianificazioneInfo])
def app_uscite_oggi(sessione: Sessione, utente: App, giorno: date | None = None):
    """Dove è pianificato oggi il tecnico, con nota in evidenza e indirizzo."""
    giorno = giorno or date.today()
    return service.uscite_di_persona(sessione, utente.id, giorno, giorno)


@router.get("/app/uscite", response_model=list[PianificazioneInfo])
def app_uscite(sessione: Sessione, utente: App, dal: date, al: date):
    return service.uscite_di_persona(sessione, utente.id, dal, al)


@router.get("/app/ore-mancanti", response_model=list[GiornoMancante])
def app_ore_mancanti(sessione: Sessione, utente: App):
    return service.giorni_mancanti(sessione, utente.id)


@router.post("/app/non-lavorato", response_model=PresenzaInfo)
def app_non_lavorato(dati: NonLavorato, sessione: Sessione, utente: App):
    return _esegui(service.dichiara_non_lavorato, sessione, dati, utente.id)


@router.post("/app/lavori-manuali", response_model=LavoroManualeInfo)
def app_lavoro_manuale(dati: LavoroManualeDaApp, sessione: Sessione, utente: App):
    return _esegui(service.registra_lavoro_manuale, sessione, dati, utente.id)


@router.get("/app/lavori-manuali", response_model=list[LavoroManualeInfo])
def app_miei_lavori(sessione: Sessione, utente: App, dal: date | None = None, al: date | None = None):
    return service.elenco_lavori_manuali(sessione, utente.id, None, dal, al)


@router.get("/app/cantieri/{cantiere_id}/documenti", response_model=list[DocumentoCantiere])
def app_documenti(cantiere_id: uuid.UUID, sessione: Sessione, _u: App):
    """Solo disegni e documenti spuntati "visibile ai tecnici" (il filtro è in Commesse)."""
    return _esegui(service.documenti_cantiere, sessione, cantiere_id, True)


@router.get("/app/cantieri/{cantiere_id}/documenti/{documento_id}/file")
def app_file_documento(cantiere_id: uuid.UUID, documento_id: uuid.UUID, sessione: Sessione, _u: App):
    info, percorso = _esegui(service.file_documento_per_tecnico, sessione, cantiere_id, documento_id)
    if not percorso.exists():
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="File non presente sul volume")
    return FileResponse(percorso, media_type=info.mime, filename=info.nome_originale)


# ---------- Giorno di montaggio (31/12/2026, spec 06 §4.1-quinquies) ----------


@router.get("/posa/da-gestire", response_model=list[PosaInfo])
def posa_da_gestire(sessione: Sessione, _u: Ufficio):
    return posa.da_gestire(sessione)


@router.get("/posa/giorni-liberi", response_model=list[GiornoLibero])
def posa_giorni_liberi(sessione: Sessione, _u: Ufficio, dal: date | None = None, quanti: int = Query(10, ge=1, le=30)):
    return posa.giorni_liberi(sessione, dal, quanti)


@router.get("/cantieri/{cantiere_id}/posa", response_model=PosaInfo)
def posa_del_cantiere(cantiere_id: uuid.UUID, sessione: Sessione, _u: Ufficio):
    return _esegui(posa.posa, sessione, cantiere_id)


@router.post("/cantieri/{cantiere_id}/posa/prepara", response_model=PosaInfo)
def posa_prepara(cantiere_id: uuid.UUID, sessione: Sessione, utente: Ufficio):
    return _esegui(posa.prepara, sessione, cantiere_id, utente.id)


@router.put("/cantieri/{cantiere_id}/posa/giorni", response_model=PosaInfo)
def posa_giorni(cantiere_id: uuid.UUID, dati: GiorniPosa, sessione: Sessione, utente: Ufficio):
    return _esegui(posa.cambia_giorni, sessione, cantiere_id, dati, utente.id)


@router.post("/cantieri/{cantiere_id}/posa/invia", response_model=PosaInfo)
def posa_invia(cantiere_id: uuid.UUID, dati: InvioPosa, sessione: Sessione, utente: Ufficio):
    return _esegui(posa.invia_richiesta, sessione, cantiere_id, dati.testo, utente.id)


@router.post("/cantieri/{cantiere_id}/posa/promemoria", response_model=PosaInfo)
def posa_promemoria(cantiere_id: uuid.UUID, dati: InvioPosa, sessione: Sessione, utente: Ufficio):
    return _esegui(posa.invia_promemoria, sessione, cantiere_id, dati.testo, utente.id)


@router.post("/cantieri/{cantiere_id}/posa/risposta", response_model=PosaInfo)
def posa_risposta(cantiere_id: uuid.UUID, dati: RispostaPosa, sessione: Sessione, utente: Ufficio):
    return _esegui(posa.registra_risposta, sessione, cantiere_id, dati.risposta, utente.id)


@router.post("/cantieri/{cantiere_id}/posa/conferma", response_model=PosaInfo)
def posa_conferma(cantiere_id: uuid.UUID, dati: ConfermaPosa, sessione: Sessione, utente: Ufficio):
    return _esegui(posa.conferma, sessione, cantiere_id, dati, utente.id)
