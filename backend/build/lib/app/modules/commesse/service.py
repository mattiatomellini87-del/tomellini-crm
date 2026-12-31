"""Funzioni del modulo Commesse usabili dagli altri moduli e dalle API (PUBBLICO).

Uso tipico da un altro modulo:

    from app.modules.commesse import service as commesse
    aperte = commesse.elenco_commesse_aperte(sessione)
    parametri = commesse.parametri_economici(sessione, commessa_id)

Tutte le funzioni ricevono come primo argomento la `sessione` SQLAlchemy: il commit lo fa chi chiama.
Ogni modifica viene registrata in core.audit. Nulla si cancella: commesse archiviate, righe annullate.
Specifica: docs/specifiche/05-commesse.md.
"""

import uuid
from datetime import UTC, date, datetime
from decimal import ROUND_HALF_UP, Decimal
from typing import BinaryIO
from zoneinfo import ZoneInfo

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.schemas import AzioneAudit
from app.core.service import audit, documenti, eventi
from app.modules.anagrafiche import service as anagrafiche
from app.modules.preventivi import service as preventivi
from app.modules.commesse import events, repository
from app.modules.commesse.models import Commessa, Costo, DocumentoCommessa, Mancanza, Ricavo
from app.modules.commesse.schemas import (
    CATEGORIE_MAI_TECNICI,
    CATEGORIE_ORE,
    CATEGORIE_SEMPRE_TECNICI,
    STATI_APERTI,
    CategoriaCosto,
    CategoriaDocumento,
    CommessaChiusa,
    CommessaDettaglio,
    CommessaInfo,
    CostoInfo,
    DocumentoCommessaInfo,
    FiltriCommesse,
    FiltriStorico,
    FonteCosto,
    FontePrezzo,
    MancanzaInfo,
    ModificaCommessa,
    ModificaParametri,
    NuovaMancanza,
    NuovoCosto,
    ParametriEconomici,
    PreventivoFirmato,
    RicavoInfo,
    RiepilogoEconomico,
    StatoCommessa,
    StatoMancanza,
    StatoRiga,
    TipoRicavo,
)

MODULO = "commesse"
FUSO_ITALIA = ZoneInfo("Europe/Rome")
CENTESIMO = Decimal("0.01")
ZERO = Decimal("0.00")


class ErroreCommesse(Exception):
    """Dato non valido o operazione non permessa."""


class NonTrovato(ErroreCommesse):
    pass


def _oggi() -> date:
    return datetime.now(FUSO_ITALIA).date()


def _euro(valore: Decimal) -> Decimal:
    return Decimal(valore).quantize(CENTESIMO, rounding=ROUND_HALF_UP)


def _riga(oggetto) -> dict:
    """Valori delle colonne, per l'audit."""
    valori = {}
    for colonna in oggetto.__table__.columns:
        v = getattr(oggetto, colonna.key)
        valori[colonna.key] = str(v) if isinstance(v, Decimal) else v
    return valori


def _audit(sessione: Session, tabella: str, record_id: uuid.UUID, azione: AzioneAudit, prima, dopo, utente_id):
    audit.registra(sessione, MODULO, tabella, record_id, azione, prima, dopo, utente_id)


# =====================================================================
# Conversioni in oggetti pubblici
# =====================================================================


def _info_commessa(c: Commessa) -> CommessaInfo:
    return CommessaInfo(
        id=c.com_com_id,
        numero=c.com_com_numero,
        titolo=c.com_com_titolo,
        cliente_id=c.com_com_ana_sog_id,
        indirizzo_id=c.com_com_ana_ind_id,
        preventivo_id=c.com_com_pre_pre_id,
        versione_id=c.com_com_pre_ver_id,
        metodo_accettazione=c.com_com_metodo_accettazione,
        responsabile_id=c.com_com_responsabile_cor_ute_id,
        stato=StatoCommessa(c.com_com_stato),
        data_accettazione=c.com_com_data_accettazione,
        data_chiusura=c.com_com_data_chiusura,
        importo_contratto=c.com_com_importo_contratto,
        note=c.com_com_note,
        pronta_il=c.com_com_pronta_il,
        pronta_da=c.com_com_pronta_da,
        creato_il=c.com_com_creato_il,
        modificato_il=c.com_com_modificato_il,
    )


def _info_mancanza(m: Mancanza) -> MancanzaInfo:
    return MancanzaInfo(
        id=m.com_man_id,
        commessa_id=m.com_man_com_com_id,
        descrizione=m.com_man_descrizione,
        contatto_id=m.com_man_ana_con_id,
        stato=StatoMancanza(m.com_man_stato),
        fatta_il=m.com_man_fatta_il,
        creato_il=m.com_man_creato_il,
    )


