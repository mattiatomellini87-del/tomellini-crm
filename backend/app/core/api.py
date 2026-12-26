"""Endpoint HTTP del Core: login, utenti, documenti, calendario."""

import uuid
from datetime import datetime

from fastapi import APIRouter, Depends, File, Form, HTTPException, Request, Response, UploadFile, status
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

from app.core.db import get_sessione
from app.core.schemas import (
    AppuntamentoInfo,
    Credenziali,
    DocumentoInfo,
    DocumentoPerBackup,
    ModificaAppuntamento,
    NuovoAppuntamento,
    NuovoUtente,
    Ruolo,
    Token,
    UtenteInfo,
)
from app.core.service import (
    ErroreCore,
    FileTroppoGrande,
    calendario,
    crea_utente,
    documenti,
    elenco_utenti,
    imposta_attivo,
    login,
    richiede_ruolo,
    utente_corrente,
)

router = APIRouter(prefix="/api/core", tags=["core"])

solo_amministratore = richiede_ruolo(Ruolo.AMMINISTRATORE)


def _errore(e: ErroreCore) -> HTTPException:
    return HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))


# ---------- Login e utenti ----------


@router.post("/login", response_model=Token)
def accedi(credenziali: Credenziali, sessione: Session = Depends(get_sessione)) -> Token:
    token = login(sessione, credenziali.email, credenziali.password)
    if token is None:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Email o password errate")
    return token


@router.get("/me", response_model=UtenteInfo)
def io(utente: UtenteInfo = Depends(utente_corrente)) -> UtenteInfo:
    return utente


@router.get("/utenti", response_model=list[UtenteInfo])
def utenti(
    _: UtenteInfo = Depends(utente_corrente), sessione: Session = Depends(get_sessione)
) -> list[UtenteInfo]:
    return elenco_utenti(sessione)


@router.post("/utenti", response_model=UtenteInfo, status_code=status.HTTP_201_CREATED)
def nuovo_utente(
    dati: NuovoUtente,
    admin: UtenteInfo = Depends(solo_amministratore),
    sessione: Session = Depends(get_sessione),
) -> UtenteInfo:
    try:
        return crea_utente(sessione, dati, admin.id)
    except ErroreCore as e:
        raise _errore(e) from e


@router.post("/utenti/{utente_id}/disattiva", response_model=UtenteInfo)
def disattiva_utente(
    utente_id: uuid.UUID,
    admin: UtenteInfo = Depends(solo_amministratore),
    sessione: Session = Depends(get_sessione),
) -> UtenteInfo:
    if utente_id == admin.id:
        raise HTTPException(status_code=400, detail="Non puoi disattivare te stesso")
    try:
        return imposta_attivo(sessione, utente_id, False, admin.id)
    except ErroreCore as e:
        raise _errore(e) from e


@router.post("/utenti/{utente_id}/riattiva", response_model=UtenteInfo)
def riattiva_utente(
    utente_id: uuid.UUID,
    admin: UtenteInfo = Depends(solo_amministratore),
    sessione: Session = Depends(get_sessione),
) -> UtenteInfo:
    try:
        return imposta_attivo(sessione, utente_id, True, admin.id)
    except ErroreCore as e:
        raise _errore(e) from e


# ---------- Documenti ----------


@router.post("/documenti", response_model=DocumentoInfo, status_code=status.HTTP_201_CREATED)
def carica_documento(
    file: UploadFile = File(...),
    modulo: str = Form(...),
    riferimento_id: uuid.UUID | None = Form(None),
    utente: UtenteInfo = Depends(utente_corrente),
    sessione: Session = Depends(get_sessione),
) -> DocumentoInfo:
    try:
        documento_id = documenti.salva(
            sessione, file.file, modulo, file.filename or "file", riferimento_id, utente.id,
            file.content_type,
        )
    except FileTroppoGrande as e:
        raise HTTPException(status_code=status.HTTP_413_CONTENT_TOO_LARGE, detail=str(e)) from e
    except ErroreCore as e:
        raise _errore(e) from e
    return documenti.get(sessione, documento_id)


def _controlla_visibile(sessione: Session, info: DocumentoInfo, utente: UtenteInfo) -> None:
    # Il ruolo Cantiere apre solo i file che il modulo proprietario gli concede.
    if not documenti.visibile_a(sessione, info, utente):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Permesso negato")


@router.get("/documenti/{documento_id}", response_model=DocumentoInfo)
def info_documento(
    documento_id: uuid.UUID,
    utente: UtenteInfo = Depends(utente_corrente),
    sessione: Session = Depends(get_sessione),
) -> DocumentoInfo:
    info = documenti.get(sessione, documento_id)
    if info is None:
        raise HTTPException(status_code=404, detail="Documento non trovato")
    _controlla_visibile(sessione, info, utente)
    return info


