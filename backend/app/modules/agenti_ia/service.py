"""Funzioni pubbliche del modulo Agenti IA (specifica 08, §8).

Nessun modulo di business importa agenti_ia: queste funzioni servono alle API del modulo.
Ogni decisione dell'operatore finisce in core.audit; i valori si applicano solo tramite il service
del modulo proprietario della scheda.
"""

import uuid
from collections.abc import Callable
from datetime import UTC, datetime

from sqlalchemy.orm import Session

from app.core import service as core
from app.core.schemas import AzioneAudit
from app.modules.agenti_ia import bozza_risposta as bozza_risposta_agente
from app.modules.agenti_ia import (
    contatti_automatici,
    data_quality,
    events,
    prima_risposta,
    repository,
)
from app.modules.agenti_ia.models import (
    Duplicato,
    Esecuzione,
    Impostazione,
    Modifica,
    Percorso,
    TempoRiferimento,
)
from app.modules.agenti_ia.schemas import (
    PASSI_APERTI,
    Agente,
    BozzaRispostaInfo,
    ConfermaScheda,
    DuplicatoInfo,
    EsecuzioneInfo,
    EsitoScheda,
    ImpostazioniAgenti,
    ModificaInfo,
    PassoPercorso,
    PercorsoInfo,
    ProposteDaConfermare,
    RichiestaBozza,
    RispostaInviata,
    RispostaPronta,
    SchedaProposta,
    StatoBozzaPreventivo,
    StatoDuplicato,
    StatoModifica,
    StimaRicontrollo,
    TempoRiferimentoInfo,
)
from app.modules.anagrafiche import service as anagrafiche
from app.modules.anagrafiche.schemas import (
    DatiMittente,
    FiltriSoggetti,
    ModificaSoggetto,
    SoggettoInfo,
    StatoValidazione,
)

MODULO = "agenti_ia"
AGENTI_SUI_MESSAGGI = {bozza_risposta_agente.AGENTE, contatti_automatici.AGENTE, prima_risposta.AGENTE}
COSTO_STIMATO_PER_SCHEDA = 0.01  # euro, stima prudente: il modello IA si chiama solo per i casi dubbi
PAGINA = 500


class ErroreAgentiIA(Exception):
    """Operazione non ammessa (es. proposta già decisa)."""


class NonTrovato(ErroreAgentiIA):
    pass


# Agenti che si possono rilanciare a mano su una scheda: agente → (modulo della scheda, funzione).
_AGENTI: dict[Agente, tuple[str, Callable[[Session, uuid.UUID, str], Esecuzione | None]]] = {
    Agente.DATA_QUALITY_ANAGRAFICHE: (data_quality.MODULO, data_quality.esegui),
}


def _adesso() -> datetime:
    return datetime.now(UTC)


def _riga(oggetto) -> dict:
    return {c.key: getattr(oggetto, c.key) for c in oggetto.__table__.columns}


# ---------------------------------------------------------------------
# Conversioni negli oggetti pubblici
# ---------------------------------------------------------------------


def _info_esecuzione(e: Esecuzione) -> EsecuzioneInfo:
    return EsecuzioneInfo(
        id=e.aia_ese_id,
        agente=e.aia_ese_agente,
        modulo=e.aia_ese_modulo,
        riferimento_id=e.aia_ese_riferimento_id,
        stato=e.aia_ese_stato,
        esito=e.aia_ese_esito,
        log=e.aia_ese_log,
        uscita=e.aia_ese_uscita,
        modello=e.aia_ese_modello,
        durata_ms=e.aia_ese_durata_ms,
        errore=e.aia_ese_errore,
        creato_il=e.aia_ese_creato_il,
    )


