"""Funzioni del modulo Cantieri usabili dagli altri moduli e dalle API (PUBBLICO).

Uso tipico da un altro modulo:

    from app.modules.cantieri import service as cantieri
    cantiere = cantieri.cantiere_di_commessa(sessione, com_com_id)

Tutte le funzioni ricevono come primo argomento la `sessione` SQLAlchemy della richiesta:
il commit lo fa chi chiama (per le API, `app.core.db.get_sessione`).
Ogni modifica viene registrata in core.audit; nulla si cancella (specifica 06).
"""

import importlib.util
import logging
import mimetypes
import re
import uuid
from datetime import UTC, date, datetime, timedelta
from decimal import ROUND_HALF_UP, Decimal
from typing import Any

from pydantic import ValidationError
from sqlalchemy.orm import Session

from app.core.schemas import FORMATI_IMMAGINE_IA, AzioneAudit
from app.core.service import ServizioNonDisponibile, audit, documenti, eventi, modello_ia
from app.modules.cantieri import events, repository
from app.modules.cantieri.models import (
    Cantiere,
    DiarioDocumento,
    Pianificazione,
    Presenza,
    Scontrino,
    Squadra,
    SquadraMembro,
    VoceDiario,
)
from app.modules.cantieri.schemas import (
    CantiereApp,
    CantiereInfo,
    CategoriaSpesa,
    CommessaSenzaCantiere,
    ConfermaPresenza,
    CorrezioneOre,
    CorrezioneScontrino,
    DatiCantiere,
    DatiPianificazione,
    DatiSquadra,
    EsitoLettura,
    FiltriCantieri,
    FiltriPresenze,
    FiltriScontrini,
    LetturaScontrino,
    ModificaCantiere,
    ModoPresenza,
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
    StatoPresenza,
    StatoScontrino,
    TipoDiario,
    VoceDiarioDaApp,
    VoceDiarioInfo,
)

log = logging.getLogger("crm.cantieri")

MODULO = "cantieri"
CENTESIMO = Decimal("0.01")
TOLLERANZA_TOTALE = Decimal("0.02")
GIORNI_MASSIMI_SCONTRINO = 60
ORE_MASSIME_GIORNO = Decimal("24")


class ErroreCantieri(Exception):
    """Dato non valido o operazione non permessa."""


class NonTrovato(ErroreCantieri):
    pass


class PermessoNegato(ErroreCantieri):
    pass


def _adesso() -> datetime:
    return datetime.now(UTC)


def _testo(v: Any) -> Any:
    if isinstance(v, Decimal):
        return str(v)
    return v


def _riga(oggetto) -> dict:
    return {c.key: _testo(getattr(oggetto, c.key)) for c in oggetto.__table__.columns}


def _registra(sessione: Session, tabella: str, record_id: uuid.UUID, azione, prima, dopo, utente_id) -> None:
    audit.registra(sessione, MODULO, tabella, record_id, azione, prima, dopo, utente_id)


def _soldi(v: Decimal | None) -> Decimal | None:
    return None if v is None else Decimal(v).quantize(CENTESIMO, rounding=ROUND_HALF_UP)


def _commesse():
    """Il modulo Commesse, se il suo codice è già presente; altrimenti None."""
    if importlib.util.find_spec("app.modules.commesse.service") is None:
        return None
    from app.modules.commesse import service as commesse  # dipendenza ammessa (CLAUDE.md, 4.5)

    return commesse


def _id_commessa(voce: Any) -> uuid.UUID | None:
    for nome in ("id", "com_com_id"):
        valore = voce.get(nome) if isinstance(voce, dict) else getattr(voce, nome, None)
        if valore:
            return uuid.UUID(str(valore))
    return None


def _commesse_aperte(sessione: Session) -> list | None:
    """Elenco delle commesse aperte da Commesse, o None se il modulo non c'è ancora."""
    commesse = _commesse()
    funzione = getattr(commesse, "elenco_commesse_aperte", None) if commesse else None
    if funzione is None:
        return None
    try:
        return list(funzione(sessione))
    except TypeError:
        return list(funzione())


# =====================================================================
# Cantieri
# =====================================================================


def _info_cantiere(c: Cantiere) -> CantiereInfo:
    return CantiereInfo(
        id=c.can_can_id,
        codice=c.can_can_codice,
        nome=c.can_can_nome,
        com_com_id=c.can_can_com_com_id,
        ana_sog_id=c.can_can_ana_sog_id,
        ana_ind_id=c.can_can_ana_ind_id,
        via=c.can_can_via,
        cap=c.can_can_cap,
        comune=c.can_can_comune,
        provincia=c.can_can_provincia,
        nazione=c.can_can_nazione,
        lat=c.can_can_lat,
        lng=c.can_can_lng,
        raggio_m=c.can_can_raggio_m,
        stato=StatoCantiere(c.can_can_stato),
        data_inizio_prevista=c.can_can_data_inizio_prevista,
        data_fine_prevista=c.can_can_data_fine_prevista,
        aperto_il=c.can_can_aperto_il,
        chiuso_il=c.can_can_chiuso_il,
        istruzioni_accesso=c.can_can_istruzioni_accesso,
        note=c.can_can_note,
        creato_il=c.can_can_creato_il,
    )


def _carica_cantiere(sessione: Session, cantiere_id: uuid.UUID) -> Cantiere:
    c = repository.cantiere(sessione, cantiere_id)
    if c is None:
        raise NonTrovato("Cantiere non trovato")
    return c


def _nuovo_codice(sessione: Session, anno: int) -> str:
    prefisso = f"C-{anno}-"
    ultimo = repository.ultimo_codice(sessione, prefisso)
    numero = int(ultimo.rsplit("-", 1)[1]) + 1 if ultimo else 1
    return f"{prefisso}{numero:04d}"


