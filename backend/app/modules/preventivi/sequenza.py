"""Messaggi automatici ai clienti privati dopo il preventivo (specifica 04, §4.10; Mattia, 31/12/2026).

Giorno 4 un sollecito, giorno 14 la richiesta di feedback, 3 giorni prima della scadenza il promemoria, alla conferma
solo il grazie. Sollecito, feedback e grazie partono solo se PRE_MESSAGGI_DAL contiene una data (es. 2027-01-15) e solo
per i preventivi emessi da quel giorno: prima servono i modelli approvati da Meta. Il promemoria c'era già e resta
acceso, anche per le aziende.
"""

import logging
import os
import uuid
from datetime import date, timedelta

from sqlalchemy.orm import Session

from app.core import service as core
from app.modules.anagrafiche import service as anagrafiche
from app.modules.anagrafiche.schemas import SoggettoDettaglio, TipoSoggetto
from app.modules.preventivi import calcoli, repository, service
from app.modules.preventivi.models import Preventivo, Versione
from app.modules.preventivi.schemas import (
    GIORNI_PROMEMORIA,
    CanaleInvio,
    Layout,
    MessaggiPreventivo,
    StatoInvio,
    StatoPreventivo,
    StatoVersione,
    TipoInvio,
)

log = logging.getLogger("crm.preventivi.sequenza")

VARIABILE_DAL = "PRE_MESSAGGI_DAL"
# Primo e ultimo giorno utile dall'emissione: dopo l'ultimo il messaggio non avrebbe più senso e si salta.
FINESTRE = {TipoInvio.SOLLECITO: (4, 10), TipoInvio.FEEDBACK: (14, 20)}


def attivi_dal() -> date | None:
    valore = os.environ.get(VARIABILE_DAL, "").strip()
    try:
        return date.fromisoformat(valore) if valore else None
    except ValueError:
        log.error("%s non è una data (AAAA-MM-GG): messaggi automatici spenti", VARIABILE_DAL)
        return None


def _non_privato(s: SoggettoDettaglio | None, v: Versione) -> str | None:
    """Perché il cliente non riceve i messaggi per i privati; None se è un privato. Nel dubbio non parte niente."""
    if s is None or s.tipo != TipoSoggetto.PRIVATO:
        return "Solo per i clienti privati"
    if s.partita_iva or s.ragione_sociale:
        return "Controlla il tipo di cliente: è Privato ma ha partita IVA o ragione sociale"
    if v.pre_ver_layout == Layout.AZIENDA:
        return "Controlla il tipo di cliente: è Privato ma il preventivo ha il layout Azienda"
    return None


def _fermo(sessione: Session, p: Preventivo, v: Versione, s: SoggettoDettaglio | None) -> str | None:
    """Perché i messaggi di questo preventivo sono fermi; None se possono partire."""
    if p.pre_pre_stato != StatoPreventivo.INVIATO or v.pre_ver_stato != StatoVersione.INVIATA:
        return "Il preventivo non è in attesa di risposta"
    if p.pre_pre_archiviato_il is not None:
        return "Il preventivo è in archivio"
    if p.pre_pre_messaggi_fermati_il is not None:
        return "Fermati dall'ufficio"
    if s is not None and s.messaggi_stop_il is not None:
        return "Il cliente non vuole messaggi"
    if anagrafiche.ha_scritto_dal(sessione, p.pre_pre_ana_sog_id, v.pre_ver_bloccata_il):
        return "Il cliente ha risposto"
    return None


def _destinatari(sessione: Session, v: Versione) -> list[tuple[str, str | None, uuid.UUID | None]]:
    """Canali e recapiti a cui è andato il preventivo, senza doppioni."""
    trovati: dict = {}
    for i in repository.invii_di(sessione, v.pre_ver_id):
        if (
            i.pre_inv_tipo == TipoInvio.PREVENTIVO
            and i.pre_inv_canale != CanaleInvio.A_MANO
            and i.pre_inv_stato != StatoInvio.ERRORE
        ):
            trovati.setdefault((i.pre_inv_canale, i.pre_inv_destinatario), i.pre_inv_ana_rec_id)
    return [(canale, destinatario, recapito) for (canale, destinatario), recapito in trovati.items()]


def _manda(sessione: Session, p: Preventivo, v: Versione, tipo: TipoInvio, destinatari: list, chiave: str) -> bool:
    """Un messaggio per destinatario. Un canale non disponibile non ferma gli altri preventivi."""
    partito = False
    for canale, destinatario, recapito_id in destinatari:
        try:
            with sessione.begin_nested():
                service._spedisci(
                    sessione, p, v, tipo, CanaleInvio(canale), destinatario, recapito_id, None, None,
                    chiave=f"{chiave}:{canale}:{destinatario}",
                )
            partito = True
        except core.ServizioNonDisponibile as e:
            log.warning("Messaggio %s del preventivo %s non inviato: %s", tipo.value, p.pre_pre_id, e)
    return partito


def _gia_mandati(sessione: Session, v: Versione) -> set[str]:
    return {i.pre_inv_tipo for i in repository.invii_di(sessione, v.pre_ver_id)}


def invia_messaggi(sessione: Session) -> None:
    """Lavoro delle 10:00, solo nei giorni lavorativi. Si può ripetere senza doppioni."""
    oggi = service._oggi()
    if not calcoli.lavorativo(oggi):
        return
    _promemoria(sessione, oggi)
    dal = attivi_dal()
    if dal is not None:
        _sequenza(sessione, oggi, dal)


