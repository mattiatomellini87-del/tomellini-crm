"""Endpoint HTTP del modulo Preventivi (prefisso /api/preventivi).

Permessi (specifica 04, sezione 4.7):
- Amministratore, Ufficio e Agente vedono, creano e inviano tutti i preventivi;
- i testi modello li gestiscono Amministratore e Ufficio (gli agenti li possono solo leggere);
- il ruolo Cantiere non ha accesso;
- oltre il 20% di sconto passa solo l'Amministratore (deroga registrata in core.audit).

I PDF salvati (versione inviata, file del cliente) si scaricano da /api/core/documenti/{id}.
"""

import uuid
from typing import Annotated
from urllib.parse import quote

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, Response, UploadFile, status
from sqlalchemy.orm import Session

from app.core.db import get_sessione
from app.core.schemas import Ruolo, UtenteInfo
from app.core.service import ErroreCore, FileTroppoGrande, richiede_ruolo
from app.modules.configuratore.schemas import ArticoloInfo, ConfigurazionePrezzata, FiltriConfigurazioni
from app.modules.preventivi import allegati, foto, sequenza, service
from app.modules.preventivi.schemas import (
    AllegatoCaricato,
    AnteprimaBlocco,
    ControlloPdf,
    CorrezioneOreCantiere,
    DatiAccettazione,
    DatiReferentePreventivo,
    DatiTrasformaInCommessa,
    DatiRiga,
    DatiRifiuto,
    DatiTestoModello,
    DisegnoAllegato,
    DisegnoFinestra,
    EsitoAllineamento,
    FiltriPreventivi,
    EsitoMessaggio,
    FermaMessaggi,
    FotoPreventivo,
    MessaggiPreventivo,
    MessaggioPronto,
    MetodoFirma,
    ModificaPreventivo,
    ModificaTestoModello,
    ModificaVersione,
    NuoveMisure,
    NuovoPreventivo,
    OreCantiere,
    PreventivoDettaglio,
    PosizioneProposta,
    PreventivoInfo,
    PrezziVersione,
    PropostaAllegati,
    ReferentePreventivo,
    RichiestaBlocco,
    RichiestaInserimento,
    RichiestaInvio,
    RichiestaProposta,
    RigaInfo,
    SceltaBasePrezzi,
    SceltaFoto,
    TestoModelloInfo,
    TipoTesto,
    VersioneInfo,
)

router = APIRouter(prefix="/api/preventivi", tags=["preventivi"])

Sessione = Annotated[Session, Depends(get_sessione)]
Operatore = Annotated[UtenteInfo, Depends(richiede_ruolo(Ruolo.UFFICIO, Ruolo.AGENTE))]
Ufficio = Annotated[UtenteInfo, Depends(richiede_ruolo(Ruolo.UFFICIO))]


def _vede_costi(utente: UtenteInfo) -> bool:
    """Costo materiale e ore delle righe: solo Amministratore e Ufficio (specifica 04, §4.2-quater)."""
    return utente.ruolo in (Ruolo.AMMINISTRATORE, Ruolo.UFFICIO)


_CAMPI_COSTI = {
    "costo_materiale": None, "ore_officina": None, "ore_montaggio": None, "costi_stimati": False,
    "base_prezzo": None, "prezzo_consigliato": None,
}


def _senza_costi(risultato, utente: UtenteInfo):
    """Toglie costo materiale, ore e scelta tra listino e consigliato dalle righe per chi non li deve vedere (Agenti)."""
    if _vede_costi(utente):
        return risultato
    if isinstance(risultato, list):
        return [_senza_costi(x, utente) for x in risultato]
    if isinstance(risultato, RigaInfo):
        return risultato.model_copy(update=_CAMPI_COSTI)
    if isinstance(risultato, DatiRiga):
        return risultato.model_copy(update=_CAMPI_COSTI)
    if isinstance(risultato, VersioneInfo):
        return risultato.model_copy(update={"righe": _senza_costi(risultato.righe, utente)})
    if isinstance(risultato, PreventivoDettaglio) and risultato.versione_corrente is not None:
        return risultato.model_copy(update={"versione_corrente": _senza_costi(risultato.versione_corrente, utente)})
    return risultato