def _info_costo(c: Costo) -> CostoInfo:
    return CostoInfo(
        id=c.com_cos_id,
        commessa_id=c.com_cos_com_com_id,
        categoria=CategoriaCosto(c.com_cos_categoria),
        descrizione=c.com_cos_descrizione,
        data=c.com_cos_data,
        quantita=c.com_cos_quantita,
        unita=c.com_cos_unita,
        prezzo_unitario=c.com_cos_prezzo_unitario,
        importo=c.com_cos_importo,
        fonte_prezzo=FontePrezzo(c.com_cos_fonte_prezzo),
        riferimento_prezzo=c.com_cos_riferimento_prezzo,
        contatto_id=c.com_cos_ana_con_id,
        fornitore_id=c.com_cos_fornitore_ana_sog_id,
        documento_id=c.com_cos_cor_doc_id,
        fonte=FonteCosto(c.com_cos_fonte),
        id_esterno=c.com_cos_id_esterno,
        stato=StatoRiga(c.com_cos_stato),
        creato_il=c.com_cos_creato_il,
    )


def _info_ricavo(r: Ricavo) -> RicavoInfo:
    return RicavoInfo(
        id=r.com_ric_id,
        commessa_id=r.com_ric_com_com_id,
        tipo=TipoRicavo(r.com_ric_tipo),
        descrizione=r.com_ric_descrizione,
        data=r.com_ric_data,
        importo=r.com_ric_importo,
        preventivo_id=r.com_ric_pre_pre_id,
        stato=StatoRiga(r.com_ric_stato),
        creato_il=r.com_ric_creato_il,
    )


def _info_documento(sessione: Session, d: DocumentoCommessa) -> DocumentoCommessaInfo:
    doc = documenti.get(sessione, d.com_doc_cor_doc_id)
    return DocumentoCommessaInfo(
        id=d.com_doc_id,
        commessa_id=d.com_doc_com_com_id,
        documento_id=d.com_doc_cor_doc_id,
        categoria=CategoriaDocumento(d.com_doc_categoria),
        nome_originale=doc.nome_originale if doc else None,
        visibile_tecnici=d.com_doc_visibile_tecnici,
        creato_il=d.com_doc_creato_il,
    )


def _commessa_o_errore(sessione: Session, commessa_id: uuid.UUID, blocca: bool = False) -> Commessa:
    c = repository.commessa(sessione, commessa_id, blocca=blocca)
    if c is None:
        raise NonTrovato("Commessa non trovata")
    return c


def _non_archiviata(c: Commessa) -> None:
    if c.com_com_stato == StatoCommessa.ARCHIVIATA.value:
        raise ErroreCommesse("La commessa è archiviata")


# =====================================================================
# Lettura
# =====================================================================


def get_commessa(sessione: Session, commessa_id: uuid.UUID) -> CommessaInfo | None:
    c = repository.commessa(sessione, commessa_id)
    return _info_commessa(c) if c else None


def get_commessa_di_preventivo(sessione: Session, preventivo_id: uuid.UUID) -> CommessaInfo | None:
    c = repository.commessa_di_preventivo(sessione, preventivo_id)
    return _info_commessa(c) if c else None


def dettaglio_commessa(sessione: Session, commessa_id: uuid.UUID) -> CommessaDettaglio:
    """Scheda completa: cose da finire, costi, ricavi, documenti, riepilogo e parametri."""
    c = _commessa_o_errore(sessione, commessa_id)
    mancanze = [_info_mancanza(m) for m in repository.mancanze_di(sessione, commessa_id)]
    return CommessaDettaglio(
        **_info_commessa(c).model_dump(),
        mancanze=mancanze,
        costi=[_info_costo(x) for x in repository.costi_di(sessione, commessa_id)],
        ricavi=[_info_ricavo(x) for x in repository.ricavi_di(sessione, commessa_id)],
        documenti=[_info_documento(sessione, d) for d in repository.documenti_di(sessione, commessa_id)],
        riepilogo=riepilogo_economico(sessione, commessa_id),
        parametri=parametri_economici(sessione, commessa_id),
        proponi_chiusura=_proponi_chiusura(c, mancanze),
    )


def cerca_commesse(sessione: Session, filtri: FiltriCommesse | None = None) -> list[CommessaInfo]:
    f = filtri or FiltriCommesse()
    righe = repository.cerca_commesse(
        sessione,
        f.testo,
        [f.stato.value] if f.stato else None,
        f.cliente_id,
        f.responsabile_id,
        f.dal,
        f.al,
        f.limite,
        f.salta,
    )
    return [_info_commessa(c) for c in righe]


def elenco_commesse_aperte(sessione: Session) -> list[CommessaInfo]:
    """Commesse su cui si lavora ancora (aperte e da finire). Usata da Cantieri."""
    righe = repository.cerca_commesse(
        sessione, None, [s.value for s in STATI_APERTI], None, None, None, None, limite=10000, salta=0
    )
    return [_info_commessa(c) for c in righe]


# =====================================================================
# Nascita della commessa (specifica 05, sezione 4.1)
# =====================================================================


def _titolo_predefinito(sessione: Session, cliente_id: uuid.UUID) -> str:
    cliente = anagrafiche.get_soggetto(sessione, cliente_id)
    return f"Lavoro per {cliente.denominazione}" if cliente else "Nuova commessa"


