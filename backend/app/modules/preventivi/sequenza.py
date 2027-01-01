"""Messaggi da inviare al cliente dopo il preventivo (specifica 04, §4.10).

Il CRM prepara i testi e li invia una persona (Mattia, 31/12/2026: "prepari solo i testi e io invio"): qui non parte
niente. Ai privati un sollecito dal giorno 4, la richiesta di parere dal giorno 14 e il grazie alla conferma; a tutti il
promemoria 3 giorni prima della scadenza. Le bozze si calcolano al momento: nel database resta solo cosa è stato
inviato o saltato.
"""

import uuid
from datetime import date, timedelta

from sqlalchemy.orm import Session

from app.core.schemas import AzioneAudit
from app.modules.anagrafiche import service as anagrafiche
from app.modules.anagrafiche.schemas import (
    Canale,
    Direzione,
    FiltriTimeline,
    NuovoContatto,
    SoggettoDettaglio,
    TipoRecapito,
    TipoSoggetto,
)
from app.modules.preventivi import calcoli, repository, service
from app.modules.preventivi.models import Invio, Preventivo, Versione
from app.modules.preventivi.schemas import (
    GIORNI_PROMEMORIA,
    CanaleInvio,
    EsitoMessaggio,
    Layout,
    MessaggiPreventivo,
    MessaggioPronto,
    StatoInvio,
    StatoPreventivo,
    StatoVersione,
    TipoInvio,
)

# Primo e ultimo giorno utile dal primo invio: dopo l'ultimo il testo non avrebbe più senso e la bozza sparisce.
FINESTRE = {TipoInvio.SOLLECITO: (4, 13), TipoInvio.FEEDBACK: (14, 20)}
GIORNI_GRAZIE = 7


def _primo_invio(v: Versione) -> date:
    """Il giorno vero del primo invio: la data scritta sul preventivo può essere un'altra."""
    return v.pre_ver_bloccata_il.astimezone(service.FUSO_ITALIA).date()


def _non_privato(s: SoggettoDettaglio | None, v: Versione) -> str | None:
    """Perché il cliente non riceve i messaggi per i privati; None se è un privato. Nel dubbio non si prepara niente."""
    if s is None or s.tipo != TipoSoggetto.PRIVATO:
        return "Solo per i clienti privati"
    if s.partita_iva or s.ragione_sociale:
        return "Controlla il tipo di cliente: è Privato ma ha partita IVA o ragione sociale"
    if v.pre_ver_layout == Layout.AZIENDA:
        return "Controlla il tipo di cliente: è Privato ma il preventivo ha il layout Azienda"
    return None


def _fermo(sessione: Session, p: Preventivo, v: Versione, s: SoggettoDettaglio | None) -> str | None:
    """Perché i messaggi di questo preventivo sono fermi; None se si possono preparare."""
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


def _destinatario(sessione: Session, s: SoggettoDettaglio, v: Versione) -> tuple[CanaleInvio | None, str | None]:
    """Il canale con cui il cliente ha scritto per ultimo, poi quello del preventivo, poi i recapiti della scheda."""
    entrata = FiltriTimeline(direzione=Direzione.ENTRATA, limite=50)
    for c in anagrafiche.timeline(sessione, s.id, entrata):
        if c.canale in (Canale.WHATSAPP, Canale.EMAIL) and c.mittente:
            return CanaleInvio(c.canale.value), c.mittente
    for i in repository.invii_di(sessione, v.pre_ver_id):
        if (
            i.pre_inv_tipo == TipoInvio.PREVENTIVO
            and i.pre_inv_canale != CanaleInvio.A_MANO
            and i.pre_inv_stato != StatoInvio.ERRORE
        ):
            return CanaleInvio(i.pre_inv_canale), i.pre_inv_destinatario
    for tipo, canale in ((TipoRecapito.CELLULARE, CanaleInvio.WHATSAPP), (TipoRecapito.EMAIL, CanaleInvio.EMAIL)):
        recapiti = sorted((r for r in s.recapiti if r.tipo == tipo), key=lambda r: (not r.whatsapp, not r.principale))
        if recapiti:
            return canale, recapiti[0].valore
    return None, None