def _info_modifica(m: Modifica, e: Esecuzione) -> ModificaInfo:
    return ModificaInfo(
        id=m.aia_mod_id,
        esecuzione_id=e.aia_ese_id,
        agente=e.aia_ese_agente,
        modulo=e.aia_ese_modulo,
        riferimento_id=e.aia_ese_riferimento_id,
        campo=m.aia_mod_campo,
        valore_prima=m.aia_mod_valore_prima,
        valore_nuovo=m.aia_mod_valore_nuovo,
        fonte=m.aia_mod_fonte,
        certezza=m.aia_mod_certezza,
        stato=m.aia_mod_stato,
        deciso_da=m.aia_mod_decisore_cor_ute_id,
        deciso_il=m.aia_mod_deciso_il,
        creato_il=m.aia_mod_creato_il,
    )


def _info_duplicato(d: Duplicato) -> DuplicatoInfo:
    return DuplicatoInfo(
        id=d.aia_dup_id,
        esecuzione_id=d.aia_dup_aia_ese_id,
        riferimento_id=d.aia_dup_riferimento_id,
        simile_riferimento_id=d.aia_dup_simile_riferimento_id,
        motivo=d.aia_dup_motivo,
        punteggio=d.aia_dup_punteggio,
        certo=d.aia_dup_certo,
        stato=d.aia_dup_stato,
        deciso_da=d.aia_dup_decisore_cor_ute_id,
        creato_il=d.aia_dup_creato_il,
    )


# ---------------------------------------------------------------------
# Consultazione
# ---------------------------------------------------------------------


def esecuzioni_di(sessione: Session, modulo: str, riferimento_id: uuid.UUID, limite: int = 50) -> list[EsecuzioneInfo]:
    """Storico delle esecuzioni degli agenti su una scheda, dalla più recente, con il log leggibile."""
    return [_info_esecuzione(e) for e in repository.esecuzioni_di(sessione, modulo, riferimento_id, limite)]


def proposte_da_confermare(sessione: Session, modulo: str | None = None, limite: int = 200) -> ProposteDaConfermare:
    """Modifiche proposte dall'IA ancora da confermare e possibili doppioni da valutare."""
    modifiche = [
        _info_modifica(m, e)
        for m, e in repository.modifiche_con_esecuzione(sessione, StatoModifica.DA_CONFERMARE.value, limite)
        if modulo is None or e.aia_ese_modulo == modulo
    ]
    duplicati = []
    for d in repository.duplicati_per_stato(sessione, StatoDuplicato.DA_VALUTARE.value, limite):
        e = repository.esecuzione(sessione, d.aia_dup_aia_ese_id)
        if modulo is None or e.aia_ese_modulo == modulo:
            duplicati.append(_info_duplicato(d))
    return ProposteDaConfermare(modifiche=modifiche, duplicati=duplicati)


# ---------------------------------------------------------------------
# Schede proposte dai messaggi (§4.5)
# ---------------------------------------------------------------------


def scheda_proposta(sessione: Session, mittente: str) -> SchedaProposta | None:
    """La scheda già compilata di un mittente ancora da abbinare, se c'è e non è stata rifiutata."""
    contatti = anagrafiche.coda_da_abbinare(sessione, 100, mittente=mittente)
    e = repository.ultima_lettura(sessione, contatti_automatici.AGENTE, [c.id for c in contatti])
    uscita = (e.aia_ese_uscita or {}) if e else {}
    if not uscita.get("proposta") or uscita.get("proposta_stato"):
        return None
    dati = dict(uscita["proposta"])
    controllare = dati.pop("da_controllare", [])
    return SchedaProposta(esecuzione_id=e.aia_ese_id, dati=DatiMittente(**dati), da_controllare=controllare)


def _proposta_da_decidere(sessione: Session, esecuzione_id: uuid.UUID) -> Esecuzione:
    e = repository.esecuzione(sessione, esecuzione_id)
    if e is None or e.aia_ese_agente != contatti_automatici.AGENTE or not (e.aia_ese_uscita or {}).get("proposta"):
        raise NonTrovato("Proposta non trovata")
    sessione.refresh(e, with_for_update=True)
    if e.aia_ese_uscita.get("proposta_stato"):
        raise ErroreAgentiIA("La proposta è già stata decisa")
    return e