def crea_da_preventivo(
    sessione: Session, dati: PreventivoFirmato, utente_id: uuid.UUID | None = None
) -> CommessaInfo:
    """Crea la commessa da un preventivo accettato. Idempotente: un preventivo dà una sola commessa.

    Se il preventivo è una variante (`variante_di_pre_pre_id`), non apre una nuova commessa:
    aggiunge un ricavo `variante` alla commessa del preventivo originale e la restituisce.
    """
    if dati.variante_di_pre_pre_id:
        return _registra_variante(sessione, dati, utente_id)

    esistente = repository.commessa_di_preventivo(sessione, dati.pre_pre_id)
    if esistente:
        return _info_commessa(esistente)

    data_accettazione = dati.data_accettazione or _oggi()
    importo = _euro(dati.totale_imponibile)
    c = Commessa(
        com_com_id=uuid.uuid4(),
        com_com_numero=repository.prossimo_numero(sessione, _oggi().year),
        com_com_titolo=(dati.titolo or "").strip() or _titolo_predefinito(sessione, dati.ana_sog_id),
        com_com_ana_sog_id=dati.ana_sog_id,
        com_com_ana_ind_id=dati.ana_ind_id,
        com_com_pre_pre_id=dati.pre_pre_id,
        com_com_pre_ver_id=dati.pre_ver_id,
        com_com_metodo_accettazione=dati.metodo,
        com_com_stato=StatoCommessa.APERTA.value,
        com_com_data_accettazione=data_accettazione,
        com_com_importo_contratto=importo,
        com_com_creato_da=utente_id,
        com_com_modificato_da=utente_id,
    )
    sessione.add(c)
    sessione.flush()
    sessione.refresh(c)
    _audit(sessione, "commesse", c.com_com_id, AzioneAudit.CREA, None, _riga(c), utente_id)

    _aggiungi_ricavo(sessione, c, TipoRicavo.CONTRATTO, "Contratto", data_accettazione, importo, dati.pre_pre_id, utente_id)
    if dati.cor_doc_id:
        _collega(sessione, c.com_com_id, dati.cor_doc_id, CategoriaDocumento.ACCETTAZIONE_CLIENTE, utente_id)
    _collega_foto_preventivo(sessione, c.com_com_id, dati.pre_pre_id, utente_id)

    eventi.pubblica(
        sessione,
        events.COMMESSA_CREATA,
        {
            "com_com_id": c.com_com_id,
            "numero": c.com_com_numero,
            "pre_pre_id": c.com_com_pre_pre_id,
            "pre_ver_id": c.com_com_pre_ver_id,
            "ana_sog_id": c.com_com_ana_sog_id,
        },
    )
    return _info_commessa(c)


def _registra_variante(sessione: Session, dati: PreventivoFirmato, utente_id: uuid.UUID | None) -> CommessaInfo:
    gia = repository.commessa_con_ricavo_di(sessione, dati.pre_pre_id)
    if gia:
        return _info_commessa(gia)
    # La variante può essere anche di un'altra variante: si risale alla commessa che ha quel preventivo.
    c = repository.commessa_di_preventivo(sessione, dati.variante_di_pre_pre_id) or repository.commessa_con_ricavo_di(
        sessione, dati.variante_di_pre_pre_id
    )
    if c is None:
        raise NonTrovato("Commessa del preventivo originale non trovata per la variante")
    _non_archiviata(c)
    data = dati.data_accettazione or _oggi()
    _aggiungi_ricavo(sessione, c, TipoRicavo.VARIANTE, "Variante", data, _euro(dati.totale_imponibile), dati.pre_pre_id, utente_id)
    if dati.cor_doc_id:
        _collega(sessione, c.com_com_id, dati.cor_doc_id, CategoriaDocumento.ACCETTAZIONE_CLIENTE, utente_id)
    _collega_foto_preventivo(sessione, c.com_com_id, dati.pre_pre_id, utente_id)
    return _info_commessa(c)


def _collega_foto_preventivo(
    sessione: Session, commessa_id: uuid.UUID, preventivo_id: uuid.UUID, utente_id: uuid.UUID | None
) -> None:
    """Foto e video del preventivo firmato, collegati senza copia (proposta foto 26/12/2026)."""
    foto_preventivo = getattr(preventivi, "foto_preventivo", None)
    if foto_preventivo is None:
        return
    for documento_id in foto_preventivo(sessione, preventivo_id):
        _collega(sessione, commessa_id, documento_id, CategoriaDocumento.FOTO, utente_id)


def _aggiungi_ricavo(
    sessione: Session,
    c: Commessa,
    tipo: TipoRicavo,
    descrizione: str,
    data: date,
    importo: Decimal,
    preventivo_id: uuid.UUID | None,
    utente_id: uuid.UUID | None,
) -> Ricavo:
    r = Ricavo(
        com_ric_id=uuid.uuid4(),
        com_ric_com_com_id=c.com_com_id,
        com_ric_tipo=tipo.value,
        com_ric_descrizione=descrizione,
        com_ric_data=data,
        com_ric_importo=importo,
        com_ric_pre_pre_id=preventivo_id,
        com_ric_stato=StatoRiga.VALIDO.value,
        com_ric_creato_da=utente_id,
        com_ric_modificato_da=utente_id,
    )
    sessione.add(r)
    sessione.flush()
    _audit(sessione, "ricavi", r.com_ric_id, AzioneAudit.CREA, None, _riga(r), utente_id)
    return r


