"""Funzioni del modulo Anagrafiche usabili dagli altri moduli e dalle API (PUBBLICO).

Uso tipico da un altro modulo:

    from app.modules.anagrafiche import service as anagrafiche
    soggetto = anagrafiche.trova_soggetto_da_telefono(sessione, "+390451234567")

Tutte le funzioni ricevono come primo argomento la `sessione` SQLAlchemy della richiesta:
il commit lo fa chi chiama (per le API, `app.core.db.get_sessione`).
Ogni modifica viene registrata in core.audit; un soggetto non si cancella, si archivia.
"""

import io
import logging
import re
import unicodedata
import uuid
from difflib import SequenceMatcher
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from typing import Any, BinaryIO
from zoneinfo import ZoneInfo

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.schemas import AzioneAudit, CanaleMessaggio, DocumentoInfo, RichiestaMessaggio
from app.core import service as core_service
from app.core.service import ErroreCore, ServizioNonDisponibile, audit, calendario, documenti, eventi, messaggi
from app.modules.anagrafiche import events, repository
from app.modules.anagrafiche.models import Contatto, ContattoDocumento, Indirizzo, Recapito, Referente, Soggetto
from app.modules.anagrafiche.schemas import (
    ESITO_APPUNTAMENTO_FISSATO,
    ESITO_DA_APP,
    Abbinamento,
    AllegatoInfo,
    Canale,
    ClienteConCoordinate,
    ContattoInfo,
    ConteggiViste,
    ConversazioneInfo,
    DatiAppuntamento,
    DatiIndirizzo,
    DatiMittente,
    DatiRecapito,
    DatiReferente,
    DatiSoggetto,
    DatiValidazione,
    Direzione,
    EsitoInserimento,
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
    OriginePosizione,
    PossibileDuplicato,
    RecapitoInfo,
    ReferenteCantiere,
    ReferenteInfo,
    RigaDaControllare,
    RisultatoImport,
    RuoloSoggetto,
    SoggettoCantiere,
    SoggettoCantiereDettaglio,
    SoggettoDettaglio,
    SoggettoInfo,
    StatoSoggetto,
    StatoValidazione,
    TelefonoCantiere,
    TipoIndirizzo,
    TipoRecapito,
    TipoSoggetto,
    UltimoContatto,
    WhatsAppDaApp,
)

MODULO = "anagrafiche"
log = logging.getLogger(__name__)
PREFISSO_PREDEFINITO = "+39"
DURATA_FINESTRA_WHATSAPP = timedelta(hours=24)  # regola di Meta per il testo libero
MAX_TESTO_WHATSAPP = 4096
_DA_COMPLETARE = re.compile(r"\[[^\[\]\n]+\]")  # spazi lasciati dalla bozza dell'IA, es. [confermare giovedì alle 9]
_TELEFONO_E164 = re.compile(r"^\+[1-9]\d{5,14}$")


class ErroreAnagrafiche(Exception):
    """Dato non valido o operazione non permessa."""


class NonTrovato(ErroreAnagrafiche):
    pass


# =====================================================================
# Normalizzazione di telefoni, email e codici
# =====================================================================


def normalizza_telefono(numero: str | None, prefisso: str = PREFISSO_PREDEFINITO) -> str | None:
    """Porta un numero in formato E.164 (es. "045 123 4567" -> "+390451234567").

    Senza prefisso internazionale si assume l'Italia. Solleva ErroreAnagrafiche se il numero non è valido.
    """
    if numero is None or not numero.strip():
        return None
    s = re.sub(r"[\s\-./()]", "", numero.strip())
    if s.startswith("00"):
        s = "+" + s[2:]
    elif not s.startswith("+"):
        s = prefisso + s
    if not _TELEFONO_E164.match(s):
        raise ErroreAnagrafiche(f"Numero di telefono non valido: {numero}")
    return s


def normalizza_email(indirizzo: str | None) -> str | None:
    if indirizzo is None or not indirizzo.strip():
        return None
    s = indirizzo.strip().lower()
    if "@" not in s or s.startswith("@") or s.endswith("@"):
        raise ErroreAnagrafiche(f"Indirizzo email non valido: {indirizzo}")
    return s


def _testo(valore: Any) -> str | None:
    if valore is None:
        return None
    s = str(valore).strip()
    return s or None


def _codice(valore: Any) -> str | None:
    s = _testo(valore)
    return re.sub(r"\s", "", s).upper() if s else None


def _normalizza_recapito(tipo: TipoRecapito, valore: str) -> str:
    if tipo == TipoRecapito.EMAIL:
        risultato = normalizza_email(valore)
    else:
        risultato = normalizza_telefono(valore)
    if not risultato:
        raise ErroreAnagrafiche("Il recapito è vuoto")
    return risultato


def _normalizza_mittente(canale: Canale, mittente: str | None) -> str | None:
    """Il mittente non deve bloccare la registrazione: se non è valido si salva com'è."""
    s = _testo(mittente)
    if not s:
        return None
    try:
        if canale == Canale.EMAIL:
            return normalizza_email(s)
        if canale in (Canale.TELEFONO, Canale.WHATSAPP):
            return normalizza_telefono(s)
    except ErroreAnagrafiche:
        return s
    return s


# =====================================================================
# Conversioni e audit
# =====================================================================


def _riga(oggetto) -> dict:
    """Valori delle colonne, per l'audit."""
    valori = {}
    for colonna in oggetto.__table__.columns:
        v = getattr(oggetto, colonna.key)
        valori[colonna.key] = str(v) if isinstance(v, Decimal) else v
    return valori


def _audit(sessione: Session, tabella: str, record_id: uuid.UUID, azione: AzioneAudit, prima, dopo, utente_id):
    audit.registra(sessione, MODULO, tabella, record_id, azione, prima, dopo, utente_id)


def _denominazione(s: Soggetto) -> str:
    if s.ana_sog_ragione_sociale:
        return s.ana_sog_ragione_sociale
    nome = " ".join(p for p in (s.ana_sog_nome, s.ana_sog_cognome) if p)
    return nome or "(senza nome)"


def _info_soggetto(s: Soggetto) -> SoggettoInfo:
    return SoggettoInfo(
        id=s.ana_sog_id,
        denominazione=_denominazione(s),
        tipo=TipoSoggetto(s.ana_sog_tipo),
        ruoli=[RuoloSoggetto(r) for r in s.ana_sog_ruoli or []],
        ragione_sociale=s.ana_sog_ragione_sociale,
        nome=s.ana_sog_nome,
        cognome=s.ana_sog_cognome,
        partita_iva=s.ana_sog_partita_iva,
        codice_fiscale=s.ana_sog_codice_fiscale,
        codice_sdi=s.ana_sog_codice_sdi,
        pec=s.ana_sog_pec,
        agente_id=s.ana_sog_age_age_id,
        note=s.ana_sog_note,
        stato=StatoSoggetto(s.ana_sog_stato),
        stato_validazione=StatoValidazione(s.ana_sog_stato_validazione),
        validazione_nota=s.ana_sog_validazione_nota,
        validato_il=s.ana_sog_validato_il,
        duplicato_di_id=s.ana_sog_duplicato_ana_sog_id,
        messaggi_consenso_il=s.ana_sog_messaggi_consenso_il,
        messaggi_stop_il=s.ana_sog_messaggi_stop_il,
        creato_il=s.ana_sog_creato_il,
        modificato_il=s.ana_sog_modificato_il,
    )


def _info_referente(r: Referente) -> ReferenteInfo:
    return ReferenteInfo(
        id=r.ana_ref_id,
        soggetto_id=r.ana_ref_ana_sog_id,
        nome=r.ana_ref_nome,
        cognome=r.ana_ref_cognome,
        ruolo=r.ana_ref_ruolo,
        note=r.ana_ref_note,
    )


def _info_indirizzo(i: Indirizzo) -> IndirizzoInfo:
    return IndirizzoInfo(
        id=i.ana_ind_id,
        soggetto_id=i.ana_ind_ana_sog_id,
        tipo=TipoIndirizzo(i.ana_ind_tipo),
        via=i.ana_ind_via,
        cap=i.ana_ind_cap,
        comune=i.ana_ind_comune,
        provincia=i.ana_ind_provincia,
        nazione=i.ana_ind_nazione,
        lat=i.ana_ind_lat,
        lng=i.ana_ind_lng,
        posizione_origine=OriginePosizione(i.ana_ind_posizione_origine) if i.ana_ind_posizione_origine else None,
        posizione_cercata_il=i.ana_ind_posizione_cercata_il,
    )


def _info_recapito(r: Recapito) -> RecapitoInfo:
    return RecapitoInfo(
        id=r.ana_rec_id,
        soggetto_id=r.ana_rec_ana_sog_id,
        referente_id=r.ana_rec_ana_ref_id,
        tipo=TipoRecapito(r.ana_rec_tipo),
        valore=r.ana_rec_valore,
        whatsapp=r.ana_rec_whatsapp,
        principale=r.ana_rec_principale,
    )


def _info_contatto(
    c: Contatto, allegati: list[AllegatoInfo] | None = None, suggerito: Soggetto | None = None
) -> ContattoInfo:
    return ContattoInfo(
        id=c.ana_con_id,
        soggetto_id=c.ana_con_ana_sog_id,
        referente_id=c.ana_con_ana_ref_id,
        operatore_id=c.ana_con_cor_ute_id,
        canale=Canale(c.ana_con_canale),
        direzione=Direzione(c.ana_con_direzione) if c.ana_con_direzione else None,
        data_ora=c.ana_con_data_ora,
        oggetto=c.ana_con_oggetto,
        testo=c.ana_con_testo,
        durata_sec=c.ana_con_durata_sec,
        esito=c.ana_con_esito,
        id_esterno=c.ana_con_id_esterno,
        mittente=c.ana_con_mittente,
        nome_mittente=c.ana_con_nome_mittente,
        suggerito_id=suggerito.ana_sog_id if suggerito else None,
        suggerito_nome=_denominazione(suggerito) if suggerito else None,
        appuntamento_id=c.ana_con_cor_cal_id,
        allegati=allegati or [],
        collegamento=_collegamento(c),
    )


def _collegamento(c: Contatto) -> str | None:
    """Per le voci di cantiere, la pagina del cantiere nel gestionale (l'id del cantiere è nell'id esterno)."""
    if c.ana_con_canale != Canale.CANTIERE.value or not c.ana_con_id_esterno:
        return None
    parti = c.ana_con_id_esterno.split(":")
    if len(parti) >= 2 and parti[0] in ("cantiere_aperto", "cantiere_chiuso", "cantiere_foto"):
        try:
            return f"/cantieri/{uuid.UUID(parti[1])}"
        except ValueError:
            return None
    return None


def _soggetto_o_errore(sessione: Session, soggetto_id: uuid.UUID) -> Soggetto:
    s = repository.soggetto(sessione, soggetto_id)
    if not s:
        raise NonTrovato("Soggetto non trovato")
    return s


def _contatto_o_errore(sessione: Session, contatto_id: uuid.UUID) -> Contatto:
    c = repository.contatto(sessione, contatto_id)
    if not c:
        raise NonTrovato("Contatto non trovato")
    return c


def _controlla_referente(sessione: Session, soggetto_id: uuid.UUID, referente_id: uuid.UUID | None) -> None:
    if referente_id is None:
        return
    r = repository.referente(sessione, referente_id)
    if not r or r.ana_ref_ana_sog_id != soggetto_id:
        raise ErroreAnagrafiche("Il referente non appartiene a questo soggetto")


def _soggetto_modificato(sessione: Session, soggetto_id: uuid.UUID, campi: list[str]) -> None:
    eventi.pubblica(sessione, events.SOGGETTO_MODIFICATO, {"soggetto_id": soggetto_id, "campi": sorted(set(campi))})


# =====================================================================
# Soggetti
# =====================================================================


def _valori_soggetto(dati: dict) -> dict:
    """Converte i campi dello schema nelle colonne della tabella, normalizzando i codici."""
    mappa = {
        "tipo": ("ana_sog_tipo", lambda v: TipoSoggetto(v).value),
        "ruoli": ("ana_sog_ruoli", lambda v: sorted({RuoloSoggetto(r).value for r in v or []})),
        "ragione_sociale": ("ana_sog_ragione_sociale", _testo),
        "nome": ("ana_sog_nome", _testo),
        "cognome": ("ana_sog_cognome", _testo),
        "partita_iva": ("ana_sog_partita_iva", _codice),
        "codice_fiscale": ("ana_sog_codice_fiscale", _codice),
        "codice_sdi": ("ana_sog_codice_sdi", _codice),
        "pec": ("ana_sog_pec", normalizza_email),
        "agente_id": ("ana_sog_age_age_id", lambda v: v),
        "note": ("ana_sog_note", _testo),
    }
    valori = {}
    for campo, valore in dati.items():
        if campo in mappa:
            colonna, converti = mappa[campo]
            valori[colonna] = converti(valore)
    return valori