def crea_cantiere(sessione: Session, dati: NuovoCantiere, utente_id: uuid.UUID | None = None) -> CantiereInfo:
    """Crea il cantiere di una commessa. Una commessa ha un solo cantiere."""
    if repository.cantiere_di_commessa(sessione, dati.com_com_id):
        raise ErroreCantieri("Questa commessa ha già un cantiere")
    aperte = _commesse_aperte(sessione)
    if aperte is not None:
        commessa = next((v for v in aperte if _id_commessa(v) == dati.com_com_id), None)
        if commessa is None:
            raise ErroreCantieri("La commessa non è tra quelle aperte")
        # Cliente e indirizzo si prendono dalla commessa, se non indicati.
        if dati.ana_sog_id is None:
            dati = dati.model_copy(update={"ana_sog_id": getattr(commessa, "cliente_id", None)})
        if dati.ana_ind_id is None:
            dati = dati.model_copy(update={"ana_ind_id": getattr(commessa, "indirizzo_id", None)})
    c = Cantiere(
        can_can_id=uuid.uuid4(),
        can_can_codice=_nuovo_codice(sessione, _adesso().year),
        can_can_nome=dati.nome.strip(),
        can_can_com_com_id=dati.com_com_id,
        can_can_ana_sog_id=dati.ana_sog_id,
        can_can_ana_ind_id=dati.ana_ind_id,
        can_can_via=dati.via,
        can_can_cap=dati.cap,
        can_can_comune=dati.comune,
        can_can_provincia=dati.provincia,
        can_can_nazione=dati.nazione,
        can_can_lat=dati.lat,
        can_can_lng=dati.lng,
        can_can_raggio_m=dati.raggio_m,
        can_can_stato=StatoCantiere.PIANIFICATO.value,
        can_can_data_inizio_prevista=dati.data_inizio_prevista,
        can_can_data_fine_prevista=dati.data_fine_prevista,
        can_can_istruzioni_accesso=dati.istruzioni_accesso,
        can_can_note=dati.note,
        can_can_creato_da=utente_id,
        can_can_modificato_da=utente_id,
    )
    sessione.add(c)
    sessione.flush()
    sessione.refresh(c)
    _registra(sessione, "cantieri", c.can_can_id, AzioneAudit.CREA, None, _riga(c), utente_id)
    eventi.pubblica(sessione, events.CANTIERE_CREATO, {"can_can_id": c.can_can_id, "com_com_id": c.can_can_com_com_id})
    return _info_cantiere(c)


def crea_cantiere_da_commessa(
    sessione: Session, com_com_id: uuid.UUID, dati: DatiCantiere, utente_id: uuid.UUID | None = None
) -> CantiereInfo:
    return crea_cantiere(sessione, NuovoCantiere(com_com_id=com_com_id, **dati.model_dump()), utente_id)


def modifica_cantiere(
    sessione: Session, cantiere_id: uuid.UUID, dati: ModificaCantiere, utente_id: uuid.UUID | None = None
) -> CantiereInfo:
    c = _carica_cantiere(sessione, cantiere_id)
    prima = _riga(c)
    for campo, valore in dati.model_dump(exclude_unset=True).items():
        setattr(c, f"can_can_{campo}", valore)
    c.can_can_modificato_da = utente_id
    sessione.flush()
    sessione.refresh(c)
    _registra(sessione, "cantieri", c.can_can_id, AzioneAudit.MODIFICA, prima, _riga(c), utente_id)
    return _info_cantiere(c)


_PASSAGGI = {
    StatoCantiere.APERTO: {StatoCantiere.PIANIFICATO, StatoCantiere.SOSPESO, StatoCantiere.CHIUSO},
    StatoCantiere.SOSPESO: {StatoCantiere.APERTO},
    StatoCantiere.CHIUSO: {StatoCantiere.APERTO, StatoCantiere.SOSPESO},
    StatoCantiere.ARCHIVIATO: {StatoCantiere.CHIUSO},
}


def cambia_stato_cantiere(
    sessione: Session, cantiere_id: uuid.UUID, nuovo: StatoCantiere, utente_id: uuid.UUID | None = None
) -> CantiereInfo:
    c = _carica_cantiere(sessione, cantiere_id)
    attuale = StatoCantiere(c.can_can_stato)
    if attuale == nuovo:
        return _info_cantiere(c)
    if attuale not in _PASSAGGI.get(nuovo, set()):
        raise ErroreCantieri(f"Un cantiere {attuale.value} non può diventare {nuovo.value}")
    if nuovo == StatoCantiere.APERTO and (c.can_can_lat is None or c.can_can_lng is None):
        raise ErroreCantieri("Prima di aprire il cantiere va confermata la sua posizione sulla mappa")
    prima = _riga(c)
    c.can_can_stato = nuovo.value
    if nuovo == StatoCantiere.APERTO:
        c.can_can_aperto_il = c.can_can_aperto_il or _adesso()
        c.can_can_chiuso_il = None
    if nuovo == StatoCantiere.CHIUSO:
        c.can_can_chiuso_il = _adesso()
    c.can_can_modificato_da = utente_id
    sessione.flush()
    sessione.refresh(c)
    _registra(sessione, "cantieri", c.can_can_id, AzioneAudit.MODIFICA, prima, _riga(c), utente_id)
    evento = {StatoCantiere.APERTO: events.CANTIERE_APERTO, StatoCantiere.CHIUSO: events.CANTIERE_CHIUSO}.get(nuovo)
    if evento:
        eventi.pubblica(sessione, evento, {"can_can_id": c.can_can_id, "com_com_id": c.can_can_com_com_id})
    return _info_cantiere(c)


def get_cantiere(sessione: Session, cantiere_id: uuid.UUID) -> CantiereInfo | None:
    c = repository.cantiere(sessione, cantiere_id)
    return _info_cantiere(c) if c else None


def cerca_cantieri(sessione: Session, filtri: FiltriCantieri | None = None) -> list[CantiereInfo]:
    f = filtri or FiltriCantieri()
    trovati = repository.cerca_cantieri(
        sessione, f.testo, f.stato.value if f.stato else None, f.comune, f.limite, f.salta
    )
    return [_info_cantiere(c) for c in trovati]


def cantiere_di_commessa(sessione: Session, com_com_id: uuid.UUID) -> CantiereInfo | None:
    c = repository.cantiere_di_commessa(sessione, com_com_id)
    return _info_cantiere(c) if c else None


def commesse_senza_cantiere(sessione: Session) -> list[CommessaSenzaCantiere] | None:
    """Commesse aperte che non hanno ancora un cantiere (None se Commesse non c'è ancora)."""
    aperte = _commesse_aperte(sessione)
    if aperte is None:
        return None
    con_cantiere = repository.commesse_con_cantiere(sessione)
    risultato = []
    for voce in aperte:
        commessa_id = _id_commessa(voce)
        if commessa_id and commessa_id not in con_cantiere:
            dati = voce if isinstance(voce, dict) else (voce.model_dump(mode="json") if hasattr(voce, "model_dump") else {})
            risultato.append(CommessaSenzaCantiere(com_com_id=commessa_id, dati=dati))
    return risultato


def _indirizzo(c: Cantiere) -> str:
    parti = [c.can_can_via, " ".join(p for p in [c.can_can_cap, c.can_can_comune] if p), c.can_can_provincia]
    return ", ".join(p for p in parti if p)


def cantieri_per_app(sessione: Session, utente_id: uuid.UUID, oggi: date | None = None) -> list[CantiereApp]:
    """Cantieri aperti per l'app: tutti (decisione 03/12/2026), con in cima quelli pianificati oggi."""
    oggi = oggi or date.today()
    squadre = repository.squadre_di_utente(sessione, utente_id, oggi)
    pianificati = repository.cantieri_pianificati_per(sessione, utente_id, squadre, oggi)
    elenco = [
        CantiereApp(
            id=c.can_can_id,
            codice=c.can_can_codice,
            nome=c.can_can_nome,
            indirizzo=_indirizzo(c),
            lat=c.can_can_lat,
            lng=c.can_can_lng,
            raggio_m=c.can_can_raggio_m,
            pianificato_oggi=c.can_can_id in pianificati,
        )
        for c in repository.cantieri_aperti(sessione)
        if c.can_can_lat is not None and c.can_can_lng is not None
    ]
    return sorted(elenco, key=lambda x: (not x.pianificato_oggi, x.nome))