# =====================================================================
# Modifica, stati e cose da finire (sezioni 4.2 e 4.3)
# =====================================================================


def modifica_commessa(
    sessione: Session, commessa_id: uuid.UUID, dati: ModificaCommessa, utente_id: uuid.UUID | None = None
) -> CommessaInfo:
    c = _commessa_o_errore(sessione, commessa_id)
    _non_archiviata(c)
    prima = _riga(c)
    campi = dati.model_dump(exclude_unset=True)
    colonne = {
        "titolo": "com_com_titolo",
        "indirizzo_id": "com_com_ana_ind_id",
        "responsabile_id": "com_com_responsabile_cor_ute_id",
        "note": "com_com_note",
    }
    if "titolo" in campi and not (campi["titolo"] or "").strip():
        raise ErroreCommesse("Il titolo non può essere vuoto")
    for campo, valore in campi.items():
        setattr(c, colonne[campo], valore.strip() if isinstance(valore, str) else valore)
    c.com_com_modificato_da = utente_id
    sessione.flush()
    sessione.refresh(c)
    _audit(sessione, "commesse", c.com_com_id, AzioneAudit.MODIFICA, prima, _riga(c), utente_id)
    return _info_commessa(c)


def _cambia_stato(sessione: Session, c: Commessa, nuovo: StatoCommessa, utente_id: uuid.UUID | None) -> None:
    precedente = c.com_com_stato
    if precedente == nuovo.value:
        return
    prima = _riga(c)
    c.com_com_stato = nuovo.value
    c.com_com_modificato_da = utente_id
    sessione.flush()
    sessione.refresh(c)
    azione = AzioneAudit.ARCHIVIA if nuovo == StatoCommessa.ARCHIVIATA else AzioneAudit.MODIFICA
    _audit(sessione, "commesse", c.com_com_id, azione, prima, _riga(c), utente_id)
    eventi.pubblica(
        sessione, events.COMMESSA_STATO_CAMBIATO, {"com_com_id": c.com_com_id, "prima": precedente, "dopo": nuovo.value}
    )


def _proponi_chiusura(c: Commessa, mancanze: list[MancanzaInfo]) -> bool:
    if c.com_com_stato != StatoCommessa.DA_FINIRE.value:
        return False
    return not any(m.stato == StatoMancanza.DA_FARE for m in mancanze)


def aggiungi_mancanza(
    sessione: Session, commessa_id: uuid.UUID, dati: NuovaMancanza, utente_id: uuid.UUID | None = None
) -> MancanzaInfo:
    """Aggiunge una cosa da finire. Una commessa aperta passa a "da finire"."""
    c = _commessa_o_errore(sessione, commessa_id, blocca=True)
    if c.com_com_stato not in (s.value for s in STATI_APERTI):
        raise ErroreCommesse("Si possono aggiungere cose da finire solo a una commessa aperta o da finire")
    if dati.contatto_id:
        contatto = anagrafiche.get_contatto(sessione, dati.contatto_id)
        if contatto is None:
            raise ErroreCommesse("Contatto della timeline non trovato")
        if contatto.soggetto_id != c.com_com_ana_sog_id:
            raise ErroreCommesse("Il contatto non è del cliente di questa commessa")
    m = Mancanza(
        com_man_id=uuid.uuid4(),
        com_man_com_com_id=c.com_com_id,
        com_man_descrizione=dati.descrizione.strip(),
        com_man_ana_con_id=dati.contatto_id,
        com_man_stato=StatoMancanza.DA_FARE.value,
        com_man_creato_da=utente_id,
        com_man_modificato_da=utente_id,
    )
    sessione.add(m)
    sessione.flush()
    sessione.refresh(m)
    _audit(sessione, "mancanze", m.com_man_id, AzioneAudit.CREA, None, _riga(m), utente_id)
    _cambia_stato(sessione, c, StatoCommessa.DA_FINIRE, utente_id)
    return _info_mancanza(m)


def _aggiorna_mancanza(
    sessione: Session, mancanza_id: uuid.UUID, stato: StatoMancanza, utente_id: uuid.UUID | None
) -> MancanzaInfo:
    m = repository.mancanza(sessione, mancanza_id)
    if m is None:
        raise NonTrovato("Cosa da finire non trovata")
    c = _commessa_o_errore(sessione, m.com_man_com_com_id)
    _non_archiviata(c)
    if m.com_man_stato != StatoMancanza.DA_FARE.value:
        raise ErroreCommesse("Questa cosa da finire è già fatta o annullata")
    prima = _riga(m)
    m.com_man_stato = stato.value
    m.com_man_fatta_il = _oggi() if stato == StatoMancanza.FATTA else None
    m.com_man_modificato_da = utente_id
    sessione.flush()
    sessione.refresh(m)
    _audit(sessione, "mancanze", m.com_man_id, AzioneAudit.MODIFICA, prima, _riga(m), utente_id)
    return _info_mancanza(m)