def crea_soggetto(sessione: Session, dati: DatiSoggetto, utente_id: uuid.UUID | None = None) -> SoggettoInfo:
    s = Soggetto(
        ana_sog_id=uuid.uuid4(),
        ana_sog_stato=StatoSoggetto.ATTIVO.value,
        ana_sog_creato_da=utente_id,
        ana_sog_modificato_da=utente_id,
        **_valori_soggetto(dati.model_dump()),
    )
    sessione.add(s)
    sessione.flush()
    sessione.refresh(s)
    _audit(sessione, "soggetti", s.ana_sog_id, AzioneAudit.CREA, None, _riga(s), utente_id)
    eventi.pubblica(sessione, events.SOGGETTO_CREATO, {"soggetto_id": s.ana_sog_id})
    return _info_soggetto(s)


# Colonna -> nome del campo pubblico (per l'elenco dei campi cambiati negli eventi).
_CAMPI_SOGGETTO = {
    "ana_sog_tipo": "tipo",
    "ana_sog_ruoli": "ruoli",
    "ana_sog_ragione_sociale": "ragione_sociale",
    "ana_sog_nome": "nome",
    "ana_sog_cognome": "cognome",
    "ana_sog_partita_iva": "partita_iva",
    "ana_sog_codice_fiscale": "codice_fiscale",
    "ana_sog_codice_sdi": "codice_sdi",
    "ana_sog_pec": "pec",
    "ana_sog_age_age_id": "agente_id",
    "ana_sog_note": "note",
}
# Se cambia uno di questi campi la validazione riparte da "da_verificare" (sezione 11-bis).
_CAMPI_IDENTIFICATIVI = {"partita_iva", "codice_fiscale", "ragione_sociale"}


def _applica_valori(s: Soggetto, valori: dict) -> list[str]:
    """Scrive i valori sul soggetto e restituisce i campi che sono davvero cambiati."""
    cambiati = []
    for colonna, valore in valori.items():
        if getattr(s, colonna) != valore:
            setattr(s, colonna, valore)
            cambiati.append(_CAMPI_SOGGETTO[colonna])
    return cambiati


def _torna_da_verificare_se_serve(s: Soggetto, cambiati: list[str]) -> list[str]:
    if not _CAMPI_IDENTIFICATIVI.intersection(cambiati):
        return []
    if s.ana_sog_stato_validazione == StatoValidazione.DA_VERIFICARE.value and s.ana_sog_duplicato_ana_sog_id is None:
        return []
    s.ana_sog_stato_validazione = StatoValidazione.DA_VERIFICARE.value
    s.ana_sog_validazione_nota = "Modificati partita IVA, codice fiscale o ragione sociale"
    s.ana_sog_duplicato_ana_sog_id = None
    return ["stato_validazione"]


def modifica_soggetto(
    sessione: Session, soggetto_id: uuid.UUID, modifica: ModificaSoggetto, utente_id: uuid.UUID | None = None
) -> SoggettoInfo:
    """Cambia solo i campi indicati nella richiesta."""
    s = _soggetto_o_errore(sessione, soggetto_id)
    campi = modifica.model_dump(exclude_unset=True)
    if campi.get("tipo") is None:
        campi.pop("tipo", None)
    if not campi:
        return _info_soggetto(s)
    prima = _riga(s)
    cambiati = _applica_valori(s, _valori_soggetto(campi))
    if not cambiati:
        return _info_soggetto(s)
    s.ana_sog_modificato_da = utente_id
    cambiati += _torna_da_verificare_se_serve(s, cambiati)
    sessione.flush()
    sessione.refresh(s)
    _audit(sessione, "soggetti", s.ana_sog_id, AzioneAudit.MODIFICA, prima, _riga(s), utente_id)
    _soggetto_modificato(sessione, s.ana_sog_id, cambiati)
    return _info_soggetto(s)


def _cambia_stato(sessione: Session, soggetto_id: uuid.UUID, stato: StatoSoggetto, utente_id, azione) -> SoggettoInfo:
    s = _soggetto_o_errore(sessione, soggetto_id)
    if s.ana_sog_stato == stato.value:
        return _info_soggetto(s)
    prima = {"ana_sog_stato": s.ana_sog_stato}
    s.ana_sog_stato = stato.value
    s.ana_sog_modificato_da = utente_id
    sessione.flush()
    sessione.refresh(s)
    _audit(sessione, "soggetti", s.ana_sog_id, azione, prima, {"ana_sog_stato": stato.value}, utente_id)
    _soggetto_modificato(sessione, s.ana_sog_id, ["stato"])
    return _info_soggetto(s)


def archivia_soggetto(sessione: Session, soggetto_id: uuid.UUID, utente_id: uuid.UUID | None = None) -> SoggettoInfo:
    """Un soggetto non si cancella: si archivia. Timeline e documenti restano."""
    return _cambia_stato(sessione, soggetto_id, StatoSoggetto.ARCHIVIATO, utente_id, AzioneAudit.ARCHIVIA)


def ripristina_soggetto(sessione: Session, soggetto_id: uuid.UUID, utente_id: uuid.UUID | None = None) -> SoggettoInfo:
    return _cambia_stato(sessione, soggetto_id, StatoSoggetto.ATTIVO, utente_id, AzioneAudit.MODIFICA)


def get_soggetto(sessione: Session, soggetto_id: uuid.UUID) -> SoggettoDettaglio | None:
    """Scheda del soggetto con referenti, indirizzi e recapiti."""
    s = repository.soggetto(sessione, soggetto_id)
    if not s:
        return None
    return SoggettoDettaglio(
        **_info_soggetto(s).model_dump(),
        referenti=[_info_referente(r) for r in repository.referenti_di(sessione, soggetto_id)],
        indirizzi=[_info_indirizzo(i) for i in repository.indirizzi_di(sessione, soggetto_id)],
        recapiti=[_info_recapito(r) for r in repository.recapiti_di(sessione, soggetto_id)],
    )


def _telefono_cercato(testo: str | None) -> str | None:
    """Un numero di telefono si cerca anche nel formato E.164."""
    if testo and re.fullmatch(r"[\d\s+\-./()]{6,}", testo):
        try:
            return normalizza_telefono(testo)
        except ErroreAnagrafiche:
            pass
    return None


def cerca_soggetti(sessione: Session, filtri: FiltriSoggetti | None = None) -> list[SoggettoInfo]:
    """Ricerca per nome, ragione sociale, codici, PEC, telefono o email. Per default solo i soggetti attivi."""
    f = filtri or FiltriSoggetti()
    telefono = _telefono_cercato(f.testo)
    trovati = repository.cerca_soggetti(
        sessione,
        testo=f.testo,
        telefono=telefono,
        tipo=f.tipo.value if f.tipo else None,
        ruolo=f.ruolo.value if f.ruolo else None,
        stato=f.stato.value if f.stato else None,
        stato_validazione=f.stato_validazione.value if f.stato_validazione else None,
        agente_id=f.agente_id,
        limite=f.limite,
        salta=f.salta,
    )
    return [_info_soggetto(s) for s in trovati]


# ---------- Scheda ridotta per il ruolo Cantiere (specifica 01, sezione 10) ----------


def _soggetto_cantiere(s: Soggetto) -> SoggettoCantiere:
    return SoggettoCantiere(
        id=s.ana_sog_id,
        tipo=TipoSoggetto(s.ana_sog_tipo),
        denominazione=_denominazione(s),
        ragione_sociale=s.ana_sog_ragione_sociale,
        nome=s.ana_sog_nome,
        cognome=s.ana_sog_cognome,
    )


def cerca_soggetti_cantiere(
    sessione: Session, filtri: FiltriSoggettiCantiere | None = None
) -> list[SoggettoCantiere]:
    """Ricerca dei soggetti attivi per il ruolo Cantiere, con i soli dati che quel ruolo può vedere."""
    f = filtri or FiltriSoggettiCantiere()
    telefono = _telefono_cercato(f.testo)
    trovati = repository.cerca_soggetti(
        sessione,
        testo=f.testo,
        telefono=telefono,
        tipo=None,
        ruolo=None,
        stato=StatoSoggetto.ATTIVO.value,
        stato_validazione=None,
        agente_id=None,
        limite=f.limite,
        salta=f.salta,
    )
    return [_soggetto_cantiere(s) for s in trovati]


def scheda_cantiere(sessione: Session, soggetto_id: uuid.UUID) -> SoggettoCantiereDettaglio | None:
    """Scheda per il ruolo Cantiere: nome, telefoni fissi e cellulari, referenti (senza note).

    Gli indirizzi del cliente non ci sono (decisione del 26/12/2026): il tecnico vede solo l'indirizzo del
    cantiere, che mostra il modulo Cantieri.
    """
    s = repository.soggetto(sessione, soggetto_id)
    if not s:
        return None
    telefoni = [
        TelefonoCantiere(
            id=r.ana_rec_id,
            tipo=TipoRecapito(r.ana_rec_tipo),
            valore=r.ana_rec_valore,
            referente_id=r.ana_rec_ana_ref_id,
            principale=r.ana_rec_principale,
        )
        for r in repository.recapiti_di(sessione, soggetto_id)
        if r.ana_rec_tipo in (TipoRecapito.TELEFONO.value, TipoRecapito.CELLULARE.value)
    ]
    referenti = [
        ReferenteCantiere(id=r.ana_ref_id, nome=r.ana_ref_nome, cognome=r.ana_ref_cognome, ruolo=r.ana_ref_ruolo)
        for r in repository.referenti_di(sessione, soggetto_id)
    ]
    return SoggettoCantiereDettaglio(
        **_soggetto_cantiere(s).model_dump(),
        telefoni=telefoni,
        referenti=referenti,
    )


def foto_soggetto(sessione: Session, soggetto_id: uuid.UUID) -> list[DocumentoInfo]:
    """Solo le immagini del soggetto: caricate nella scheda o arrivate come allegati della timeline."""
    return [d for d in documenti_soggetto(sessione, soggetto_id) if (d.mime or "").startswith("image/")]


def trova_soggetto_da_telefono(sessione: Session, numero: str) -> SoggettoInfo | None:
    """Riconosce chi chiama o scrive su WhatsApp. Se più soggetti hanno il numero, vince quello attivo e principale."""
    try:
        valore = normalizza_telefono(numero)
    except ErroreAnagrafiche:
        return None
    if not valore:
        return None
    recapiti = repository.recapiti_con_valore(sessione, [valore])
    return _info_soggetto(repository.soggetto(sessione, recapiti[0].ana_rec_ana_sog_id)) if recapiti else None


def trova_soggetto_da_email(sessione: Session, indirizzo: str) -> SoggettoInfo | None:
    """Riconosce il soggetto dall'email (recapiti) o, in mancanza, dalla PEC."""
    try:
        valore = normalizza_email(indirizzo)
    except ErroreAnagrafiche:
        return None
    if not valore:
        return None
    recapiti = repository.recapiti_con_valore(sessione, [valore])
    if recapiti:
        return _info_soggetto(repository.soggetto(sessione, recapiti[0].ana_rec_ana_sog_id))
    con_pec = repository.soggetti_con_pec(sessione, valore)
    return _info_soggetto(con_pec[0]) if con_pec else None


def _trova_da_mittente(sessione: Session, canale: Canale, mittente: str | None) -> tuple[uuid.UUID | None, uuid.UUID | None]:
    """Restituisce (soggetto_id, referente_id) riconosciuti dal mittente, o (None, None)."""
    if not mittente or canale == Canale.NOTA:
        return None, None
    recapiti = repository.recapiti_con_valore(sessione, [mittente])
    if recapiti:
        return recapiti[0].ana_rec_ana_sog_id, recapiti[0].ana_rec_ana_ref_id
    if canale == Canale.EMAIL:
        con_pec = repository.soggetti_con_pec(sessione, mittente)
        if con_pec:
            return con_pec[0].ana_sog_id, None
    return None, None


# =====================================================================
# Validazione dei dati (specifica 01, sezione 11-bis)
# =====================================================================

# Campi che compila_campi_vuoti può scrivere: mai le note, lo stato o l'agente.
CAMPI_COMPILABILI = ("ragione_sociale", "nome", "cognome", "partita_iva", "codice_fiscale", "codice_sdi", "pec")

# Domini email che non dicono nulla sull'azienda (posta gratuita e PEC).
DOMINI_GENERICI = {
    "gmail.com", "googlemail.com", "libero.it", "hotmail.com", "hotmail.it", "outlook.com", "outlook.it",
    "live.com", "live.it", "msn.com", "yahoo.com", "yahoo.it", "icloud.com", "me.com", "alice.it", "tim.it",
    "tin.it", "virgilio.it", "tiscali.it", "fastwebnet.it", "email.it", "inwind.it", "aruba.it",
    "pec.it", "legalmail.it", "arubapec.it", "postacert.it", "pec.aruba.it", "registerpec.it", "sicurezzapostale.it",
}
SOGLIA_SOMIGLIANZA_NOME = 0.85

_FORME_SOCIETARIE = re.compile(
    r"\b(s\.?\s?r\.?\s?l\.?s?|s\.?\s?p\.?\s?a\.?|s\.?\s?n\.?\s?c\.?|s\.?\s?a\.?\s?s\.?|"
    r"s\.?\s?c\.?\s?a\.?\s?r\.?\s?l\.?|soc(ieta)?\.?|coop(erativa)?\.?|ditta|di|e|&|unipersonale)\b"
)