# =====================================================================
# Squadre e pianificazione
# =====================================================================


def _info_squadra(sessione: Session, s: Squadra) -> SquadraInfo:
    return SquadraInfo(
        id=s.can_squ_id,
        nome=s.can_squ_nome,
        caposquadra_id=s.can_squ_cor_ute_id,
        note=s.can_squ_note,
        stato=s.can_squ_stato,
        membri=[m.can_sme_cor_ute_id for m in repository.membri_attivi(sessione, s.can_squ_id, date.today())],
    )


def crea_squadra(sessione: Session, dati: DatiSquadra, utente_id: uuid.UUID | None = None) -> SquadraInfo:
    s = Squadra(
        can_squ_id=uuid.uuid4(),
        can_squ_nome=dati.nome.strip(),
        can_squ_cor_ute_id=dati.caposquadra_id,
        can_squ_stato="attiva",
        can_squ_note=dati.note,
        can_squ_creato_da=utente_id,
        can_squ_modificato_da=utente_id,
    )
    sessione.add(s)
    sessione.flush()
    _registra(sessione, "squadre", s.can_squ_id, AzioneAudit.CREA, None, _riga(s), utente_id)
    return _info_squadra(sessione, s)


def elenco_squadre(sessione: Session) -> list[SquadraInfo]:
    return [_info_squadra(sessione, s) for s in repository.squadre(sessione)]


def _carica_squadra(sessione: Session, squadra_id: uuid.UUID) -> Squadra:
    s = repository.squadra(sessione, squadra_id)
    if s is None:
        raise NonTrovato("Squadra non trovata")
    return s


def aggiungi_membro(
    sessione: Session, squadra_id: uuid.UUID, dati: NuovoMembro, utente_id: uuid.UUID | None = None
) -> SquadraInfo:
    s = _carica_squadra(sessione, squadra_id)
    dal = dati.dal or date.today()
    if any(m.can_sme_cor_ute_id == dati.cor_ute_id for m in repository.membri_attivi(sessione, squadra_id, dal)):
        return _info_squadra(sessione, s)
    m = SquadraMembro(
        can_sme_id=uuid.uuid4(),
        can_sme_can_squ_id=squadra_id,
        can_sme_cor_ute_id=dati.cor_ute_id,
        can_sme_dal=dal,
        can_sme_creato_da=utente_id,
        can_sme_modificato_da=utente_id,
    )
    sessione.add(m)
    sessione.flush()
    _registra(sessione, "squadre_membri", m.can_sme_id, AzioneAudit.CREA, None, _riga(m), utente_id)
    return _info_squadra(sessione, s)


def togli_membro(
    sessione: Session, squadra_id: uuid.UUID, membro_utente_id: uuid.UUID, utente_id: uuid.UUID | None = None
) -> SquadraInfo:
    """Il membro esce dalla squadra da oggi: la riga resta (storico), si chiude con la data."""
    s = _carica_squadra(sessione, squadra_id)
    oggi = date.today()
    for m in repository.membri_attivi(sessione, squadra_id, oggi):
        if m.can_sme_cor_ute_id == membro_utente_id:
            prima = _riga(m)
            m.can_sme_al = oggi - timedelta(days=1) if m.can_sme_dal < oggi else oggi
            m.can_sme_modificato_da = utente_id
            sessione.flush()
            _registra(sessione, "squadre_membri", m.can_sme_id, AzioneAudit.ARCHIVIA, prima, _riga(m), utente_id)
    return _info_squadra(sessione, s)


def pianifica(sessione: Session, dati: DatiPianificazione, utente_id: uuid.UUID | None = None) -> PianificazioneInfo:
    _carica_cantiere(sessione, dati.can_can_id)
    if (dati.can_squ_id is None) == (dati.cor_ute_id is None):
        raise ErroreCantieri("Indica una squadra oppure una persona")
    if dati.can_squ_id:
        _carica_squadra(sessione, dati.can_squ_id)
    if dati.al < dati.dal:
        raise ErroreCantieri("La data di fine è prima di quella di inizio")
    p = Pianificazione(
        can_pia_id=uuid.uuid4(),
        can_pia_can_can_id=dati.can_can_id,
        can_pia_can_squ_id=dati.can_squ_id,
        can_pia_cor_ute_id=dati.cor_ute_id,
        can_pia_dal=dati.dal,
        can_pia_al=dati.al,
        can_pia_note=dati.note,
        can_pia_creato_da=utente_id,
        can_pia_modificato_da=utente_id,
    )
    sessione.add(p)
    sessione.flush()
    _registra(sessione, "pianificazioni", p.can_pia_id, AzioneAudit.CREA, None, _riga(p), utente_id)
    return PianificazioneInfo(id=p.can_pia_id, **dati.model_dump())


def elenco_pianificazioni(
    sessione: Session, cantiere_id: uuid.UUID | None = None, dal: date | None = None, al: date | None = None
) -> list[PianificazioneInfo]:
    return [
        PianificazioneInfo(
            id=p.can_pia_id,
            can_can_id=p.can_pia_can_can_id,
            can_squ_id=p.can_pia_can_squ_id,
            cor_ute_id=p.can_pia_cor_ute_id,
            dal=p.can_pia_dal,
            al=p.can_pia_al,
            note=p.can_pia_note,
        )
        for p in repository.pianificazioni(sessione, cantiere_id, dal, al)
    ]


# =====================================================================
# Presenze e ore
# =====================================================================


def _info_presenza(p: Presenza) -> PresenzaInfo:
    return PresenzaInfo(
        id=p.can_prs_id,
        can_can_id=p.can_prs_can_can_id,
        cor_ute_id=p.can_prs_cor_ute_id,
        registrata_da_cor_ute_id=p.can_prs_registrata_da_cor_ute_id,
        data=p.can_prs_data,
        arrivo_il=p.can_prs_arrivo_il,
        ore=p.can_prs_ore,
        modo=ModoPresenza(p.can_prs_modo),
        distanza_m=p.can_prs_distanza_m,
        stato=StatoPresenza(p.can_prs_stato),
        note=p.can_prs_note,
        sincronizzata_il=p.can_prs_sincronizzata_il,
    )


def _cantiere_per_registrare(sessione: Session, cantiere_id: uuid.UUID) -> Cantiere:
    c = _carica_cantiere(sessione, cantiere_id)
    if c.can_can_stato in (StatoCantiere.PIANIFICATO.value, StatoCantiere.ARCHIVIATO.value):
        raise ErroreCantieri("Su questo cantiere non si possono registrare presenze")
    return c