def segna_mancanza_fatta(sessione: Session, mancanza_id: uuid.UUID, utente_id: uuid.UUID | None = None) -> MancanzaInfo:
    return _aggiorna_mancanza(sessione, mancanza_id, StatoMancanza.FATTA, utente_id)


def annulla_mancanza(sessione: Session, mancanza_id: uuid.UUID, utente_id: uuid.UUID | None = None) -> MancanzaInfo:
    return _aggiorna_mancanza(sessione, mancanza_id, StatoMancanza.ANNULLATA, utente_id)


def chiudi_commessa(sessione: Session, commessa_id: uuid.UUID, utente_id: uuid.UUID | None = None) -> CommessaInfo:
    """Chiusura confermata dall'ufficio: solo se non restano cose da finire."""
    c = _commessa_o_errore(sessione, commessa_id, blocca=True)
    if c.com_com_stato not in (s.value for s in STATI_APERTI):
        raise ErroreCommesse("Si può chiudere solo una commessa aperta o da finire")
    if any(m.com_man_stato == StatoMancanza.DA_FARE.value for m in repository.mancanze_di(sessione, commessa_id)):
        raise ErroreCommesse("Ci sono ancora cose da finire")
    c.com_com_data_chiusura = _oggi()
    _cambia_stato(sessione, c, StatoCommessa.CHIUSA, utente_id)
    eventi.pubblica(
        sessione,
        events.COMMESSA_CHIUSA,
        {
            "com_com_id": c.com_com_id,
            "pre_pre_id": c.com_com_pre_pre_id,
            "ana_sog_id": c.com_com_ana_sog_id,
            "data_chiusura": c.com_com_data_chiusura,
        },
    )
    return _info_commessa(c)


def segna_pronta(sessione: Session, commessa_id: uuid.UUID, utente_id: uuid.UUID | None = None) -> CommessaInfo:
    """"Lavoro pronto": lo stato non cambia; la seconda volta non fa nulla."""
    c = _commessa_o_errore(sessione, commessa_id, blocca=True)
    if c.com_com_stato not in (s.value for s in STATI_APERTI):
        raise ErroreCommesse("Si può segnare pronta solo una commessa aperta o da finire")
    if c.com_com_pronta_il:
        return _info_commessa(c)
    prima = _riga(c)
    c.com_com_pronta_il = datetime.now(UTC)
    c.com_com_pronta_da = utente_id
    c.com_com_modificato_da = utente_id
    sessione.flush()
    sessione.refresh(c)
    _audit(sessione, "commesse", c.com_com_id, AzioneAudit.MODIFICA, prima, _riga(c), utente_id)
    eventi.pubblica(
        sessione,
        events.COMMESSA_PRONTA,
        {"com_com_id": c.com_com_id, "ana_sog_id": c.com_com_ana_sog_id, "pronta_il": c.com_com_pronta_il},
    )
    return _info_commessa(c)


def archivia_commessa(sessione: Session, commessa_id: uuid.UUID, utente_id: uuid.UUID | None = None) -> CommessaInfo:
    """Al posto della cancellazione: la commessa resta nel database con tutti i suoi dati."""
    c = _commessa_o_errore(sessione, commessa_id, blocca=True)
    _non_archiviata(c)
    _cambia_stato(sessione, c, StatoCommessa.ARCHIVIATA, utente_id)
    return _info_commessa(c)


# =====================================================================
# Parametri economici (sezioni 3 e 4.4)
# =====================================================================


def parametri_economici(sessione: Session, commessa_id: uuid.UUID | None = None) -> ParametriEconomici:
    """Tariffe e percentuali in vigore: quelle generali, o quelle della commessa dove ha un'eccezione."""
    imp = repository.impostazioni(sessione)
    generali = {
        "tariffa_officina": imp.com_imp_tariffa_officina,
        "tariffa_cantiere": imp.com_imp_tariffa_cantiere,
        "perc_costi_generali": imp.com_imp_perc_costi_generali,
        "perc_utile_target": imp.com_imp_perc_utile_target,
    }
    if commessa_id is None:
        return ParametriEconomici(**generali)
    c = _commessa_o_errore(sessione, commessa_id)
    valori, personalizzati = {}, False
    for campo, generale in generali.items():
        proprio = getattr(c, f"com_com_{campo}")
        valori[campo] = proprio if proprio is not None else generale
        personalizzati = personalizzati or proprio is not None
    return ParametriEconomici(**valori, personalizzati=personalizzati)


def modifica_impostazioni(
    sessione: Session, dati: ModificaParametri, utente_id: uuid.UUID | None = None
) -> ParametriEconomici:
    """Impostazioni generali (solo Amministratore, controllato dalle API). I valori None restano com'erano."""
    imp = repository.impostazioni(sessione, blocca=True)
    prima = _riga(imp)
    for campo, valore in dati.model_dump(exclude_none=True).items():
        setattr(imp, f"com_imp_{campo}", valore)
    imp.com_imp_modificato_da = utente_id
    sessione.flush()
    sessione.refresh(imp)
    _audit(sessione, "impostazioni", imp.com_imp_id, AzioneAudit.MODIFICA, prima, _riga(imp), utente_id)
    return parametri_economici(sessione)