def _gestiti(sessione: Session, v: Versione) -> set[str]:
    """Tipi di messaggio già inviati o saltati."""
    return {i.pre_inv_tipo for i in repository.invii_di(sessione, v.pre_ver_id)}


def _entro_promemoria(oggi: date) -> date:
    # Prima di un fine settimana o di una festa si anticipano i promemoria che cadrebbero in quei giorni.
    return calcoli.aggiungi_giorni_lavorativi(oggi, 1) + timedelta(days=GIORNI_PROMEMORIA - 1)


def _tipo_pronto(sessione: Session, p: Preventivo, v: Versione, s: SoggettoDettaglio, oggi: date) -> TipoInvio | None:
    if p.pre_pre_corrente_pre_ver_id != v.pre_ver_id or p.pre_pre_archiviato_il is not None:
        return None
    gestiti, non_privato = _gestiti(sessione, v), _non_privato(s, v)
    if p.pre_pre_stato == StatoPreventivo.FIRMATO:
        if non_privato or s.messaggi_stop_il is not None or TipoInvio.GRAZIE in gestiti:
            return None
        return TipoInvio.GRAZIE
    if p.pre_pre_stato != StatoPreventivo.INVIATO or v.pre_ver_stato != StatoVersione.INVIATA:
        return None
    if non_privato is None and _fermo(sessione, p, v, s):
        return None
    if v.pre_ver_promemoria_inviato_il is None and v.pre_ver_valida_fino and oggi <= v.pre_ver_valida_fino <= _entro_promemoria(oggi):
        return TipoInvio.PROMEMORIA_SCADENZA
    if non_privato or v.pre_ver_bloccata_il is None or (v.pre_ver_valida_fino and v.pre_ver_valida_fino < oggi):
        return None
    giorni = (oggi - _primo_invio(v)).days
    return next((t for t, (a, b) in FINESTRE.items() if a <= giorni <= b and t not in gestiti), None)


def _pronto(sessione: Session, v: Versione, oggi: date) -> MessaggioPronto | None:
    p = repository.preventivo(sessione, v.pre_ver_pre_pre_id)
    s = anagrafiche.get_soggetto(sessione, p.pre_pre_ana_sog_id) if p else None
    tipo = _tipo_pronto(sessione, p, v, s, oggi) if s else None
    if tipo is None:
        return None
    canale, destinatario = _destinatario(sessione, s, v)
    oggetto, testo = service._messaggio(sessione, p, v, tipo, canale or CanaleInvio.WHATSAPP)
    return MessaggioPronto(
        versione_id=v.pre_ver_id, preventivo_id=p.pre_pre_id, numero=p.pre_pre_numero, soggetto_id=s.id,
        cliente=s.denominazione, tipo=tipo, canale=canale, destinatario=destinatario, oggetto=oggetto, testo=testo,
    )


def da_inviare(sessione: Session) -> list[MessaggioPronto]:
    """Tutti i messaggi pronti, dal preventivo più vecchio."""
    oggi = service._oggi()
    dal = service._adesso() - timedelta(days=GIORNI_GRAZIE)
    versioni = repository.versioni_con_messaggi(sessione, oggi, dal)
    return [m for v in versioni if (m := _pronto(sessione, v, oggi)) is not None]