def _decidi_scheda(sessione: Session, e: Esecuzione, stato: StatoModifica, utente_id: uuid.UUID | None) -> None:
    prima = _riga(e)
    e.aia_ese_uscita = {**e.aia_ese_uscita, "proposta_stato": stato.value}
    e.aia_ese_modificato_da = utente_id
    sessione.flush()
    core.audit.registra(sessione, MODULO, "esecuzioni", e.aia_ese_id, AzioneAudit.MODIFICA, prima, _riga(e), utente_id)


def conferma_scheda(
    sessione: Session, esecuzione_id: uuid.UUID, dati: ConfermaScheda, utente_id: uuid.UUID | None = None
) -> EsitoScheda:
    """Crea la scheda con i dati visti dall'operatore. Se c'è una scheda simile si ferma, salvo `persona_nuova`."""
    e = _proposta_da_decidere(sessione, esecuzione_id)
    esito = anagrafiche.inserisci_mittente(
        sessione,
        e.aia_ese_riferimento_id,
        DatiMittente(**dati.model_dump(exclude={"persona_nuova"})),
        utente_id,
        confermato=True,
        persona_nuova=dati.persona_nuova,
    )
    if esito.soggetto_id is None:
        return EsitoScheda(simile=esito.simili[0].soggetto.denominazione)
    _decidi_scheda(sessione, e, StatoModifica.CONFERMATA, utente_id)
    return EsitoScheda(soggetto_id=esito.soggetto_id)


def rifiuta_scheda(sessione: Session, esecuzione_id: uuid.UUID, utente_id: uuid.UUID | None = None) -> None:
    """La proposta sparisce e il contatto resta da abbinare; se la persona scrive ancora si rilegge."""
    _decidi_scheda(sessione, _proposta_da_decidere(sessione, esecuzione_id), StatoModifica.RIFIUTATA, utente_id)


# ---------------------------------------------------------------------
# Bozza di risposta ai clienti (§4.4)
# ---------------------------------------------------------------------


def bozza_risposta(
    sessione: Session, richiesta: RichiestaBozza, utente_id: uuid.UUID | None = None
) -> BozzaRispostaInfo:
    """Testo proposto per rispondere su WhatsApp. Lo invia sempre una persona, da Anagrafiche."""
    return bozza_risposta_agente.prepara(sessione, richiesta, utente_id)


# ---------------------------------------------------------------------
# Prima risposta ai clienti privati (§4.6)
# ---------------------------------------------------------------------


def impostazioni(sessione: Session) -> ImpostazioniAgenti:
    return ImpostazioniAgenti(prima_risposta_attiva=prima_risposta.attiva(sessione))


def imposta_prima_risposta(sessione: Session, attiva: bool, utente_id: uuid.UUID | None = None) -> ImpostazioniAgenti:
    """Accende o spegne i messaggi automatici ai clienti nuovi."""
    i = repository.impostazioni(sessione)
    prima = _riga(i) if i else None
    if i is None:
        i = Impostazione(aia_imp_id=uuid.uuid4(), aia_imp_creato_da=utente_id)
        sessione.add(i)
    i.aia_imp_prima_risposta_attiva = attiva
    i.aia_imp_modificato_da = utente_id
    sessione.flush()
    azione = AzioneAudit.MODIFICA if prima else AzioneAudit.CREA
    core.audit.registra(sessione, MODULO, "impostazioni", i.aia_imp_id, azione, prima, _riga(i), utente_id)
    return ImpostazioniAgenti(prima_risposta_attiva=attiva)