def _controlla_ore_del_giorno(
    sessione: Session, persona_id: uuid.UUID, il_giorno: date, ore: Decimal | None, escludi_id: uuid.UUID | None
) -> None:
    if ore is None:
        return
    gia = Decimal(str(repository.ore_del_giorno(sessione, persona_id, il_giorno, escludi_id)))
    if gia + ore > ORE_MASSIME_GIORNO:
        raise ErroreCantieri(f"In questo giorno risultano già {gia} ore: il totale supererebbe le 24")


def _puo_registrare_per(sessione: Session, caposquadra_id: uuid.UUID, persona_id: uuid.UUID, il_giorno: date) -> bool:
    guidate = set(repository.squadre_guidate_da(sessione, caposquadra_id))
    return bool(guidate & set(repository.squadre_di_utente(sessione, persona_id, il_giorno)))


def registra_presenza_da_app(sessione: Session, dati: PresenzaDaApp, utente_id: uuid.UUID) -> PresenzaInfo:
    """Presenza inviata dall'app. Reinviare la stessa presenza (stesso id) non crea doppioni:
    finché l'ufficio non l'ha confermata, l'ultimo invio aggiorna le ore."""
    persona_id = dati.per_cor_ute_id or utente_id
    if persona_id != utente_id and not _puo_registrare_per(sessione, utente_id, persona_id, dati.data):
        raise PermessoNegato("Puoi registrare le ore solo per i ragazzi della tua squadra")
    if dati.data > date.today() + timedelta(days=1):
        raise ErroreCantieri("La data della presenza è nel futuro")
    if dati.modo == ModoPresenza.INSERITO_UFFICIO:
        raise ErroreCantieri("Modo non valido per l'app")
    _cantiere_per_registrare(sessione, dati.can_can_id)

    p = repository.presenza(sessione, dati.id)
    if p is not None and (p.can_prs_cor_ute_id != persona_id or p.can_prs_can_can_id != dati.can_can_id):
        raise ErroreCantieri("Questo identificativo è già usato da un'altra presenza")
    if p is None:
        p = repository.presenza_del_giorno(sessione, persona_id, dati.can_can_id, dati.data)
    if p is not None:
        if p.can_prs_stato != StatoPresenza.DA_CONFERMARE.value:
            if dati.ore is None or dati.ore == p.can_prs_ore:
                return _info_presenza(p)  # reinvio di una presenza già confermata: nulla da fare
            raise ErroreCantieri("La presenza è già stata confermata dall'ufficio: chiedi a loro di correggerla")
        _controlla_ore_del_giorno(sessione, persona_id, dati.data, dati.ore, p.can_prs_id)
        prima = _riga(p)
        if dati.ore is not None:
            p.can_prs_ore = _soldi(dati.ore)
        if dati.note is not None:
            p.can_prs_note = dati.note
        p.can_prs_sincronizzata_il = _adesso()
        p.can_prs_modificato_da = utente_id
        sessione.flush()
        _registra(sessione, "presenze", p.can_prs_id, AzioneAudit.MODIFICA, prima, _riga(p), utente_id)
        return _info_presenza(p)

    _controlla_ore_del_giorno(sessione, persona_id, dati.data, dati.ore, None)
    p = Presenza(
        can_prs_id=dati.id,
        can_prs_can_can_id=dati.can_can_id,
        can_prs_cor_ute_id=persona_id,
        can_prs_registrata_da_cor_ute_id=utente_id if persona_id != utente_id else None,
        can_prs_data=dati.data,
        can_prs_arrivo_il=dati.arrivo_il,
        can_prs_ore=_soldi(dati.ore),
        can_prs_modo=dati.modo.value,
        can_prs_distanza_m=dati.distanza_m,
        can_prs_stato=StatoPresenza.DA_CONFERMARE.value,
        can_prs_note=dati.note,
        can_prs_sincronizzata_il=_adesso(),
        can_prs_creato_da=utente_id,
        can_prs_modificato_da=utente_id,
    )
    sessione.add(p)
    sessione.flush()
    _registra(sessione, "presenze", p.can_prs_id, AzioneAudit.CREA, None, _riga(p), utente_id)
    return _info_presenza(p)


def _pubblica_ore(sessione: Session, p: Presenza, ore: Decimal) -> None:
    c = _carica_cantiere(sessione, p.can_prs_can_can_id)
    eventi.pubblica(
        sessione,
        events.ORE_REGISTRATE,
        {
            "id_evento": uuid.uuid4(),
            "com_com_id": c.can_can_com_com_id,
            "can_can_id": c.can_can_id,
            "can_prs_id": p.can_prs_id,
            "data": p.can_prs_data,
            "ore": str(_soldi(ore)),
            "cor_ute_id": p.can_prs_cor_ute_id,
        },
    )


def registra_presenza_da_ufficio(
    sessione: Session, dati: PresenzaDaUfficio, utente_id: uuid.UUID | None = None
) -> PresenzaInfo:
    """Presenza inserita dall'ufficio: è già confermata e parte subito verso Commesse."""
    _cantiere_per_registrare(sessione, dati.can_can_id)
    if repository.presenza_del_giorno(sessione, dati.cor_ute_id, dati.can_can_id, dati.data):
        raise ErroreCantieri("Esiste già una presenza per questa persona, cantiere e giorno: correggi quella")
    _controlla_ore_del_giorno(sessione, dati.cor_ute_id, dati.data, dati.ore, None)
    p = Presenza(
        can_prs_id=uuid.uuid4(),
        can_prs_can_can_id=dati.can_can_id,
        can_prs_cor_ute_id=dati.cor_ute_id,
        can_prs_registrata_da_cor_ute_id=utente_id,
        can_prs_data=dati.data,
        can_prs_ore=_soldi(dati.ore),
        can_prs_modo=ModoPresenza.INSERITO_UFFICIO.value,
        can_prs_stato=StatoPresenza.CONFERMATA.value,
        can_prs_note=dati.note,
        can_prs_sincronizzata_il=_adesso(),
        can_prs_creato_da=utente_id,
        can_prs_modificato_da=utente_id,
    )
    sessione.add(p)
    sessione.flush()
    _registra(sessione, "presenze", p.can_prs_id, AzioneAudit.CREA, None, _riga(p), utente_id)
    _pubblica_ore(sessione, p, dati.ore)
    return _info_presenza(p)


def _carica_presenza(sessione: Session, presenza_id: uuid.UUID) -> Presenza:
    p = repository.presenza(sessione, presenza_id)
    if p is None:
        raise NonTrovato("Presenza non trovata")
    return p