def _esegui(funzione, *args, **kwargs):
    """Traduce gli errori del service in risposte HTTP."""
    try:
        return funzione(*args, **kwargs)
    except service.NonTrovato as e:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(e)) from e
    except service.ScontoOltreLimite as e:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=str(e)) from e
    except service.ConfermaNecessaria as e:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(e)) from e
    except FileTroppoGrande as e:
        raise HTTPException(status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE, detail=str(e)) from e
    except (service.ErrorePreventivi, ErroreCore) as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e)) from e


def _deroga(utente: UtenteInfo) -> bool:
    return utente.ruolo == Ruolo.AMMINISTRATORE


def _trovato(valore, messaggio: str):
    if valore is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=messaggio)
    return valore


# ---------- Testi modello ----------
# (prima di "/{preventivo_id}", altrimenti "/testi-modello" verrebbe letto come un id)


@router.get("/testi-modello", response_model=list[TestoModelloInfo])
def testi_modello(sessione: Sessione, _u: Operatore, tipo: TipoTesto | None = None):
    return service.elenco_testi_modello(sessione, tipo)


@router.post("/testi-modello", response_model=TestoModelloInfo, status_code=status.HTTP_201_CREATED)
def nuovo_testo(dati: DatiTestoModello, sessione: Sessione, utente: Ufficio):
    return _esegui(service.crea_testo_modello, sessione, dati, utente.id)


@router.patch("/testi-modello/{testo_id}", response_model=TestoModelloInfo)
def modifica_testo(testo_id: uuid.UUID, dati: ModificaTestoModello, sessione: Sessione, utente: Ufficio):
    return _esegui(service.modifica_testo_modello, sessione, testo_id, dati, utente.id)


@router.post("/testi-modello/{testo_id}/archivia", response_model=TestoModelloInfo)
def archivia_testo(testo_id: uuid.UUID, sessione: Sessione, utente: Ufficio):
    return _esegui(service.archivia_testo_modello, sessione, testo_id, utente.id)


# ---------- Configurazioni del Configuratore ----------
# (prima di "/{preventivo_id}", come i testi modello)


@router.get("/configurazioni", response_model=list[ConfigurazionePrezzata])
def configurazioni(sessione: Sessione, _u: Operatore, filtri: Annotated[FiltriConfigurazioni, Query()]):
    """Configurazioni salvate, per "Aggiungi prodotto". Le crea e le modifica il Configuratore."""
    return service.cerca_configurazioni(sessione, filtri)


@router.get("/configurazioni/{cfg_cnf_id}", response_model=ConfigurazionePrezzata)
def configurazione(cfg_cnf_id: uuid.UUID, sessione: Sessione, _u: Operatore):
    return _esegui(service.leggi_configurazione, sessione, cfg_cnf_id)


@router.get("/configurazioni/{cfg_cnf_id}/disegno", response_model=DisegnoFinestra)
def disegno_finestra(cfg_cnf_id: uuid.UUID, sessione: Sessione, _u: Operatore):
    """Anteprima della finestra (SVG del Configuratore) per le righe prodotto della scheda."""
    return _esegui(service.disegno_finestra, sessione, cfg_cnf_id)


@router.post("/configurazioni/{cfg_cnf_id}/duplica", response_model=ConfigurazionePrezzata, status_code=status.HTTP_201_CREATED)
def duplica_configurazione(cfg_cnf_id: uuid.UUID, sessione: Sessione, utente: Operatore):
    """"Duplica prodotto" su una riga: la copia ha una configurazione propria, modificabile senza toccare l'originale."""
    return _esegui(service.duplica_configurazione, sessione, cfg_cnf_id, utente.id)