def modifica_parametri_commessa(
    sessione: Session, commessa_id: uuid.UUID, dati: ModificaParametri, utente_id: uuid.UUID | None = None
) -> ParametriEconomici:
    """Eccezione sulla singola commessa (solo Amministratore). Un valore None torna al valore generale.

    Vale per i costi registrati da qui in avanti: quelli già registrati tengono il loro prezzo.
    """
    c = _commessa_o_errore(sessione, commessa_id)
    _non_archiviata(c)
    prima = _riga(c)
    for campo, valore in dati.model_dump().items():
        setattr(c, f"com_com_{campo}", valore)
    c.com_com_modificato_da = utente_id
    sessione.flush()
    sessione.refresh(c)
    _audit(sessione, "commesse", c.com_com_id, AzioneAudit.MODIFICA, prima, _riga(c), utente_id)
    return parametri_economici(sessione, commessa_id)


# =====================================================================
# Costi e ricavi (sezione 4.4)
# =====================================================================


def registra_costo(
    sessione: Session, commessa_id: uuid.UUID, dati: NuovoCosto, utente_id: uuid.UUID | None = None
) -> CostoInfo:
    """Aggiunge una riga di costo. Idempotente su `id_esterno` (eventi dei cantieri).

    Ore: se manca il prezzo si usa la tariffa officina o cantiere in vigore per la commessa.
    L'importo è quantità × prezzo unitario; si accetta a mano solo se mancano. Le correzioni
    dei cantieri possono avere quantità e importo negativi (differenza rispetto a prima).
    """
    if dati.id_esterno:
        gia = repository.costo_da_id_esterno(sessione, dati.id_esterno)
        if gia:
            return _info_costo(gia)
    c = _commessa_o_errore(sessione, commessa_id)
    _non_archiviata(c)

    prezzo, fonte_prezzo, unita = dati.prezzo_unitario, dati.fonte_prezzo, dati.unita
    if dati.categoria in CATEGORIE_ORE:
        if dati.quantita is None:
            raise ErroreCommesse("Per le ore serve la quantità")
        unita = unita or "h"
        if prezzo is None:
            parametri = parametri_economici(sessione, commessa_id)
            prezzo = (
                parametri.tariffa_officina if dati.categoria == CategoriaCosto.ORE_OFFICINA else parametri.tariffa_cantiere
            )
            fonte_prezzo = FontePrezzo.TARIFFA_ORARIA
    if dati.quantita is not None and prezzo is not None:
        importo = _euro(dati.quantita * prezzo)
    elif dati.importo is not None:
        importo = _euro(dati.importo)
    else:
        raise ErroreCommesse("Indica quantità e prezzo unitario, oppure l'importo")
    fonte_prezzo = fonte_prezzo or FontePrezzo.MANUALE

    if fonte_prezzo == FontePrezzo.OFFERTA_FORNITORE and not (dati.contatto_id or dati.riferimento_prezzo):
        raise ErroreCommesse("Per un'offerta del fornitore collega la sua email o scrivi il riferimento")
    if dati.contatto_id and anagrafiche.get_contatto(sessione, dati.contatto_id) is None:
        raise ErroreCommesse("Contatto della timeline non trovato")
    if dati.fornitore_id and anagrafiche.get_soggetto(sessione, dati.fornitore_id) is None:
        raise ErroreCommesse("Fornitore non trovato in anagrafica")
    if dati.documento_id and documenti.get(sessione, dati.documento_id) is None:
        raise ErroreCommesse("Documento non trovato")

    riga = Costo(
        com_cos_id=uuid.uuid4(),
        com_cos_com_com_id=c.com_com_id,
        com_cos_categoria=dati.categoria.value,
        com_cos_descrizione=(dati.descrizione or "").strip() or None,
        com_cos_data=dati.data,
        com_cos_quantita=dati.quantita,
        com_cos_unita=unita,
        com_cos_prezzo_unitario=prezzo,
        com_cos_importo=importo,
        com_cos_fonte_prezzo=fonte_prezzo.value,
        com_cos_riferimento_prezzo=(dati.riferimento_prezzo or "").strip() or None,
        com_cos_ana_con_id=dati.contatto_id,
        com_cos_fornitore_ana_sog_id=dati.fornitore_id,
        com_cos_cor_doc_id=dati.documento_id,
        com_cos_fonte=dati.fonte.value,
        com_cos_id_esterno=dati.id_esterno,
        com_cos_stato=StatoRiga.VALIDO.value,
        com_cos_creato_da=utente_id,
        com_cos_modificato_da=utente_id,
    )
    try:
        with sessione.begin_nested():
            sessione.add(riga)
            sessione.flush()
    except IntegrityError:
        # Lo stesso evento è arrivato due volte insieme: vale la riga già salvata.
        gia = repository.costo_da_id_esterno(sessione, dati.id_esterno) if dati.id_esterno else None
        if gia:
            return _info_costo(gia)
        raise
    sessione.refresh(riga)
    _audit(sessione, "costi", riga.com_cos_id, AzioneAudit.CREA, None, _riga(riga), utente_id)
    return _info_costo(riga)


