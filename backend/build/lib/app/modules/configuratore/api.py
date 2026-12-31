"""Endpoint HTTP del modulo Configuratore (prefisso /api/configuratore).

Permessi (specifica 03, decisione del 06/12/2026): solo Ufficio e Amministratore. Agente e Cantiere non accedono.
Dal 09/12/2026 (Allegato H) listini, materiali e validazione dei fuori standard sono solo dell'Amministratore.
Dal 29/12/2026 (Allegato AE) anche l'elenco delle configurazioni, gli articoli e le varianti: l'Ufficio configura solo da un preventivo.
Gli altri moduli (es. Preventivi) non passano dalle API: usano le funzioni di service.py.
"""

import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, Response, UploadFile, status
from sqlalchemy.orm import Session

from app.core.db import get_sessione
from app.core.schemas import Ruolo, UtenteInfo
from app.core.service import richiede_ruolo
from app.modules.configuratore import service
from app.modules.configuratore.schemas import (
    AnteprimaConfigurazione,
    ArticoloDettaglio,
    ArticoloInfo,
    CopiaArticolo,
    DatiArticolo,
    FiltriArticoli,
    ArticoloDelGruppo,
    DatiVariante,
    FiltriVarianti,
    GruppoVarianti,
    NuovaVariante,
    NuovoArticolo,
    NuovoPrezzoVariante,
    VarianteDettaglio,
    VarianteListino,
    NuovoPrezzo,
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
    DatiScheda,
    NonServe,
    SchedaTecnicaInfo,
    StatoArticolo,
    VoceSchedabile,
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


# ---------- Articoli (Allegato R): solo Amministratore, anche in lettura (Mattia, 29/12/2026) ----------


@router.get("/articoli", response_model=list[ArticoloInfo])
def articoli(sessione: Sessione, _u: Amministratore, filtri: Annotated[FiltriArticoli, Query()]):
    return service.elenca_articoli(sessione, filtri)


@router.get("/articoli/{cfg_prd_id}", response_model=ArticoloDettaglio)
def articolo(cfg_prd_id: uuid.UUID, sessione: Sessione, _u: Amministratore):
    return _trovato(service.get_articolo(sessione, cfg_prd_id), "Articolo non trovato")


@router.post("/articoli", response_model=ArticoloDettaglio, status_code=status.HTTP_201_CREATED)
def crea_articolo(dati: NuovoArticolo, sessione: Sessione, utente: Amministratore):
    return _esegui(service.crea_articolo, sessione, dati, utente.id)


@router.put("/articoli/{cfg_prd_id}", response_model=ArticoloDettaglio)
def modifica_articolo(cfg_prd_id: uuid.UUID, dati: DatiArticolo, sessione: Sessione, utente: Amministratore):
    return _esegui(service.modifica_articolo, sessione, cfg_prd_id, dati, utente.id)


@router.post("/articoli/{cfg_prd_id}/duplica", response_model=ArticoloDettaglio, status_code=status.HTTP_201_CREATED)
def duplica_articolo(cfg_prd_id: uuid.UUID, dati: CopiaArticolo, sessione: Sessione, utente: Amministratore):
    return _esegui(service.duplica_articolo, sessione, cfg_prd_id, dati, utente.id)


@router.post("/articoli/{cfg_prd_id}/archivia", response_model=ArticoloDettaglio)
def archivia_articolo(cfg_prd_id: uuid.UUID, sessione: Sessione, utente: Amministratore):
    return _esegui(service.archivia_articolo, sessione, cfg_prd_id, utente.id)


@router.post("/articoli/{cfg_prd_id}/ripristina", response_model=ArticoloDettaglio)
def ripristina_articolo(cfg_prd_id: uuid.UUID, sessione: Sessione, utente: Amministratore):
    return _esegui(service.ripristina_articolo, sessione, cfg_prd_id, utente.id)


@router.post("/articoli/{cfg_prd_id}/prezzi", response_model=ArticoloDettaglio, status_code=status.HTTP_201_CREATED)
def nuovo_prezzo(cfg_prd_id: uuid.UUID, dati: NuovoPrezzo, sessione: Sessione, utente: Amministratore):
    """Il prezzo vecchio resta: si aggiunge una riga con la data da cui vale."""
    return _esegui(service.nuovo_prezzo_articolo, sessione, cfg_prd_id, dati, utente.id)


# ---------- Varianti dei serramenti nell'elenco Articoli (Allegato AC) ----------


@router.get("/varianti/gruppi", response_model=list[GruppoVarianti])
def gruppi_varianti(sessione: Sessione, _u: Amministratore):
    return service.gruppi_varianti(sessione)


@router.get("/varianti/gruppi/{gruppo}/articoli", response_model=list[ArticoloDelGruppo])
def articoli_del_gruppo(gruppo: str, sessione: Sessione, _u: Amministratore):
    """Articoli che hanno il gruppo di varianti: dove aggiungere una variante nuova (AC.5)."""
    return _esegui(service.articoli_del_gruppo, sessione, gruppo)


@router.get("/varianti", response_model=list[VarianteListino])
def varianti(sessione: Sessione, _u: Amministratore, filtri: Annotated[FiltriVarianti, Query()]):
    return _esegui(service.elenca_varianti, sessione, filtri)


@router.get("/varianti/{gruppo}/{codice}", response_model=VarianteDettaglio)
def variante(gruppo: str, codice: str, sessione: Sessione, _u: Amministratore):
    return _trovato(_esegui(service.get_variante, sessione, gruppo, codice), "Variante non trovata")


@router.post("/varianti/{gruppo}/{codice}/prezzi", response_model=VarianteDettaglio, status_code=status.HTTP_201_CREATED)
def nuovo_prezzo_variante(gruppo: str, codice: str, dati: NuovoPrezzoVariante, sessione: Sessione, utente: Amministratore):
    """Il prezzo nuovo vale in tutti gli articoli che usano la variante; i prezzi vecchi restano."""
    return _esegui(service.nuovo_prezzo_variante, sessione, gruppo, codice, dati, utente.id)


@router.post("/varianti/{gruppo}", response_model=VarianteDettaglio, status_code=status.HTTP_201_CREATED)
def crea_variante(gruppo: str, dati: NuovaVariante, sessione: Sessione, utente: Amministratore):
    """Variante nuova (es. un profilo) negli articoli scelti, con il suo prezzo (AC.5)."""
    return _esegui(service.crea_variante, sessione, gruppo, dati, utente.id)


@router.put("/varianti/{gruppo}/{codice}", response_model=VarianteDettaglio)
def modifica_variante(gruppo: str, codice: str, dati: DatiVariante, sessione: Sessione, utente: Amministratore):
    """Nome, descrizione, dati Uw e colore in tutti gli articoli che usano la variante (AC.5)."""
    return _esegui(service.modifica_variante, sessione, gruppo, codice, dati, utente.id)


@router.post("/varianti/{gruppo}/{codice}/archivia", response_model=VarianteDettaglio)
def archivia_variante(gruppo: str, codice: str, sessione: Sessione, utente: Amministratore):
    return _esegui(service.archivia_variante, sessione, gruppo, codice, utente.id)


@router.post("/varianti/{gruppo}/{codice}/ripristina", response_model=VarianteDettaglio)
def ripristina_variante(gruppo: str, codice: str, sessione: Sessione, utente: Amministratore):
    return _esegui(service.ripristina_variante, sessione, gruppo, codice, utente.id)


# ---------- Schede tecniche dei materiali (Allegato AF): solo Amministratore ----------


@router.get("/schede-tecniche", response_model=list[SchedaTecnicaInfo])
def schede_tecniche(sessione: Sessione, _u: Amministratore, stato: StatoArticolo = StatoArticolo.ATTIVO):
    return service.elenca_schede_tecniche(sessione, stato.value)


@router.get("/schede-tecniche/voci", response_model=list[VoceSchedabile])
def voci_schede_tecniche(sessione: Sessione, _u: Amministratore):
    return service.voci_schedabili(sessione)


@router.post("/schede-tecniche/voci/non-serve", status_code=status.HTTP_204_NO_CONTENT)
def scheda_non_serve(dati: NonServe, sessione: Sessione, utente: Amministratore):
    _esegui(service.segna_non_serve, sessione, dati, utente.id)


@router.post("/schede-tecniche", response_model=SchedaTecnicaInfo, status_code=status.HTTP_201_CREATED)
def crea_scheda_tecnica(sessione: Sessione, utente: Amministratore, titolo: Annotated[str, Form()], file: UploadFile = File(...)):
    return _esegui(service.crea_scheda_tecnica, sessione, titolo, file.file, file.filename or "scheda.pdf", utente.id)


@router.put("/schede-tecniche/{cfg_sch_id}", response_model=SchedaTecnicaInfo)
def modifica_scheda_tecnica(cfg_sch_id: uuid.UUID, dati: DatiScheda, sessione: Sessione, utente: Amministratore):
    return _esegui(service.modifica_scheda_tecnica, sessione, cfg_sch_id, dati, utente.id)


@router.post("/schede-tecniche/{cfg_sch_id}/pdf", response_model=SchedaTecnicaInfo)
def sostituisci_pdf_scheda(cfg_sch_id: uuid.UUID, sessione: Sessione, utente: Amministratore, file: UploadFile = File(...)):
    return _esegui(service.sostituisci_pdf_scheda, sessione, cfg_sch_id, file.file, file.filename or "scheda.pdf", utente.id)


@router.post("/schede-tecniche/{cfg_sch_id}/archivia", response_model=SchedaTecnicaInfo)
def archivia_scheda_tecnica(cfg_sch_id: uuid.UUID, sessione: Sessione, utente: Amministratore):
    return _esegui(service.archivia_scheda_tecnica, sessione, cfg_sch_id, utente.id)


@router.post("/schede-tecniche/{cfg_sch_id}/ripristina", response_model=SchedaTecnicaInfo)
def ripristina_scheda_tecnica(cfg_sch_id: uuid.UUID, sessione: Sessione, utente: Amministratore):
    return _esegui(service.ripristina_scheda_tecnica, sessione, cfg_sch_id, utente.id)


# ---------- Configurazioni ----------


@router.post("/anteprima", response_model=AnteprimaConfigurazione)
def anteprima(dati: DatiConfigurazione, sessione: Sessione, _u: Ufficio):
    """Controllo delle regole e prezzo mentre si configura, senza salvare."""
    return _esegui(service.anteprima, sessione, dati)


@router.get("/configurazioni", response_model=list[ConfigurazionePrezzata])
def elenco(sessione: Sessione, _u: Amministratore, filtri: Annotated[FiltriConfigurazioni, Query()]):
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