@router.post("/configurazioni/{cfg_cnf_id}/misure", response_model=ConfigurazionePrezzata)
def modifica_misure(cfg_cnf_id: uuid.UUID, misure: NuoveMisure, sessione: Sessione, utente: Operatore):
    """"Modifica misure" su una riga prodotto: per tutti i ruoli che lavorano sui preventivi (decisione 09/12/2026).

    Restituisce la configurazione aggiornata (o la nuova versione, se era già in uso): la riga va salvata con questa.
    """
    return _esegui(service.modifica_misure, sessione, cfg_cnf_id, misure, utente.id)


@router.get("/configurazioni/{cfg_cnf_id}/voci", response_model=list[DatiRiga])
def voci_configurazione(cfg_cnf_id: uuid.UUID, sessione: Sessione, utente: Operatore):
    """Righe di un prodotto da aggiungere: serramento e voci separate con prezzi scorporati e stime di costo e ore (§4.2-quater)."""
    return _senza_costi(_esegui(service.voci_configurazione, sessione, cfg_cnf_id), utente)


# ---------- Preventivi ----------


@router.get("", response_model=list[PreventivoInfo])
def elenco(sessione: Sessione, _u: Operatore, filtri: Annotated[FiltriPreventivi, Query()]):
    return service.cerca_preventivi(sessione, filtri)


@router.post("", response_model=PreventivoDettaglio, status_code=status.HTTP_201_CREATED)
def nuovo(dati: NuovoPreventivo, sessione: Sessione, utente: Operatore):
    return _senza_costi(_esegui(service.crea_preventivo, sessione, dati, utente.id), utente)


@router.get("/da-inviare", response_model=list[MessaggioPronto])
def messaggi_da_inviare(sessione: Sessione, _u: Operatore):
    return sequenza.da_inviare(sessione)


@router.post("/da-inviare/{versione_id}", status_code=status.HTTP_204_NO_CONTENT)
def registra_messaggio(versione_id: uuid.UUID, esito: EsitoMessaggio, sessione: Sessione, utente: Operatore):
    _esegui(sequenza.registra, sessione, versione_id, esito, utente.id)


@router.get("/soggetti/{soggetto_id}", response_model=list[PreventivoInfo])
def preventivi_del_soggetto(soggetto_id: uuid.UUID, sessione: Sessione, _u: Operatore):
    return service.elenca_preventivi_soggetto(sessione, soggetto_id)


@router.get("/{preventivo_id}", response_model=PreventivoDettaglio)
def dettaglio(preventivo_id: uuid.UUID, sessione: Sessione, utente: Operatore):
    return _senza_costi(_trovato(service.get_preventivo(sessione, preventivo_id), "Preventivo non trovato"), utente)


@router.patch("/{preventivo_id}", response_model=PreventivoDettaglio)
def modifica(preventivo_id: uuid.UUID, dati: ModificaPreventivo, sessione: Sessione, utente: Operatore):
    return _senza_costi(_esegui(service.modifica_preventivo, sessione, preventivo_id, dati, utente.id), utente)


@router.get("/{preventivo_id}/referenti", response_model=list[ReferentePreventivo])
def referenti(preventivo_id: uuid.UUID, sessione: Sessione, _u: Operatore):
    return _esegui(service.referenti_cliente, sessione, preventivo_id)


@router.post("/{preventivo_id}/referenti", response_model=ReferentePreventivo, status_code=status.HTTP_201_CREATED)
def nuovo_referente(preventivo_id: uuid.UUID, dati: DatiReferentePreventivo, sessione: Sessione, utente: Operatore):
    return _esegui(service.salva_referente, sessione, preventivo_id, dati, None, utente.id)


@router.put("/{preventivo_id}/referenti/{referente_id}", response_model=ReferentePreventivo)
def correggi_referente(
    preventivo_id: uuid.UUID, referente_id: uuid.UUID, dati: DatiReferentePreventivo, sessione: Sessione, utente: Operatore
):
    return _esegui(service.salva_referente, sessione, preventivo_id, dati, referente_id, utente.id)