def annulla_costo(sessione: Session, costo_id: uuid.UUID, utente_id: uuid.UUID | None = None) -> CostoInfo:
    """Una riga sbagliata non si cancella: si segna annullata e non conta più nel riepilogo."""
    r = repository.costo(sessione, costo_id)
    if r is None:
        raise NonTrovato("Costo non trovato")
    _non_archiviata(_commessa_o_errore(sessione, r.com_cos_com_com_id))
    if r.com_cos_stato == StatoRiga.ANNULLATO.value:
        return _info_costo(r)
    prima = _riga(r)
    r.com_cos_stato = StatoRiga.ANNULLATO.value
    r.com_cos_modificato_da = utente_id
    sessione.flush()
    sessione.refresh(r)
    _audit(sessione, "costi", r.com_cos_id, AzioneAudit.MODIFICA, prima, _riga(r), utente_id)
    return _info_costo(r)


def annulla_ricavo(sessione: Session, ricavo_id: uuid.UUID, utente_id: uuid.UUID | None = None) -> RicavoInfo:
    r = repository.ricavo(sessione, ricavo_id)
    if r is None:
        raise NonTrovato("Ricavo non trovato")
    _non_archiviata(_commessa_o_errore(sessione, r.com_ric_com_com_id))
    if r.com_ric_stato == StatoRiga.ANNULLATO.value:
        return _info_ricavo(r)
    prima = _riga(r)
    r.com_ric_stato = StatoRiga.ANNULLATO.value
    r.com_ric_modificato_da = utente_id
    sessione.flush()
    sessione.refresh(r)
    _audit(sessione, "ricavi", r.com_ric_id, AzioneAudit.MODIFICA, prima, _riga(r), utente_id)
    return _info_ricavo(r)


def riepilogo_economico(sessione: Session, commessa_id: uuid.UUID) -> RiepilogoEconomico:
    """Ricavi (contratto + varianti), costi reali per categoria e margine. Le righe annullate non contano."""
    _commessa_o_errore(sessione, commessa_id)
    ricavi = [r for r in repository.ricavi_di(sessione, commessa_id) if r.com_ric_stato == StatoRiga.VALIDO.value]
    costi = [x for x in repository.costi_di(sessione, commessa_id) if x.com_cos_stato == StatoRiga.VALIDO.value]

    contratto = sum((r.com_ric_importo for r in ricavi if r.com_ric_tipo == TipoRicavo.CONTRATTO.value), ZERO)
    varianti = sum((r.com_ric_importo for r in ricavi if r.com_ric_tipo == TipoRicavo.VARIANTE.value), ZERO)
    per_categoria = {cat: ZERO for cat in CategoriaCosto}
    ore = {cat: Decimal("0") for cat in CATEGORIE_ORE}
    for x in costi:
        cat = CategoriaCosto(x.com_cos_categoria)
        per_categoria[cat] += x.com_cos_importo
        if cat in ore and x.com_cos_quantita is not None:
            ore[cat] += x.com_cos_quantita
    ricavi_totali = _euro(contratto + varianti)
    costi_totali = _euro(sum(per_categoria.values(), ZERO))
    margine = _euro(ricavi_totali - costi_totali)
    return RiepilogoEconomico(
        commessa_id=commessa_id,
        ricavi_contratto=_euro(contratto),
        ricavi_varianti=_euro(varianti),
        ricavi_totali=ricavi_totali,
        costi_per_categoria={k: _euro(v) for k, v in per_categoria.items()},
        ore_per_categoria=ore,
        costi_totali=costi_totali,
        margine=margine,
        margine_perc=_euro(margine * 100 / ricavi_totali) if ricavi_totali else None,
    )


def storico_commesse_chiuse(sessione: Session, filtri: FiltriStorico | None = None) -> list[CommessaChiusa]:
    """Commesse chiuse con il loro riepilogo, per le medie dell'agente di controllo economico."""
    f = filtri or FiltriStorico()
    return [
        CommessaChiusa(commessa=_info_commessa(c), riepilogo=riepilogo_economico(sessione, c.com_com_id))
        for c in repository.commesse_chiuse(sessione, f.cliente_id, f.dal, f.al, f.limite)
    ]


# =====================================================================
# Documenti (sezione 4.5)
# =====================================================================


def _collega(
    sessione: Session,
    commessa_id: uuid.UUID,
    documento_id: uuid.UUID,
    categoria: CategoriaDocumento,
    utente_id: uuid.UUID | None,
) -> DocumentoCommessa:
    gia = repository.documento_collegato(sessione, commessa_id, documento_id)
    if gia:
        return gia
    d = DocumentoCommessa(
        com_doc_id=uuid.uuid4(),
        com_doc_com_com_id=commessa_id,
        com_doc_cor_doc_id=documento_id,
        com_doc_categoria=categoria.value,
        com_doc_creato_da=utente_id,
        com_doc_modificato_da=utente_id,
    )
    sessione.add(d)
    sessione.flush()
    sessione.refresh(d)
    _audit(sessione, "documenti", d.com_doc_id, AzioneAudit.CREA, None, _riga(d), utente_id)
    return d