def conferma_presenza(
    sessione: Session, presenza_id: uuid.UUID, dati: ConfermaPresenza | None = None, utente_id: uuid.UUID | None = None
) -> PresenzaInfo:
    """L'ufficio conferma le ore: parte l'evento cantieri.ore_registrate. Confermare due volte non fa nulla."""
    p = _carica_presenza(sessione, presenza_id)
    if p.can_prs_stato != StatoPresenza.DA_CONFERMARE.value:
        return _info_presenza(p)
    ore = dati.ore if dati and dati.ore is not None else p.can_prs_ore
    if ore is None:
        raise ErroreCantieri("Mancano le ore: indicale prima di confermare")
    _controlla_ore_del_giorno(sessione, p.can_prs_cor_ute_id, p.can_prs_data, ore, p.can_prs_id)
    prima = _riga(p)
    p.can_prs_ore = _soldi(ore)
    p.can_prs_stato = StatoPresenza.CONFERMATA.value
    p.can_prs_modificato_da = utente_id
    sessione.flush()
    _registra(sessione, "presenze", p.can_prs_id, AzioneAudit.MODIFICA, prima, _riga(p), utente_id)
    _pubblica_ore(sessione, p, ore)
    return _info_presenza(p)


def correggi_presenza(
    sessione: Session, presenza_id: uuid.UUID, dati: CorrezioneOre, utente_id: uuid.UUID | None = None
) -> PresenzaInfo:
    """Correzione dell'ufficio. Su una presenza già confermata manda a Commesse la differenza di ore."""
    p = _carica_presenza(sessione, presenza_id)
    da_confermare = p.can_prs_stato == StatoPresenza.DA_CONFERMARE.value
    if da_confermare and dati.ore == 0:
        raise ErroreCantieri("Le ore devono essere più di zero")
    _controlla_ore_del_giorno(sessione, p.can_prs_cor_ute_id, p.can_prs_data, dati.ore, p.can_prs_id)
    prima = _riga(p)
    differenza = dati.ore - (p.can_prs_ore or Decimal(0))
    p.can_prs_ore = _soldi(dati.ore)
    if dati.note is not None:
        p.can_prs_note = dati.note
    if not da_confermare and differenza != 0:
        p.can_prs_stato = StatoPresenza.CORRETTA.value
    p.can_prs_modificato_da = utente_id
    sessione.flush()
    _registra(sessione, "presenze", p.can_prs_id, AzioneAudit.MODIFICA, prima, _riga(p), utente_id)
    if not da_confermare and differenza != 0:
        _pubblica_ore(sessione, p, differenza)
    return _info_presenza(p)


def elenco_presenze(sessione: Session, filtri: FiltriPresenze | None = None) -> list[PresenzaInfo]:
    f = filtri or FiltriPresenze()
    trovate = repository.cerca_presenze(
        sessione,
        f.can_can_id,
        f.cor_ute_id,
        [f.stato.value] if f.stato else None,
        f.dal,
        f.al,
        f.limite,
        f.salta,
    )
    return [_info_presenza(p) for p in trovate]


def ore_confermate(
    sessione: Session, com_com_id: uuid.UUID, dal: date | None = None, al: date | None = None
) -> OreCommessa:
    """Ore confermate (o corrette) sul cantiere di una commessa, in totale e per persona."""
    c = repository.cantiere_di_commessa(sessione, com_com_id)
    if c is None:
        return OreCommessa(com_com_id=com_com_id, can_can_id=None, ore=Decimal(0), per_persona={})
    presenze = repository.cerca_presenze(
        sessione,
        c.can_can_id,
        None,
        [StatoPresenza.CONFERMATA.value, StatoPresenza.CORRETTA.value],
        dal,
        al,
        100000,
        0,
    )
    per_persona: dict[uuid.UUID, Decimal] = {}
    for p in presenze:
        per_persona[p.can_prs_cor_ute_id] = per_persona.get(p.can_prs_cor_ute_id, Decimal(0)) + (p.can_prs_ore or 0)
    return OreCommessa(
        com_com_id=com_com_id, can_can_id=c.can_can_id, ore=sum(per_persona.values(), Decimal(0)), per_persona=per_persona
    )


# =====================================================================
# Diario di cantiere
# =====================================================================


def _info_voce(sessione: Session, v: VoceDiario) -> VoceDiarioInfo:
    return VoceDiarioInfo(
        id=v.can_dia_id,
        can_can_id=v.can_dia_can_can_id,
        cor_ute_id=v.can_dia_cor_ute_id,
        data_ora=v.can_dia_data_ora,
        tipo=TipoDiario(v.can_dia_tipo),
        fase=v.can_dia_fase,
        testo=v.can_dia_testo,
        sincronizzata_il=v.can_dia_sincronizzata_il,
        documenti=[d.can_ddo_cor_doc_id for d in repository.documenti_voce(sessione, v.can_dia_id)],
    )


def registra_voce_da_app(sessione: Session, dati: VoceDiarioDaApp, utente_id: uuid.UUID) -> VoceDiarioInfo:
    """Nota, foto, problema, materiale mancante o fine lavori. Reinviarla (stesso id) non crea doppioni."""
    v = repository.voce_diario(sessione, dati.id)
    if v is not None:
        if v.can_dia_cor_ute_id != utente_id:
            raise ErroreCantieri("Questo identificativo è già usato da un'altra voce del diario")
        return _info_voce(sessione, v)
    c = _cantiere_per_registrare(sessione, dati.can_can_id)
    v = VoceDiario(
        can_dia_id=dati.id,
        can_dia_can_can_id=dati.can_can_id,
        can_dia_cor_ute_id=utente_id,
        can_dia_data_ora=dati.data_ora,
        can_dia_tipo=dati.tipo.value,
        can_dia_fase=dati.fase.value if dati.fase else None,
        can_dia_testo=dati.testo,
        can_dia_sincronizzata_il=_adesso(),
        can_dia_creato_da=utente_id,
        can_dia_modificato_da=utente_id,
    )
    sessione.add(v)
    sessione.flush()
    _registra(sessione, "diario", v.can_dia_id, AzioneAudit.CREA, None, _riga(v), utente_id)
    evento = {
        TipoDiario.PROBLEMA: events.PROBLEMA_SEGNALATO,
        TipoDiario.FINE_LAVORI: events.FINE_LAVORI_SEGNALATA,
    }.get(dati.tipo)
    if evento:
        eventi.pubblica(
            sessione,
            evento,
            {
                "can_dia_id": v.can_dia_id,
                "can_can_id": c.can_can_id,
                "com_com_id": c.can_can_com_com_id,
                "cor_ute_id": utente_id,
                "testo": v.can_dia_testo,
            },
        )
    return _info_voce(sessione, v)


def allega_foto(
    sessione: Session,
    voce_id: uuid.UUID,
    collegamento_id: uuid.UUID,
    file: bytes,
    nome_originale: str,
    mime: str | None,
    utente_id: uuid.UUID,
) -> VoceDiarioInfo:
    """Foto della voce di diario, salvata in core.documenti. L'id del collegamento lo genera l'app."""
    v = repository.voce_diario(sessione, voce_id)
    if v is None:
        raise NonTrovato("Voce di diario non trovata")
    if v.can_dia_cor_ute_id != utente_id:
        raise PermessoNegato("Puoi allegare foto solo alle tue voci di diario")
    if repository.collegamento_diario(sessione, collegamento_id) is None:
        documento_id = documenti.salva(sessione, file, MODULO, nome_originale, v.can_dia_id, utente_id, mime)
        d = DiarioDocumento(
            can_ddo_id=collegamento_id,
            can_ddo_can_dia_id=voce_id,
            can_ddo_cor_doc_id=documento_id,
            can_ddo_creato_da=utente_id,
            can_ddo_modificato_da=utente_id,
        )
        sessione.add(d)
        sessione.flush()
        _registra(sessione, "diario_documenti", d.can_ddo_id, AzioneAudit.CREA, None, _riga(d), utente_id)
    return _info_voce(sessione, v)