def _nome_confrontabile(ragione_sociale: str | None, nome: str | None, cognome: str | None) -> str:
    """Nome in minuscolo, senza accenti, punteggiatura e forma societaria. Nome e cognome in ordine alfabetico."""
    if ragione_sociale:
        testo = ragione_sociale
    else:
        testo = " ".join(sorted(p for p in (nome, cognome) if p))
    testo = unicodedata.normalize("NFKD", testo).encode("ascii", "ignore").decode().lower()
    testo = _FORME_SOCIETARIE.sub(" ", testo)
    testo = re.sub(r"[^a-z0-9]+", " ", testo)
    return " ".join(testo.split())


# Telefono ed email uguali: doppioni possibili, mai sicuri (solo partita IVA e codice fiscale valgono 1).
PUNTEGGIO_STESSO_TELEFONO = 0.8
PUNTEGGIO_STESSA_EMAIL = 0.8


def _dominio(email: str) -> str | None:
    dominio = email.rsplit("@", 1)[-1].lower() if "@" in email else None
    return dominio if dominio and dominio not in DOMINI_GENERICI else None


def cerca_possibili_duplicati(sessione: Session, soggetto_id: uuid.UUID, limite: int = 10) -> list[PossibileDuplicato]:
    """Altri soggetti che sembrano la stessa persona o azienda, dal più probabile.

    Controlla: stessa partita IVA, stesso codice fiscale, stesso telefono o cellulare, stessa email,
    stesso dominio email (esclusi i domini generici), ragione sociale o nome simile. Telefono ed email
    danno solo doppioni possibili (punteggio sotto 1). Non cambia nulla: propone soltanto.
    """
    s = _soggetto_o_errore(sessione, soggetto_id)
    candidati: dict[uuid.UUID, dict] = {}

    def aggiungi(altro_id: uuid.UUID, motivo: str, punteggio: float) -> None:
        if altro_id == soggetto_id:
            return
        c = candidati.setdefault(altro_id, {"motivi": [], "punteggio": 0.0})
        if motivo not in c["motivi"]:
            c["motivi"].append(motivo)
        c["punteggio"] = max(c["punteggio"], punteggio)

    for altro in repository.soggetti_con_codice(sessione, s.ana_sog_partita_iva, None):
        aggiungi(altro.ana_sog_id, "stessa partita IVA", 1.0)
    for altro in repository.soggetti_con_codice(sessione, None, s.ana_sog_codice_fiscale):
        aggiungi(altro.ana_sog_id, "stesso codice fiscale", 1.0)

    recapiti = repository.recapiti_di(sessione, soggetto_id)
    telefoni = {r.ana_rec_valore for r in recapiti if r.ana_rec_tipo in _TIPI_TELEFONO}
    email = {r.ana_rec_valore for r in recapiti if r.ana_rec_tipo == TipoRecapito.EMAIL.value}
    for altro in repository.recapiti_con_valore(sessione, telefoni | email):
        if altro.ana_rec_tipo in _TIPI_TELEFONO and altro.ana_rec_valore in telefoni:
            aggiungi(altro.ana_rec_ana_sog_id, f"stesso telefono ({altro.ana_rec_valore})", PUNTEGGIO_STESSO_TELEFONO)
        elif altro.ana_rec_tipo == TipoRecapito.EMAIL.value and altro.ana_rec_valore in email:
            aggiungi(altro.ana_rec_ana_sog_id, f"stessa email ({altro.ana_rec_valore})", PUNTEGGIO_STESSA_EMAIL)

    domini = {d for r in recapiti if r.ana_rec_tipo == "email" and (d := _dominio(r.ana_rec_valore))}
    for altro_id, email in repository.soggetti_con_dominio_email(sessione, domini):
        aggiungi(altro_id, f"stesso dominio email ({email.rsplit('@', 1)[-1]})", 0.6)

    nome = _nome_confrontabile(s.ana_sog_ragione_sociale, s.ana_sog_nome, s.ana_sog_cognome)
    if len(nome) >= 3:
        for altro_id, ragione_sociale, altro_nome, altro_cognome in repository.nomi_soggetti(sessione):
            confronto = _nome_confrontabile(ragione_sociale, altro_nome, altro_cognome)
            if not confronto or altro_id == soggetto_id:
                continue
            somiglianza = 1.0 if confronto == nome else SequenceMatcher(None, nome, confronto).ratio()
            if somiglianza >= SOGLIA_SOMIGLIANZA_NOME:
                aggiungi(altro_id, "nome simile" if somiglianza < 1 else "stesso nome", round(0.9 * somiglianza, 2))

    ordinati = sorted(candidati.items(), key=lambda kv: (-kv[1]["punteggio"], -len(kv[1]["motivi"])))[:limite]
    return [
        PossibileDuplicato(
            soggetto=_info_soggetto(repository.soggetto(sessione, altro_id)), motivi=c["motivi"], punteggio=c["punteggio"]
        )
        for altro_id, c in ordinati
    ]


def compila_campi_vuoti(
    sessione: Session, soggetto_id: uuid.UUID, campi: dict[str, str | None], autore: uuid.UUID | None = None
) -> list[str]:
    """Scrive solo nei campi ancora vuoti, mai nelle note. Restituisce i campi compilati.

    I campi già pieni restano come sono. Un campo non compilabile (es. note) è un errore.
    """
    non_ammessi = set(campi) - set(CAMPI_COMPILABILI)
    if non_ammessi:
        raise ErroreAnagrafiche(f"Campi non compilabili: {', '.join(sorted(non_ammessi))}")
    s = _soggetto_o_errore(sessione, soggetto_id)
    da_scrivere = {}
    for colonna, valore in _valori_soggetto({k: v for k, v in campi.items() if _testo(v)}).items():
        if getattr(s, colonna) in (None, ""):
            da_scrivere[colonna] = valore
    if not da_scrivere:
        return []
    prima = _riga(s)
    compilati = _applica_valori(s, da_scrivere)
    s.ana_sog_modificato_da = autore
    cambiati = compilati + _torna_da_verificare_se_serve(s, compilati)
    sessione.flush()
    sessione.refresh(s)
    _audit(sessione, "soggetti", s.ana_sog_id, AzioneAudit.MODIFICA, prima, _riga(s), autore)
    _soggetto_modificato(sessione, s.ana_sog_id, cambiati)
    return compilati


def imposta_stato_validazione(
    sessione: Session,
    soggetto_id: uuid.UUID,
    stato: StatoValidazione,
    nota: str | None = None,
    autore: uuid.UUID | None = None,
    duplicato_di_id: uuid.UUID | None = None,
) -> SoggettoInfo:
    """Imposta lo stato di validazione (a mano dall'operatore o dall'agente IA).

    Con "duplicato_rilevato" va indicata la scheda originale; con gli altri stati il collegamento si svuota.
    """
    stato = StatoValidazione(stato)
    s = _soggetto_o_errore(sessione, soggetto_id)
    if stato == StatoValidazione.DUPLICATO_RILEVATO:
        if duplicato_di_id is None:
            raise ErroreAnagrafiche("Indica la scheda di cui questo soggetto è doppione")
        if duplicato_di_id == soggetto_id:
            raise ErroreAnagrafiche("Un soggetto non può essere doppione di sé stesso")
        _soggetto_o_errore(sessione, duplicato_di_id)
    else:
        duplicato_di_id = None
    era_verificato = s.ana_sog_stato_validazione == StatoValidazione.VERIFICATO.value
    colonne = ("ana_sog_stato_validazione", "ana_sog_validazione_nota", "ana_sog_validato_il", "ana_sog_duplicato_ana_sog_id")
    prima = {c: getattr(s, c) for c in colonne}
    s.ana_sog_stato_validazione = stato.value
    s.ana_sog_validazione_nota = _testo(nota)
    s.ana_sog_validato_il = datetime.now(UTC)
    s.ana_sog_duplicato_ana_sog_id = duplicato_di_id
    s.ana_sog_modificato_da = autore
    sessione.flush()
    sessione.refresh(s)
    _audit(sessione, "soggetti", s.ana_sog_id, AzioneAudit.MODIFICA, prima, {c: getattr(s, c) for c in colonne}, autore)
    _soggetto_modificato(sessione, s.ana_sog_id, ["stato_validazione"])
    if stato == StatoValidazione.VERIFICATO and not era_verificato:
        eventi.pubblica(sessione, events.SOGGETTO_VERIFICATO, {"soggetto_id": s.ana_sog_id})
    return _info_soggetto(s)


def imposta_validazione(
    sessione: Session, soggetto_id: uuid.UUID, dati: DatiValidazione, autore: uuid.UUID | None = None
) -> SoggettoInfo:
    """Come imposta_stato_validazione, con i dati in un unico oggetto (usata dalle API)."""
    return imposta_stato_validazione(sessione, soggetto_id, dati.stato, dati.nota, autore, dati.duplicato_di_id)


# =====================================================================
# Messaggi automatici ai privati (sezione 5.9)
# =====================================================================


def _e_privato(s: Soggetto) -> bool:
    return s.ana_sog_tipo == TipoSoggetto.PRIVATO.value and not s.ana_sog_partita_iva and not s.ana_sog_ragione_sociale


def imposta_messaggi(
    sessione: Session,
    soggetto_id: uuid.UUID,
    consenso: bool | None = None,
    stop: bool | None = None,
    utente_id: uuid.UUID | None = None,
) -> SoggettoInfo:
    """Consenso e stop ai messaggi automatici. True segna l'ora attuale, False toglie, None lascia com'è.

    Il consenso vale solo per i privati; lo stop si può sempre segnare.
    """
    s = _soggetto_o_errore(sessione, soggetto_id)
    if consenso and not _e_privato(s):
        raise ErroreAnagrafiche("I messaggi automatici valgono solo per i clienti privati (tipo Privato, senza partita IVA né ragione sociale)")
    prima = _riga(s)
    adesso = datetime.now(UTC)
    campi = []
    if consenso is not None and bool(s.ana_sog_messaggi_consenso_il) != consenso:
        s.ana_sog_messaggi_consenso_il = adesso if consenso else None
        campi.append("messaggi_consenso_il")
    if stop is not None and bool(s.ana_sog_messaggi_stop_il) != stop:
        s.ana_sog_messaggi_stop_il = adesso if stop else None
        campi.append("messaggi_stop_il")
    if campi:
        s.ana_sog_modificato_da = utente_id
        sessione.flush()
        _audit(sessione, "soggetti", s.ana_sog_id, AzioneAudit.MODIFICA, prima, _riga(s), utente_id)
        _soggetto_modificato(sessione, s.ana_sog_id, campi)
    return _info_soggetto(s)


def ha_scritto_dal(sessione: Session, soggetto_id: uuid.UUID, dal: datetime) -> bool:
    """True se il soggetto ha scritto (WhatsApp o email in entrata) da `dal` in poi."""
    return repository.ha_scritto_dal(sessione, soggetto_id, dal, [Canale.WHATSAPP.value, Canale.EMAIL.value])


# =====================================================================
# Referenti, indirizzi, recapiti
# =====================================================================


def _valori_referente(dati: DatiReferente) -> dict:
    return {
        "ana_ref_nome": _testo(dati.nome),
        "ana_ref_cognome": _testo(dati.cognome),
        "ana_ref_ruolo": _testo(dati.ruolo),
        "ana_ref_note": _testo(dati.note),
    }


def aggiungi_referente(
    sessione: Session, soggetto_id: uuid.UUID, dati: DatiReferente, utente_id: uuid.UUID | None = None
) -> ReferenteInfo:
    _soggetto_o_errore(sessione, soggetto_id)
    r = Referente(
        ana_ref_id=uuid.uuid4(),
        ana_ref_ana_sog_id=soggetto_id,
        ana_ref_creato_da=utente_id,
        ana_ref_modificato_da=utente_id,
        **_valori_referente(dati),
    )
    sessione.add(r)
    sessione.flush()
    _audit(sessione, "referenti", r.ana_ref_id, AzioneAudit.CREA, None, _riga(r), utente_id)
    _soggetto_modificato(sessione, soggetto_id, ["referenti"])
    return _info_referente(r)


def modifica_referente(
    sessione: Session, referente_id: uuid.UUID, dati: DatiReferente, utente_id: uuid.UUID | None = None
) -> ReferenteInfo:
    r = repository.referente(sessione, referente_id)
    if not r:
        raise NonTrovato("Referente non trovato")
    prima = _riga(r)
    for colonna, valore in _valori_referente(dati).items():
        setattr(r, colonna, valore)
    r.ana_ref_modificato_da = utente_id
    sessione.flush()
    _audit(sessione, "referenti", r.ana_ref_id, AzioneAudit.MODIFICA, prima, _riga(r), utente_id)
    _soggetto_modificato(sessione, r.ana_ref_ana_sog_id, ["referenti"])
    return _info_referente(r)


_CAMPI_POSIZIONE = ("ana_ind_via", "ana_ind_cap", "ana_ind_comune", "ana_ind_provincia", "ana_ind_nazione")