@router.post("/{preventivo_id}/archivia", response_model=PreventivoDettaglio)
def archivia(preventivo_id: uuid.UUID, sessione: Sessione, utente: Operatore):
    return _senza_costi(_esegui(service.archivia_preventivo, sessione, preventivo_id, utente.id), utente)


@router.post("/{preventivo_id}/metti-in-archivio", response_model=PreventivoDettaglio)
def metti_in_archivio(preventivo_id: uuid.UUID, sessione: Sessione, utente: Operatore):
    return _senza_costi(_esegui(service.metti_in_archivio, sessione, preventivo_id, utente.id), utente)


@router.post("/{preventivo_id}/ripristina", response_model=PreventivoDettaglio)
def ripristina(preventivo_id: uuid.UUID, sessione: Sessione, utente: Operatore):
    return _senza_costi(_esegui(service.ripristina_da_archivio, sessione, preventivo_id, utente.id), utente)


@router.post("/{preventivo_id}/rifiutato", response_model=PreventivoDettaglio)
def segna_rifiutato(preventivo_id: uuid.UUID, dati: DatiRifiuto, sessione: Sessione, utente: Operatore):
    return _senza_costi(_esegui(service.segna_rifiutato, sessione, preventivo_id, dati, utente.id), utente)


@router.get("/{preventivo_id}/messaggi", response_model=MessaggiPreventivo)
def messaggi_automatici(preventivo_id: uuid.UUID, sessione: Sessione, _u: Operatore):
    return _esegui(sequenza.stato, sessione, preventivo_id)


@router.put("/{preventivo_id}/messaggi", response_model=MessaggiPreventivo)
def ferma_messaggi(preventivo_id: uuid.UUID, dati: FermaMessaggi, sessione: Sessione, utente: Operatore):
    _esegui(service.ferma_messaggi, sessione, preventivo_id, dati.fermi, utente.id)
    return sequenza.stato(sessione, preventivo_id)


@router.post("/{preventivo_id}/nuova-versione", response_model=PreventivoDettaglio)
def nuova_versione(preventivo_id: uuid.UUID, sessione: Sessione, utente: Operatore):
    return _senza_costi(_esegui(service.nuova_versione, sessione, preventivo_id, utente.id), utente)


@router.post("/{preventivo_id}/variante", response_model=PreventivoDettaglio, status_code=status.HTTP_201_CREATED)
def variante(preventivo_id: uuid.UUID, sessione: Sessione, utente: Operatore):
    return _senza_costi(_esegui(service.nuova_variante, sessione, preventivo_id, utente.id), utente)


# ---------- Foto e video interni (§4.2-nonies): solo Amministratore e Ufficio, mai al cliente ----------


@router.get("/{preventivo_id}/foto", response_model=FotoPreventivo)
def foto_del_preventivo(preventivo_id: uuid.UUID, sessione: Sessione, _u: Ufficio):
    return foto.elenco(sessione, _esegui(service._preventivo, sessione, preventivo_id))


@router.post("/{preventivo_id}/foto", response_model=FotoPreventivo, status_code=status.HTTP_201_CREATED)
def carica_foto(preventivo_id: uuid.UUID, sessione: Sessione, utente: Ufficio, file: Annotated[UploadFile, File()]):
    nome = file.filename or ""
    if not foto.ammessa(nome):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=f"{nome}: non è una foto o un video")
    p = _esegui(service._preventivo, sessione, preventivo_id, per_modifica=True)
    _esegui(foto.carica, sessione, p, file.file, nome, utente.id)
    return foto.elenco(sessione, p)


@router.put("/{preventivo_id}/foto/{documento_id}", response_model=FotoPreventivo)
def spunta_foto(preventivo_id: uuid.UUID, documento_id: uuid.UUID, dati: SceltaFoto, sessione: Sessione, utente: Ufficio):
    p = _esegui(service._preventivo, sessione, preventivo_id, per_modifica=True)
    _trovato(foto.spunta(sessione, p, documento_id, dati.spuntata, utente.id) or None, "Foto non trovata")
    return foto.elenco(sessione, p)