def diario_cantiere(sessione: Session, cantiere_id: uuid.UUID) -> list[VoceDiarioInfo]:
    _carica_cantiere(sessione, cantiere_id)
    return [_info_voce(sessione, v) for v in repository.diario(sessione, cantiere_id)]


# =====================================================================
# Scontrini (specifica 06, punto 4.4)
# =====================================================================

ISTRUZIONI_LETTURA = (
    "Sei un assistente che legge scontrini e ricevute fiscali italiane fotografate in cantiere. "
    "Leggi dalla foto: data del documento, nome del negozio o fornitore, partita IVA del fornitore, "
    "numero del documento, totale pagato (IVA compresa), imponibile (senza IVA), IVA, metodo di pagamento "
    "(contanti, carta o altro), una breve descrizione di cosa è stato comprato, e la categoria della spesa: "
    "materiali, trasporti (anche carburante e pedaggi), noleggi, altro. "
    "Se un campo non si legge con certezza, lascialo vuoto: non indovinare. Se lo scontrino riporta solo il "
    "totale con l'IVA 'di cui', ricava imponibile e IVA da quello che c'è scritto. Gli importi sono in euro, "
    "con il punto come separatore decimale. Indica l'affidabilità della lettura: alta solo se la foto è "
    "nitida e tutti gli importi si leggono senza dubbi; media o bassa negli altri casi."
)


def _schema_lettura() -> dict:
    """Schema JSON fisso chiesto al modello (derivato da LetturaScontrino)."""
    return LetturaScontrino.model_json_schema()


def _info_scontrino(s: Scontrino) -> ScontrinoInfo:
    return ScontrinoInfo(
        id=s.can_sco_id,
        can_can_id=s.can_sco_can_can_id,
        com_com_id=s.can_sco_com_com_id,
        cor_ute_id=s.can_sco_cor_ute_id,
        cor_doc_id=s.can_sco_cor_doc_id,
        caricato_il=s.can_sco_caricato_il,
        stato=StatoScontrino(s.can_sco_stato),
        data=s.can_sco_data,
        fornitore=s.can_sco_fornitore,
        fornitore_partita_iva=s.can_sco_fornitore_partita_iva,
        fornitore_ana_sog_id=s.can_sco_fornitore_ana_sog_id,
        numero=s.can_sco_numero,
        totale=s.can_sco_totale,
        imponibile=s.can_sco_imponibile,
        iva=s.can_sco_iva,
        pagamento=s.can_sco_pagamento,
        descrizione=s.can_sco_descrizione,
        categoria=s.can_sco_categoria,
        lettura_affidabilita=s.can_sco_lettura_affidabilita,
        letto_il=s.can_sco_letto_il,
        esito_lettura=EsitoLettura(s.can_sco_esito_lettura) if s.can_sco_esito_lettura else None,
        motivi_controllo=list(s.can_sco_motivi_controllo or []),
        confermato_il=s.can_sco_confermato_il,
        confermato_da_cor_ute_id=s.can_sco_confermato_da_cor_ute_id,
        note=s.can_sco_note,
    )


def _carica_scontrino(sessione: Session, scontrino_id: uuid.UUID) -> Scontrino:
    s = repository.scontrino(sessione, scontrino_id)
    if s is None:
        raise NonTrovato("Scontrino non trovato")
    return s


def carica_scontrino(
    sessione: Session,
    scontrino_id: uuid.UUID,
    cantiere_id: uuid.UUID,
    file: bytes,
    nome_originale: str,
    mime: str | None,
    utente_id: uuid.UUID,
    caricato_il: datetime | None = None,
) -> ScontrinoInfo:
    """Foto di uno scontrino dall'app. La commessa si ricava dal cantiere; la lettura avviene dopo,
    in sottofondo. Reinviare lo stesso scontrino (stesso id) non crea doppioni."""
    esistente = repository.scontrino(sessione, scontrino_id)
    if esistente is not None:
        if esistente.can_sco_cor_ute_id != utente_id:
            raise ErroreCantieri("Questo identificativo è già usato da un altro scontrino")
        return _info_scontrino(esistente)
    c = _cantiere_per_registrare(sessione, cantiere_id)
    if not file:
        raise ErroreCantieri("La foto dello scontrino è vuota")
    mime = mime if mime and mime != "application/octet-stream" else mimetypes.guess_type(nome_originale or "")[0]
    if mime not in FORMATI_IMMAGINE_IA:
        raise ErroreCantieri("La foto dello scontrino deve essere JPEG, PNG o WebP")
    documento_id = documenti.salva(sessione, file, MODULO, nome_originale or "scontrino.jpg", scontrino_id, utente_id, mime)
    s = Scontrino(
        can_sco_id=scontrino_id,
        can_sco_can_can_id=c.can_can_id,
        can_sco_com_com_id=c.can_can_com_com_id,
        can_sco_cor_ute_id=utente_id,
        can_sco_cor_doc_id=documento_id,
        can_sco_caricato_il=caricato_il or _adesso(),
        can_sco_stato=StatoScontrino.DA_LEGGERE.value,
        can_sco_creato_da=utente_id,
        can_sco_modificato_da=utente_id,
    )
    sessione.add(s)
    sessione.flush()
    _registra(sessione, "scontrini", s.can_sco_id, AzioneAudit.CREA, None, _riga(s), utente_id)
    eventi.pubblica(sessione, events.SCONTRINO_CARICATO, {"can_sco_id": s.can_sco_id})
    return _info_scontrino(s)


def _normalizza_partita_iva(valore: str | None) -> str | None:
    if not valore:
        return None
    pulita = re.sub(r"[^0-9A-Za-z]", "", valore).upper()
    if pulita.startswith("IT") and len(pulita) == 13:
        pulita = pulita[2:]
    return pulita or None


def _trova_fornitore(sessione: Session, partita_iva: str | None) -> uuid.UUID | None:
    """Fornitore in Anagrafiche con la stessa partita IVA (solo se coincide esattamente)."""
    if not partita_iva:
        return None
    try:
        from app.modules.anagrafiche import service as anagrafiche
        from app.modules.anagrafiche.schemas import FiltriSoggetti

        trovati = anagrafiche.cerca_soggetti(sessione, FiltriSoggetti(testo=partita_iva, limite=10))
    except Exception:  # noqa: BLE001 - il fornitore è facoltativo: mai bloccare lo scontrino
        log.exception("Ricerca del fornitore non riuscita")
        return None
    uguali = [s.id for s in trovati if _normalizza_partita_iva(s.partita_iva) == partita_iva]
    return uguali[0] if len(uguali) == 1 else None