def _info_percorso(sessione: Session, p: Percorso) -> PercorsoInfo:
    s = anagrafiche.get_soggetto(sessione, p.aia_per_ana_sog_id) if p.aia_per_ana_sog_id else None
    return PercorsoInfo(
        id=p.aia_per_id,
        numero=p.aia_per_numero,
        soggetto_id=p.aia_per_ana_sog_id,
        cliente=s.denominazione if s else None,
        passo=p.aia_per_passo,
        motivo=p.aia_per_motivo,
        lavoro=p.aia_per_lavoro,
        riassunto=p.aia_per_riassunto,
        bozza_stato=p.aia_per_bozza_stato,
        bozza_errore=p.aia_per_bozza_errore,
        preventivo_id=p.aia_per_pre_pre_id,
        risposta=RispostaPronta(
            passo=p.aia_per_risposta_passo, canale=p.aia_per_risposta_canale, testo=p.aia_per_risposta_testo,
            preparata_il=p.aia_per_risposta_preparata_il,
        ) if p.aia_per_risposta_testo and prima_risposta.si_puo_scrivere(s) else None,
        creato_il=p.aia_per_creato_il,
    )


def percorsi(sessione: Session, limite: int = 50) -> list[PercorsoInfo]:
    return [_info_percorso(sessione, p) for p in repository.percorsi(sessione, limite)]


def risposte_da_inviare(sessione: Session) -> list[PercorsoInfo]:
    """Risposte pronte, dalla più vecchia. Le invia una persona da WhatsApp."""
    tutte = [_info_percorso(sessione, p) for p in repository.percorsi_da_inviare(sessione)]
    return [p for p in tutte if p.risposta]


def percorso_di(sessione: Session, numero: str) -> PercorsoInfo | None:
    p = repository.percorso_per_numero(sessione, numero)
    return _info_percorso(sessione, p) if p else None


def _percorso_o_errore(sessione: Session, percorso_id: uuid.UUID) -> Percorso:
    p = repository.percorso(sessione, percorso_id, blocca=True)
    if p is None:
        raise NonTrovato("Richiesta non trovata")
    return p


def risposta_inviata(
    sessione: Session, percorso_id: uuid.UUID, dati: RispostaInviata, utente_id: uuid.UUID | None = None
) -> PercorsoInfo:
    p = _percorso_o_errore(sessione, percorso_id)
    if dati.passo not in (PassoPercorso.SALUTO, PassoPercorso.DOMANDE, PassoPercorso.MISURE, PassoPercorso.CONCLUSO):
        raise ErroreAgentiIA("Risposta non valida")
    if not dati.testo.strip():
        raise ErroreAgentiIA("Il testo è vuoto")
    prima = _riga(p)
    prima_risposta.risposta_inviata(sessione, p, dati.passo, dati.testo.strip(), utente_id)
    sessione.flush()
    core.audit.registra(sessione, MODULO, "percorsi", p.aia_per_id, AzioneAudit.MODIFICA, prima, _riga(p), utente_id)
    return _info_percorso(sessione, p)


def salta_risposta(sessione: Session, percorso_id: uuid.UUID, utente_id: uuid.UUID | None = None) -> PercorsoInfo:
    p = _percorso_o_errore(sessione, percorso_id)
    if p.aia_per_risposta_testo is None:
        raise ErroreAgentiIA("Non c'è nessuna risposta da saltare")
    prima = _riga(p)
    prima_risposta.salta_risposta(p, utente_id)
    sessione.flush()
    core.audit.registra(sessione, MODULO, "percorsi", p.aia_per_id, AzioneAudit.MODIFICA, prima, _riga(p), utente_id)
    return _info_percorso(sessione, p)


def ferma_percorso(sessione: Session, percorso_id: uuid.UUID, utente_id: uuid.UUID | None = None) -> PercorsoInfo:
    p = _percorso_o_errore(sessione, percorso_id)
    if p.aia_per_passo not in PASSI_APERTI:
        raise ErroreAgentiIA("Le risposte per questo cliente sono già finite")
    prima = _riga(p)
    prima_risposta.passa_all_ufficio(p, "Fermato dall'ufficio", utente_id)
    sessione.flush()
    core.audit.registra(sessione, MODULO, "percorsi", p.aia_per_id, AzioneAudit.MODIFICA, prima, _riga(p), utente_id)
    return _info_percorso(sessione, p)