def _valori_indirizzo(dati: DatiIndirizzo) -> dict:
    return {
        "ana_ind_tipo": TipoIndirizzo(dati.tipo).value,
        "ana_ind_via": _testo(dati.via),
        "ana_ind_cap": _testo(dati.cap),
        "ana_ind_comune": _testo(dati.comune),
        "ana_ind_provincia": _codice(dati.provincia),
        "ana_ind_nazione": _testo(dati.nazione),
        "ana_ind_lat": dati.lat,
        "ana_ind_lng": dati.lng,
    }


# ---------- Posizione degli indirizzi sulla mappa (core.mappe, spec 01 §5.7) ----------

GIORNI_PRIMA_DI_RICERCARE = 30
QUANTI_PER_NOTTE = 100


def _da_cercare(sessione: Session, i: Indirizzo) -> None:
    """Chiede la ricerca in sottofondo, dopo il salvataggio, se l'indirizzo non ha già un punto."""
    if i.ana_ind_lat is None and i.ana_ind_via and i.ana_ind_comune:
        eventi.pubblica(sessione, events.INDIRIZZO_DA_CERCARE, {"indirizzo_id": i.ana_ind_id})


def _servizio_mappe():
    """Il servizio delle mappe, o None se non c'è (Core senza mappe o Integrazioni senza chiave)."""
    trova = getattr(core_service, "mappe", None)
    if trova is None:
        return None
    try:
        return trova()
    except ServizioNonDisponibile:
        return None


def cerca_posizione(sessione: Session, indirizzo_id: uuid.UUID) -> bool:
    """Cerca il punto dell'indirizzo con core.mappe. Restituisce True se l'ha salvato.

    Al servizio vanno solo via, CAP, comune, provincia e nazione. Il punto si salva solo se il servizio trova
    il numero civico; un punto messo a mano non si sostituisce mai. Se il servizio è spento non fa niente;
    se non risponde, l'indirizzo resta da cercare e ci riprova la ricerca notturna.
    """
    i = repository.indirizzo(sessione, indirizzo_id)
    if i is None or i.ana_ind_lat is not None or i.ana_ind_posizione_origine == OriginePosizione.MANUALE.value:
        return False
    if not (i.ana_ind_via and i.ana_ind_comune):
        return False
    mappe = _servizio_mappe()
    if mappe is None:
        return False
    try:
        trovata = mappe.trova_posizione(i.ana_ind_via, i.ana_ind_cap, i.ana_ind_comune, i.ana_ind_provincia, i.ana_ind_nazione)
    except Exception as errore:  # noqa: BLE001 - ErroreMappe o altro: si riprova di notte
        log.warning("Ricerca della posizione non riuscita per l'indirizzo %s: %s", indirizzo_id, type(errore).__name__)
        return False
    prima = _riga(i)
    i.ana_ind_posizione_cercata_il = datetime.now(UTC)
    salvata = trovata is not None and getattr(trovata.precisione, "value", trovata.precisione) == "civico"
    if salvata:
        i.ana_ind_lat, i.ana_ind_lng = trovata.lat, trovata.lng
        i.ana_ind_posizione_origine = OriginePosizione.AUTOMATICA.value
    sessione.flush()
    if salvata:
        _audit(sessione, "indirizzi", i.ana_ind_id, AzioneAudit.MODIFICA, prima, _riga(i), None)
    return salvata


def cerca_posizioni_mancanti(sessione: Session, quanti: int = QUANTI_PER_NOTTE) -> int:
    """Ricerca notturna: pochi indirizzi senza punto alla volta. Restituisce quanti punti ha salvato."""
    if _servizio_mappe() is None:
        return 0
    limite = datetime.now(UTC) - timedelta(days=GIORNI_PRIMA_DI_RICERCARE)
    return sum(cerca_posizione(sessione, i.ana_ind_id) for i in repository.indirizzi_senza_posizione(sessione, limite, quanti))


def aggiungi_indirizzo(
    sessione: Session, soggetto_id: uuid.UUID, dati: DatiIndirizzo, utente_id: uuid.UUID | None = None
) -> IndirizzoInfo:
    _soggetto_o_errore(sessione, soggetto_id)
    i = Indirizzo(
        ana_ind_id=uuid.uuid4(),
        ana_ind_ana_sog_id=soggetto_id,
        ana_ind_creato_da=utente_id,
        ana_ind_modificato_da=utente_id,
        **_valori_indirizzo(dati),
    )
    if i.ana_ind_lat is not None and i.ana_ind_lng is not None:
        i.ana_ind_posizione_origine = OriginePosizione.MANUALE.value
    sessione.add(i)
    sessione.flush()
    _audit(sessione, "indirizzi", i.ana_ind_id, AzioneAudit.CREA, None, _riga(i), utente_id)
    _soggetto_modificato(sessione, soggetto_id, ["indirizzi"])
    _da_cercare(sessione, i)
    return _info_indirizzo(i)


def modifica_indirizzo(
    sessione: Session, indirizzo_id: uuid.UUID, dati: DatiIndirizzo, utente_id: uuid.UUID | None = None
) -> IndirizzoInfo:
    i = repository.indirizzo(sessione, indirizzo_id)
    if not i:
        raise NonTrovato("Indirizzo non trovato")
    prima = _riga(i)
    valori = _valori_indirizzo(dati)
    # Le coordinate non mandate restano come sono se l'indirizzo è lo stesso; se cambia l'indirizzo si azzerano.
    stesso = all(getattr(i, c) == valori[c] for c in _CAMPI_POSIZIONE)
    if "lat" not in dati.model_fields_set and "lng" not in dati.model_fields_set:
        valori["ana_ind_lat"] = i.ana_ind_lat if stesso else None
        valori["ana_ind_lng"] = i.ana_ind_lng if stesso else None
        if not stesso:
            i.ana_ind_posizione_origine = None
            i.ana_ind_posizione_cercata_il = None
    elif (valori["ana_ind_lat"], valori["ana_ind_lng"]) != (i.ana_ind_lat, i.ana_ind_lng):
        # Punto scritto da una persona: manuale, o nessuno se l'ha tolto.
        manuale = valori["ana_ind_lat"] is not None and valori["ana_ind_lng"] is not None
        i.ana_ind_posizione_origine = OriginePosizione.MANUALE.value if manuale else None
        i.ana_ind_posizione_cercata_il = None
    for colonna, valore in valori.items():
        setattr(i, colonna, valore)
    i.ana_ind_modificato_da = utente_id
    sessione.flush()
    _audit(sessione, "indirizzi", i.ana_ind_id, AzioneAudit.MODIFICA, prima, _riga(i), utente_id)
    _soggetto_modificato(sessione, i.ana_ind_ana_sog_id, ["indirizzi"])
    if not stesso:
        _da_cercare(sessione, i)
    return _info_indirizzo(i)


def _email_modificata(sessione: Session, r: Recapito, prima: str | None) -> None:
    eventi.pubblica(
        sessione,
        events.EMAIL_MODIFICATA,
        {"soggetto_id": r.ana_rec_ana_sog_id, "recapito_id": r.ana_rec_id, "prima": prima, "dopo": r.ana_rec_valore},
    )


_TIPI_TELEFONO = (TipoRecapito.TELEFONO.value, TipoRecapito.CELLULARE.value)


def _telefono_modificato(sessione: Session, r: Recapito, prima: str | None) -> None:
    eventi.pubblica(
        sessione,
        events.TELEFONO_MODIFICATO,
        {"soggetto_id": r.ana_rec_ana_sog_id, "recapito_id": r.ana_rec_id, "prima": prima, "dopo": r.ana_rec_valore},
    )


def _togli_principale(sessione: Session, r: Recapito, utente_id) -> None:
    """Un solo recapito principale per tipo e soggetto."""
    for altro in repository.recapiti_di(sessione, r.ana_rec_ana_sog_id):
        if altro.ana_rec_id != r.ana_rec_id and altro.ana_rec_tipo == r.ana_rec_tipo and altro.ana_rec_principale:
            altro.ana_rec_principale = False
            altro.ana_rec_modificato_da = utente_id
            _audit(
                sessione, "recapiti", altro.ana_rec_id, AzioneAudit.MODIFICA,
                {"ana_rec_principale": True}, {"ana_rec_principale": False}, utente_id,
            )


def aggiungi_recapito(
    sessione: Session, soggetto_id: uuid.UUID, dati: DatiRecapito, utente_id: uuid.UUID | None = None
) -> RecapitoInfo:
    """Telefoni salvati in E.164, email in minuscolo."""
    _soggetto_o_errore(sessione, soggetto_id)
    _controlla_referente(sessione, soggetto_id, dati.referente_id)
    r = Recapito(
        ana_rec_id=uuid.uuid4(),
        ana_rec_ana_sog_id=soggetto_id,
        ana_rec_ana_ref_id=dati.referente_id,
        ana_rec_tipo=TipoRecapito(dati.tipo).value,
        ana_rec_valore=_normalizza_recapito(dati.tipo, dati.valore),
        ana_rec_whatsapp=dati.whatsapp,
        ana_rec_principale=dati.principale,
        ana_rec_creato_da=utente_id,
        ana_rec_modificato_da=utente_id,
    )
    sessione.add(r)
    sessione.flush()
    if r.ana_rec_principale:
        _togli_principale(sessione, r, utente_id)
    _audit(sessione, "recapiti", r.ana_rec_id, AzioneAudit.CREA, None, _riga(r), utente_id)
    _soggetto_modificato(sessione, soggetto_id, ["recapiti"])
    if r.ana_rec_tipo == TipoRecapito.EMAIL.value:
        _email_modificata(sessione, r, None)
    elif r.ana_rec_tipo in _TIPI_TELEFONO:
        _telefono_modificato(sessione, r, None)
    sessione.flush()
    return _info_recapito(r)


def modifica_recapito(
    sessione: Session, recapito_id: uuid.UUID, dati: DatiRecapito, utente_id: uuid.UUID | None = None
) -> RecapitoInfo:
    r = repository.recapito(sessione, recapito_id)
    if not r:
        raise NonTrovato("Recapito non trovato")
    _controlla_referente(sessione, r.ana_rec_ana_sog_id, dati.referente_id)
    prima = _riga(r)
    email_prima = r.ana_rec_valore if r.ana_rec_tipo == TipoRecapito.EMAIL.value else None
    telefono_prima = r.ana_rec_valore if r.ana_rec_tipo in _TIPI_TELEFONO else None
    r.ana_rec_ana_ref_id = dati.referente_id
    r.ana_rec_tipo = TipoRecapito(dati.tipo).value
    r.ana_rec_valore = _normalizza_recapito(dati.tipo, dati.valore)
    r.ana_rec_whatsapp = dati.whatsapp
    r.ana_rec_principale = dati.principale
    r.ana_rec_modificato_da = utente_id
    sessione.flush()
    if r.ana_rec_principale:
        _togli_principale(sessione, r, utente_id)
    _audit(sessione, "recapiti", r.ana_rec_id, AzioneAudit.MODIFICA, prima, _riga(r), utente_id)
    _soggetto_modificato(sessione, r.ana_rec_ana_sog_id, ["recapiti"])
    if r.ana_rec_tipo == TipoRecapito.EMAIL.value and r.ana_rec_valore != email_prima:
        _email_modificata(sessione, r, email_prima)
    elif r.ana_rec_tipo in _TIPI_TELEFONO and r.ana_rec_valore != telefono_prima:
        _telefono_modificato(sessione, r, telefono_prima)
    sessione.flush()
    return _info_recapito(r)


# =====================================================================
# Contatti (timeline)
# =====================================================================


def _collega_allegato(
    sessione: Session, contatto_id: uuid.UUID, documento_id: uuid.UUID, utente_id, provenienza: str | None = None
) -> None:
    if documenti.get(sessione, documento_id) is None:
        raise ErroreAnagrafiche(f"Documento {documento_id} non trovato")
    cdo = ContattoDocumento(
        ana_cdo_id=uuid.uuid4(),
        ana_cdo_ana_con_id=contatto_id,
        ana_cdo_cor_doc_id=documento_id,
        ana_cdo_provenienza=provenienza,
        ana_cdo_creato_da=utente_id,
        ana_cdo_modificato_da=utente_id,
    )
    sessione.add(cdo)
    sessione.flush()
    _audit(sessione, "contatti_documenti", cdo.ana_cdo_id, AzioneAudit.CREA, None, _riga(cdo), utente_id)


def _allegati(sessione: Session, contatti: list[Contatto]) -> dict[uuid.UUID, list[AllegatoInfo]]:
    """Allegati di ogni contatto, con il PDF convertito (per DWG/DXF) se esiste."""
    risultato: dict[uuid.UUID, list[AllegatoInfo]] = {}
    derivati: dict[tuple[str, uuid.UUID], list[DocumentoInfo]] = {}
    for cdo in repository.allegati_di(sessione, [c.ana_con_id for c in contatti]):
        d = documenti.get(sessione, cdo.ana_cdo_cor_doc_id)
        if d is None:
            continue
        pdf_id = None
        if d.riferimento_id is not None:
            chiave = (d.modulo, d.riferimento_id)
            if chiave not in derivati:
                derivati[chiave] = documenti.di(sessione, d.modulo, d.riferimento_id)
            pdf_id = next((x.id for x in derivati[chiave] if x.origine_id == d.id), None)
        risultato.setdefault(cdo.ana_cdo_ana_con_id, []).append(
            AllegatoInfo(
                documento_id=d.id,
                nome_originale=d.nome_originale,
                estensione=d.estensione,
                dimensione=d.dimensione,
                stato_conversione=d.stato_conversione.value,
                pdf_id=pdf_id,
                provenienza=cdo.ana_cdo_provenienza,
            )
        )
    return risultato