def collega_documento(
    sessione: Session,
    commessa_id: uuid.UUID,
    documento_id: uuid.UUID,
    categoria: CategoriaDocumento,
    utente_id: uuid.UUID | None = None,
) -> DocumentoCommessaInfo:
    """Collega un file già presente in core.documenti (nessuna copia)."""
    _non_archiviata(_commessa_o_errore(sessione, commessa_id))
    if documenti.get(sessione, documento_id) is None:
        raise ErroreCommesse("Documento non trovato")
    return _info_documento(sessione, _collega(sessione, commessa_id, documento_id, categoria, utente_id))


def carica_documento(
    sessione: Session,
    commessa_id: uuid.UUID,
    file: bytes | BinaryIO,
    nome_originale: str,
    categoria: CategoriaDocumento,
    utente_id: uuid.UUID | None = None,
) -> DocumentoCommessaInfo:
    """Salva il file tramite core.documenti (volume /data/documenti/commesse/...) e lo collega."""
    _non_archiviata(_commessa_o_errore(sessione, commessa_id))
    documento_id = documenti.salva(sessione, file, MODULO, nome_originale, commessa_id, utente_id)
    return _info_documento(sessione, _collega(sessione, commessa_id, documento_id, categoria, utente_id))


def documenti_commessa(
    sessione: Session, commessa_id: uuid.UUID, categoria: CategoriaDocumento | None = None
) -> list[DocumentoCommessaInfo]:
    _commessa_o_errore(sessione, commessa_id)
    righe = repository.documenti_di(sessione, commessa_id)
    if categoria:
        righe = [d for d in righe if d.com_doc_categoria == categoria.value]
    return [_info_documento(sessione, d) for d in righe]


# ---------- Per i tecnici (Cantieri) ----------


def documenti_per_tecnici(sessione: Session, commessa_id: uuid.UUID) -> list[DocumentoCommessaInfo]:
    """Disegni sempre, gli altri solo se spuntati; mai fatture, ordini e accettazione."""
    _commessa_o_errore(sessione, commessa_id)
    return [
        _info_documento(sessione, d)
        for d in repository.documenti_di(sessione, commessa_id)
        if d.com_doc_categoria not in CATEGORIE_MAI_TECNICI
        and (d.com_doc_categoria in CATEGORIE_SEMPRE_TECNICI or d.com_doc_visibile_tecnici)
    ]


def imposta_visibile_tecnici(
    sessione: Session, documento_commessa_id: uuid.UUID, visibile: bool, utente_id: uuid.UUID | None = None
) -> DocumentoCommessaInfo:
    d = repository.documento(sessione, documento_commessa_id)
    if d is None:
        raise NonTrovato("Documento non trovato")
    if visibile and d.com_doc_categoria in CATEGORIE_MAI_TECNICI:
        raise ErroreCommesse("Fatture, ordini e accettazioni non si mostrano ai tecnici")
    if d.com_doc_visibile_tecnici != visibile:
        prima = _riga(d)
        d.com_doc_visibile_tecnici = visibile
        d.com_doc_modificato_da = utente_id
        sessione.flush()
        sessione.refresh(d)
        _audit(sessione, "documenti", d.com_doc_id, AzioneAudit.MODIFICA, prima, _riga(d), utente_id)
    return _info_documento(sessione, d)


def _versioni_firmate(sessione: Session, commessa_id: uuid.UUID) -> list[uuid.UUID]:
    """Versione firmata della commessa, poi quelle delle varianti valide."""
    c = _commessa_o_errore(sessione, commessa_id)
    versioni = [c.com_com_pre_ver_id] if c.com_com_pre_ver_id else []
    for r in repository.ricavi_di(sessione, commessa_id):
        if r.com_ric_tipo == TipoRicavo.VARIANTE and r.com_ric_stato == StatoRiga.VALIDO and r.com_ric_pre_pre_id:
            v = preventivi.get_versione_firmata(sessione, r.com_ric_pre_pre_id)
            if v and v.id not in versioni:
                versioni.append(v.id)
    return versioni


def schede_lavoro(sessione: Session, commessa_id: uuid.UUID) -> list:
    """Schede senza prezzi (preventivi.schemas.SchedaLavoro): contratto e varianti firmate."""
    schede = (preventivi.scheda_lavoro(sessione, v) for v in _versioni_firmate(sessione, commessa_id))
    return [s for s in schede if s is not None]


def scheda_lavoro(sessione: Session, commessa_id: uuid.UUID):
    """Scheda senza prezzi del contratto principale, None se manca."""
    schede = schede_lavoro(sessione, commessa_id)
    return schede[0] if schede else None


def scheda_lavoro_pdf(
    sessione: Session, commessa_id: uuid.UUID, indirizzo_cantiere: str | None = None
) -> bytes | None:
    """Un solo PDF con contratto e varianti firmate, senza prezzi."""
    versioni = _versioni_firmate(sessione, commessa_id)
    if not versioni:
        return None
    return preventivi.scheda_lavoro_pdf(sessione, *versioni, indirizzo_cantiere=indirizzo_cantiere)