@router.get("/{preventivo_id}/foto/{documento_id}/miniatura")
def miniatura_foto(preventivo_id: uuid.UUID, documento_id: uuid.UUID, sessione: Sessione, _u: Ufficio) -> Response:
    p = _esegui(service._preventivo, sessione, preventivo_id)
    contenuto = _trovato(foto.miniatura(sessione, p, documento_id), "Anteprima non disponibile")
    return Response(content=contenuto, media_type="image/jpeg", headers={"Cache-Control": "private, max-age=86400"})


# ---------- Versioni ----------


@router.get("/versioni/{versione_id}", response_model=VersioneInfo)
def versione(versione_id: uuid.UUID, sessione: Sessione, utente: Operatore):
    return _senza_costi(_trovato(service.get_versione(sessione, versione_id), "Versione non trovata"), utente)


@router.patch("/versioni/{versione_id}", response_model=VersioneInfo)
def modifica_versione(versione_id: uuid.UUID, dati: ModificaVersione, sessione: Sessione, utente: Operatore):
    return _senza_costi(_esegui(service.modifica_versione, sessione, versione_id, dati, utente.id, deroga_sconto=_deroga(utente)), utente)


@router.put("/versioni/{versione_id}/righe", response_model=VersioneInfo)
def righe(versione_id: uuid.UUID, dati: list[DatiRiga], sessione: Sessione, utente: Operatore):
    return _senza_costi(_esegui(
        service.imposta_righe, sessione, versione_id, dati, utente.id,
        deroga_sconto=_deroga(utente), vede_costi=_vede_costi(utente),
    ), utente)


@router.post("/versioni/{versione_id}/allinea", response_model=EsitoAllineamento)
def allinea(versione_id: uuid.UUID, sessione: Sessione, utente: Operatore):
    """Aprendo una bozza: posizioni aggiornate dal Configuratore e configurazioni proprie (§4.2-undecies)."""
    esito = _esegui(service.allinea_configurazioni, sessione, versione_id, utente.id)
    return esito.model_copy(update={"versione": _senza_costi(esito.versione, utente)})


@router.post("/versioni/{versione_id}/togli-trasporto", response_model=VersioneInfo)
def togli_trasporto(versione_id: uuid.UUID, sessione: Sessione, utente: Operatore):
    """Aprendo una bozza di prima del 29/12/2026: toglie la voce Trasporto (§4.2-decies)."""
    return _senza_costi(_esegui(service.togli_trasporto, sessione, versione_id, utente.id), utente)


@router.get("/versioni/{versione_id}/ore-cantiere", response_model=OreCantiere)
def ore_cantiere(versione_id: uuid.UUID, sessione: Sessione, _u: Ufficio):
    """Ore di montaggio di tutto il preventivo: solo Amministratore e Ufficio, mai per il cliente."""
    return _esegui(service.ore_cantiere, sessione, versione_id)


@router.put("/versioni/{versione_id}/ore-cantiere", response_model=OreCantiere)
def correggi_ore_cantiere(versione_id: uuid.UUID, dati: CorrezioneOreCantiere, sessione: Sessione, utente: Ufficio):
    """Cambia operatori e ore di un gruppo; vuoti = si torna alla stima."""
    return _esegui(service.correggi_ore_cantiere, sessione, versione_id, dati, utente.id)


@router.get("/versioni/{versione_id}/prezzi", response_model=PrezziVersione)
def prezzi_versione(versione_id: uuid.UUID, sessione: Sessione, _u: Ufficio):
    """Listino o consigliato: scelta di ogni posizione e imponibile con l'uno e con l'altro."""
    return _esegui(service.prezzi_versione, sessione, versione_id)