def _con_allegati(sessione: Session, contatti: list[Contatto]) -> list[ContattoInfo]:
    allegati = _allegati(sessione, contatti)
    return [
        _info_contatto(
            c,
            allegati.get(c.ana_con_id),
            # La sessione tiene in memoria le schede già lette: una lettura per scheda, non per contatto.
            repository.soggetto(sessione, c.ana_con_suggerito_ana_sog_id)
            if c.ana_con_ana_sog_id is None and c.ana_con_suggerito_ana_sog_id
            else None,
        )
        for c in contatti
    ]


def get_contatto(sessione: Session, contatto_id: uuid.UUID) -> ContattoInfo | None:
    c = repository.contatto(sessione, contatto_id)
    return _con_allegati(sessione, [c])[0] if c else None


def registra_contatto(sessione: Session, dati: NuovoContatto, utente_id: uuid.UUID | None = None) -> ContattoInfo:
    """Registra una telefonata, un WhatsApp, un'email o una nota nella timeline.

    Idempotente su (canale, id_esterno): se il contatto è già registrato lo restituisce senza duplicarlo.
    Se il soggetto non è indicato lo riconosce dal mittente; se non lo trova il contatto va nella coda
    "da abbinare".
    """
    if dati.data_ora.tzinfo is None:
        raise ErroreAnagrafiche("Data e ora devono avere il fuso orario")
    canale = Canale(dati.canale)
    id_esterno = _testo(dati.id_esterno)
    if id_esterno:
        esistente = repository.contatto_per_id_esterno(sessione, canale.value, id_esterno)
        if esistente:
            return _con_allegati(sessione, [esistente])[0]

    mittente = _normalizza_mittente(canale, dati.mittente)
    soggetto_id, referente_id = dati.soggetto_id, dati.referente_id
    if soggetto_id is not None:
        _soggetto_o_errore(sessione, soggetto_id)
        _controlla_referente(sessione, soggetto_id, referente_id)
    else:
        if referente_id is not None:
            raise ErroreAnagrafiche("Il referente richiede il soggetto")
        soggetto_id, referente_id = _trova_da_mittente(sessione, canale, mittente)
    if canale == Canale.NOTA and soggetto_id is None:
        raise ErroreAnagrafiche("Una nota va sempre collegata a un soggetto")

    c = Contatto(
        ana_con_id=uuid.uuid4(),
        ana_con_ana_sog_id=soggetto_id,
        ana_con_ana_ref_id=referente_id,
        ana_con_cor_ute_id=dati.operatore_id,
        ana_con_canale=canale.value,
        ana_con_direzione=Direzione(dati.direzione).value if dati.direzione else None,
        ana_con_data_ora=dati.data_ora,
        ana_con_oggetto=_testo(dati.oggetto),
        ana_con_testo=dati.testo,
        ana_con_durata_sec=dati.durata_sec,
        ana_con_esito=_testo(dati.esito),
        ana_con_id_esterno=id_esterno,
        ana_con_mittente=mittente,
        ana_con_nome_mittente=_testo(dati.nome_mittente),
        ana_con_creato_da=utente_id,
        ana_con_modificato_da=utente_id,
    )
    try:
        with sessione.begin_nested():
            sessione.add(c)
            sessione.flush()
    except IntegrityError:
        # Stesso contatto registrato in parallelo da un'altra richiesta.
        esistente = repository.contatto_per_id_esterno(sessione, canale.value, id_esterno or "")
        if esistente:
            return _con_allegati(sessione, [esistente])[0]
        raise

    for documento_id in dict.fromkeys(dati.allegati):
        _collega_allegato(sessione, c.ana_con_id, documento_id, utente_id)
    _audit(sessione, "contatti", c.ana_con_id, AzioneAudit.CREA, None, _riga(c), utente_id)
    eventi.pubblica(
        sessione,
        events.CONTATTO_REGISTRATO,
        {
            "contatto_id": c.ana_con_id,
            "soggetto_id": c.ana_con_ana_sog_id,
            "canale": c.ana_con_canale,
            "direzione": c.ana_con_direzione,
        },
    )
    return _con_allegati(sessione, [c])[0]


def aggiungi_nota(
    sessione: Session,
    soggetto_id: uuid.UUID,
    testo: str,
    utente_id: uuid.UUID | None = None,
    data_ora: datetime | None = None,
) -> ContattoInfo:
    return registra_contatto(
        sessione,
        NuovoContatto(
            canale=Canale.NOTA,
            data_ora=data_ora or datetime.now(UTC),
            soggetto_id=soggetto_id,
            operatore_id=utente_id,
            testo=testo,
        ),
        utente_id,
    )


def timeline(
    sessione: Session, soggetto_id: uuid.UUID, filtri: FiltriTimeline | None = None
) -> list[ContattoInfo]:
    """Tutte le comunicazioni del soggetto, ordinate sul momento reale (per default dal più recente)."""
    _soggetto_o_errore(sessione, soggetto_id)
    f = filtri or FiltriTimeline()
    contatti = repository.timeline(
        sessione,
        soggetto_id,
        canale=f.canale.value if f.canale else None,
        direzione=f.direzione.value if f.direzione else None,
        dal=f.dal,
        al=f.al,
        operatore_id=f.operatore_id,
        piu_recenti_prima=f.piu_recenti_prima,
        limite=f.limite,
        salta=f.salta,
    )
    return _con_allegati(sessione, contatti)


def _accorcia(testo: str | None, massimo: int = 160) -> str | None:
    return " ".join(testo[: massimo * 4].split())[:massimo] if testo else None


def conversazioni(sessione: Session, filtri: FiltriConversazioni | None = None) -> list[ConversazioneInfo]:
    """Un elemento per soggetto con il suo ultimo contatto, dal più recente (con `tutti` in ordine di nome).

    `da_rispondere`: l'ultimo contatto, escluse le note, è un messaggio del cliente o una sua chiamata persa.
    """
    f = filtri or FiltriConversazioni()
    righe = repository.conversazioni(
        sessione,
        canale=f.canale.value if f.canale else None,
        da_rispondere=f.da_rispondere,
        tutti=f.tutti,
        testo=f.testo,
        telefono=_telefono_cercato(f.testo),
        tipo=f.tipo.value if f.tipo else None,
        ruolo=f.ruolo.value if f.ruolo else None,
        stato=f.stato.value if f.stato else None,
        stato_validazione=f.stato_validazione.value if f.stato_validazione else None,
        agente_id=f.agente_id,
        limite=f.limite,
        salta=f.salta,
    )
    ids = [s.ana_sog_id for s, _, _ in righe]
    telefoni: dict[uuid.UUID, str] = {}
    email: dict[uuid.UUID, str] = {}
    comuni: dict[uuid.UUID, str] = {}
    for r in repository.recapiti_di_molti(sessione, ids):  # prima i principali
        (email if r.ana_rec_tipo == TipoRecapito.EMAIL.value else telefoni).setdefault(r.ana_rec_ana_sog_id, r.ana_rec_valore)
    for i in repository.indirizzi_di_molti(sessione, ids):
        if i.ana_ind_comune:
            comuni.setdefault(i.ana_ind_ana_sog_id, i.ana_ind_comune)
    return [
        ConversazioneInfo(
            soggetto=_info_soggetto(s),
            ultimo=UltimoContatto(
                canale=Canale(c.ana_con_canale),
                direzione=Direzione(c.ana_con_direzione) if c.ana_con_direzione else None,
                data_ora=c.ana_con_data_ora,
                oggetto=_accorcia(c.ana_con_oggetto),
                testo=_accorcia(c.ana_con_testo),
                durata_sec=c.ana_con_durata_sec,
                esito=c.ana_con_esito,
            )
            if c
            else None,
            da_rispondere=aspetta,
            telefono=telefoni.get(s.ana_sog_id),
            email=email.get(s.ana_sog_id),
            comune=comuni.get(s.ana_sog_id),
        )
        for s, c, aspetta in righe
    ]


def conteggi_viste(sessione: Session) -> ConteggiViste:
    """I numeri accanto alle viste di Anagrafiche."""
    totale, da_rispondere, canali = repository.conta_conversazioni(sessione)
    attivi, archiviati, ruoli = repository.conta_soggetti(sessione)
    return ConteggiViste(
        conversazioni=totale,
        da_rispondere=da_rispondere,
        da_abbinare=repository.conta_da_abbinare(sessione),
        canali={c: canali.get(c.value, 0) for c in Canale if c != Canale.CANTIERE},
        contatti=attivi,
        ruoli={r: ruoli.get(r.value, 0) for r in RuoloSoggetto},
        archiviati=archiviati,
    )


def coda_da_abbinare(
    sessione: Session, limite: int = 100, salta: int = 0, mittente: str | None = None
) -> list[ContattoInfo]:
    """Contatti arrivati da numeri o indirizzi sconosciuti, dal più recente. `mittente`: solo quel numero."""
    return _con_allegati(
        sessione, repository.timeline(sessione, None, limite=limite, salta=salta, mittente=mittente)
    )


# =====================================================================
# Risposte WhatsApp (specifica 01, sezione 5.2)
# =====================================================================


def finestre_whatsapp(
    sessione: Session, soggetto_id: uuid.UUID | None = None, numero: str | None = None
) -> list[FinestraWhatsApp]:
    """Numeri a cui si può rispondere su WhatsApp, prima chi ha scritto per ultimo.

    Con `soggetto_id` i numeri che hanno scritto a quel soggetto; altrimenti il `numero` non ancora abbinato.
    """
    if soggetto_id is not None:
        _soggetto_o_errore(sessione, soggetto_id)
    elif not numero:
        raise ErroreAnagrafiche("Indica il soggetto o il numero")
    numero = normalizza_telefono(numero) if numero else None
    ultimi: dict[str, Contatto] = {}  # ultimo WhatsApp scambiato con ogni numero
    entrate: dict[str, Contatto] = {}  # ultimo scritto dal cliente
    for c in repository.whatsapp_dal_piu_recente(sessione, soggetto_id, numero):
        ultimi.setdefault(c.ana_con_mittente, c)
        if c.ana_con_direzione == Direzione.ENTRATA:
            entrate.setdefault(c.ana_con_mittente, c)
    adesso = datetime.now(UTC)
    return [
        FinestraWhatsApp(
            numero=n,
            referente_id=entrata.ana_con_ana_ref_id,
            scade_il=entrata.ana_con_data_ora + DURATA_FINESTRA_WHATSAPP,
            aperta=adesso < entrata.ana_con_data_ora + DURATA_FINESTRA_WHATSAPP,
            ultimo_contatto_id=ultimi[n].ana_con_id,
            da_rispondere=ultimi[n].ana_con_id == entrata.ana_con_id,
        )
        for n, entrata in entrate.items()
    ]


def prepara_risposta(
    sessione: Session,
    dati: NuovaRisposta,
    utente_id: uuid.UUID,
    file: bytes | BinaryIO | None = None,
    nome_file: str | None = None,
) -> RichiestaMessaggio:
    """Controlla la risposta e salva l'allegato. L'invio si fa con `invia_risposta`, dopo il commit:
    la coda di Integrazioni legge l'allegato da un'altra sessione."""
    messaggi()  # se WhatsApp non è configurato si dice subito
    testo = dati.testo.strip()
    if not testo and file is None:
        raise ErroreAnagrafiche("Scrivi un messaggio o allega un file")
    if len(testo) > MAX_TESTO_WHATSAPP:
        raise ErroreAnagrafiche(f"Il messaggio è troppo lungo: al massimo {MAX_TESTO_WHATSAPP} caratteri")
    if spazio := _DA_COMPLETARE.search(testo):
        raise ErroreAnagrafiche(f"Completa la parte tra parentesi quadre prima di inviare: {spazio[0]}")
    finestre = finestre_whatsapp(sessione, dati.soggetto_id, dati.numero)
    if not finestre:
        raise ErroreAnagrafiche("Questo numero non ha mai scritto su WhatsApp")
    if not finestre[0].aperta:
        raise ErroreAnagrafiche(
            "Sono passate più di 24 ore dall'ultimo messaggio del cliente: telefona o scrivi dall'app WhatsApp"
        )
    allegati = []
    if file is not None:
        allegati = [documenti.salva(sessione, file, MODULO, nome_file or "file", dati.soggetto_id, utente_id)]
    return RichiestaMessaggio(
        canale=CanaleMessaggio.WHATSAPP,
        destinatario=finestre[0].numero,
        testo=testo,
        allegati=allegati,
        modulo_origine=MODULO,
        riferimento_id=dati.soggetto_id,
        chiave_idempotenza=f"anagrafiche:{utente_id}:{dati.chiave}",
        operatore_id=utente_id,
    )


def invia_risposta(richiesta: RichiestaMessaggio) -> uuid.UUID:
    """Consegna la risposta a Integrazioni, che la invia e la registra nella conversazione."""
    return uuid.UUID(messaggi().invia_messaggio(richiesta))