def motivi_di_controllo(sessione: Session, s: Scontrino, affidabilita: str | None, oggi: date | None = None) -> list[str]:
    """Perché lo scontrino non si può confermare da solo. Lista vuota = lettura sicura (punto 4.4)."""
    oggi = oggi or date.today()
    motivi = []
    for campo, nome in (("data", "data"), ("totale", "totale"), ("imponibile", "imponibile"), ("iva", "IVA")):
        if getattr(s, f"can_sco_{campo}") is None:
            motivi.append(f"{nome} mancante")
    if s.can_sco_totale is not None and s.can_sco_imponibile is not None and s.can_sco_iva is not None:
        if abs(s.can_sco_imponibile + s.can_sco_iva - s.can_sco_totale) > TOLLERANZA_TOTALE:
            motivi.append("imponibile + IVA non corrisponde al totale")
    if s.can_sco_data is not None:
        if s.can_sco_data > oggi:
            motivi.append("data nel futuro")
        elif s.can_sco_data < oggi - timedelta(days=GIORNI_MASSIMI_SCONTRINO):
            motivi.append(f"data più vecchia di {GIORNI_MASSIMI_SCONTRINO} giorni")
    if affidabilita != "alta":
        motivi.append("lettura poco affidabile")
    if s.can_sco_fornitore_partita_iva and s.can_sco_numero and s.can_sco_data:
        if repository.scontrini_uguali(
            sessione, s.can_sco_id, s.can_sco_fornitore_partita_iva, s.can_sco_numero, s.can_sco_data
        ):
            motivi.append("possibile doppione di un altro scontrino")
    return motivi


def _pubblica_scontrino(sessione: Session, s: Scontrino, imponibile: Decimal) -> None:
    eventi.pubblica(
        sessione,
        events.SCONTRINO_REGISTRATO,
        {
            "id_evento": uuid.uuid4(),
            "can_sco_id": s.can_sco_id,
            "com_com_id": s.can_sco_com_com_id,
            "can_can_id": s.can_sco_can_can_id,
            "data": s.can_sco_data,
            "categoria": s.can_sco_categoria or CategoriaSpesa.ALTRO.value,
            "descrizione": s.can_sco_descrizione,
            "fornitore": s.can_sco_fornitore,
            "fornitore_partita_iva": s.can_sco_fornitore_partita_iva,
            "fornitore_ana_sog_id": s.can_sco_fornitore_ana_sog_id,
            "imponibile": str(_soldi(imponibile)),
            "cor_doc_id": s.can_sco_cor_doc_id,
        },
    )


def _conferma(sessione: Session, s: Scontrino, utente_id: uuid.UUID | None) -> None:
    s.can_sco_stato = StatoScontrino.CONFERMATO.value
    s.can_sco_categoria = s.can_sco_categoria or CategoriaSpesa.ALTRO.value
    s.can_sco_confermato_il = _adesso()
    s.can_sco_confermato_da_cor_ute_id = utente_id
    s.can_sco_modificato_da = utente_id
    sessione.flush()
    _pubblica_scontrino(sessione, s, s.can_sco_imponibile)


def leggi_scontrino(sessione: Session, scontrino_id: uuid.UUID) -> ScontrinoInfo:
    """Lettura automatica della foto (in sottofondo). Se la lettura è sicura lo scontrino si conferma da solo,
    altrimenti va all'ufficio come "da controllare". Agisce solo sugli scontrini "da leggere"."""
    s = repository.scontrino_per_aggiornare(sessione, scontrino_id)
    if s is None:
        raise NonTrovato("Scontrino non trovato")
    if s.can_sco_stato != StatoScontrino.DA_LEGGERE.value:
        return _info_scontrino(s)
    prima = _riga(s)
    s.can_sco_letto_il = _adesso()

    lettura: LetturaScontrino | None = None
    esito: EsitoLettura
    try:
        modello = modello_ia()
        info = documenti.get(sessione, s.can_sco_cor_doc_id)
        risposta = modello.genera_json_da_immagine(
            ISTRUZIONI_LETTURA, documenti.leggi(sessione, s.can_sco_cor_doc_id), info.mime, _schema_lettura()
        )
        s.can_sco_lettura = risposta
        lettura = LetturaScontrino.model_validate(risposta)
        esito = EsitoLettura.SICURA
    except ServizioNonDisponibile:
        esito = EsitoLettura.NON_DISPONIBILE
    except ValidationError:
        esito = EsitoLettura.NON_RIUSCITA
    except Exception:  # noqa: BLE001 - errore del modello o del servizio: lo scontrino va all'ufficio
        log.exception("Lettura dello scontrino %s non riuscita", scontrino_id)
        esito = EsitoLettura.NON_RIUSCITA

    if lettura is None:
        s.can_sco_esito_lettura = esito.value
        s.can_sco_motivi_controllo = [
            "lettura automatica non disponibile: compila a mano"
            if esito == EsitoLettura.NON_DISPONIBILE
            else "lettura automatica non riuscita: compila a mano"
        ]
        s.can_sco_stato = StatoScontrino.DA_CONTROLLARE.value
        sessione.flush()
        _registra(sessione, "scontrini", s.can_sco_id, AzioneAudit.MODIFICA, prima, _riga(s), None)
        return _info_scontrino(s)

    s.can_sco_data = lettura.data
    s.can_sco_fornitore = lettura.fornitore
    s.can_sco_fornitore_partita_iva = _normalizza_partita_iva(lettura.fornitore_partita_iva)
    s.can_sco_fornitore_ana_sog_id = _trova_fornitore(sessione, s.can_sco_fornitore_partita_iva)
    s.can_sco_numero = lettura.numero
    s.can_sco_totale = _soldi(lettura.totale)
    s.can_sco_imponibile = _soldi(lettura.imponibile)
    s.can_sco_iva = _soldi(lettura.iva)
    s.can_sco_pagamento = lettura.pagamento.value if lettura.pagamento else None
    s.can_sco_descrizione = lettura.descrizione
    s.can_sco_categoria = lettura.categoria.value if lettura.categoria else None
    s.can_sco_lettura_affidabilita = lettura.affidabilita.value
    motivi = motivi_di_controllo(sessione, s, lettura.affidabilita.value, s.can_sco_caricato_il.date())
    s.can_sco_motivi_controllo = motivi
    s.can_sco_esito_lettura = (EsitoLettura.DA_CONTROLLARE if motivi else EsitoLettura.SICURA).value
    if motivi:
        s.can_sco_stato = StatoScontrino.DA_CONTROLLARE.value
        sessione.flush()
    else:
        _conferma(sessione, s, None)  # conferma automatica (decisione del 05/12/2026)
    _registra(sessione, "scontrini", s.can_sco_id, AzioneAudit.MODIFICA, prima, _riga(s), None)
    return _info_scontrino(s)