def registra(
    sessione: Session, versione_id: uuid.UUID, esito: EsitoMessaggio, utente_id: uuid.UUID | None = None
) -> None:
    """L'ufficio ha inviato il messaggio con WhatsApp o la posta, oppure ha scelto di non mandarlo."""
    v = repository.versione(sessione, versione_id, blocca=True)
    pronto = _pronto(sessione, v, service._oggi()) if v else None
    if pronto is None or pronto.tipo != esito.tipo:
        raise service.ErrorePreventivi("Questo messaggio non è più da inviare: aggiorna la pagina")
    testo = (esito.testo or "").strip() or pronto.testo
    canale = pronto.canale or CanaleInvio.A_MANO
    invio = Invio(
        pre_inv_id=uuid.uuid4(),
        pre_inv_pre_ver_id=v.pre_ver_id,
        pre_inv_tipo=pronto.tipo.value,
        pre_inv_canale=canale.value,
        pre_inv_destinatario=pronto.destinatario,
        pre_inv_messaggio=testo if esito.inviato else None,
        pre_inv_stato=(StatoInvio.INVIATO if esito.inviato else StatoInvio.SALTATO).value,
        pre_inv_data_ora=service._adesso(),
        pre_inv_creato_da=utente_id,
        pre_inv_modificato_da=utente_id,
    )
    sessione.add(invio)
    if pronto.tipo == TipoInvio.PROMEMORIA_SCADENZA:
        v.pre_ver_promemoria_inviato_il = service._adesso()
    sessione.flush()
    service._audit(sessione, "invii", invio.pre_inv_id, AzioneAudit.CREA, None, service._valori(invio), utente_id)
    if esito.inviato and pronto.canale:
        anagrafiche.registra_contatto(
            sessione,
            NuovoContatto(
                canale=Canale(canale.value), direzione=Direzione.USCITA, data_ora=service._adesso(),
                soggetto_id=pronto.soggetto_id, operatore_id=utente_id, mittente=pronto.destinatario,
                oggetto=pronto.oggetto if canale == CanaleInvio.EMAIL else None, testo=testo,
                id_esterno=f"preventivi:{invio.pre_inv_id}",
            ),
            utente_id,
        )


def _firmato_da_poco(sessione: Session, p: Preventivo, v: Versione) -> bool:
    """Falso solo per i preventivi confermati da più di una settimana: il grazie arriverebbe tardi."""
    if p.pre_pre_stato != StatoPreventivo.FIRMATO:
        return True
    dal = service._adesso() - timedelta(days=GIORNI_GRAZIE)
    return any(f.pre_fir_esito_il and f.pre_fir_esito_il >= dal for f in repository.firme_di(sessione, v.pre_ver_id))


def stato(sessione: Session, preventivo_id: uuid.UUID) -> MessaggiPreventivo:
    """Il messaggio pronto o il prossimo previsto, oppure perché non ce ne sono: per la scheda del preventivo."""
    p = service._preventivo(sessione, preventivo_id)
    fermati_il = p.pre_pre_messaggi_fermati_il
    v = repository.versione(sessione, p.pre_pre_corrente_pre_ver_id)
    oggi = service._oggi()
    pronto = _pronto(sessione, v, oggi) if v and v.pre_ver_bloccata_il and _firmato_da_poco(sessione, p, v) else None
    if pronto:
        return MessaggiPreventivo(visibile=True, pronto=pronto, fermati_il=fermati_il)
    if v is None or v.pre_ver_bloccata_il is None or p.pre_pre_stato != StatoPreventivo.INVIATO:
        return MessaggiPreventivo(visibile=False, fermati_il=fermati_il)
    s = anagrafiche.get_soggetto(sessione, p.pre_pre_ana_sog_id)
    motivo = _non_privato(s, v) or _fermo(sessione, p, v, s)
    if motivo:
        return MessaggiPreventivo(visibile=True, motivo=motivo, fermati_il=fermati_il)
    gestiti = _gestiti(sessione, v)
    previsti = [
        (t, _primo_invio(v) + timedelta(days=a))
        for t, (a, b) in FINESTRE.items()
        if t.value not in gestiti and _primo_invio(v) + timedelta(days=b) >= oggi
    ]
    if v.pre_ver_promemoria_inviato_il is None and v.pre_ver_valida_fino:
        previsti.append((TipoInvio.PROMEMORIA_SCADENZA, v.pre_ver_valida_fino - timedelta(days=GIORNI_PROMEMORIA)))
    previsti = [(t, max(g, oggi)) for t, g in previsti if v.pre_ver_valida_fino is None or g <= v.pre_ver_valida_fino]
    if not previsti:
        return MessaggiPreventivo(visibile=True, motivo="Nessun altro messaggio previsto", fermati_il=fermati_il)
    tipo, giorno = min(previsti, key=lambda x: x[1])
    return MessaggiPreventivo(visibile=True, prossimo=tipo, prossimo_il=giorno, fermati_il=fermati_il)