def _recapito_del_soggetto(sessione: Session, soggetto_id: uuid.UUID, valore: str, tipi: set[str]) -> Recapito | None:
    return next(
        (r for r in repository.recapiti_di(sessione, soggetto_id) if r.ana_rec_tipo in tipi and r.ana_rec_valore == valore),
        None,
    )


def prepara_email(
    sessione: Session,
    dati: NuovaEmail,
    utente_id: uuid.UUID,
    file: bytes | BinaryIO | None = None,
    nome_file: str | None = None,
) -> RichiestaMessaggio:
    """Controlla l'email scritta al cliente e salva l'allegato. L'invio si fa con `invia_risposta`, dopo il commit."""
    s = _soggetto_o_errore(sessione, dati.soggetto_id)
    testo = dati.testo.strip()
    if not testo:
        raise ErroreAnagrafiche("Scrivi il testo dell'email")
    if spazio := _DA_COMPLETARE.search(testo):
        raise ErroreAnagrafiche(f"Completa la parte tra parentesi quadre prima di inviare: {spazio[0]}")
    destinatario = normalizza_email(dati.destinatario)
    pec = normalizza_email(s.ana_sog_pec) if s.ana_sog_pec else None
    if destinatario != pec and not _recapito_del_soggetto(sessione, s.ana_sog_id, destinatario, {TipoRecapito.EMAIL.value}):
        raise ErroreAnagrafiche("L'indirizzo non è tra le email del cliente: aggiungilo prima nei recapiti")
    allegati = []
    if file is not None:
        allegati = [documenti.salva(sessione, file, MODULO, nome_file or "file", s.ana_sog_id, utente_id)]
    return RichiestaMessaggio(
        canale=CanaleMessaggio.EMAIL,
        destinatario=destinatario,
        oggetto=dati.oggetto.strip() or "Tomellini Corporation",
        testo=testo,
        allegati=allegati,
        modulo_origine=MODULO,
        riferimento_id=s.ana_sog_id,
        chiave_idempotenza=f"anagrafiche:{utente_id}:{dati.chiave}",
        operatore_id=utente_id,
    )


def registra_whatsapp_da_app(
    sessione: Session, soggetto_id: uuid.UUID, dati: WhatsAppDaApp, utente_id: uuid.UUID
) -> ContattoInfo:
    """Salva nella conversazione un WhatsApp che una persona ha mandato dall'app del telefono."""
    _soggetto_o_errore(sessione, soggetto_id)
    numero = normalizza_telefono(dati.numero)
    r = _recapito_del_soggetto(sessione, soggetto_id, numero, {TipoRecapito.CELLULARE.value, TipoRecapito.TELEFONO.value})
    if r is None:
        raise ErroreAnagrafiche("Il numero non è tra i telefoni del cliente")
    return registra_contatto(
        sessione,
        NuovoContatto(
            canale=Canale.WHATSAPP,
            direzione=Direzione.USCITA,
            data_ora=datetime.now(UTC),
            soggetto_id=soggetto_id,
            referente_id=r.ana_rec_ana_ref_id,
            operatore_id=utente_id,
            mittente=numero,
            testo=dati.testo.strip(),
            esito=ESITO_DA_APP,
            id_esterno=f"da_app:{utente_id}:{dati.chiave}",
        ),
        utente_id,
    )


def abbina_contatto(
    sessione: Session, contatto_id: uuid.UUID, abbinamento: Abbinamento, utente_id: uuid.UUID | None = None
) -> ContattoInfo:
    """Collega un contatto della coda a un soggetto.

    Con `salva_recapito` il mittente diventa un recapito del soggetto, e gli altri contatti in coda
    con lo stesso mittente vengono abbinati anche loro.
    """
    c = _contatto_o_errore(sessione, contatto_id)
    _soggetto_o_errore(sessione, abbinamento.soggetto_id)
    _controlla_referente(sessione, abbinamento.soggetto_id, abbinamento.referente_id)

    da_abbinare = [c]
    if abbinamento.salva_recapito and c.ana_con_mittente:
        tipo = TipoRecapito.EMAIL if c.ana_con_canale == Canale.EMAIL else TipoRecapito.CELLULARE
        gia_presente = any(
            r.ana_rec_valore == c.ana_con_mittente
            for r in repository.recapiti_di(sessione, abbinamento.soggetto_id)
        )
        if not gia_presente:
            aggiungi_recapito(
                sessione,
                abbinamento.soggetto_id,
                DatiRecapito(
                    tipo=tipo,
                    valore=c.ana_con_mittente,
                    referente_id=abbinamento.referente_id,
                    whatsapp=c.ana_con_canale == Canale.WHATSAPP,
                ),
                utente_id,
            )
        da_abbinare += [
            altro
            for altro in repository.timeline(sessione, None, limite=1000)
            if altro.ana_con_id != c.ana_con_id and altro.ana_con_mittente == c.ana_con_mittente
        ]

    for contatto in da_abbinare:
        prima = {"ana_con_ana_sog_id": contatto.ana_con_ana_sog_id, "ana_con_ana_ref_id": contatto.ana_con_ana_ref_id}
        contatto.ana_con_ana_sog_id = abbinamento.soggetto_id
        contatto.ana_con_ana_ref_id = abbinamento.referente_id
        contatto.ana_con_modificato_da = utente_id
        sessione.flush()
        _audit(
            sessione, "contatti", contatto.ana_con_id, AzioneAudit.MODIFICA, prima,
            {"ana_con_ana_sog_id": abbinamento.soggetto_id, "ana_con_ana_ref_id": abbinamento.referente_id},
            utente_id,
        )
    return _con_allegati(sessione, [c])[0]


# =====================================================================
# Contatti automatici (specifica 01, sezione 5.8)
# =====================================================================


def cerca_schede_esistenti(sessione: Session, dati: DatiMittente, limite: int = 5) -> list[PossibileDuplicato]:
    """Schede che potrebbero già essere di chi ha scritto: stessa email o PEC, nome uguale o simile
    (anche tra i referenti), stesso telefono o stesso dominio email. Il mittente lo controlla già `registra_contatto`."""
    trovate: dict[uuid.UUID, tuple[float, str]] = {}

    def aggiungi(soggetto_id: uuid.UUID, motivo: str, punteggio: float) -> None:
        if punteggio > trovate.get(soggetto_id, (0.0, ""))[0]:
            trovate[soggetto_id] = (punteggio, motivo)

    email = normalizza_email(dati.email)
    if email:
        for r in repository.recapiti_con_valore(sessione, [email]):
            aggiungi(r.ana_rec_ana_sog_id, "stessa email", 0.95)
        for s in repository.soggetti_con_pec(sessione, email):
            aggiungi(s.ana_sog_id, "stessa email", 0.95)
        if dominio := _dominio(email):
            for soggetto_id, _ in repository.soggetti_con_dominio_email(sessione, [dominio]):
                aggiungi(soggetto_id, f"stesso dominio email ({dominio})", 0.6)
    if dati.telefono:
        for r in repository.recapiti_con_valore(sessione, [normalizza_telefono(dati.telefono)]):
            aggiungi(r.ana_rec_ana_sog_id, "stesso telefono", 0.95)

    cercati = {
        n
        for n in (_nome_confrontabile(dati.ditta, None, None), _nome_confrontabile(None, dati.nome, dati.cognome))
        if len(n) >= 3
    }
    if cercati:
        schede = [(i, _nome_confrontabile(*nomi)) for i, *nomi in repository.nomi_soggetti(sessione)]
        schede += [(i, _nome_confrontabile(None, *nomi)) for i, *nomi in repository.nomi_referenti(sessione)]
        for soggetto_id, confronto in schede:
            for nome in cercati if confronto else ():
                somiglianza = 1.0 if confronto == nome else SequenceMatcher(None, nome, confronto).ratio()
                if somiglianza >= SOGLIA_SOMIGLIANZA_NOME:
                    aggiungi(soggetto_id, "stesso nome" if somiglianza == 1 else "nome simile", round(0.9 * somiglianza, 2))

    ordinate = sorted(trovate.items(), key=lambda kv: -kv[1][0])[:limite]
    return [
        PossibileDuplicato(soggetto=_info_soggetto(repository.soggetto(sessione, i)), motivi=[motivo], punteggio=punteggio)
        for i, (punteggio, motivo) in ordinate
    ]


def _azienda_del_dominio(sessione: Session, email: str) -> Soggetto | None:
    """L'unica azienda attiva con quel dominio: in un'altra sua email, oppure uguale al suo nome
    (ferramentaveneta.com → Ferramenta Veneta Srl). Con più aziende possibili non sceglie."""
    dominio = _dominio(email)
    if not dominio:
        return None
    trovate = {i for i, _ in repository.soggetti_con_dominio_email(sessione, [dominio])}
    etichetta = re.sub(r"[^a-z0-9]", "", dominio.split(".")[-2]) if "." in dominio else ""
    if len(etichetta) >= 5:
        trovate |= {
            i
            for i, ragione_sociale, *_ in repository.nomi_soggetti(sessione)
            if ragione_sociale and _nome_confrontabile(ragione_sociale, None, None).replace(" ", "") == etichetta
        }
    schede = [s for i in trovate if (s := repository.soggetto(sessione, i)).ana_sog_stato == StatoSoggetto.ATTIVO]
    return schede[0] if len(schede) == 1 and schede[0].ana_sog_tipo == TipoSoggetto.AZIENDA else None


def collega_ad_azienda(
    sessione: Session, contatto_id: uuid.UUID, dati: DatiMittente, autore: uuid.UUID | None = None
) -> SoggettoInfo | None:
    """Chi scrive dall'email di un'azienda già in anagrafica diventa un suo referente, con email e telefono.

    Senza nome (es. info@) l'email va all'azienda. None se l'azienda non si riconosce o il contatto è già abbinato.
    """
    c = _contatto_o_errore(sessione, contatto_id)
    if c.ana_con_canale != Canale.EMAIL or not c.ana_con_mittente:
        return None
    repository.blocca_mittente(sessione, c.ana_con_mittente)
    sessione.refresh(c, with_for_update=True)
    if c.ana_con_ana_sog_id or _trova_da_mittente(sessione, Canale.EMAIL, c.ana_con_mittente)[0]:
        return None
    s = _azienda_del_dominio(sessione, c.ana_con_mittente)
    if s is None:
        return None
    referente_id = None
    if nome := _nome_confrontabile(None, dati.nome, dati.cognome):
        referente_id = next(
            (
                r.ana_ref_id
                for r in repository.referenti_di(sessione, s.ana_sog_id)
                if _nome_confrontabile(None, r.ana_ref_nome, r.ana_ref_cognome) == nome
            ),
            None,
        ) or aggiungi_referente(sessione, s.ana_sog_id, DatiReferente(nome=dati.nome, cognome=dati.cognome), autore).id
    if referente_id and dati.telefono:
        numero = normalizza_telefono(dati.telefono)
        if not repository.recapiti_con_valore(sessione, [numero]):
            _aggiungi_telefono(sessione, s.ana_sog_id, numero, referente_id, autore)
    abbina_contatto(
        sessione,
        contatto_id,
        Abbinamento(soggetto_id=s.ana_sog_id, referente_id=referente_id, salva_recapito=True),
        autore,
    )
    return _info_soggetto(s)


def _aggiungi_telefono(
    sessione: Session, soggetto_id: uuid.UUID, numero: str, referente_id: uuid.UUID | None, autore: uuid.UUID | None
) -> None:
    tipo = TipoRecapito.CELLULARE if numero.startswith("+393") else TipoRecapito.TELEFONO
    aggiungi_recapito(sessione, soggetto_id, DatiRecapito(tipo=tipo, valore=numero, referente_id=referente_id), autore)