@router.put("/versioni/{versione_id}/prezzi", response_model=VersioneInfo)
def scegli_prezzi(versione_id: uuid.UUID, dati: SceltaBasePrezzi, sessione: Sessione, utente: Ufficio):
    """Passa tutto il preventivo, o una posizione, al listino o al consigliato."""
    return _esegui(service.scegli_prezzi, sessione, versione_id, dati, utente.id, deroga_sconto=_deroga(utente))


@router.get("/versioni/{versione_id}/anteprima-pdf")
def anteprima_pdf(versione_id: uuid.UUID, sessione: Sessione, _u: Operatore) -> Response:
    contenuto = _esegui(service.anteprima_pdf, sessione, versione_id)
    return Response(
        content=contenuto,
        media_type="application/pdf",
        headers={"Content-Disposition": 'inline; filename="anteprima.pdf"'},
    )


@router.get("/schede/{codice}")
def scheda_tecnica(codice: str, sessione: Sessione) -> Response:
    """Scheda tecnica aperta dal cliente con il link del preventivo: senza accesso, solo quel PDF (§4.4)."""
    trovata = service.scheda_pubblica(sessione, codice)
    if trovata is None:
        raise HTTPException(status_code=404, detail="Scheda non trovata")
    nome, contenuto = trovata
    return Response(
        content=contenuto,
        media_type="application/pdf",
        headers={
            "Content-Disposition": f"inline; filename*=UTF-8''{quote(nome)}", "X-Robots-Tag": "noindex",
            "X-Content-Type-Options": "nosniff", "Cache-Control": "private, max-age=86400",
        },
    )


@router.get("/versioni/{versione_id}/controllo-pdf", response_model=ControlloPdf)
def controllo_pdf(versione_id: uuid.UUID, sessione: Sessione, _u: Operatore):
    """Avvisi per l'ufficio e posizioni detraibili (§4.12)."""
    return _esegui(service.controllo_pdf, sessione, versione_id)


@router.get("/versioni/{versione_id}/stampa-interna")
def stampa_interna(versione_id: uuid.UUID, sessione: Sessione, _u: Ufficio) -> Response:
    """Listino e consigliati con composizione e fonte: solo Amministratore e Ufficio, mai per il cliente (§4.4)."""
    nome, contenuto = _esegui(service.stampa_interna, sessione, versione_id)
    return Response(
        content=contenuto,
        media_type="application/pdf",
        headers={"Content-Disposition": f'inline; filename="{nome}"'},
    )


@router.post("/versioni/{versione_id}/invia", response_model=VersioneInfo)
def invia(versione_id: uuid.UUID, dati: RichiestaInvio, sessione: Sessione, utente: Operatore):
    return _senza_costi(_esegui(service.invia, sessione, versione_id, dati, utente.id), utente)


@router.post("/versioni/{versione_id}/accettazione", response_model=VersioneInfo)
def accettazione(
    versione_id: uuid.UUID,
    sessione: Sessione,
    utente: Operatore,
    metodo: Annotated[MetodoFirma, Form()],
    firmatario_nome: Annotated[str | None, Form()] = None,
    firmatario_cognome: Annotated[str | None, Form()] = None,
    firmatario_recapito: Annotated[str | None, Form()] = None,
    contatto_id: Annotated[uuid.UUID | None, Form()] = None,
    conferma_fuori_validita: Annotated[bool, Form()] = False,
    file: Annotated[UploadFile | None, File()] = None,
):
    """Registra l'accettazione del cliente arrivata per email o con il PDF firmato (multipart)."""
    dati = DatiAccettazione(
        metodo=metodo,
        firmatario_nome=firmatario_nome,
        firmatario_cognome=firmatario_cognome,
        firmatario_recapito=firmatario_recapito,
        contatto_id=contatto_id,
        conferma_fuori_validita=conferma_fuori_validita,
    )
    contenuto = file.file.read() if file is not None else None
    nome = file.filename if file is not None else None
    return _senza_costi(_esegui(service.registra_accettazione, sessione, versione_id, dati, contenuto or None, nome, utente.id), utente)