def rileggi_scontrino(sessione: Session, scontrino_id: uuid.UUID, utente_id: uuid.UUID | None = None) -> ScontrinoInfo:
    """Rimette in coda la lettura automatica di uno scontrino ancora da controllare."""
    s = _carica_scontrino(sessione, scontrino_id)
    if s.can_sco_stato != StatoScontrino.DA_CONTROLLARE.value:
        raise ErroreCantieri("Si può rileggere solo uno scontrino da controllare")
    prima = _riga(s)
    s.can_sco_stato = StatoScontrino.DA_LEGGERE.value
    s.can_sco_modificato_da = utente_id
    sessione.flush()
    _registra(sessione, "scontrini", s.can_sco_id, AzioneAudit.MODIFICA, prima, _riga(s), utente_id)
    eventi.pubblica(sessione, events.SCONTRINO_CARICATO, {"can_sco_id": s.can_sco_id})
    return _info_scontrino(s)


_CAMPI_COSTO = ("data", "categoria", "descrizione", "fornitore", "fornitore_partita_iva")


def correggi_scontrino(
    sessione: Session, scontrino_id: uuid.UUID, dati: CorrezioneScontrino, utente_id: uuid.UUID | None = None
) -> ScontrinoInfo:
    """Correzione dell'ufficio. Su uno scontrino già confermato aggiorna anche il costo in Commesse:
    differenza di imponibile, oppure storno e nuovo costo se cambiano data, categoria o fornitore."""
    s = _carica_scontrino(sessione, scontrino_id)
    if s.can_sco_stato in (StatoScontrino.DA_LEGGERE.value, StatoScontrino.SCARTATO.value):
        raise ErroreCantieri(f"Uno scontrino {s.can_sco_stato.replace('_', ' ')} non si può correggere")
    valori = dati.model_dump(exclude_unset=True)
    if "fornitore_partita_iva" in valori:
        valori["fornitore_partita_iva"] = _normalizza_partita_iva(valori["fornitore_partita_iva"])
    for campo in ("totale", "imponibile", "iva"):
        if campo in valori:
            valori[campo] = _soldi(valori[campo])
    for campo in ("pagamento", "categoria"):
        if valori.get(campo) is not None:
            valori[campo] = valori[campo].value
    confermato = s.can_sco_stato == StatoScontrino.CONFERMATO.value
    prima = _riga(s)
    imponibile_prima = s.can_sco_imponibile or Decimal(0)
    cambia_costo = any(campo in valori and valori[campo] != getattr(s, f"can_sco_{campo}") for campo in _CAMPI_COSTO)
    if confermato and cambia_costo and imponibile_prima:
        _pubblica_scontrino(sessione, s, -imponibile_prima)  # storno con i dati vecchi
    for campo, valore in valori.items():
        setattr(s, f"can_sco_{campo}", valore)
    if "fornitore_partita_iva" in valori:
        s.can_sco_fornitore_ana_sog_id = _trova_fornitore(sessione, s.can_sco_fornitore_partita_iva)
    if confermato and s.can_sco_imponibile is None:
        raise ErroreCantieri("L'imponibile di uno scontrino confermato non può restare vuoto")
    s.can_sco_modificato_da = utente_id
    sessione.flush()
    if confermato:
        if cambia_costo:
            _pubblica_scontrino(sessione, s, s.can_sco_imponibile)
        elif s.can_sco_imponibile != imponibile_prima:
            _pubblica_scontrino(sessione, s, s.can_sco_imponibile - imponibile_prima)
    _registra(sessione, "scontrini", s.can_sco_id, AzioneAudit.MODIFICA, prima, _riga(s), utente_id)
    return _info_scontrino(s)


def conferma_scontrino(sessione: Session, scontrino_id: uuid.UUID, utente_id: uuid.UUID | None = None) -> ScontrinoInfo:
    """Conferma dell'ufficio di uno scontrino da controllare. Confermare due volte non fa nulla."""
    s = _carica_scontrino(sessione, scontrino_id)
    if s.can_sco_stato == StatoScontrino.CONFERMATO.value:
        return _info_scontrino(s)
    if s.can_sco_stato != StatoScontrino.DA_CONTROLLARE.value:
        raise ErroreCantieri("Si può confermare solo uno scontrino da controllare")
    mancanti = [nome for campo, nome in (("data", "data"), ("imponibile", "imponibile")) if getattr(s, f"can_sco_{campo}") is None]
    if mancanti:
        raise ErroreCantieri("Prima di confermare compila: " + ", ".join(mancanti))
    prima = _riga(s)
    _conferma(sessione, s, utente_id)
    _registra(sessione, "scontrini", s.can_sco_id, AzioneAudit.MODIFICA, prima, _riga(s), utente_id)
    return _info_scontrino(s)


def scarta_scontrino(
    sessione: Session, scontrino_id: uuid.UUID, motivo: str | None = None, utente_id: uuid.UUID | None = None
) -> ScontrinoInfo:
    """Cancellazione logica. Se era già confermato, il costo in Commesse viene stornato."""
    s = _carica_scontrino(sessione, scontrino_id)
    if s.can_sco_stato == StatoScontrino.SCARTATO.value:
        return _info_scontrino(s)
    prima = _riga(s)
    era_confermato = s.can_sco_stato == StatoScontrino.CONFERMATO.value
    s.can_sco_stato = StatoScontrino.SCARTATO.value
    if motivo:
        s.can_sco_note = f"{s.can_sco_note}\n{motivo}" if s.can_sco_note else motivo
    s.can_sco_modificato_da = utente_id
    sessione.flush()
    if era_confermato and s.can_sco_imponibile:
        _pubblica_scontrino(sessione, s, -s.can_sco_imponibile)
    _registra(sessione, "scontrini", s.can_sco_id, AzioneAudit.ARCHIVIA, prima, _riga(s), utente_id)
    return _info_scontrino(s)


def get_scontrino(sessione: Session, scontrino_id: uuid.UUID) -> ScontrinoInfo | None:
    s = repository.scontrino(sessione, scontrino_id)
    return _info_scontrino(s) if s else None


def elenco_scontrini(sessione: Session, filtri: FiltriScontrini | None = None) -> list[ScontrinoInfo]:
    f = filtri or FiltriScontrini()
    trovati = repository.cerca_scontrini(
        sessione, f.can_can_id, f.com_com_id, f.stato.value if f.stato else None, f.limite, f.salta
    )
    return [_info_scontrino(s) for s in trovati]


def scontrini_di_commessa(sessione: Session, com_com_id: uuid.UUID) -> list[ScontrinoInfo]:
    """Scontrini confermati di una commessa, con imponibile e foto."""
    return elenco_scontrini(
        sessione, FiltriScontrini(com_com_id=com_com_id, stato=StatoScontrino.CONFERMATO, limite=500)
    )