def inserisci_mittente(
    sessione: Session,
    contatto_id: uuid.UUID,
    dati: DatiMittente,
    autore: uuid.UUID | None = None,
    *,
    confermato: bool = False,
    persona_nuova: bool = False,
) -> EsitoInserimento:
    """Crea la scheda di chi ha scritto e le collega tutti i suoi contatti da abbinare.

    Prima controlla chi c'è già: con lo stesso numero collega a quella scheda; con email o nome già presenti
    non crea e non collega, ma lascia il suggerimento in "da abbinare".
    Con `confermato` (lo ha deciso una persona) basta un solo nome; con `persona_nuova` le schede simili non fermano.
    """
    c = _contatto_o_errore(sessione, contatto_id)
    if not c.ana_con_mittente:
        raise ErroreAnagrafiche("Il contatto non ha un mittente")
    nomi = [_testo(dati.nome), _testo(dati.cognome)]
    if not (_testo(dati.ditta) or (any(nomi) if confermato else all(nomi))):
        raise ErroreAnagrafiche(
            "Serve almeno il nome o la ditta" if confermato else "Servono nome e cognome, oppure la ditta"
        )
    repository.blocca_mittente(sessione, c.ana_con_mittente)
    sessione.refresh(c, with_for_update=True)
    if c.ana_con_ana_sog_id is not None:  # abbinato nel frattempo
        return EsitoInserimento(soggetto_id=c.ana_con_ana_sog_id)

    soggetto_id, referente_id = _trova_da_mittente(sessione, Canale(c.ana_con_canale), c.ana_con_mittente)
    creato = soggetto_id is None
    if creato:
        if c.ana_con_canale == Canale.EMAIL:
            dati = dati.model_copy(update={"email": c.ana_con_mittente})
        simili = [] if persona_nuova else cerca_schede_esistenti(sessione, dati)
        if simili:
            prima = {"ana_con_suggerito_ana_sog_id": c.ana_con_suggerito_ana_sog_id}
            c.ana_con_suggerito_ana_sog_id = simili[0].soggetto.id
            c.ana_con_modificato_da = autore
            sessione.flush()
            _audit(
                sessione, "contatti", c.ana_con_id, AzioneAudit.MODIFICA, prima,
                {"ana_con_suggerito_ana_sog_id": c.ana_con_suggerito_ana_sog_id}, autore,
            )
            return EsitoInserimento(simili=simili)
        ditta = _testo(dati.ditta)
        ruolo = dati.ruolo or (RuoloSoggetto.POTENZIALE if c.ana_con_canale == Canale.WHATSAPP else None)
        ruoli = [ruolo] if ruolo else []
        if ditta:
            soggetto_id = crea_soggetto(
                sessione, DatiSoggetto(tipo=TipoSoggetto.AZIENDA, ruoli=ruoli, ragione_sociale=ditta), autore
            ).id
            if _testo(dati.nome) or _testo(dati.cognome):
                referente_id = aggiungi_referente(
                    sessione, soggetto_id, DatiReferente(nome=dati.nome, cognome=dati.cognome), autore
                ).id
        else:
            soggetto_id = crea_soggetto(
                sessione,
                DatiSoggetto(tipo=TipoSoggetto.PRIVATO, ruoli=ruoli, nome=dati.nome, cognome=dati.cognome),
                autore,
            ).id
        if dati.email:
            aggiungi_recapito(
                sessione,
                soggetto_id,
                DatiRecapito(tipo=TipoRecapito.EMAIL, valore=dati.email, referente_id=referente_id),
                autore,
            )
        if dati.telefono:
            _aggiungi_telefono(sessione, soggetto_id, normalizza_telefono(dati.telefono), referente_id, autore)
    abbina_contatto(
        sessione,
        contatto_id,
        Abbinamento(soggetto_id=soggetto_id, referente_id=referente_id, salva_recapito=True),
        autore,
    )
    return EsitoInserimento(soggetto_id=soggetto_id, creato=creato)


def schede_senza_ruolo(sessione: Session) -> list[uuid.UUID]:
    """Soggetti attivi senza ruolo che ci hanno scritto su WhatsApp o per email."""
    return repository.soggetti_senza_ruolo(sessione, [Canale.WHATSAPP.value, Canale.EMAIL.value])


def assegna_ruolo_se_manca(
    sessione: Session, soggetto_id: uuid.UUID, ruolo: RuoloSoggetto, autore: uuid.UUID | None = None
) -> bool:
    """Dà il ruolo solo a una scheda che non ne ha nessuno: un ruolo già scelto non si tocca."""
    s = _soggetto_o_errore(sessione, soggetto_id)
    sessione.refresh(s, with_for_update=True)
    if s.ana_sog_ruoli:
        return False
    modifica_soggetto(sessione, soggetto_id, ModificaSoggetto(ruoli=[ruolo]), autore)
    return True


def segna_cliente(sessione: Session, soggetto_id: uuid.UUID, autore: uuid.UUID | None = None) -> None:
    """Alla nascita di una commessa: aggiunge Cliente e toglie Potenziale. Gli altri ruoli restano."""
    s = _soggetto_o_errore(sessione, soggetto_id)
    sessione.refresh(s, with_for_update=True)
    ruoli = {RuoloSoggetto(r) for r in s.ana_sog_ruoli or []} - {RuoloSoggetto.POTENZIALE} | {RuoloSoggetto.CLIENTE}
    modifica_soggetto(sessione, soggetto_id, ModificaSoggetto(ruoli=sorted(ruoli)), autore)


def fissa_appuntamento(
    sessione: Session, contatto_id: uuid.UUID, dati: DatiAppuntamento, utente_id: uuid.UUID | None = None
) -> ContattoInfo:
    """Esito "appuntamento fissato": crea l'evento nel calendario del Core, collegato al soggetto e al contatto."""
    c = _contatto_o_errore(sessione, contatto_id)
    if c.ana_con_ana_sog_id is None:
        raise ErroreAnagrafiche("Abbina prima il contatto a un soggetto")
    if c.ana_con_cor_cal_id is not None:
        raise ErroreAnagrafiche("Per questo contatto è già stato fissato un appuntamento")
    partecipanti = list(dict.fromkeys([*dati.partecipanti, *([utente_id] if utente_id else [])]))
    try:
        appuntamento_id = calendario.crea_evento(
            sessione,
            titolo=dati.titolo,
            inizio=dati.inizio,
            fine=dati.fine,
            luogo=dati.luogo,
            descrizione=f"Fissato dal contatto {c.ana_con_canale} del {c.ana_con_data_ora:%d/%m/%Y}",
            partecipanti=partecipanti,
            modulo=MODULO,
            riferimento_id=c.ana_con_ana_sog_id,
            utente_id=utente_id,
        )
    except ErroreCore as e:  # errori di validazione del Core (es. orari)
        raise ErroreAnagrafiche(str(e)) from e
    prima = {"ana_con_esito": c.ana_con_esito, "ana_con_cor_cal_id": None}
    c.ana_con_esito = ESITO_APPUNTAMENTO_FISSATO
    c.ana_con_cor_cal_id = appuntamento_id
    c.ana_con_modificato_da = utente_id
    sessione.flush()
    _audit(
        sessione, "contatti", c.ana_con_id, AzioneAudit.MODIFICA, prima,
        {"ana_con_esito": ESITO_APPUNTAMENTO_FISSATO, "ana_con_cor_cal_id": appuntamento_id}, utente_id,
    )
    eventi.pubblica(
        sessione,
        events.APPUNTAMENTO_FISSATO,
        {"contatto_id": c.ana_con_id, "soggetto_id": c.ana_con_ana_sog_id, "appuntamento_id": appuntamento_id},
    )
    return _con_allegati(sessione, [c])[0]


# =====================================================================
# Documenti
# =====================================================================


def allega_documento(
    sessione: Session,
    contatto_id: uuid.UUID,
    file: bytes | BinaryIO,
    nome_originale: str,
    utente_id: uuid.UUID | None = None,
) -> ContattoInfo:
    """Salva il file tramite core.documenti (DWG/DXF vengono convertiti in PDF) e lo collega al contatto."""
    _contatto_o_errore(sessione, contatto_id)
    documento_id = documenti.salva(sessione, file, MODULO, nome_originale, contatto_id, utente_id)
    _collega_allegato(sessione, contatto_id, documento_id, utente_id)
    return get_contatto(sessione, contatto_id)


def salva_documento_soggetto(
    sessione: Session,
    soggetto_id: uuid.UUID,
    file: bytes | BinaryIO,
    nome_originale: str,
    utente_id: uuid.UUID | None = None,
) -> DocumentoInfo:
    """Documento caricato direttamente nella scheda del soggetto (non legato a un contatto)."""
    _soggetto_o_errore(sessione, soggetto_id)
    documento_id = documenti.salva(sessione, file, MODULO, nome_originale, soggetto_id, utente_id)
    _soggetto_modificato(sessione, soggetto_id, ["documenti"])
    return documenti.get(sessione, documento_id)


def documenti_soggetto(sessione: Session, soggetto_id: uuid.UUID) -> list[DocumentoInfo]:
    """Tutti i file del soggetto: quelli della scheda e gli allegati della timeline, compresi i PDF convertiti."""
    _soggetto_o_errore(sessione, soggetto_id)
    trovati: dict[uuid.UUID, DocumentoInfo] = {d.id: d for d in documenti.di(sessione, MODULO, soggetto_id)}
    contatti_id = repository.contatti_id_di(sessione, soggetto_id)
    riferimenti: set[tuple[str, uuid.UUID]] = set()
    for cdo in repository.allegati_di(sessione, contatti_id):
        d = documenti.get(sessione, cdo.ana_cdo_cor_doc_id)
        if d is None or d.stato != "attivo":
            continue
        trovati[d.id] = d
        if d.riferimento_id is not None:
            riferimenti.add((d.modulo, d.riferimento_id))
    for modulo, riferimento_id in riferimenti:
        for d in documenti.di(sessione, modulo, riferimento_id):
            if d.origine_id in trovati:
                trovati[d.id] = d
    return sorted(trovati.values(), key=lambda d: d.creato_il, reverse=True)


# =====================================================================
# Foto e video del soggetto, cantieri nella cronologia (dagli eventi di Cantieri)
# =====================================================================

_ESTENSIONI_FOTO = {"jpg", "jpeg", "png", "webp", "gif", "heic", "heif"}
_ESTENSIONI_VIDEO = {"mp4", "mov", "m4v", "webm", "3gp"}
_PROVENIENZA_CANALE = {
    Canale.WHATSAPP.value: "WhatsApp",
    Canale.EMAIL.value: "Email",
    Canale.TELEFONO.value: "Telefonata",
    Canale.NOTA.value: "Nota",
    Canale.CANTIERE.value: "Cantiere",
}
_FASI = {"prima", "durante", "dopo"}


def _tipo_media(d: DocumentoInfo) -> str | None:
    """'foto', 'video' o None. Conta l'estensione, non il tipo dichiarato da chi ha mandato il file."""
    estensione = (d.estensione or "").lower().lstrip(".")
    if estensione in _ESTENSIONI_FOTO:
        return "foto"
    if estensione in _ESTENSIONI_VIDEO:
        return "video"
    return None


def foto_e_video_soggetto(sessione: Session, soggetto_id: uuid.UUID) -> list[FotoSoggetto]:
    """Tutte le foto e i video del soggetto, ognuno una volta sola, dal più recente, con la provenienza.

    Arrivano dalla scheda ("Scheda cliente"), dagli allegati della cronologia (es. "WhatsApp") e dalle foto
    di cantiere collegate dagli eventi di Cantieri (es. "Cantiere C-2026/004 · prima"). Uso interno: il cliente
    non le vede mai.
    """
    _soggetto_o_errore(sessione, soggetto_id)
    trovate: dict[uuid.UUID, FotoSoggetto] = {}
    contatti = {c.ana_con_id: c for c in repository.contatti_di(sessione, soggetto_id)}
    for cdo in repository.allegati_di(sessione, contatti):
        d = documenti.get(sessione, cdo.ana_cdo_cor_doc_id)
        if d is None or d.stato != "attivo" or d.id in trovate or not (tipo := _tipo_media(d)):
            continue
        provenienza = cdo.ana_cdo_provenienza or _PROVENIENZA_CANALE.get(contatti[cdo.ana_cdo_ana_con_id].ana_con_canale, "Cronologia")
        trovate[d.id] = FotoSoggetto(documento=d, tipo=tipo, provenienza=provenienza)
    for d in documenti.di(sessione, MODULO, soggetto_id):
        if d.stato == "attivo" and d.id not in trovate and (tipo := _tipo_media(d)):
            trovate[d.id] = FotoSoggetto(documento=d, tipo=tipo, provenienza="Scheda cliente")
    return sorted(trovate.values(), key=lambda f: f.documento.creato_il, reverse=True)


def visibile_ai_tecnici(sessione: Session, d: DocumentoInfo) -> bool:
    """Regola per il Core (decisione del 18/12/2026): il ruolo Cantiere apre solo le foto legate a un soggetto.

    Sono le stesse della scheda ridotta: foto caricate nella scheda, allegati della cronologia (WhatsApp compreso)
    e foto di cantiere collegate al cliente. Gli altri documenti e i contatti da abbinare no.
    """
    if d.stato != "attivo" or _tipo_media(d) != "foto":
        return False
    if d.modulo == MODULO and d.riferimento_id is not None and repository.soggetto(sessione, d.riferimento_id) is not None:
        return True
    return repository.documento_di_un_soggetto(sessione, d.id)


def _uuid(valore: Any) -> uuid.UUID | None:
    try:
        return uuid.UUID(str(valore)) if valore else None
    except ValueError:
        return None


def _momento(dati: dict) -> datetime:
    """Momento dell'evento: "data_ora" con fuso; altrimenti la data a mezzogiorno di Roma; altrimenti adesso."""
    if dati.get("data_ora"):
        try:
            momento = datetime.fromisoformat(str(dati["data_ora"]))
            if momento.tzinfo is not None:
                return momento
        except ValueError:
            pass
    if dati.get("data"):
        try:
            giorno = datetime.fromisoformat(str(dati["data"])[:10])
            return giorno.replace(hour=12, tzinfo=ZoneInfo("Europe/Rome"))
        except ValueError:
            pass
    return datetime.now(UTC)