def chiedi_bozza(sessione: Session, percorso_id: uuid.UUID, utente_id: uuid.UUID | None = None) -> PercorsoInfo:
    """L'ufficio chiede la bozza di preventivo a mano, o riprova quella non riuscita."""
    p = _percorso_o_errore(sessione, percorso_id)
    if p.aia_per_pre_pre_id is not None:
        raise ErroreAgentiIA("La bozza di preventivo c'è già")
    if p.aia_per_bozza_stato == StatoBozzaPreventivo.RICHIESTA:
        raise ErroreAgentiIA("La bozza di preventivo è già in preparazione")
    if p.aia_per_ana_sog_id is None:
        trovato = anagrafiche.trova_soggetto_da_telefono(sessione, p.aia_per_numero)
        if trovato is None:
            raise ErroreAgentiIA("Prima abbina il numero a una scheda")
        p.aia_per_ana_sog_id = trovato.id
    prima = _riga(p)
    if PassoPercorso(p.aia_per_passo) in PASSI_APERTI:  # se ne occupa l'ufficio: niente altre domande automatiche
        prima_risposta.passa_all_ufficio(p, "Bozza chiesta dall'ufficio", utente_id)
    prima_risposta.chiedi_bozza(sessione, p)
    p.aia_per_modificato_da = utente_id
    sessione.flush()
    core.audit.registra(sessione, MODULO, "percorsi", p.aia_per_id, AzioneAudit.MODIFICA, prima, _riga(p), utente_id)
    return _info_percorso(sessione, p)


# ---------------------------------------------------------------------
# Decisioni dell'operatore
# ---------------------------------------------------------------------


def _modifica_da_decidere(sessione: Session, modifica_id: uuid.UUID) -> tuple[Modifica, Esecuzione]:
    m = repository.modifica(sessione, modifica_id)
    if m is None:
        raise NonTrovato("Proposta non trovata")
    if m.aia_mod_stato != StatoModifica.DA_CONFERMARE.value:
        raise ErroreAgentiIA("La proposta è già stata decisa")
    return m, repository.esecuzione(sessione, m.aia_mod_aia_ese_id)


def _decidi_modifica(sessione: Session, m: Modifica, stato: StatoModifica, utente_id: uuid.UUID | None) -> None:
    prima = _riga(m)
    m.aia_mod_stato = stato.value
    m.aia_mod_decisore_cor_ute_id = utente_id
    m.aia_mod_deciso_il = _adesso()
    m.aia_mod_modificato_da = utente_id
    sessione.flush()
    core.audit.registra(sessione, MODULO, "modifiche", m.aia_mod_id, AzioneAudit.MODIFICA, prima, _riga(m), utente_id)


def conferma_proposta(sessione: Session, modifica_id: uuid.UUID, utente_id: uuid.UUID | None = None) -> ModificaInfo:
    """L'operatore conferma una proposta: il valore si applica tramite il service del modulo proprietario.

    Se nel frattempo il campo è stato cambiato a mano, la proposta non si applica (mai sovrascrivere l'operatore).
    """
    m, e = _modifica_da_decidere(sessione, modifica_id)
    if e.aia_ese_modulo != "anagrafiche":
        raise ErroreAgentiIA(f"Conferma non prevista per il modulo {e.aia_ese_modulo}")
    campo = m.aia_mod_campo.removeprefix("ana_sog_")
    scheda = anagrafiche.get_soggetto(sessione, e.aia_ese_riferimento_id)
    if scheda is None:
        raise NonTrovato("Scheda non trovata")
    if getattr(scheda, campo, None) != m.aia_mod_valore_prima:
        raise ErroreAgentiIA("Il campo è stato cambiato dopo la proposta: rilancia l'agente sulla scheda")
    anagrafiche.modifica_soggetto(
        sessione, e.aia_ese_riferimento_id, ModificaSoggetto(**{campo: m.aia_mod_valore_nuovo}), utente_id
    )
    _decidi_modifica(sessione, m, StatoModifica.CONFERMATA, utente_id)
    return _info_modifica(m, e)