@router.post("/versioni/{versione_id}/trasforma-in-commessa", response_model=VersioneInfo)
def trasforma_in_commessa(versione_id: uuid.UUID, dati: DatiTrasformaInCommessa, sessione: Sessione, utente: Ufficio):
    """Conferma dell'ufficio senza firma né file: il preventivo diventa accettato e nasce la commessa."""
    return _senza_costi(_esegui(service.trasforma_in_commessa, sessione, versione_id, dati, utente.id), utente)


# ---------- Preventivo da allegati (§4.8, 17/12/2026): solo Amministratore e Ufficio ----------


@router.post("/versioni/{versione_id}/allegati", response_model=list[AllegatoCaricato], status_code=status.HTTP_201_CREATED)
def carica_allegati(
    versione_id: uuid.UUID, sessione: Sessione, utente: Ufficio, file: Annotated[list[UploadFile], File()],
):
    """Carica uno o più allegati (PDF, foto, Excel, CSV, testo) in core.documenti, legati alla versione."""
    return [
        _esegui(allegati.carica_allegato, sessione, versione_id, f.file.read(), f.filename or "allegato", utente.id)
        for f in file
    ]


@router.post("/versioni/{versione_id}/allegati/proposta", response_model=PropostaAllegati)
def proposta_da_allegati(versione_id: uuid.UUID, dati: RichiestaProposta, sessione: Sessione, _u: Ufficio):
    """L'IA legge gli allegati (con le risposte dell'ufficio alle sue domande) e propone le posizioni prezzate."""
    return _esegui(allegati.proponi, sessione, versione_id, dati)


@router.post("/allegati/prezzo", response_model=PosizioneProposta)
def prezzo_posizione(dati: PosizioneProposta, sessione: Sessione, _u: Ufficio):
    """Ricalcola prezzo e controlli di una posizione modificata dall'ufficio (articolo, misure, varianti)."""
    return _esegui(allegati.prezza_posizione, sessione, dati)


@router.get("/allegati/articoli", response_model=list[ArticoloInfo])
def articoli_da_allegati(sessione: Sessione, _u: Ufficio):
    """Articoli del catalogo che si possono scegliere per una posizione."""
    return _esegui(allegati._articoli, sessione)


@router.post("/versioni/{versione_id}/allegati/inserisci", response_model=VersioneInfo)
def inserisci_da_allegati(versione_id: uuid.UUID, dati: RichiestaInserimento, sessione: Sessione, utente: Ufficio):
    """"Inserisci nel preventivo": una configurazione per posizione e le sue righe in fondo al preventivo."""
    return _esegui(allegati.inserisci, sessione, versione_id, dati, utente.id, vede_costi=_vede_costi(utente))


# ---------- Modifica in blocco (§4.2-septies, 22/12/2026): solo Amministratore e Ufficio ----------


@router.post("/versioni/{versione_id}/blocco/anteprima", response_model=AnteprimaBlocco)
def anteprima_blocco(versione_id: uuid.UUID, dati: RichiestaBlocco, sessione: Sessione, _u: Ufficio):
    """Prezzo di ora e nuovo di ogni posizione scelta, senza salvare nulla."""
    return _esegui(service.anteprima_blocco, sessione, versione_id, dati)


@router.post("/versioni/{versione_id}/blocco", response_model=VersioneInfo)
def modifica_in_blocco(versione_id: uuid.UUID, dati: RichiestaBlocco, sessione: Sessione, utente: Ufficio):
    """Cambia gruppo, voce e varianti delle posizioni scelte: tutte o nessuna."""
    return _esegui(service.modifica_in_blocco, sessione, versione_id, dati, utente.id, _deroga(utente))


@router.get("/disegni/{documento_id}", response_model=DisegnoAllegato)
def disegno_allegato(documento_id: uuid.UUID, sessione: Sessione, _u: Operatore):
    """Disegno di una posizione ritagliato dall'allegato (§4.8), per Riepilogo e Righe dettagliate."""
    return _esegui(allegati.leggi_disegno, sessione, documento_id)
