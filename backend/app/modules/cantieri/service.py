"""Funzioni del modulo Cantieri usabili dagli altri moduli e dalle API (PUBBLICO).

Uso tipico da un altro modulo:

    from app.modules.cantieri import service as cantieri
    cantiere = cantieri.cantiere_di_commessa(sessione, com_com_id)

Tutte le funzioni ricevono come primo argomento la `sessione` SQLAlchemy della richiesta:
il commit lo fa chi chiama (per le API, `app.core.db.get_sessione`).
Ogni modifica viene registrata in core.audit; nulla si cancella (specifica 06).
"""

import importlib.util
import inspect
import logging
import mimetypes
import re
import uuid
from datetime import UTC, date, datetime, time, timedelta
from urllib.parse import quote
from zoneinfo import ZoneInfo
from decimal import ROUND_HALF_UP, Decimal
from typing import Any

from pydantic import ValidationError
from sqlalchemy.orm import Session

from app.core.schemas import FORMATI_IMMAGINE_IA, AzioneAudit, ModificaAppuntamento
from app.core.service import (
    ErroreCore,
    ServizioNonDisponibile,
    audit,
    calendario,
    documenti,
    elenco_utenti,
    eventi,
    modello_ia,
)
from app.modules.cantieri import events, repository
from app.modules.cantieri.models import (
    Cantiere,
    FotoDaCollegare,
    DiarioDocumento,
    LavoroManuale,
    Pianificazione,
    Presenza,
    Scontrino,
    Squadra,
    SquadraMembro,
    VoceDiario,
)
from app.modules.cantieri.schemas import (
    CollegaFoto,
    FotoDaCollegareInfo,
    FotoDaSalvare,
    FotoSalvata,
    ORA_FINE_PREDEFINITA,
    ORA_INIZIO_PREDEFINITA,
    AppuntamentoDaNota,
    CantiereApp,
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


class ServizioMancante(ErroreCantieri):
    """Serve una funzione di un altro modulo non ancora presente (es. Commesse o Preventivi)."""


ROMA = ZoneInfo("Europe/Rome")
GIORNI_PROMEMORIA = 60
ORA_INIZIO = ORA_INIZIO_PREDEFINITA
ORA_FINE = ORA_FINE_PREDEFINITA


def _adesso() -> datetime:
    return datetime.now(UTC)


def _testo(v: Any) -> Any:
    if isinstance(v, (Decimal, time)):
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


ORDINE_INDIRIZZI = ("residenza", "sede operativa", "altro", "sede legale")


def apri_cantiere_di_commessa(sessione: Session, com_com_id: uuid.UUID) -> CantiereInfo | None:
    """Ascoltatore di commesse.commessa_creata: apre il cantiere "da pianificare" una volta sola per commessa.

    Indirizzo: quello dei lavori della commessa; se manca, quello principale del cliente. Si cambia dalla scheda.
    """
    if repository.cantiere_di_commessa(sessione, com_com_id):
        return None
    commesse = _commesse()
    commessa = commesse.get_commessa(sessione, com_com_id) if commesse else None
    if commessa is None:
        return None
    from app.modules.anagrafiche import service as anagrafiche  # dipendenza ammessa (CLAUDE.md, 4.5)

    cliente = anagrafiche.get_soggetto(sessione, commessa.cliente_id)
    indirizzi = list(cliente.indirizzi) if cliente else []
    ind = next((i for i in indirizzi if i.id == commessa.indirizzo_id), None)
    if ind is None and indirizzi:
        ind = min(indirizzi, key=lambda i: ORDINE_INDIRIZZI.index(i.tipo) if i.tipo in ORDINE_INDIRIZZI else 9)
    dati = DatiCantiere(
        nome=commessa.titolo or "Cantiere",
        ana_sog_id=commessa.cliente_id,
        ana_ind_id=ind.id if ind else None,
        via=ind.via if ind else None,
        cap=ind.cap if ind else None,
        comune=ind.comune if ind else None,
        provincia=ind.provincia if ind else None,
        nazione=(ind.nazione if ind and ind.nazione else "IT"),
        lat=ind.lat if ind else None,
        lng=ind.lng if ind else None,
    )
    return crea_cantiere(sessione, NuovoCantiere(com_com_id=com_com_id, **dati.model_dump()))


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
        eventi.pubblica(sessione, evento, _dati_stato(sessione, c, nuovo, utente_id))
    return _info_cantiere(c)


def _dati_stato(sessione: Session, c: Cantiere, nuovo: StatoCantiere, utente_id: uuid.UUID | None) -> dict:
    """Dati per cantiere_aperto/chiuso: bastano ad Anagrafiche per la cronologia del cliente, senza leggere Cantieri."""
    momento = c.can_can_aperto_il if nuovo == StatoCantiere.APERTO else c.can_can_chiuso_il
    indirizzo = _indirizzo(c) or None
    return {
        "can_can_id": c.can_can_id,
        "com_com_id": c.can_can_com_com_id,
        "ana_sog_id": c.can_can_ana_sog_id,
        "ana_ind_id": c.can_can_ana_ind_id,
        "codice": c.can_can_codice,
        "nome": c.can_can_nome,
        "indirizzo": indirizzo,
        "commessa_numero": _numero_commessa(sessione, c.can_can_com_com_id, {}),
        "data": momento.astimezone(ROMA).date().isoformat(),
        "data_ora": momento.isoformat(),
        "cor_ute_id": utente_id,
        "cantiere_id": c.can_can_id,
        "soggetto_id": c.can_can_ana_sog_id,
    }


def _nome_cliente(sessione: Session, soggetto_id: uuid.UUID | None, cache: dict) -> str | None:
    if soggetto_id is None:
        return None
    if soggetto_id not in cache:
        from app.modules.anagrafiche import service as anagrafiche  # dipendenza ammessa (CLAUDE.md, 4.5)

        s = anagrafiche.get_soggetto(sessione, soggetto_id)
        cache[soggetto_id] = getattr(s, "denominazione", None) if s else None
    return cache[soggetto_id]


def _numero_commessa(sessione: Session, commessa_id: uuid.UUID, cache: dict) -> str | None:
    if commessa_id not in cache:
        commesse = _commesse()
        funzione = getattr(commesse, "get_commessa", None) if commesse else None
        c = funzione(sessione, commessa_id) if funzione else None
        cache[commessa_id] = getattr(c, "numero", None) if c else None
    return cache[commessa_id]


def _codice_mostrato(sessione: Session, c: Cantiere) -> str:
    """Nel gestionale si mostra solo il numero della commessa (Mattia, 28/12/2026); il codice resta di riserva."""
    cache = sessione.info.setdefault("cantieri_numeri_commessa", {})
    return _numero_commessa(sessione, c.can_can_com_com_id, cache) or c.can_can_codice


def _arricchisci(sessione: Session, cantieri: list[Cantiere]) -> list[CantiereInfo]:
    """Aggiunge il nome del cliente (Anagrafiche) e il numero della commessa (Commesse)."""
    clienti: dict = {}
    numeri: dict = {}
    return [
        _info_cantiere(c).model_copy(
            update={
                "cliente": _nome_cliente(sessione, c.can_can_ana_sog_id, clienti),
                "commessa_numero": _numero_commessa(sessione, c.can_can_com_com_id, numeri),
            }
        )
        for c in cantieri
    ]


def get_cantiere(sessione: Session, cantiere_id: uuid.UUID) -> CantiereInfo | None:
    c = repository.cantiere(sessione, cantiere_id)
    return _arricchisci(sessione, [c])[0] if c else None


def cerca_cantieri(sessione: Session, filtri: FiltriCantieri | None = None) -> list[CantiereInfo]:
    f = filtri or FiltriCantieri()
    trovati = repository.cerca_cantieri(
        sessione, f.testo, f.stato.value if f.stato else None, f.comune, f.limite, f.salta
    )
    return _arricchisci(sessione, trovati)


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
            codice=_codice_mostrato(sessione, c),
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


def modifica_squadra(
    sessione: Session, squadra_id: uuid.UUID, dati: ModificaSquadra, utente_id: uuid.UUID | None = None
) -> SquadraInfo:
    """Rinomina, cambia caposquadra o note, oppure scioglie la squadra (resta nel database)."""
    s = _carica_squadra(sessione, squadra_id)
    prima = _riga(s)
    valori = dati.model_dump(exclude_unset=True)
    if "nome" in valori and valori["nome"]:
        s.can_squ_nome = valori["nome"].strip()
    if "caposquadra_id" in valori:
        s.can_squ_cor_ute_id = valori["caposquadra_id"]
    if "note" in valori:
        s.can_squ_note = valori["note"]
    if valori.get("sciolta") is not None:
        s.can_squ_stato = "sciolta" if valori["sciolta"] else "attiva"
    s.can_squ_modificato_da = utente_id
    sessione.flush()
    azione = AzioneAudit.ARCHIVIA if valori.get("sciolta") else AzioneAudit.MODIFICA
    _registra(sessione, "squadre", s.can_squ_id, azione, prima, _riga(s), utente_id)
    return _info_squadra(sessione, s)


def _persone_pianificate(sessione: Session, p: Pianificazione) -> list[uuid.UUID]:
    """Tecnici dell'uscita: membri della squadra il primo giorno, tecnici singoli e la vecchia persona singola."""
    persone: list[uuid.UUID] = []
    if p.can_pia_can_squ_id:
        persone += [m.can_sme_cor_ute_id for m in repository.membri_attivi(sessione, p.can_pia_can_squ_id, p.can_pia_dal)]
    persone += list(p.can_pia_tecnici_cor_ute_id or [])
    if p.can_pia_cor_ute_id:
        persone.append(p.can_pia_cor_ute_id)
    return list(dict.fromkeys(persone))


def link_maps(c: Cantiere) -> str:
    """Link che apre Google Maps con la strada fino al cantiere."""
    if c.can_can_lat is not None and c.can_can_lng is not None:
        destinazione = f"{c.can_can_lat},{c.can_can_lng}"
    else:
        destinazione = _indirizzo(c)
    return f"https://www.google.com/maps/dir/?api=1&destination={quote(destinazione)}"


def _info_pianificazione(sessione: Session, p: Pianificazione, c: Cantiere | None = None) -> PianificazioneInfo:
    c = c or _carica_cantiere(sessione, p.can_pia_can_can_id)
    return PianificazioneInfo(
        id=p.can_pia_id,
        can_can_id=p.can_pia_can_can_id,
        can_squ_id=p.can_pia_can_squ_id,
        cor_ute_id=p.can_pia_cor_ute_id,
        tecnici=list(p.can_pia_tecnici_cor_ute_id or []),
        dal=p.can_pia_dal,
        al=p.can_pia_al,
        ora_inizio=p.can_pia_ora_inizio or ORA_INIZIO,
        ora_fine=p.can_pia_ora_fine or ORA_FINE,
        nota_evidenza=p.can_pia_nota_evidenza,
        note=p.can_pia_note,
        persone=_persone_pianificate(sessione, p),
        cantiere_codice=_codice_mostrato(sessione, c),
        cantiere_nome=c.can_can_nome,
        indirizzo=_indirizzo(c),
        lat=c.can_can_lat,
        lng=c.can_can_lng,
        cor_cal_id=p.can_pia_cor_cal_id,
        annullata_il=p.can_pia_annullata_il,
        caposquadra_id=_caposquadra(sessione, p.can_pia_can_squ_id),
    )


def _caposquadra(sessione: Session, squadra_id: uuid.UUID | None) -> uuid.UUID | None:
    s = sessione.get(Squadra, squadra_id) if squadra_id else None
    return s.can_squ_cor_ute_id if s else None


def _sincronizza_calendario(sessione: Session, p: Pianificazione, utente_id: uuid.UUID | None) -> None:
    """Ogni uscita è un appuntamento del Calendario del Core, a nome dei tecnici (modulo "cantieri")."""
    try:
        if p.can_pia_annullata_il is not None:
            if p.can_pia_cor_cal_id:
                calendario.annulla_evento(sessione, p.can_pia_cor_cal_id, utente_id)
            return
        c = _carica_cantiere(sessione, p.can_pia_can_can_id)
        titolo = f"Cantiere {c.can_can_codice} · {c.can_can_nome}"
        if p.can_pia_nota_evidenza:
            titolo += f" · ⚠ {p.can_pia_nota_evidenza}"
        descrizione = "\n".join(
            r for r in [f"⚠ {p.can_pia_nota_evidenza}" if p.can_pia_nota_evidenza else None, f"Google Maps: {link_maps(c)}"] if r
        )
        dati = dict(
            titolo=titolo,
            inizio=datetime.combine(p.can_pia_dal, p.can_pia_ora_inizio or ORA_INIZIO, ROMA),
            fine=datetime.combine(p.can_pia_al, p.can_pia_ora_fine or ORA_FINE, ROMA),
            luogo=_indirizzo(c) or None,
            descrizione=descrizione,
            partecipanti=_persone_pianificate(sessione, p),
        )
        if p.can_pia_cor_cal_id:
            calendario.modifica_evento(sessione, p.can_pia_cor_cal_id, ModificaAppuntamento(**dati), utente_id)
        else:
            p.can_pia_cor_cal_id = calendario.crea_evento(
                sessione, **dati, modulo=MODULO, riferimento_id=p.can_pia_id, utente_id=utente_id
            )
    except ErroreCore as e:
        raise ErroreCantieri(str(e)) from e


def _controlla_uscita(sessione: Session, p: Pianificazione) -> None:
    _carica_cantiere(sessione, p.can_pia_can_can_id)
    if p.can_pia_can_squ_id:
        _carica_squadra(sessione, p.can_pia_can_squ_id)
    if not _persone_pianificate(sessione, p) and not p.can_pia_can_squ_id:
        raise ErroreCantieri("Indica una squadra oppure almeno un tecnico")
    if p.can_pia_al < p.can_pia_dal:
        raise ErroreCantieri("La data di fine è prima di quella di inizio")
    inizio = datetime.combine(p.can_pia_dal, p.can_pia_ora_inizio or ORA_INIZIO)
    fine = datetime.combine(p.can_pia_al, p.can_pia_ora_fine or ORA_FINE)
    if fine <= inizio:
        raise ErroreCantieri("L'ora di fine deve essere dopo quella di inizio")


def pianifica(sessione: Session, dati: DatiPianificazione, utente_id: uuid.UUID | None = None) -> PianificazioneInfo:
    """Nuova uscita: crea anche l'appuntamento nel Calendario a nome dei tecnici."""
    p = Pianificazione(
        can_pia_id=uuid.uuid4(),
        can_pia_can_can_id=dati.can_can_id,
        can_pia_can_squ_id=dati.can_squ_id,
        can_pia_cor_ute_id=dati.cor_ute_id,
        can_pia_tecnici_cor_ute_id=list(dict.fromkeys(dati.tecnici)),
        can_pia_dal=dati.dal,
        can_pia_al=dati.al,
        can_pia_ora_inizio=dati.ora_inizio,
        can_pia_ora_fine=dati.ora_fine,
        can_pia_nota_evidenza=(dati.nota_evidenza or "").strip() or None,
        can_pia_note=dati.note,
        can_pia_creato_da=utente_id,
        can_pia_modificato_da=utente_id,
    )
    _controlla_uscita(sessione, p)
    sessione.add(p)
    sessione.flush()
    _sincronizza_calendario(sessione, p, utente_id)
    sessione.flush()
    _registra(sessione, "pianificazioni", p.can_pia_id, AzioneAudit.CREA, None, _riga(p), utente_id)
    return _info_pianificazione(sessione, p)


def _carica_pianificazione(sessione: Session, pianificazione_id: uuid.UUID) -> Pianificazione:
    p = repository.pianificazione(sessione, pianificazione_id)
    if p is None or p.can_pia_annullata_il is not None:
        raise NonTrovato("Uscita non trovata")
    return p


def modifica_pianificazione(
    sessione: Session, pianificazione_id: uuid.UUID, dati: ModificaPianificazione, utente_id: uuid.UUID | None = None
) -> PianificazioneInfo:
    """Sposta o cambia un'uscita: cambia anche l'appuntamento nel Calendario."""
    p = _carica_pianificazione(sessione, pianificazione_id)
    prima = _riga(p)
    valori = dati.model_dump(exclude_unset=True)
    if "tecnici" in valori:
        valori["tecnici_cor_ute_id"] = list(dict.fromkeys(valori.pop("tecnici") or []))
    if "nota_evidenza" in valori:
        valori["nota_evidenza"] = (valori["nota_evidenza"] or "").strip() or None
    for campo, valore in valori.items():
        setattr(p, f"can_pia_{campo}", valore)
    p.can_pia_modificato_da = utente_id
    _controlla_uscita(sessione, p)
    sessione.flush()
    _sincronizza_calendario(sessione, p, utente_id)
    sessione.flush()
    _registra(sessione, "pianificazioni", p.can_pia_id, AzioneAudit.MODIFICA, prima, _riga(p), utente_id)
    return _info_pianificazione(sessione, p)


def annulla_pianificazione(
    sessione: Session, pianificazione_id: uuid.UUID, utente_id: uuid.UUID | None = None
) -> PianificazioneInfo:
    """Toglie un'uscita senza cancellarla: l'appuntamento del Calendario viene annullato."""
    p = _carica_pianificazione(sessione, pianificazione_id)
    prima = _riga(p)
    p.can_pia_annullata_il = _adesso()
    p.can_pia_modificato_da = utente_id
    sessione.flush()
    _sincronizza_calendario(sessione, p, utente_id)
    _registra(sessione, "pianificazioni", p.can_pia_id, AzioneAudit.ARCHIVIA, prima, _riga(p), utente_id)
    return _info_pianificazione(sessione, p)


def get_pianificazione(sessione: Session, pianificazione_id: uuid.UUID) -> PianificazioneInfo | None:
    p = repository.pianificazione(sessione, pianificazione_id)
    return _info_pianificazione(sessione, p) if p else None


def elenco_pianificazioni(
    sessione: Session, cantiere_id: uuid.UUID | None = None, dal: date | None = None, al: date | None = None
) -> list[PianificazioneInfo]:
    cantieri: dict[uuid.UUID, Cantiere] = {}
    risultato = []
    for p in repository.pianificazioni(sessione, cantiere_id, dal, al):
        c = cantieri.setdefault(p.can_pia_can_can_id, _carica_cantiere(sessione, p.can_pia_can_can_id))
        risultato.append(_info_pianificazione(sessione, p, c))
    return risultato


def uscite_di_persona(sessione: Session, utente_id: uuid.UUID, dal: date, al: date) -> list[PianificazioneInfo]:
    """Uscite in cui la persona è pianificata (da sola, come tecnico singolo o con la squadra)."""
    trovate: dict[uuid.UUID, Pianificazione] = {}
    giorno = dal
    while giorno <= al:
        squadre = repository.squadre_di_utente(sessione, utente_id, giorno)
        for p in repository.pianificazioni_di_persona(sessione, utente_id, squadre, giorno, giorno):
            if utente_id in _persone_pianificate(sessione, p) or p.can_pia_can_squ_id in squadre:
                trovate[p.can_pia_id] = p
        giorno += timedelta(days=1)
    return [_info_pianificazione(sessione, p) for p in sorted(trovate.values(), key=lambda x: x.can_pia_dal)]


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
        non_lavorato=bool(p.can_prs_non_lavorato),
        motivo_non_lavorato=p.can_prs_motivo_non_lavorato,
        nota_fatta_il=p.can_prs_nota_fatta_il,
        nota_fatta_da=p.can_prs_nota_fatta_da,
        cor_cal_id=p.can_prs_cor_cal_id,
        com_man_id=p.can_prs_com_man_id,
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
            p.can_prs_non_lavorato = False
            p.can_prs_motivo_non_lavorato = None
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
    if p.can_prs_non_lavorato and not (dati and dati.ore):
        prima = _riga(p)
        p.can_prs_stato = StatoPresenza.CONFERMATA.value
        p.can_prs_modificato_da = utente_id
        sessione.flush()
        _registra(sessione, "presenze", p.can_prs_id, AzioneAudit.MODIFICA, prima, _riga(p), utente_id)
        return _info_presenza(p)
    ore = dati.ore if dati and dati.ore is not None else p.can_prs_ore
    if ore is None:
        raise ErroreCantieri("Mancano le ore: indicale prima di confermare")
    _controlla_ore_del_giorno(sessione, p.can_prs_cor_ute_id, p.can_prs_data, ore, p.can_prs_id)
    prima = _riga(p)
    p.can_prs_ore = _soldi(ore)
    p.can_prs_non_lavorato = False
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
        c = _carica_cantiere(sessione, v.can_dia_can_can_id)
        _pubblica_foto(sessione, documento_id, mime, c.can_can_ana_sog_id, c, v.can_dia_fase, v.can_dia_data_ora, utente_id)
    return _info_voce(sessione, v)


def _preventivo_di(sessione: Session, commessa_id: uuid.UUID) -> uuid.UUID | None:
    try:
        commessa = _funzione_commesse("get_commessa")(sessione, commessa_id)
    except ServizioMancante:
        return None
    return getattr(commessa, "preventivo_id", None) if commessa else None


def _pubblica_foto(
    sessione: Session,
    documento_id: uuid.UUID,
    mime: str | None,
    soggetto_id: uuid.UUID | None,
    c: Cantiere | None,
    fase: str | None,
    scattata_il: datetime | None,
    utente_id: uuid.UUID,
) -> None:
    """Anagrafiche e Preventivi collegano lo stesso file alla scheda del cliente e al preventivo, senza copie.
    Il cliente non vede mai foto e video (Mattia, 26/12/2026)."""
    eventi.pubblica(
        sessione,
        events.FOTO_SALVATA,
        {
            "id_evento": uuid.uuid4(),
            "documento_id": documento_id,
            "tipo": "video" if (mime or "").startswith("video/") else "foto",
            "soggetto_id": soggetto_id,
            "cantiere_id": c.can_can_id if c else None,
            "codice": c.can_can_codice if c else None,
            "com_com_id": c.can_can_com_com_id if c else None,
            "preventivo_id": _preventivo_di(sessione, c.can_can_com_com_id) if c else None,
            "fase": fase,
            "scattata_il": (scattata_il or _adesso()).isoformat(),
            "cor_ute_id": utente_id,
        },
    )


def salva_foto(
    sessione: Session,
    dati: FotoDaSalvare,
    file: bytes,
    nome_originale: str,
    mime: str | None,
    utente_id: uuid.UUID,
) -> FotoSalvata:
    """Foto o video da "Foto e video": nel diario del cantiere scelto, oppure solo nella scheda del cliente.
    Le coordinate non arrivano al server: il telefono manda solo il cantiere o il cliente scelto."""
    if not (mime or "").startswith(("image/", "video/")):
        raise ErroreCantieri("Si possono caricare solo foto e video")
    if dati.can_can_id is None and dati.ana_sog_id is None and dati.piu_tardi:
        documento_id = documenti.salva(sessione, file, MODULO, nome_originale, dati.id, utente_id, mime)
        f = FotoDaCollegare(
            can_fdc_id=dati.id,
            can_fdc_cor_doc_id=documento_id,
            can_fdc_cor_ute_id=utente_id,
            can_fdc_scattata_il=dati.scattata_il or _adesso(),
            can_fdc_lat=dati.lat,
            can_fdc_lng=dati.lng,
            can_fdc_tipo="video" if (mime or "").startswith("video/") else "foto",
            can_fdc_stato="da_collegare",
            can_fdc_creato_da=utente_id,
            can_fdc_modificato_da=utente_id,
        )
        sessione.add(f)
        sessione.flush()
        _registra(sessione, "foto_da_collegare", f.can_fdc_id, AzioneAudit.CREA, None, _riga(f), utente_id)
        return FotoSalvata(documento_id=documento_id, can_can_id=None, ana_sog_id=None)
    if dati.can_can_id is None:
        if dati.ana_sog_id is None:
            raise ErroreCantieri("Scegli il cantiere o il cliente, oppure Più tardi")
        documento_id = documenti.salva(sessione, file, MODULO, nome_originale, dati.ana_sog_id, utente_id, mime)
        _pubblica_foto(sessione, documento_id, mime, dati.ana_sog_id, None, None, dati.scattata_il, utente_id)
        return FotoSalvata(documento_id=documento_id, can_can_id=None, ana_sog_id=dati.ana_sog_id)
    voce = registra_voce_da_app(
        sessione,
        VoceDiarioDaApp(
            id=dati.id,
            can_can_id=dati.can_can_id,
            data_ora=dati.scattata_il or _adesso(),
            tipo=TipoDiario.FOTO,
            fase=dati.fase,
            testo=dati.testo,
        ),
        utente_id,
    )
    info = allega_foto(sessione, voce.id, uuid.uuid5(voce.id, "foto"), file, nome_originale, mime, utente_id)
    c = _carica_cantiere(sessione, dati.can_can_id)
    return FotoSalvata(documento_id=info.documenti[-1], can_can_id=c.can_can_id, ana_sog_id=c.can_can_ana_sog_id)


def _info_fdc(f: FotoDaCollegare) -> FotoDaCollegareInfo:
    return FotoDaCollegareInfo(
        id=f.can_fdc_id,
        documento_id=f.can_fdc_cor_doc_id,
        cor_ute_id=f.can_fdc_cor_ute_id,
        scattata_il=f.can_fdc_scattata_il,
        lat=f.can_fdc_lat,
        lng=f.can_fdc_lng,
        tipo=f.can_fdc_tipo,
        stato=f.can_fdc_stato,
        can_can_id=f.can_fdc_can_can_id,
        ana_sog_id=f.can_fdc_ana_sog_id,
    )


def foto_da_collegare(sessione: Session) -> list[FotoDaCollegareInfo]:
    return [_info_fdc(f) for f in repository.foto_da_collegare(sessione)]


def collega_foto(sessione: Session, foto_id: uuid.UUID, dati: CollegaFoto, utente_id: uuid.UUID) -> FotoDaCollegareInfo:
    """Collega a un cantiere (nel diario) o a un cliente lo stesso file, senza copie."""
    f = sessione.get(FotoDaCollegare, foto_id)
    if f is None:
        raise NonTrovato("Foto non trovata")
    if f.can_fdc_stato != "da_collegare":
        raise ErroreCantieri("Questa foto è già stata sistemata")
    if (dati.can_can_id is None) == (dati.ana_sog_id is None):
        raise ErroreCantieri("Scegli il cantiere oppure il cliente")
    prima = _riga(f)
    mime = "video/" if f.can_fdc_tipo == "video" else "image/"
    if dati.can_can_id:
        c = _cantiere_per_registrare(sessione, dati.can_can_id)
        voce = registra_voce_da_app(
            sessione,
            VoceDiarioDaApp(id=uuid.uuid5(f.can_fdc_id, "voce"), can_can_id=c.can_can_id, data_ora=f.can_fdc_scattata_il,
                            tipo=TipoDiario.FOTO, fase=dati.fase),
            utente_id,
        )
        d = DiarioDocumento(
            can_ddo_id=uuid.uuid5(f.can_fdc_id, "foto"),
            can_ddo_can_dia_id=voce.id,
            can_ddo_cor_doc_id=f.can_fdc_cor_doc_id,
            can_ddo_creato_da=utente_id,
            can_ddo_modificato_da=utente_id,
        )
        sessione.add(d)
        sessione.flush()
        _registra(sessione, "diario_documenti", d.can_ddo_id, AzioneAudit.CREA, None, _riga(d), utente_id)
        f.can_fdc_can_can_id = c.can_can_id
        _pubblica_foto(sessione, f.can_fdc_cor_doc_id, mime, c.can_can_ana_sog_id, c,
                       dati.fase.value if dati.fase else None, f.can_fdc_scattata_il, utente_id)
    else:
        f.can_fdc_ana_sog_id = dati.ana_sog_id
        _pubblica_foto(sessione, f.can_fdc_cor_doc_id, mime, dati.ana_sog_id, None, None, f.can_fdc_scattata_il, utente_id)
    f.can_fdc_stato = "collegata"
    f.can_fdc_collegata_il = _adesso()
    f.can_fdc_modificato_da = utente_id
    sessione.flush()
    _registra(sessione, "foto_da_collegare", f.can_fdc_id, AzioneAudit.MODIFICA, prima, _riga(f), utente_id)
    return _info_fdc(f)


def scarta_foto(sessione: Session, foto_id: uuid.UUID, utente_id: uuid.UUID) -> FotoDaCollegareInfo:
    """Scarto logico: il file resta in core.documenti."""
    f = sessione.get(FotoDaCollegare, foto_id)
    if f is None:
        raise NonTrovato("Foto non trovata")
    prima = _riga(f)
    f.can_fdc_stato = "scartata"
    f.can_fdc_modificato_da = utente_id
    sessione.flush()
    _registra(sessione, "foto_da_collegare", f.can_fdc_id, AzioneAudit.ARCHIVIA, prima, _riga(f), utente_id)
    return _info_fdc(f)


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


# =====================================================================
# Telefono del tecnico: uscita di oggi, ore mancanti, "non ho lavorato"
# =====================================================================


def _giorni_lavorativi(dal: date, al: date):
    giorno = dal
    while giorno <= al:
        if giorno.weekday() < 5:  # sabato e domenica non si chiedono
            yield giorno
        giorno += timedelta(days=1)


def giorni_mancanti(
    sessione: Session, utente_id: uuid.UUID | None = None, oggi: date | None = None
) -> list[GiornoMancante]:
    """Giorni passati (non oggi, ultimi 60, lun-ven) in cui la persona era pianificata e non ha ore,
    né un "non ho lavorato", né un lavoro non in elenco. Con utente_id=None vale per tutti (vista ufficio)."""
    oggi = oggi or datetime.now(ROMA).date()
    al = oggi - timedelta(days=1)
    dal = oggi - timedelta(days=GIORNI_PROMEMORIA)
    fatti: set[tuple[uuid.UUID, date]] = set()
    for pr in repository.presenze_nel_periodo(sessione, dal, al):
        if pr.can_prs_ore or pr.can_prs_non_lavorato:
            fatti.add((pr.can_prs_cor_ute_id, pr.can_prs_data))
    for lm in repository.lavori_manuali(sessione, utente_id, None, dal, al):
        if lm.can_lma_stato != StatoLavoroManuale.SCARTATO.value:
            fatti.add((lm.can_lma_cor_ute_id, lm.can_lma_data))
    cantieri: dict[uuid.UUID, Cantiere] = {}
    mancanti: dict[tuple[uuid.UUID, date], GiornoMancante] = {}
    for p in repository.pianificazioni(sessione, None, dal, al):
        c = cantieri.setdefault(p.can_pia_can_can_id, _carica_cantiere(sessione, p.can_pia_can_can_id))
        for giorno in _giorni_lavorativi(max(p.can_pia_dal, dal), min(p.can_pia_al, al)):
            persone = list(p.can_pia_tecnici_cor_ute_id or []) + ([p.can_pia_cor_ute_id] if p.can_pia_cor_ute_id else [])
            if p.can_pia_can_squ_id:
                persone += [m.can_sme_cor_ute_id for m in repository.membri_attivi(sessione, p.can_pia_can_squ_id, giorno)]
            for persona in dict.fromkeys(persone):
                if (utente_id and persona != utente_id) or (persona, giorno) in fatti:
                    continue
                mancanti.setdefault(
                    (persona, giorno),
                    GiornoMancante(
                        data=giorno,
                        cor_ute_id=persona,
                        can_can_id=c.can_can_id,
                        cantiere_codice=_codice_mostrato(sessione, c),
                        cantiere_nome=c.can_can_nome,
                        pianificazione_id=p.can_pia_id,
                    ),
                )
    return sorted(mancanti.values(), key=lambda g: (g.data, g.cantiere_codice), reverse=True)


def dichiara_non_lavorato(sessione: Session, dati: NonLavorato, utente_id: uuid.UUID) -> PresenzaInfo:
    """Il tecnico dice che in un giorno pianificato non ha lavorato (ferie, malattia, programma cambiato...)."""
    if dati.data > date.today():
        raise ErroreCantieri("Non si può dichiarare un giorno futuro")
    _carica_cantiere(sessione, dati.can_can_id)
    p = repository.presenza(sessione, dati.id) or repository.presenza_del_giorno(
        sessione, utente_id, dati.can_can_id, dati.data
    )
    if p is not None:
        if p.can_prs_cor_ute_id != utente_id:
            raise ErroreCantieri("Questo identificativo è già usato da un'altra presenza")
        if p.can_prs_ore:
            raise ErroreCantieri("Per questo giorno hai già inserito delle ore: chiedi all'ufficio di correggerle")
        prima = _riga(p)
        p.can_prs_non_lavorato = True
        p.can_prs_motivo_non_lavorato = dati.motivo.value
        if dati.note is not None:
            p.can_prs_note = dati.note
        p.can_prs_modificato_da = utente_id
        sessione.flush()
        _registra(sessione, "presenze", p.can_prs_id, AzioneAudit.MODIFICA, prima, _riga(p), utente_id)
        return _info_presenza(p)
    p = Presenza(
        can_prs_id=dati.id,
        can_prs_can_can_id=dati.can_can_id,
        can_prs_cor_ute_id=utente_id,
        can_prs_data=dati.data,
        can_prs_modo=ModoPresenza.SCELTO_A_MANO.value,
        can_prs_stato=StatoPresenza.DA_CONFERMARE.value,
        can_prs_note=dati.note,
        can_prs_non_lavorato=True,
        can_prs_motivo_non_lavorato=dati.motivo.value,
        can_prs_sincronizzata_il=_adesso(),
        can_prs_creato_da=utente_id,
        can_prs_modificato_da=utente_id,
    )
    sessione.add(p)
    sessione.flush()
    _registra(sessione, "presenze", p.can_prs_id, AzioneAudit.CREA, None, _riga(p), utente_id)
    return _info_presenza(p)


# =====================================================================
# Lavori non in elenco cantieri
# =====================================================================


def _info_lavoro(lm: LavoroManuale) -> LavoroManualeInfo:
    return LavoroManualeInfo(
        id=lm.can_lma_id,
        data=lm.can_lma_data,
        ore=lm.can_lma_ore,
        cliente=lm.can_lma_cliente,
        luogo=lm.can_lma_luogo,
        descrizione=lm.can_lma_descrizione,
        note=lm.can_lma_note,
        cor_ute_id=lm.can_lma_cor_ute_id,
        stato=StatoLavoroManuale(lm.can_lma_stato),
        motivo_scarto=lm.can_lma_motivo_scarto,
        can_prs_id=lm.can_lma_can_prs_id,
        nota_fatta_il=lm.can_lma_nota_fatta_il,
        nota_fatta_da=lm.can_lma_nota_fatta_da,
        cor_cal_id=lm.can_lma_cor_cal_id,
        com_man_id=lm.can_lma_com_man_id,
        creato_il=lm.can_lma_creato_il,
    )


def registra_lavoro_manuale(sessione: Session, dati: LavoroManualeDaApp, utente_id: uuid.UUID) -> LavoroManualeInfo:
    """Lavoro non in elenco scritto dal tecnico. Reinviarlo (stesso id) aggiorna finché l'ufficio non lo ha gestito."""
    if dati.data > date.today():
        raise ErroreCantieri("La data del lavoro è nel futuro")
    lm = repository.lavoro_manuale(sessione, dati.id)
    if lm is not None:
        if lm.can_lma_cor_ute_id != utente_id:
            raise ErroreCantieri("Questo identificativo è già usato da un altro lavoro")
        if lm.can_lma_stato != StatoLavoroManuale.DA_COLLEGARE.value:
            return _info_lavoro(lm)
        prima = _riga(lm)
    else:
        prima = None
        lm = LavoroManuale(
            can_lma_id=dati.id,
            can_lma_cor_ute_id=utente_id,
            can_lma_stato=StatoLavoroManuale.DA_COLLEGARE.value,
            can_lma_creato_da=utente_id,
        )
        sessione.add(lm)
    lm.can_lma_data = dati.data
    lm.can_lma_ore = _soldi(dati.ore)
    lm.can_lma_cliente = dati.cliente
    lm.can_lma_luogo = dati.luogo
    lm.can_lma_descrizione = dati.descrizione
    lm.can_lma_note = dati.note
    lm.can_lma_modificato_da = utente_id
    sessione.flush()
    sessione.refresh(lm)
    _registra(
        sessione, "lavori_manuali", lm.can_lma_id, AzioneAudit.MODIFICA if prima else AzioneAudit.CREA, prima, _riga(lm), utente_id
    )
    return _info_lavoro(lm)


def elenco_lavori_manuali(
    sessione: Session,
    utente_id: uuid.UUID | None = None,
    stato: StatoLavoroManuale | None = None,
    dal: date | None = None,
    al: date | None = None,
) -> list[LavoroManualeInfo]:
    return [_info_lavoro(lm) for lm in repository.lavori_manuali(sessione, utente_id, [stato.value] if stato else None, dal, al)]


def _carica_lavoro(sessione: Session, lavoro_id: uuid.UUID) -> LavoroManuale:
    lm = repository.lavoro_manuale(sessione, lavoro_id)
    if lm is None:
        raise NonTrovato("Lavoro non trovato")
    return lm


def _cambia_stato_lavoro(
    sessione: Session, lm: LavoroManuale, stato: StatoLavoroManuale, utente_id, **campi
) -> LavoroManualeInfo:
    if lm.can_lma_stato == StatoLavoroManuale.COLLEGATO.value:
        raise ErroreCantieri("Il lavoro è già collegato a un cantiere: correggi la presenza")
    prima = _riga(lm)
    lm.can_lma_stato = stato.value
    for campo, valore in campi.items():
        setattr(lm, f"can_lma_{campo}", valore)
    lm.can_lma_modificato_da = utente_id
    sessione.flush()
    _registra(sessione, "lavori_manuali", lm.can_lma_id, AzioneAudit.MODIFICA, prima, _riga(lm), utente_id)
    return _info_lavoro(lm)


def collega_lavoro(
    sessione: Session, lavoro_id: uuid.UUID, dati: CollegaLavoro, utente_id: uuid.UUID | None = None
) -> LavoroManualeInfo:
    """L'ufficio collega il lavoro a un cantiere: diventa una presenza confermata e va nei costi della commessa."""
    lm = _carica_lavoro(sessione, lavoro_id)
    if lm.can_lma_stato == StatoLavoroManuale.COLLEGATO.value:
        return _info_lavoro(lm)
    presenza = registra_presenza_da_ufficio(
        sessione,
        PresenzaDaUfficio(
            can_can_id=dati.can_can_id,
            cor_ute_id=lm.can_lma_cor_ute_id,
            data=lm.can_lma_data,
            ore=lm.can_lma_ore,
            note=" · ".join(x for x in [lm.can_lma_cliente, lm.can_lma_luogo, lm.can_lma_descrizione] if x) or None,
        ),
        utente_id,
    )
    return _cambia_stato_lavoro(sessione, lm, StatoLavoroManuale.COLLEGATO, utente_id, can_prs_id=presenza.id)


def lavoro_a_se(sessione: Session, lavoro_id: uuid.UUID, utente_id: uuid.UUID | None = None) -> LavoroManualeInfo:
    """Le ore restano contate per la persona ma non vanno in nessuna commessa."""
    return _cambia_stato_lavoro(sessione, _carica_lavoro(sessione, lavoro_id), StatoLavoroManuale.A_SE, utente_id)


def scarta_lavoro(
    sessione: Session, lavoro_id: uuid.UUID, motivo: str | None, utente_id: uuid.UUID | None = None
) -> LavoroManualeInfo:
    return _cambia_stato_lavoro(
        sessione, _carica_lavoro(sessione, lavoro_id), StatoLavoroManuale.SCARTATO, utente_id, motivo_scarto=motivo
    )


# =====================================================================
# Note dei tecnici: restano "da fare" finché l'ufficio non preme Fatta
# =====================================================================


def note_da_fare(sessione: Session) -> list[NotaDaFare]:
    cantieri: dict[uuid.UUID, Cantiere] = {}
    note = []
    for p in repository.note_presenze_da_fare(sessione):
        c = cantieri.setdefault(p.can_prs_can_can_id, _carica_cantiere(sessione, p.can_prs_can_can_id))
        note.append(
            NotaDaFare(
                tipo=TipoNota.PRESENZA,
                id=p.can_prs_id,
                cor_ute_id=p.can_prs_cor_ute_id,
                data=p.can_prs_data,
                testo=p.can_prs_note,
                can_can_id=c.can_can_id,
                cantiere_codice=_codice_mostrato(sessione, c),
                cantiere_nome=c.can_can_nome,
                com_com_id=c.can_can_com_com_id,
                cor_cal_id=p.can_prs_cor_cal_id,
                com_man_id=p.can_prs_com_man_id,
                creato_il=p.can_prs_creato_il,
            )
        )
    for lm in repository.note_lavori_da_fare(sessione):
        c = None
        if lm.can_lma_can_prs_id:
            pr = repository.presenza(sessione, lm.can_lma_can_prs_id)
            c = cantieri.setdefault(pr.can_prs_can_can_id, _carica_cantiere(sessione, pr.can_prs_can_can_id)) if pr else None
        note.append(
            NotaDaFare(
                tipo=TipoNota.LAVORO,
                id=lm.can_lma_id,
                cor_ute_id=lm.can_lma_cor_ute_id,
                data=lm.can_lma_data,
                testo=" · ".join(x for x in [lm.can_lma_descrizione, lm.can_lma_note] if x),
                can_can_id=c.can_can_id if c else None,
                cantiere_codice=_codice_mostrato(sessione, c) if c else None,
                cantiere_nome=c.can_can_nome if c else None,
                com_com_id=c.can_can_com_com_id if c else None,
                cliente=lm.can_lma_cliente,
                luogo=lm.can_lma_luogo,
                cor_cal_id=lm.can_lma_cor_cal_id,
                com_man_id=lm.can_lma_com_man_id,
                creato_il=lm.can_lma_creato_il,
            )
        )
    return sorted(note, key=lambda n: (n.data, n.creato_il), reverse=True)


def _oggetto_nota(sessione: Session, tipo: TipoNota, nota_id: uuid.UUID):
    if tipo == TipoNota.PRESENZA:
        return "presenze", "can_prs", _carica_presenza(sessione, nota_id)
    return "lavori_manuali", "can_lma", _carica_lavoro(sessione, nota_id)


def _aggiorna_nota(sessione: Session, tipo: TipoNota, nota_id: uuid.UUID, utente_id, **campi) -> None:
    tabella, prefisso, o = _oggetto_nota(sessione, tipo, nota_id)
    prima = _riga(o)
    for campo, valore in campi.items():
        setattr(o, f"{prefisso}_{campo}", valore)
    setattr(o, f"{prefisso}_modificato_da", utente_id)
    sessione.flush()
    _registra(sessione, tabella, nota_id, AzioneAudit.MODIFICA, prima, _riga(o), utente_id)


def segna_nota_fatta(sessione: Session, tipo: TipoNota, nota_id: uuid.UUID, utente_id: uuid.UUID | None = None) -> None:
    _aggiorna_nota(sessione, tipo, nota_id, utente_id, nota_fatta_il=_adesso(), nota_fatta_da=utente_id)


def _nota(sessione: Session, tipo: TipoNota, nota_id: uuid.UUID) -> NotaDaFare:
    nota = next((n for n in note_da_fare(sessione) if n.tipo == tipo and n.id == nota_id), None)
    if nota is None:
        raise NonTrovato("Nota non trovata o già fatta")
    return nota


def appuntamento_da_nota(
    sessione: Session, tipo: TipoNota, nota_id: uuid.UUID, dati: AppuntamentoDaNota, utente_id: uuid.UUID | None = None
) -> NotaDaFare:
    """Crea un appuntamento nel Calendario partendo dalla nota. La nota resta da fare."""
    nota = _nota(sessione, tipo, nota_id)
    try:
        appuntamento_id = calendario.crea_evento(
            sessione,
            titolo=dati.titolo or f"Da nota di cantiere: {nota.testo[:80]}",
            inizio=dati.inizio,
            fine=dati.fine,
            luogo=nota.luogo,
            descrizione=nota.testo,
            partecipanti=dati.partecipanti,
            modulo=MODULO,
            riferimento_id=nota.can_can_id,
            utente_id=utente_id,
        )
    except ErroreCore as e:
        raise ErroreCantieri(str(e)) from e
    _aggiorna_nota(sessione, tipo, nota_id, utente_id, cor_cal_id=appuntamento_id)
    return _nota(sessione, tipo, nota_id)


def cosa_manca_da_nota(
    sessione: Session, tipo: TipoNota, nota_id: uuid.UUID, dati: CosaMancaDaNota, utente_id: uuid.UUID | None = None
) -> NotaDaFare:
    """Aggiunge la nota alla lista "cosa manca" della commessa del cantiere. La nota resta da fare."""
    nota = _nota(sessione, tipo, nota_id)
    if nota.com_com_id is None:
        raise ErroreCantieri("Questa nota non è collegata a un cantiere: collegala prima")
    commesse = _commesse()
    funzione = getattr(commesse, "aggiungi_mancanza", None) if commesse else None
    if funzione is None:
        raise ServizioMancante("Il modulo Commesse non è ancora disponibile")
    from app.modules.commesse.schemas import NuovaMancanza  # dipendenza ammessa (CLAUDE.md, 4.5)

    try:
        mancanza = funzione(sessione, nota.com_com_id, NuovaMancanza(descrizione=dati.descrizione or nota.testo), utente_id)
    except Exception as e:  # errori di validazione di Commesse (commessa chiusa, ecc.)
        if type(e).__name__ != "ErroreCommesse":
            raise
        raise ErroreCantieri(str(e)) from e
    _aggiorna_nota(sessione, tipo, nota_id, utente_id, com_man_id=mancanza.id)
    return _nota(sessione, tipo, nota_id)


# =====================================================================
# Ricerca generale e nel singolo cantiere
# =====================================================================


def cerca(sessione: Session, testo: str, cantiere_id: uuid.UUID | None = None, limite: int = 20) -> list[RisultatoRicerca]:
    """Cerca in cantieri, clienti, indirizzi, tecnici, note, uscite, lavori non in elenco e scontrini."""
    testo = (testo or "").strip()
    if len(testo) < 2:
        return []
    t = testo.lower()
    risultati: list[RisultatoRicerca] = []
    cantieri: dict[uuid.UUID, Cantiere] = {}

    def cantiere(cid: uuid.UUID) -> Cantiere:
        return cantieri.setdefault(cid, _carica_cantiere(sessione, cid))

    if cantiere_id is None:
        visti = set()
        for c in repository.cerca_cantieri(sessione, testo, None, None, limite, 0):
            visti.add(c.can_can_id)
            risultati.append(
                RisultatoRicerca(tipo="cantiere", id=c.can_can_id, can_can_id=c.can_can_id,
                                 titolo=f"{c.can_can_codice} {c.can_can_nome}", dettaglio=_indirizzo(c))
            )
        from app.modules.anagrafiche import service as anagrafiche  # dipendenza ammessa
        from app.modules.anagrafiche.schemas import FiltriSoggetti

        clienti = {s.id: s.denominazione for s in anagrafiche.cerca_soggetti(sessione, FiltriSoggetti(testo=testo, limite=limite))}
        if clienti:
            for c in repository.cerca_cantieri(sessione, None, None, None, 500, 0):
                if c.can_can_ana_sog_id in clienti and c.can_can_id not in visti:
                    risultati.append(
                        RisultatoRicerca(tipo="cantiere", id=c.can_can_id, can_can_id=c.can_can_id,
                                         titolo=f"{c.can_can_codice} {c.can_can_nome}",
                                         dettaglio=f"Cliente: {clienti[c.can_can_ana_sog_id]}")
                    )
        for lm in repository.cerca_lavori_testo(sessione, testo, limite):
            risultati.append(
                RisultatoRicerca(tipo="lavoro", id=lm.can_lma_id, titolo=f"Lavoro non in elenco: {lm.can_lma_cliente or ''}".strip(),
                                 dettaglio=" · ".join(x for x in [lm.can_lma_luogo, lm.can_lma_descrizione] if x), data=lm.can_lma_data)
            )
    nomi = {u.id: f"{u.nome} {u.cognome}".strip() for u in elenco_utenti(sessione)}
    tecnici = [uid for uid, nome in nomi.items() if t in nome.lower()]
    presenze = {p.can_prs_id: p for p in repository.cerca_presenze_testo(sessione, testo, cantiere_id, limite)}
    presenze.update({p.can_prs_id: p for p in repository.cerca_presenze_di(sessione, tecnici, cantiere_id, limite)})
    for p in sorted(presenze.values(), key=lambda x: x.can_prs_data, reverse=True)[:limite]:
        c = cantiere(p.can_prs_can_can_id)
        ore = "non ha lavorato" if p.can_prs_non_lavorato else f"{p.can_prs_ore or 0} h"
        risultati.append(
            RisultatoRicerca(tipo="presenza", id=p.can_prs_id, can_can_id=c.can_can_id,
                             titolo=f"{nomi.get(p.can_prs_cor_ute_id, 'Tecnico')} · {ore} · {c.can_can_codice}",
                             dettaglio=p.can_prs_note, data=p.can_prs_data)
        )
    for p in repository.cerca_pianificazioni_testo(sessione, testo, cantiere_id, limite):
        c = cantiere(p.can_pia_can_can_id)
        risultati.append(
            RisultatoRicerca(tipo="pianificazione", id=p.can_pia_id, can_can_id=c.can_can_id,
                             titolo=f"Uscita {c.can_can_codice} dal {p.can_pia_dal:%d/%m/%Y}", dettaglio=p.can_pia_nota_evidenza,
                             data=p.can_pia_dal)
        )
    for s in repository.cerca_scontrini_testo(sessione, testo, cantiere_id, limite):
        risultati.append(
            RisultatoRicerca(tipo="scontrino", id=s.can_sco_id, can_can_id=s.can_sco_can_can_id,
                             titolo=f"Scontrino {s.can_sco_fornitore or ''} {s.can_sco_totale or ''}".strip(),
                             dettaglio=s.can_sco_descrizione, data=s.can_sco_data)
        )
    return risultati


# =====================================================================
# Lavoro da fare (senza prezzi) e documenti della commessa, tramite Commesse
# =====================================================================


def _funzione_commesse(nome: str):
    commesse = _commesse()
    funzione = getattr(commesse, nome, None) if commesse else None
    if funzione is None:
        raise ServizioMancante("Questa funzione arriverà con il prossimo aggiornamento di Commesse")
    return funzione


def scheda_lavoro(sessione: Session, cantiere_id: uuid.UUID) -> list[dict]:
    """Preventivo firmato (contratto e varianti) senza alcun importo: lo toglie Preventivi, non la schermata."""
    c = _carica_cantiere(sessione, cantiere_id)
    try:
        schede = _funzione_commesse("schede_lavoro")(sessione, c.can_can_com_com_id)
    except ServizioMancante:
        scheda = _funzione_commesse("scheda_lavoro")(sessione, c.can_can_com_com_id)
        schede = [scheda] if scheda else []
    # I tecnici vedono solo l'indirizzo del cantiere, non gli altri indirizzi del cliente (Mattia, 26/12/2026).
    return [
        {**(s.model_dump(mode="json") if hasattr(s, "model_dump") else dict(s)), "indirizzo_lavoro": _indirizzo(c) or None}
        for s in schede or []
    ]


def scheda_lavoro_pdf(sessione: Session, cantiere_id: uuid.UUID) -> bytes:
    c = _carica_cantiere(sessione, cantiere_id)
    funzione = _funzione_commesse("scheda_lavoro_pdf")
    extra = {"indirizzo_cantiere": _indirizzo(c) or None} if "indirizzo_cantiere" in inspect.signature(funzione).parameters else {}
    pdf = funzione(sessione, c.can_can_com_com_id, **extra)
    if not pdf:
        raise NonTrovato("Nessun preventivo firmato per questa commessa")
    return pdf


def _documento_cantiere(d: Any) -> DocumentoCantiere:
    return DocumentoCantiere(
        id=d.id,
        documento_id=d.documento_id,
        categoria=str(getattr(d.categoria, "value", d.categoria)),
        nome_originale=getattr(d, "nome_originale", None),
        visibile_tecnici=bool(getattr(d, "visibile_tecnici", False)),
        creato_il=getattr(d, "creato_il", None),
    )


def documenti_cantiere(sessione: Session, cantiere_id: uuid.UUID, per_tecnici: bool = False) -> list[DocumentoCantiere]:
    """Documenti della commessa del cantiere (nessuna copia). Per i tecnici solo disegni e quelli spuntati."""
    c = _carica_cantiere(sessione, cantiere_id)
    nome = "documenti_per_tecnici" if per_tecnici else "documenti_commessa"
    return [_documento_cantiere(d) for d in _funzione_commesse(nome)(sessione, c.can_can_com_com_id)]


def _errore_commesse(funzione, *args):
    try:
        return funzione(*args)
    except Exception as e:
        if type(e).__name__ != "ErroreCommesse":
            raise
        raise ErroreCantieri(str(e)) from e


def carica_documento_cantiere(
    sessione: Session, cantiere_id: uuid.UUID, file: bytes, nome_originale: str, categoria: str, utente_id: uuid.UUID | None
) -> DocumentoCantiere:
    from app.modules.commesse.schemas import CategoriaDocumento  # dipendenza ammessa

    c = _carica_cantiere(sessione, cantiere_id)
    d = _errore_commesse(
        _funzione_commesse("carica_documento"), sessione, c.can_can_com_com_id, file, nome_originale,
        CategoriaDocumento(categoria), utente_id,
    )
    return _documento_cantiere(d)


def collega_documento_cantiere(
    sessione: Session, cantiere_id: uuid.UUID, documento_id: uuid.UUID, categoria: str, utente_id: uuid.UUID | None
) -> DocumentoCantiere:
    """Collega alla commessa un file già presente (per esempio dalla scheda del cliente), senza copiarlo."""
    from app.modules.commesse.schemas import CategoriaDocumento  # dipendenza ammessa

    c = _carica_cantiere(sessione, cantiere_id)
    d = _errore_commesse(
        _funzione_commesse("collega_documento"), sessione, c.can_can_com_com_id, documento_id,
        CategoriaDocumento(categoria), utente_id,
    )
    return _documento_cantiere(d)


def imposta_visibile_tecnici(
    sessione: Session, cantiere_id: uuid.UUID, collegamento_id: uuid.UUID, visibile: bool, utente_id: uuid.UUID | None
) -> DocumentoCantiere:
    if all(d.id != collegamento_id for d in documenti_cantiere(sessione, cantiere_id)):
        raise NonTrovato("Documento non trovato in questo cantiere")
    d = _errore_commesse(_funzione_commesse("imposta_visibile_tecnici"), sessione, collegamento_id, visibile, utente_id)
    return _documento_cantiere(d)


def file_documento_per_tecnico(sessione: Session, cantiere_id: uuid.UUID, documento_id: uuid.UUID):
    """Il file solo se è tra quelli visibili ai tecnici per quel cantiere (il controllo sta qui, nel server)."""
    if all(d.documento_id != documento_id for d in documenti_cantiere(sessione, cantiere_id, per_tecnici=True)):
        raise PermessoNegato("Questo documento non è visibile ai tecnici")
    trovato = documenti.scarica(sessione, documento_id)
    if trovato is None:
        raise NonTrovato("Documento non trovato")
    return trovato