def rifiuta_proposta(sessione: Session, modifica_id: uuid.UUID, utente_id: uuid.UUID | None = None) -> ModificaInfo:
    """L'operatore rifiuta una proposta: la scheda non cambia."""
    m, e = _modifica_da_decidere(sessione, modifica_id)
    _decidi_modifica(sessione, m, StatoModifica.RIFIUTATA, utente_id)
    return _info_modifica(m, e)


def _duplicato_da_decidere(sessione: Session, duplicato_id: uuid.UUID) -> Duplicato:
    d = repository.duplicato(sessione, duplicato_id)
    if d is None:
        raise NonTrovato("Possibile doppione non trovato")
    if d.aia_dup_stato != StatoDuplicato.DA_VALUTARE.value:
        raise ErroreAgentiIA("Il possibile doppione è già stato valutato")
    return d


def _decidi_duplicato(sessione: Session, d: Duplicato, stato: StatoDuplicato, utente_id: uuid.UUID | None) -> None:
    prima = _riga(d)
    d.aia_dup_stato = stato.value
    d.aia_dup_decisore_cor_ute_id = utente_id
    d.aia_dup_modificato_da = utente_id
    sessione.flush()
    core.audit.registra(sessione, MODULO, "duplicati", d.aia_dup_id, AzioneAudit.MODIFICA, prima, _riga(d), utente_id)


def conferma_duplicato(sessione: Session, duplicato_id: uuid.UUID, utente_id: uuid.UUID | None = None) -> DuplicatoInfo:
    """L'operatore conferma il doppione: la scheda passa a "duplicato rilevato" (in Anagrafiche)."""
    d = _duplicato_da_decidere(sessione, duplicato_id)
    anagrafiche.imposta_stato_validazione(
        sessione,
        d.aia_dup_riferimento_id,
        StatoValidazione.DUPLICATO_RILEVATO,
        "Doppione confermato dall'operatore",
        utente_id,
        d.aia_dup_simile_riferimento_id,
    )
    _decidi_duplicato(sessione, d, StatoDuplicato.CONFERMATO, utente_id)
    return _info_duplicato(d)


def escludi_duplicato(sessione: Session, duplicato_id: uuid.UUID, utente_id: uuid.UUID | None = None) -> DuplicatoInfo:
    """L'operatore dice che non è un doppione. Lo stato della scheda lo decide l'operatore in Anagrafiche."""
    d = _duplicato_da_decidere(sessione, duplicato_id)
    _decidi_duplicato(sessione, d, StatoDuplicato.ESCLUSO, utente_id)
    return _info_duplicato(d)


# ---------------------------------------------------------------------
# Esecuzioni a mano
# ---------------------------------------------------------------------


def rilancia(sessione: Session, agente: Agente, riferimento_id: uuid.UUID) -> EsecuzioneInfo:
    """Riesegue subito un agente su una scheda (pulsante "Rilancia")."""
    agente = Agente(agente)
    if agente not in _AGENTI:
        raise ErroreAgentiIA(f"L'agente {agente.value} non si rilancia a mano")
    _modulo, esegui = _AGENTI[agente]
    e = esegui(sessione, riferimento_id, "rilancio manuale")
    if e is None:
        raise NonTrovato("Scheda non trovata o archiviata")
    return _info_esecuzione(e)


def _schede_con_stato(sessione: Session, stato: StatoValidazione) -> list[SoggettoInfo]:
    schede: list[SoggettoInfo] = []
    salta = 0
    while True:
        pagina = anagrafiche.cerca_soggetti(
            sessione, FiltriSoggetti(stato_validazione=stato, limite=PAGINA, salta=salta)
        )
        schede.extend(pagina)
        if len(pagina) < PAGINA:
            return schede
        salta += PAGINA


def _schede_da_verificare(sessione: Session) -> list[uuid.UUID]:
    return [s.id for s in _schede_con_stato(sessione, StatoValidazione.DA_VERIFICARE)]