def _promemoria(sessione: Session, oggi: date) -> None:
    # Prima di un fine settimana o di una festa si anticipano i promemoria che cadrebbero in quei giorni.
    prossimo = calcoli.aggiungi_giorni_lavorativi(oggi, 1)
    entro = prossimo + timedelta(days=GIORNI_PROMEMORIA - 1)
    for v in repository.versioni_da_ricordare(sessione, oggi, entro):
        p = repository.preventivo(sessione, v.pre_ver_pre_pre_id)
        if (
            p.pre_pre_corrente_pre_ver_id != v.pre_ver_id
            or p.pre_pre_stato != StatoPreventivo.INVIATO
            or p.pre_pre_archiviato_il is not None
        ):
            continue
        destinatari = _destinatari(sessione, v)
        s = anagrafiche.get_soggetto(sessione, p.pre_pre_ana_sog_id)
        if _non_privato(s, v) is None:
            if _fermo(sessione, p, v, s):
                continue
            destinatari = destinatari[:1]  # ai privati un canale solo
        if not destinatari or _manda(sessione, p, v, TipoInvio.PROMEMORIA_SCADENZA, destinatari, f"promemoria:{v.pre_ver_id}"):
            v.pre_ver_promemoria_inviato_il = service._adesso()
            sessione.flush()


def _sequenza(sessione: Session, oggi: date, dal: date) -> None:
    primo, ultimo = min(a for a, _ in FINESTRE.values()), max(b for _, b in FINESTRE.values())
    serviti: set[uuid.UUID] = set()  # chi ha più preventivi riceve un messaggio al giorno
    inizio = max(dal, oggi - timedelta(days=ultimo))
    for v in repository.versioni_in_attesa(sessione, inizio, oggi - timedelta(days=primo), oggi):
        giorni = (oggi - v.pre_ver_data_emissione).days
        tipo = next((t for t, (a, b) in FINESTRE.items() if a <= giorni <= b), None)
        p = repository.preventivo(sessione, v.pre_ver_pre_pre_id)
        if tipo is None or p.pre_pre_corrente_pre_ver_id != v.pre_ver_id or p.pre_pre_ana_sog_id in serviti:
            continue
        if tipo.value in _gia_mandati(sessione, v):
            continue
        s = anagrafiche.get_soggetto(sessione, p.pre_pre_ana_sog_id)
        if _non_privato(s, v) or _fermo(sessione, p, v, s):
            continue
        if _manda(sessione, p, v, tipo, _destinatari(sessione, v)[:1], f"{tipo.value}:{v.pre_ver_id}"):
            serviti.add(p.pre_pre_ana_sog_id)


def ringrazia(sessione: Session, dati: dict) -> None:
    """Il cliente ha confermato: solo il grazie. Gli altri messaggi si fermano perché il preventivo è firmato."""
    dal = attivi_dal()
    v = repository.versione(sessione, uuid.UUID(str(dati["versione_id"])))
    if dal is None or v is None or v.pre_ver_data_emissione is None or v.pre_ver_data_emissione < dal:
        return
    p = repository.preventivo(sessione, v.pre_ver_pre_pre_id)
    s = anagrafiche.get_soggetto(sessione, p.pre_pre_ana_sog_id)
    if _non_privato(s, v) or s.messaggi_stop_il is not None or TipoInvio.GRAZIE.value in _gia_mandati(sessione, v):
        return
    _manda(sessione, p, v, TipoInvio.GRAZIE, _destinatari(sessione, v)[:1], f"grazie:{v.pre_ver_id}")


def stato(sessione: Session, preventivo_id: uuid.UUID) -> MessaggiPreventivo:
    """Prossimo messaggio previsto, oppure perché non ne partono: per la scheda del preventivo."""
    p = service._preventivo(sessione, preventivo_id)
    fermati_il = p.pre_pre_messaggi_fermati_il
    v = repository.versione(sessione, p.pre_pre_corrente_pre_ver_id)
    if v is None or v.pre_ver_bloccata_il is None or p.pre_pre_stato != StatoPreventivo.INVIATO:
        return MessaggiPreventivo(visibile=False, fermati_il=fermati_il)
    s = anagrafiche.get_soggetto(sessione, p.pre_pre_ana_sog_id)
    dal = attivi_dal()
    motivo = _non_privato(s, v) or _fermo(sessione, p, v, s)
    if motivo is None and (dal is None or v.pre_ver_data_emissione < dal):
        motivo = "Messaggi automatici non ancora accesi"
    if motivo is None and not _destinatari(sessione, v):
        motivo = "Il preventivo non è stato inviato per email o WhatsApp"
    if motivo:
        return MessaggiPreventivo(visibile=True, motivo=motivo, fermati_il=fermati_il)
    oggi, mandati = service._oggi(), _gia_mandati(sessione, v)
    previsti = [
        (t, v.pre_ver_data_emissione + timedelta(days=a))
        for t, (a, b) in FINESTRE.items()
        if t.value not in mandati and v.pre_ver_data_emissione + timedelta(days=b) >= oggi
    ]
    if v.pre_ver_promemoria_inviato_il is None and v.pre_ver_valida_fino:
        previsti.append((TipoInvio.PROMEMORIA_SCADENZA, v.pre_ver_valida_fino - timedelta(days=GIORNI_PROMEMORIA)))
    previsti = [(t, max(g, oggi)) for t, g in previsti if v.pre_ver_valida_fino is None or g <= v.pre_ver_valida_fino]
    if not previsti:
        return MessaggiPreventivo(visibile=True, motivo="Nessun altro messaggio previsto", fermati_il=fermati_il)
    tipo, giorno = min(previsti, key=lambda x: x[1])
    passo = timedelta(days=-1 if tipo == TipoInvio.PROMEMORIA_SCADENZA else 1)  # il promemoria si anticipa
    while not calcoli.lavorativo(giorno):
        giorno += passo
    return MessaggiPreventivo(visibile=True, prossimo=tipo, prossimo_il=giorno, fermati_il=fermati_il)
