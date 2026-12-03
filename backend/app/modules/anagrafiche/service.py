"""Funzioni del modulo Anagrafiche usabili dagli altri moduli e dalle API (PUBBLICO).

Uso tipico da un altro modulo:

    from app.modules.anagrafiche import service as anagrafiche
    soggetto = anagrafiche.trova_soggetto_da_telefono(sessione, "+390451234567")

Tutte le funzioni ricevono come primo argomento la `sessione` SQLAlchemy della richiesta:
il commit lo fa chi chiama (per le API, `app.core.db.get_sessione`).
Ogni modifica viene registrata in core.audit; un soggetto non si cancella, si archivia.
"""

import io
import re
import unicodedata
import uuid
from datetime import UTC, datetime
from decimal import Decimal
from typing import Any, BinaryIO

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.schemas import AzioneAudit, DocumentoInfo
from app.core.service import ErroreCore, audit, calendario, documenti, eventi
from app.modules.anagrafiche import events, repository
from app.modules.anagrafiche.models import Contatto, ContattoDocumento, Indirizzo, Recapito, Referente, Soggetto
from app.modules.anagrafiche.schemas import (
    ESITO_APPUNTAMENTO_FISSATO,
    Abbinamento,
    AllegatoInfo,
    Canale,
    ContattoInfo,
    DatiAppuntamento,
    DatiIndirizzo,
    DatiRecapito,
    DatiReferente,
    DatiSoggetto,
    Direzione,
    FiltriSoggetti,
    FiltriTimeline,
    IndirizzoInfo,
    ModificaSoggetto,
    NuovoContatto,
    RecapitoInfo,
    ReferenteInfo,
    RigaDaControllare,
    RisultatoImport,
    RuoloSoggetto,
    SoggettoDettaglio,
    SoggettoInfo,
    StatoSoggetto,
    TipoIndirizzo,
    TipoRecapito,
    TipoSoggetto,
)

MODULO = "anagrafiche"
PREFISSO_PREDEFINITO = "+39"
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


def _info_contatto(c: Contatto, allegati: list[AllegatoInfo] | None = None) -> ContattoInfo:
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
        appuntamento_id=c.ana_con_cor_cal_id,
        allegati=allegati or [],
    )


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


def _soggetto_modificato(sessione: Session, soggetto_id: uuid.UUID) -> None:
    eventi.pubblica(sessione, events.SOGGETTO_MODIFICATO, {"soggetto_id": soggetto_id})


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
    for colonna, valore in _valori_soggetto(campi).items():
        setattr(s, colonna, valore)
    s.ana_sog_modificato_da = utente_id
    sessione.flush()
    sessione.refresh(s)
    _audit(sessione, "soggetti", s.ana_sog_id, AzioneAudit.MODIFICA, prima, _riga(s), utente_id)
    _soggetto_modificato(sessione, s.ana_sog_id)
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
    _soggetto_modificato(sessione, s.ana_sog_id)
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


def cerca_soggetti(sessione: Session, filtri: FiltriSoggetti | None = None) -> list[SoggettoInfo]:
    """Ricerca per nome, ragione sociale, codici, PEC, telefono o email. Per default solo i soggetti attivi."""
    f = filtri or FiltriSoggetti()
    telefono = None
    if f.testo and re.fullmatch(r"[\d\s+\-./()]{6,}", f.testo):
        # Un numero di telefono si cerca anche nel formato E.164.
        try:
            telefono = normalizza_telefono(f.testo)
        except ErroreAnagrafiche:
            pass
    trovati = repository.cerca_soggetti(
        sessione,
        testo=f.testo,
        telefono=telefono,
        tipo=f.tipo.value if f.tipo else None,
        ruolo=f.ruolo.value if f.ruolo else None,
        stato=f.stato.value if f.stato else None,
        agente_id=f.agente_id,
        limite=f.limite,
        salta=f.salta,
    )
    return [_info_soggetto(s) for s in trovati]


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
    _soggetto_modificato(sessione, soggetto_id)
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
    _soggetto_modificato(sessione, r.ana_ref_ana_sog_id)
    return _info_referente(r)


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
    sessione.add(i)
    sessione.flush()
    _audit(sessione, "indirizzi", i.ana_ind_id, AzioneAudit.CREA, None, _riga(i), utente_id)
    _soggetto_modificato(sessione, soggetto_id)
    return _info_indirizzo(i)


def modifica_indirizzo(
    sessione: Session, indirizzo_id: uuid.UUID, dati: DatiIndirizzo, utente_id: uuid.UUID | None = None
) -> IndirizzoInfo:
    i = repository.indirizzo(sessione, indirizzo_id)
    if not i:
        raise NonTrovato("Indirizzo non trovato")
    prima = _riga(i)
    for colonna, valore in _valori_indirizzo(dati).items():
        setattr(i, colonna, valore)
    i.ana_ind_modificato_da = utente_id
    sessione.flush()
    _audit(sessione, "indirizzi", i.ana_ind_id, AzioneAudit.MODIFICA, prima, _riga(i), utente_id)
    _soggetto_modificato(sessione, i.ana_ind_ana_sog_id)
    return _info_indirizzo(i)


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
    _soggetto_modificato(sessione, soggetto_id)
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
    _soggetto_modificato(sessione, r.ana_rec_ana_sog_id)
    sessione.flush()
    return _info_recapito(r)


# =====================================================================
# Contatti (timeline)
# =====================================================================


def _collega_allegato(sessione: Session, contatto_id: uuid.UUID, documento_id: uuid.UUID, utente_id) -> None:
    if documenti.get(sessione, documento_id) is None:
        raise ErroreAnagrafiche(f"Documento {documento_id} non trovato")
    cdo = ContattoDocumento(
        ana_cdo_id=uuid.uuid4(),
        ana_cdo_ana_con_id=contatto_id,
        ana_cdo_cor_doc_id=documento_id,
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
            )
        )
    return risultato


def _con_allegati(sessione: Session, contatti: list[Contatto]) -> list[ContattoInfo]:
    allegati = _allegati(sessione, contatti)
    return [_info_contatto(c, allegati.get(c.ana_con_id)) for c in contatti]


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


def coda_da_abbinare(sessione: Session, limite: int = 100, salta: int = 0) -> list[ContattoInfo]:
    """Contatti arrivati da numeri o indirizzi sconosciuti, dal più recente."""
    return _con_allegati(sessione, repository.timeline(sessione, None, limite=limite, salta=salta))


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
    _soggetto_modificato(sessione, soggetto_id)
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