def stima_ricontrollo(sessione: Session, agente: Agente = Agente.DATA_QUALITY_ANAGRAFICHE) -> StimaRicontrollo:
    """Quante schede verrebbero ricontrollate e il costo massimo stimato, da mostrare prima di partire."""
    agente = Agente(agente)
    if agente != Agente.DATA_QUALITY_ANAGRAFICHE:
        raise ErroreAgentiIA(f"Ricontrollo non previsto per l'agente {agente.value}")
    schede = len(_schede_da_verificare(sessione))
    return StimaRicontrollo(agente=agente, schede=schede, costo_stimato_euro=round(schede * COSTO_STIMATO_PER_SCHEDA, 2))


def ricontrolla_tutti(sessione: Session, agente: Agente = Agente.DATA_QUALITY_ANAGRAFICHE) -> StimaRicontrollo:
    """Ricontrollo una tantum: mette in coda tutte le schede "da verificare", elaborate una alla volta."""
    agente = Agente(agente)
    stima = stima_ricontrollo(sessione, agente)
    for soggetto_id in _schede_da_verificare(sessione):
        core.eventi.pubblica(
            sessione,
            events.RICONTROLLO_RICHIESTO,
            {"agente": agente.value, "riferimento_id": soggetto_id, "origine": "ricontrollo una tantum"},
        )
    return stima


def _stato_messo_da(sessione: Session, soggetto_id: uuid.UUID) -> uuid.UUID | None:
    """Chi ha impostato per ultimo lo stato di validazione della scheda, dallo storico delle modifiche."""
    cambi = [
        r
        for r in core.audit.storico(sessione, soggetto_id)
        if (r["dopo"] or {}).get("ana_sog_validato_il")
        and (r["prima"] or {}).get("ana_sog_validato_il") != r["dopo"]["ana_sog_validato_il"]
    ]
    return max(cambi, key=lambda r: r["data_ora"])["utente_id"] if cambi else None


def ricontrolla_dati_non_obbligatori(sessione: Session) -> int:
    """Rimette in coda le schede "da rivedere" perché mancava la P.IVA o il codice fiscale.

    Dal 23/12/2026 non sono obbligatori. Dopo il ricontrollo il motivo sparisce dalla nota, quindi ogni scheda
    si rimette in coda una volta sola. Gli stati messi a mano dall'operatore non si toccano.
    """
    superati = {data_quality.PARTITA_IVA_MANCANTE, data_quality.CODICE_FISCALE_MANCANTE}
    agente_ia = core.utente_tecnico(sessione, "agente_ia")
    schede = [
        s.id
        for s in _schede_con_stato(sessione, StatoValidazione.RICHIEDE_REVISIONE)
        if superati.intersection((s.validazione_nota or "").split("; ")) and _stato_messo_da(sessione, s.id) == agente_ia
    ]
    for soggetto_id in schede:
        core.eventi.pubblica(
            sessione,
            events.RICONTROLLO_RICHIESTO,
            {
                "agente": Agente.DATA_QUALITY_ANAGRAFICHE.value,
                "riferimento_id": soggetto_id,
                "origine": "P.IVA e codice fiscale non più obbligatori",
            },
        )
    return len(schede)


# ---------------------------------------------------------------------
# Tempi di riferimento (specifica 08, §3)
# ---------------------------------------------------------------------


def _info_tempo(t: TempoRiferimento) -> TempoRiferimentoInfo:
    return TempoRiferimentoInfo(
        id=t.aia_tem_id,
        categoria=t.aia_tem_categoria,
        descrizione=t.aia_tem_descrizione,
        unita=t.aia_tem_unita,
        ore_officina=t.aia_tem_ore_officina,
        ore_cantiere=t.aia_tem_ore_cantiere,
        fonte=t.aia_tem_fonte,
        riferimento=t.aia_tem_riferimento,
        campioni=t.aia_tem_campioni,
        stato=t.aia_tem_stato,
    )


def tempi_riferimento(sessione: Session, categoria: str | None = None) -> list[TempoRiferimentoInfo]:
    """Ore tipiche di officina e di cantiere per unità, attive (tutte le categorie se `categoria` è None)."""
    return [_info_tempo(t) for t in repository.tempi_riferimento(sessione, categoria)]