def registra_cantiere(sessione: Session, dati: dict, chiuso: bool = False) -> ContattoInfo | None:
    """Voce "Cantiere aperto" o "Cantiere chiuso" nella cronologia del cliente (eventi cantieri.cantiere_*).

    Idempotente: lo stesso evento ricevuto due volte non crea due voci. Senza cliente non fa niente.
    """
    soggetto_id = _uuid(dati.get("soggetto_id") or dati.get("ana_sog_id"))
    cantiere_id = _uuid(dati.get("cantiere_id") or dati.get("can_can_id"))
    if soggetto_id is None or cantiere_id is None or repository.soggetto(sessione, soggetto_id) is None:
        return None
    momento = _momento(dati)
    tipo = "cantiere_chiuso" if chiuso else "cantiere_aperto"
    id_esterno = f"{tipo}:{cantiere_id}:{momento.astimezone(ZoneInfo('Europe/Rome')).date().isoformat()}"
    esistente = repository.contatto_per_id_esterno(sessione, Canale.CANTIERE.value, id_esterno)
    if esistente:
        return _con_allegati(sessione, [esistente])[0]
    testo = " · ".join(str(x) for x in (dati.get("codice"), dati.get("nome"), dati.get("indirizzo")) if x)
    return registra_contatto(
        sessione,
        NuovoContatto(
            canale=Canale.CANTIERE,
            data_ora=momento,
            soggetto_id=soggetto_id,
            oggetto="Cantiere chiuso" if chiuso else "Cantiere aperto",
            testo=testo or None,
            id_esterno=id_esterno,
        ),
    )


def collega_foto_cantiere(sessione: Session, dati: dict) -> bool:
    """Collega alla scheda del cliente una foto o un video salvato da Cantieri (evento cantieri.foto_salvata).

    Il file resta uno solo in core.documenti: qui si aggiunge solo il collegamento, con la provenienza.
    Idempotente: se il file è già nella scheda del cliente non fa niente. Restituisce True se l'ha collegato.
    """
    soggetto_id = _uuid(dati.get("soggetto_id") or dati.get("ana_sog_id"))
    documento_id = _uuid(dati.get("documento_id") or dati.get("cor_doc_id"))
    if soggetto_id is None or documento_id is None or repository.soggetto(sessione, soggetto_id) is None:
        return False
    if documenti.get(sessione, documento_id) is None:
        return False
    contatti_id = repository.contatti_id_di(sessione, soggetto_id)
    if any(cdo.ana_cdo_cor_doc_id == documento_id for cdo in repository.allegati_di(sessione, contatti_id)):
        return False

    cantiere_id = _uuid(dati.get("cantiere_id") or dati.get("can_can_id"))
    codice = dati.get("codice") or dati.get("cantiere_codice")
    fase = dati.get("fase") if dati.get("fase") in _FASI else None
    if cantiere_id is not None:
        provenienza = " · ".join(x for x in (f"Cantiere {codice}" if codice else "Cantiere", fase) if x)
        id_esterno = f"cantiere_foto:{cantiere_id}"
        oggetto = f"Foto del cantiere {codice}" if codice else "Foto del cantiere"
    else:
        provenienza = "Foto e video"
        id_esterno = f"foto_senza_cantiere:{soggetto_id}"
        oggetto = "Foto e video dal telefono"
    # Tutte le foto dello stesso cantiere stanno in una sola voce della cronologia.
    contenitore = repository.contatto_per_id_esterno(sessione, Canale.CANTIERE.value, id_esterno)
    if contenitore is None:
        info = registra_contatto(
            sessione,
            NuovoContatto(
                canale=Canale.CANTIERE, data_ora=_momento({"data_ora": dati.get("scattata_il")}),
                soggetto_id=soggetto_id, oggetto=oggetto, id_esterno=id_esterno,
            ),
        )
        contenitore_id = info.id
    else:
        contenitore_id = contenitore.ana_con_id
    _collega_allegato(sessione, contenitore_id, documento_id, None, provenienza)
    _soggetto_modificato(sessione, soggetto_id, ["documenti"])
    return True


def clienti_con_coordinate(sessione: Session) -> list[ClienteConCoordinate]:
    """Indirizzi con latitudine e longitudine dei soggetti attivi, per proporre il cliente vicino sul telefono."""
    risultato = []
    for i, s in repository.indirizzi_con_coordinate(sessione):
        testo = ", ".join(
            x for x in (i.ana_ind_via, " ".join(y for y in (i.ana_ind_cap, i.ana_ind_comune) if y), i.ana_ind_provincia) if x
        )
        risultato.append(
            ClienteConCoordinate(
                soggetto_id=s.ana_sog_id,
                denominazione=_denominazione(s),
                indirizzo_id=i.ana_ind_id,
                tipo_indirizzo=TipoIndirizzo(i.ana_ind_tipo),
                indirizzo=testo,
                lat=i.ana_ind_lat,
                lng=i.ana_ind_lng,
            )
        )
    return risultato


# =====================================================================
# Importazione da Excel
# =====================================================================

_INTESTAZIONI = {
    "tipo": "tipo",
    "ruolo": "ruoli",
    "ruoli": "ruoli",
    "ragione sociale": "ragione_sociale",
    "ragionesociale": "ragione_sociale",
    "denominazione": "ragione_sociale",
    "azienda": "ragione_sociale",
    "nome": "nome",
    "cognome": "cognome",
    "partita iva": "partita_iva",
    "p iva": "partita_iva",
    "piva": "partita_iva",
    "p.iva": "partita_iva",
    "codice fiscale": "codice_fiscale",
    "cf": "codice_fiscale",
    "c.f.": "codice_fiscale",
    "codice sdi": "codice_sdi",
    "sdi": "codice_sdi",
    "codice destinatario": "codice_sdi",
    "pec": "pec",
    "telefono": "telefono",
    "tel": "telefono",
    "cellulare": "cellulare",
    "cell": "cellulare",
    "email": "email",
    "e-mail": "email",
    "mail": "email",
    "indirizzo": "via",
    "via": "via",
    "cap": "cap",
    "comune": "comune",
    "citta": "comune",
    "localita": "comune",
    "provincia": "provincia",
    "prov": "provincia",
    "nazione": "nazione",
    "note": "note",
}


def _chiave_intestazione(valore: Any) -> str | None:
    s = _testo(valore)
    if not s:
        return None
    s = unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode().lower()
    s = re.sub(r"[_\s]+", " ", s).strip()
    return _INTESTAZIONI.get(s) or _INTESTAZIONI.get(s.replace(".", "").strip())


def _valore_cella(valore: Any) -> str | None:
    if isinstance(valore, float) and valore.is_integer():
        valore = int(valore)
    return _testo(valore)


def importa_excel(
    sessione: Session, contenuto: bytes, nome_file: str, utente_id: uuid.UUID | None = None
) -> RisultatoImport:
    """Importa i soggetti dal primo foglio di un file Excel (.xlsx). La prima riga contiene le intestazioni.

    Il file originale resta salvato in core.documenti. Nessun dato è obbligatorio.
    Le righe che sembrano doppioni (stessa partita IVA, codice fiscale, email o telefono di un soggetto
    esistente o di una riga precedente) non vengono importate e finiscono nella lista da controllare.
    """
    from openpyxl import load_workbook

    try:
        libro = load_workbook(io.BytesIO(contenuto), read_only=True, data_only=True)
    except Exception as e:  # noqa: BLE001 - qualsiasi file non leggibile
        raise ErroreAnagrafiche("Il file non è un Excel (.xlsx) leggibile") from e
    documento_id = documenti.salva(sessione, contenuto, MODULO, nome_file, None, utente_id)

    foglio = libro.worksheets[0]
    righe = foglio.iter_rows(values_only=True)
    intestazioni = next(righe, None)
    if not intestazioni:
        raise ErroreAnagrafiche("Il file è vuoto")
    colonne = [_chiave_intestazione(v) for v in intestazioni]
    if not any(colonne):
        raise ErroreAnagrafiche("Nessuna intestazione riconosciuta nella prima riga")

    creati = 0
    da_controllare: list[RigaDaControllare] = []
    visti: dict[str, uuid.UUID] = {}  # codici e recapiti già importati da questo file

    for numero_riga, riga in enumerate(righe, start=2):
        dati: dict[str, str] = {}
        for colonna, valore in zip(colonne, riga, strict=False):
            v = _valore_cella(valore)
            if colonna and v:
                dati[colonna] = v
        if not dati:
            continue
        try:
            with sessione.begin_nested():
                esito = _importa_riga(sessione, dati, visti, utente_id)
        except ErroreAnagrafiche as e:
            da_controllare.append(RigaDaControllare(riga=numero_riga, motivo=str(e), importata=False))
            continue
        soggetto_id, avvisi, doppione = esito
        if doppione:
            da_controllare.append(
                RigaDaControllare(riga=numero_riga, motivo=doppione, importata=False, soggetto_id=soggetto_id)
            )
            continue
        creati += 1
        for avviso in avvisi:
            da_controllare.append(
                RigaDaControllare(riga=numero_riga, motivo=avviso, importata=True, soggetto_id=soggetto_id)
            )
    libro.close()
    return RisultatoImport(documento_id=documento_id, creati=creati, da_controllare=da_controllare)


def _importa_riga(
    sessione: Session, dati: dict[str, str], visti: dict[str, uuid.UUID], utente_id
) -> tuple[uuid.UUID | None, list[str], str | None]:
    """Restituisce (soggetto_id, avvisi, motivo_doppione)."""
    avvisi: list[str] = []

    tipo_testo = (dati.get("tipo") or "").lower()
    if tipo_testo.startswith("az") or tipo_testo.startswith("dit") or tipo_testo.startswith("soc"):
        tipo = TipoSoggetto.AZIENDA
    elif tipo_testo.startswith("priv") or tipo_testo.startswith("pers"):
        tipo = TipoSoggetto.PRIVATO
    else:
        tipo = TipoSoggetto.AZIENDA if dati.get("ragione_sociale") or dati.get("partita_iva") else TipoSoggetto.PRIVATO

    ruoli = []
    for parola in re.split(r"[,;/]", dati.get("ruoli", "")):
        parola = parola.strip().lower()
        if parola:
            try:
                ruoli.append(RuoloSoggetto(parola))
            except ValueError:
                avvisi.append(f"Ruolo non riconosciuto, non importato: {parola}")

    pec = None
    if dati.get("pec"):
        try:
            pec = normalizza_email(dati["pec"])
        except ErroreAnagrafiche as e:
            avvisi.append(f"{e}, non importata")

    recapiti: list[DatiRecapito] = []
    for campo, tipo_recapito in (
        ("telefono", TipoRecapito.TELEFONO),
        ("cellulare", TipoRecapito.CELLULARE),
        ("email", TipoRecapito.EMAIL),
    ):
        for valore in re.split(r"[;,]|\s/\s", dati.get(campo, "")):
            if not valore.strip():
                continue
            try:
                normalizzato = _normalizza_recapito(tipo_recapito, valore)
            except ErroreAnagrafiche as e:
                avvisi.append(f"{e}, non importato")
                continue
            recapiti.append(
                DatiRecapito(tipo=tipo_recapito, valore=normalizzato, principale=not any(r.tipo == tipo_recapito for r in recapiti))
            )

    partita_iva = _codice(dati.get("partita_iva"))
    codice_fiscale = _codice(dati.get("codice_fiscale"))

    # Controllo doppioni: prima nel database, poi tra le righe già importate da questo file.
    chiavi = [f"piva:{partita_iva}" if partita_iva else None, f"cf:{codice_fiscale}" if codice_fiscale else None]
    chiavi += [f"rec:{r.valore}" for r in recapiti]
    for chiave in filter(None, chiavi):
        if chiave in visti:
            return visti[chiave], [], "Possibile doppione di una riga precedente del file"
    esistenti = repository.soggetti_con_codice(sessione, partita_iva, codice_fiscale)
    if esistenti:
        return esistenti[0].ana_sog_id, [], "Possibile doppione: stessa partita IVA o codice fiscale"
    con_recapito = repository.recapiti_con_valore(sessione, [r.valore for r in recapiti])
    if con_recapito:
        return con_recapito[0].ana_rec_ana_sog_id, [], "Possibile doppione: stesso telefono o email"

    soggetto = crea_soggetto(
        sessione,
        DatiSoggetto(
            tipo=tipo,
            ruoli=ruoli,
            ragione_sociale=dati.get("ragione_sociale"),
            nome=dati.get("nome"),
            cognome=dati.get("cognome"),
            partita_iva=partita_iva,
            codice_fiscale=codice_fiscale,
            codice_sdi=dati.get("codice_sdi"),
            pec=pec,
            note=dati.get("note"),
        ),
        utente_id,
    )
    for r in recapiti:
        aggiungi_recapito(sessione, soggetto.id, r, utente_id)
    if any(dati.get(c) for c in ("via", "cap", "comune", "provincia", "nazione")):
        aggiungi_indirizzo(
            sessione,
            soggetto.id,
            DatiIndirizzo(
                tipo=TipoIndirizzo.SEDE_LEGALE if tipo == TipoSoggetto.AZIENDA else TipoIndirizzo.RESIDENZA,
                via=dati.get("via"),
                cap=dati.get("cap"),
                comune=dati.get("comune"),
                provincia=dati.get("provincia"),
                nazione=dati.get("nazione"),
            ),
            utente_id,
        )
    for chiave in filter(None, chiavi):
        visti[chiave] = soggetto.id
    return soggetto.id, avvisi, None