@router.get("/documenti/{documento_id}/file")
def scarica_documento(
    documento_id: uuid.UUID,
    utente: UtenteInfo = Depends(utente_corrente),
    sessione: Session = Depends(get_sessione),
) -> FileResponse:
    trovato = documenti.scarica(sessione, documento_id)
    if trovato is None:
        raise HTTPException(status_code=404, detail="Documento non trovato")
    info, percorso = trovato
    _controlla_visibile(sessione, info, utente)
    if not percorso.exists():
        raise HTTPException(status_code=404, detail="File non presente sul volume")
    return FileResponse(percorso, media_type=info.mime, filename=info.nome_originale)


# ---------- Calendario ----------


def _controlla_modifica(sessione: Session, appuntamento_id: uuid.UUID, utente: UtenteInfo) -> None:
    a = calendario.get_evento(sessione, appuntamento_id)
    if a is None:
        raise HTTPException(status_code=404, detail="Appuntamento non trovato")
    if not calendario.puo_modificare(a, utente):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Permesso negato")


@router.get("/calendario", response_model=list[AppuntamentoInfo])
def mio_calendario(
    dal: datetime,
    al: datetime,
    utente: UtenteInfo = Depends(utente_corrente),
    sessione: Session = Depends(get_sessione),
) -> list[AppuntamentoInfo]:
    return calendario.eventi_utente(sessione, utente.id, dal, al)


@router.post("/calendario", response_model=AppuntamentoInfo, status_code=status.HTTP_201_CREATED)
def nuovo_appuntamento(
    dati: NuovoAppuntamento,
    utente: UtenteInfo = Depends(utente_corrente),
    sessione: Session = Depends(get_sessione),
) -> AppuntamentoInfo:
    if not calendario.puo_creare(utente):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Permesso negato")
    try:
        appuntamento_id = calendario.crea_evento(sessione, **dati.model_dump(), utente_id=utente.id)
    except ErroreCore as e:
        raise _errore(e) from e
    return calendario.get_evento(sessione, appuntamento_id)


@router.patch("/calendario/{appuntamento_id}", response_model=AppuntamentoInfo)
def modifica_appuntamento(
    appuntamento_id: uuid.UUID,
    modifiche: ModificaAppuntamento,
    utente: UtenteInfo = Depends(utente_corrente),
    sessione: Session = Depends(get_sessione),
) -> AppuntamentoInfo:
    _controlla_modifica(sessione, appuntamento_id, utente)
    try:
        return calendario.modifica_evento(sessione, appuntamento_id, modifiche, utente.id)
    except ErroreCore as e:
        raise _errore(e) from e


@router.post("/calendario/{appuntamento_id}/annulla", status_code=status.HTTP_204_NO_CONTENT)
def annulla_appuntamento(
    appuntamento_id: uuid.UUID,
    utente: UtenteInfo = Depends(utente_corrente),
    sessione: Session = Depends(get_sessione),
) -> None:
    _controlla_modifica(sessione, appuntamento_id, utente)
    try:
        calendario.annulla_evento(sessione, appuntamento_id, utente.id)
    except ErroreCore as e:
        raise _errore(e) from e


@router.get("/calendario/link")
def link_calendario(
    request: Request,
    utente: UtenteInfo = Depends(utente_corrente),
    sessione: Session = Depends(get_sessione),
) -> dict:
    """Link personale da aggiungere al calendario del telefono o di Outlook (sola lettura)."""
    token = calendario.link_personale(sessione, utente.id)
    return {"url": str(request.url_for("calendario_ics", token=token))}


@router.post("/calendario/link/rigenera")
def rigenera_link_calendario(
    request: Request,
    utente: UtenteInfo = Depends(utente_corrente),
    sessione: Session = Depends(get_sessione),
) -> dict:
    """Crea un nuovo link: quello vecchio smette di funzionare."""
    token = calendario.rigenera_link(sessione, utente.id)
    return {"url": str(request.url_for("calendario_ics", token=token))}


@router.get("/calendario/ics/{token}.ics", name="calendario_ics", include_in_schema=False)
def calendario_ics(token: str, sessione: Session = Depends(get_sessione)) -> Response:
    # Senza login: lo leggono le app di calendario. Il codice segreto nel link fa da accesso.
    testo = calendario.ics_per_token(sessione, token)
    if testo is None:
        raise HTTPException(status_code=404, detail="Calendario non trovato")
    return Response(
        content=testo,
        media_type="text/calendar; charset=utf-8",
        headers={"Cache-Control": "no-store"},
    )


# ---------- Copia sul server dell'ufficio ----------


@router.get("/backup/documenti", response_model=list[DocumentoPerBackup])
def documenti_per_backup(
    dal: datetime,
    limite: int = 1000,
    _: UtenteInfo = Depends(solo_amministratore),
    sessione: Session = Depends(get_sessione),
) -> list[DocumentoPerBackup]:
    """Documenti creati da `dal` in poi, in ordine. Il file si scarica da /documenti/{id}/file."""
    return documenti.per_backup(sessione, dal, min(max(limite, 1), 1000))
