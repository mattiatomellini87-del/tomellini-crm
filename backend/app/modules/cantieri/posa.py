"""Giorno di montaggio dopo "Lavoro pronto" (31/12/2026, spec 06 §4.1-quinquies, tunnel privati tappa 5).

Il CRM prepara solo bozze: richiesta, promemoria e conferma partono con un clic dell'ufficio
(Mattia: "sempre come bozza, la inviamo solo con nostro ok"). Solo per i clienti privati.
"""

import uuid
from datetime import UTC, date, datetime, time, timedelta
from zoneinfo import ZoneInfo

from sqlalchemy.orm import Session

from app.core.schemas import AzioneAudit, CanaleMessaggio, RichiestaMessaggio
from app.core.service import ServizioNonDisponibile, messaggi
from app.modules.anagrafiche import service as anagrafiche
from app.modules.anagrafiche.schemas import Direzione, TipoRecapito, TipoSoggetto
from app.modules.cantieri import repository, service
from app.modules.cantieri.models import Cantiere
from app.modules.cantieri.schemas import (
    RISPOSTA_ALTRO,
    RISPOSTA_DA_LEGGERE,
    ConfermaPosa,
    DatiPianificazione,
    GiorniPosa,
    GiornoLibero,
    GiornoProposto,
    PosaInfo,
    StatoPosa,
)

MODULO = "cantieri"
FUSO = ZoneInfo("Europe/Rome")
FIRMA = "Lo staff di Tomellini Corporation"
GIORNI_LAVORATIVI_ATTESA = 2
GIORNI_DA_CERCARE = 30
MODELLO_RICHIESTA = "richiesta_giorno_montaggio"
MODELLO_PROMEMORIA = "promemoria_giorno_montaggio"
MODELLO_CONFERMA = "conferma_giorno_montaggio"
DA_GESTIRE = {
    StatoPosa.CONTROLLA_TIPO,
    StatoPosa.SENZA_GIORNI,
    StatoPosa.BOZZA,
    StatoPosa.PROMEMORIA,
    StatoPosa.IN_ATTESA,
    StatoPosa.DA_LEGGERE,
    StatoPosa.SCELTO,
    StatoPosa.ALTRO_GIORNO,
}

_GIORNI = ["lunedì", "martedì", "mercoledì", "giovedì", "venerdì", "sabato", "domenica"]
_MESI = ["gennaio", "febbraio", "marzo", "aprile", "maggio", "giugno", "luglio", "agosto", "settembre", "ottobre", "novembre", "dicembre"]


def _adesso() -> datetime:
    return datetime.now(UTC)


def _oggi() -> date:
    return datetime.now(FUSO).date()


def etichetta_giorno(g: date) -> str:
    return f"{_GIORNI[g.weekday()]} {g.day} {_MESI[g.month - 1]}"


def _ora(t: time) -> str:
    return f"{t.hour}:{t.minute:02d}"


def _lavorativi_da(quando: datetime, oggi: date) -> int:
    """Giorni lavorativi (lun-ven) passati dopo `quando` fino a oggi compreso."""
    g, n = quando.astimezone(FUSO).date(), 0
    while g < oggi:
        g += timedelta(days=1)
        n += g.weekday() < 5
    return n


# ---------- Cliente ----------


def _cliente(sessione: Session, c: Cantiere):
    return anagrafiche.get_soggetto(sessione, c.can_can_ana_sog_id) if c.can_can_ana_sog_id else None


def _tipo_cliente(s) -> StatoPosa | None:
    """None se è un privato senza dubbi (spec 06 §4.1-quinquies)."""
    if s is None:
        return StatoPosa.CONTROLLA_TIPO
    azienda = bool((s.partita_iva or "").strip() or (s.ragione_sociale or "").strip())
    if s.tipo == TipoSoggetto.PRIVATO and not azienda:
        return None
    return StatoPosa.AZIENDA if s.tipo == TipoSoggetto.AZIENDA and azienda else StatoPosa.CONTROLLA_TIPO


def _nome(s) -> str:
    return (s.nome or "").strip() or s.denominazione


def _descrizione(sessione: Session, c: Cantiere) -> str:
    commesse = service._commesse()
    commessa = commesse.get_commessa(sessione, c.can_can_com_com_id) if commesse else None
    return (getattr(commessa, "titolo", None) or c.can_can_nome).strip()


def _recapito(s) -> tuple[CanaleMessaggio, str] | None:
    """Cellulare (prima quello WhatsApp, poi il principale), altrimenti email."""
    for tipo, canale in ((TipoRecapito.CELLULARE, CanaleMessaggio.WHATSAPP), (TipoRecapito.EMAIL, CanaleMessaggio.EMAIL)):
        recapiti = sorted((r for r in s.recapiti if r.tipo == tipo), key=lambda r: (not r.whatsapp, not r.principale))
        if recapiti:
            return canale, recapiti[0].valore
    return None


# ---------- Giorni liberi ----------


def giorni_liberi(sessione: Session, dal: date | None = None, quanti: int = 10) -> list[GiornoLibero]:
    """Giorni lavorativi da `dal` (di base domani) con almeno una squadra attiva senza uscite e senza membri pianificati."""
    squadre = service.elenco_squadre(sessione)
    inizio = dal or _oggi() + timedelta(days=1)
    fine = inizio + timedelta(days=GIORNI_DA_CERCARE)
    uscite = repository.pianificazioni(sessione, None, inizio, fine)
    risultato: list[GiornoLibero] = []
    g = inizio
    while g <= fine and len(risultato) < quanti:
        if g.weekday() < 5:
            del_giorno = [p for p in uscite if p.can_pia_dal <= g <= p.can_pia_al]
            occupate = {p.can_pia_can_squ_id for p in del_giorno}
            persone = {t for p in del_giorno for t in (p.can_pia_tecnici_cor_ute_id or [])} | {p.can_pia_cor_ute_id for p in del_giorno}
            libere = [s for s in squadre if s.id not in occupate and not persone & set(s.membri)]
            if libere:
                risultato.append(GiornoLibero(giorno=g, squadre=libere))
        g += timedelta(days=1)
    return risultato


def _proposti(sessione: Session, giorni: list[GiornoProposto]) -> list[dict]:
    nomi = {s.id: s.nome for s in service.elenco_squadre(sessione)}
    return [
        {"giorno": g.giorno.isoformat(), "can_squ_id": str(g.can_squ_id) if g.can_squ_id else None, "squadra": nomi.get(g.can_squ_id)}
        for g in giorni
    ]


def _giorni(c: Cantiere) -> list[GiornoProposto]:
    return [GiornoProposto.model_validate(g) for g in c.can_can_posa_giorni_proposti or []]


# ---------- Stato e testi ----------


def _stato(c: Cantiere, cliente, oggi: date) -> StatoPosa:
    if c.can_can_posa_confermata_il:
        return StatoPosa.CONFERMATA
    if not c.can_can_posa_pronta_il:
        return StatoPosa.NON_PRONTA
    if (tipo := _tipo_cliente(cliente)) is not None:
        return tipo
    if not c.can_can_posa_chiesta_il:
        return StatoPosa.BOZZA if len(_giorni(c)) == 2 else StatoPosa.SENZA_GIORNI
    if c.can_can_posa_risposta == RISPOSTA_ALTRO:
        return StatoPosa.ALTRO_GIORNO
    if c.can_can_posa_risposta == RISPOSTA_DA_LEGGERE:
        return StatoPosa.DA_LEGGERE
    if c.can_can_posa_risposta:
        return StatoPosa.SCELTO
    if c.can_can_posa_promemoria_il:
        return StatoPosa.IN_ATTESA if _lavorativi_da(c.can_can_posa_promemoria_il, oggi) >= GIORNI_LAVORATIVI_ATTESA else StatoPosa.INVIATA
    if _lavorativi_da(c.can_can_posa_chiesta_il, oggi) >= GIORNI_LAVORATIVI_ATTESA:
        return StatoPosa.PROMEMORIA
    return StatoPosa.INVIATA


def testo_richiesta(nome: str, descrizione: str, g1: date, g2: date) -> str:
    return (
        f"Buongiorno {nome}, il suo lavoro è pronto: {descrizione}.\n\n"
        f"Per il montaggio potremmo venire {etichetta_giorno(g1)} oppure {etichetta_giorno(g2)}. Quale preferisce? "
        "Se nessuno dei due va bene, ci scriva quando le è più comodo.\n\n"
        f"{FIRMA}"
    )


def testo_promemoria(nome: str, g1: date, g2: date) -> str:
    return (
        f"Buongiorno {nome}, le ricordiamo che il suo lavoro è pronto. "
        f"Per il montaggio potremmo venire {etichetta_giorno(g1)} oppure {etichetta_giorno(g2)}: quale preferisce? "
        "Se nessuno dei due va bene, ci scriva quando le è più comodo.\n\n"
        f"{FIRMA}"
    )


def testo_conferma(nome: str, giorno: date, ora: time, indirizzo: str) -> str:
    return (
        f"Perfetto {nome}, ci vediamo {etichetta_giorno(giorno)} dalle {_ora(ora)} in {indirizzo}. "
        "Se cambia qualcosa ci scriva pure qui.\n\n"
        f"{FIRMA}"
    )


def _bozza(sessione: Session, c: Cantiere, cliente, stato: StatoPosa) -> str | None:
    giorni = _giorni(c)
    if stato in (StatoPosa.BOZZA, StatoPosa.ALTRO_GIORNO) and len(giorni) == 2:
        return testo_richiesta(_nome(cliente), _descrizione(sessione, c), giorni[0].giorno, giorni[1].giorno)
    if stato == StatoPosa.PROMEMORIA:
        return testo_promemoria(_nome(cliente), giorni[0].giorno, giorni[1].giorno)
    if stato == StatoPosa.SCELTO:
        return testo_conferma(_nome(cliente), date.fromisoformat(c.can_can_posa_risposta), time(8, 0), service._indirizzo(c))
    return None


def _info(sessione: Session, c: Cantiere, oggi: date | None = None) -> PosaInfo:
    cliente = _cliente(sessione, c)
    stato = _stato(c, cliente, oggi or _oggi())
    recapito = _recapito(cliente) if cliente else None
    return PosaInfo(
        cantiere_id=c.can_can_id,
        commessa_id=c.can_can_com_com_id,
        numero=service._codice_mostrato(sessione, c),
        cliente=cliente.denominazione if cliente else None,
        stato=stato,
        giorni=_giorni(c),
        bozza=_bozza(sessione, c, cliente, stato),
        canale=recapito[0].value if recapito else None,
        destinatario=recapito[1] if recapito else None,
        pronta_il=c.can_can_posa_pronta_il,
        chiesta_il=c.can_can_posa_chiesta_il,
        promemoria_il=c.can_can_posa_promemoria_il,
        risposta=c.can_can_posa_risposta,
        risposta_il=c.can_can_posa_risposta_il,
        confermata_il=c.can_can_posa_confermata_il,
        can_pia_id=c.can_can_posa_can_pia_id,
    )


def posa(sessione: Session, cantiere_id: uuid.UUID) -> PosaInfo:
    return _info(sessione, service._carica_cantiere(sessione, cantiere_id))


def da_gestire(sessione: Session) -> list[PosaInfo]:
    """Commesse che aspettano un clic dell'ufficio (riquadro in Pianificazione)."""
    oggi = _oggi()
    return [i for c in repository.cantieri_con_posa_aperta(sessione) if (i := _info(sessione, c, oggi)).stato in DA_GESTIRE]


# ---------- Azioni ----------


def _salva(sessione: Session, c: Cantiere, prima: dict, utente_id: uuid.UUID | None) -> None:
    c.can_can_modificato_da = utente_id
    sessione.flush()
    service._registra(sessione, "cantieri", c.can_can_id, AzioneAudit.MODIFICA, prima, service._riga(c), utente_id)


def prepara(sessione: Session, cantiere_id: uuid.UUID, utente_id: uuid.UUID | None = None) -> PosaInfo:
    """Lavoro pronto: propone i primi due giorni con una squadra libera. Non invia nulla."""
    c = service._carica_cantiere(sessione, cantiere_id)
    if c.can_can_posa_confermata_il:
        raise service.ErroreCantieri("Il giorno di montaggio è già confermato")
    prima = service._riga(c)
    c.can_can_posa_pronta_il = c.can_can_posa_pronta_il or _adesso()
    if not c.can_can_posa_chiesta_il and _tipo_cliente(_cliente(sessione, c)) is None:
        liberi = giorni_liberi(sessione, quanti=2)
        c.can_can_posa_giorni_proposti = _proposti(
            sessione, [GiornoProposto(giorno=g.giorno, can_squ_id=g.squadre[0].id) for g in liberi]
        )
    _salva(sessione, c, prima, utente_id)
    return _info(sessione, c)


def alla_commessa_pronta(sessione: Session, commessa_id: uuid.UUID) -> None:
    """Evento commesse.commessa_pronta: prepara la bozza una volta sola."""
    c = repository.cantiere_di_commessa(sessione, commessa_id)
    if c is None and service.apri_cantiere_di_commessa(sessione, commessa_id) is not None:
        c = repository.cantiere_di_commessa(sessione, commessa_id)
    if c is not None and c.can_can_posa_pronta_il is None:
        prepara(sessione, c.can_can_id)


def cambia_giorni(sessione: Session, cantiere_id: uuid.UUID, dati: GiorniPosa, utente_id: uuid.UUID) -> PosaInfo:
    c = service._carica_cantiere(sessione, cantiere_id)
    if not c.can_can_posa_pronta_il or c.can_can_posa_confermata_il:
        raise service.ErroreCantieri("Il lavoro non è pronto o il giorno è già confermato")
    if dati.giorni[0].giorno == dati.giorni[1].giorno:
        raise service.ErroreCantieri("Scegli due giorni diversi")
    if min(g.giorno for g in dati.giorni) < _oggi():
        raise service.ErroreCantieri("I giorni non possono essere nel passato")
    prima = service._riga(c)
    c.can_can_posa_giorni_proposti = _proposti(sessione, sorted(dati.giorni, key=lambda g: g.giorno))
    _salva(sessione, c, prima, utente_id)
    return _info(sessione, c)


def _manda(sessione: Session, c: Cantiere, cliente, testo: str, modello: str, parametri: list[str], chiave: str, utente_id) -> None:
    """WhatsApp: testo libero entro 24 ore dall'ultimo messaggio del cliente, altrimenti il modello Meta. Senza cellulare, email."""
    recapito = _recapito(cliente)
    if recapito is None:
        raise service.ErroreCantieri("Il cliente non ha né cellulare né email: aggiungili in Anagrafiche")
    canale, destinatario = recapito
    modello_meta = None
    if canale == CanaleMessaggio.WHATSAPP:
        aperte = [f for f in anagrafiche.finestre_whatsapp(sessione, cliente.id) if f.aperta]
        if aperte:
            destinatario = aperte[0].numero
        else:
            modello_meta = modello
    richiesta = RichiestaMessaggio(
        canale=canale,
        destinatario=destinatario,
        oggetto="Giorno di montaggio" if canale == CanaleMessaggio.EMAIL else None,
        testo=testo,
        modello_meta=modello_meta,
        parametri_modello=parametri if modello_meta else [],
        modulo_origine=MODULO,
        riferimento_id=c.can_can_id,
        chiave_idempotenza=chiave,
        operatore_id=utente_id,
    )
    try:
        messaggi().invia_messaggio(richiesta)
    except ServizioNonDisponibile as e:
        raise service.ServizioMancante(str(e)) from e


def _controlla_privato(cliente) -> None:
    tipo = _tipo_cliente(cliente)
    if tipo == StatoPosa.AZIENDA:
        raise service.ErroreCantieri("Per le aziende il giorno si fissa come prima: nessun messaggio automatico")
    if tipo == StatoPosa.CONTROLLA_TIPO:
        raise service.ErroreCantieri("Controlla il tipo di cliente in Anagrafiche")


def invia_richiesta(sessione: Session, cantiere_id: uuid.UUID, testo: str | None, utente_id: uuid.UUID) -> PosaInfo:
    c = service._carica_cantiere(sessione, cantiere_id)
    cliente = _cliente(sessione, c)
    stato = _stato(c, cliente, _oggi())
    if stato not in (StatoPosa.BOZZA, StatoPosa.ALTRO_GIORNO):
        raise service.ErroreCantieri("Prima scegli due giorni" if stato == StatoPosa.SENZA_GIORNI else "Non c'è una richiesta da inviare")
    _controlla_privato(cliente)
    g1, g2 = (g.giorno for g in _giorni(c))
    if g1 < _oggi():
        raise service.ErroreCantieri("I giorni proposti sono passati: scegline altri")
    nome = _nome(cliente)
    descrizione = _descrizione(sessione, c)
    chiave = f"cantieri:posa:richiesta:{c.can_can_id}:{g1}:{g2}"
    _manda(
        sessione, c, cliente, (testo or "").strip() or testo_richiesta(nome, descrizione, g1, g2),
        MODELLO_RICHIESTA, [nome, descrizione, etichetta_giorno(g1), etichetta_giorno(g2)], chiave, utente_id,
    )
    prima = service._riga(c)
    c.can_can_posa_chiesta_il = _adesso()
    c.can_can_posa_promemoria_il = None
    c.can_can_posa_risposta = None
    c.can_can_posa_risposta_il = None
    _salva(sessione, c, prima, utente_id)
    return _info(sessione, c)


def invia_promemoria(sessione: Session, cantiere_id: uuid.UUID, testo: str | None, utente_id: uuid.UUID) -> PosaInfo:
    c = service._carica_cantiere(sessione, cantiere_id)
    cliente = _cliente(sessione, c)
    if _stato(c, cliente, _oggi()) != StatoPosa.PROMEMORIA:
        raise service.ErroreCantieri("Il promemoria si invia una volta sola, dopo due giorni lavorativi senza risposta")
    _controlla_privato(cliente)
    g1, g2 = (g.giorno for g in _giorni(c))
    nome = _nome(cliente)
    _manda(
        sessione, c, cliente, (testo or "").strip() or testo_promemoria(nome, g1, g2),
        MODELLO_PROMEMORIA, [nome, etichetta_giorno(g1), etichetta_giorno(g2)],
        f"cantieri:posa:promemoria:{c.can_can_id}:{c.can_can_posa_chiesta_il.isoformat()}", utente_id,
    )
    prima = service._riga(c)
    c.can_can_posa_promemoria_il = _adesso()
    _salva(sessione, c, prima, utente_id)
    return _info(sessione, c)


def registra_risposta(sessione: Session, cantiere_id: uuid.UUID, risposta: str, utente_id: uuid.UUID | None) -> PosaInfo:
    c = service._carica_cantiere(sessione, cantiere_id)
    if not c.can_can_posa_chiesta_il or c.can_can_posa_confermata_il:
        raise service.ErroreCantieri("Non c'è una richiesta del giorno in attesa di risposta")
    if risposta not in (RISPOSTA_ALTRO, RISPOSTA_DA_LEGGERE):
        try:
            if date.fromisoformat(risposta) < _oggi():
                raise service.ErroreCantieri("Il giorno scelto è nel passato")
        except ValueError as e:
            raise service.ErroreCantieri("Risposta non valida: un giorno (AAAA-MM-GG) oppure \"altro\"") from e
    prima = service._riga(c)
    c.can_can_posa_risposta = risposta
    c.can_can_posa_risposta_il = _adesso()
    _salva(sessione, c, prima, utente_id)
    return _info(sessione, c)


def _normalizza(testo: str) -> str:
    return " ".join(testo.lower().replace("ì", "i").split()).strip(" .!")


def alla_risposta_del_cliente(sessione: Session, soggetto_id: uuid.UUID, contatto_id: uuid.UUID) -> None:
    """Messaggio del cliente dopo la richiesta: un giorno proposto o "Altro giorno" si registrano da soli."""
    contatto = anagrafiche.get_contatto(sessione, contatto_id)
    if contatto is None or contatto.direzione != Direzione.ENTRATA:
        return
    for c in repository.cantieri_con_posa_aperta(sessione, soggetto_id):
        if not c.can_can_posa_chiesta_il or c.can_can_posa_risposta or contatto.data_ora < c.can_can_posa_chiesta_il:
            continue
        testo = _normalizza(contatto.testo or "")
        scelte = {_normalizza(etichetta_giorno(g.giorno)): g.giorno.isoformat() for g in _giorni(c)}
        scelte[_normalizza("Altro giorno")] = RISPOSTA_ALTRO
        registra_risposta(sessione, c.can_can_id, scelte.get(testo, RISPOSTA_DA_LEGGERE), None)


def conferma(sessione: Session, cantiere_id: uuid.UUID, dati: ConfermaPosa, utente_id: uuid.UUID) -> PosaInfo:
    """Crea l'uscita in Pianificazione (e nel Calendario) e invia la conferma al cliente."""
    c = service._carica_cantiere(sessione, cantiere_id)
    cliente = _cliente(sessione, c)
    if not c.can_can_posa_chiesta_il or c.can_can_posa_confermata_il:
        raise service.ErroreCantieri("Non c'è un giorno di montaggio da confermare")
    _controlla_privato(cliente)
    if dati.giorno < _oggi():
        raise service.ErroreCantieri("Il giorno è nel passato")
    uscita = service.pianifica(
        sessione,
        DatiPianificazione(
            can_can_id=c.can_can_id, can_squ_id=dati.can_squ_id, dal=dati.giorno, al=dati.giorno,
            ora_inizio=dati.ora_inizio, ora_fine=dati.ora_fine,
        ),
        utente_id,
    )
    nome = _nome(cliente)
    indirizzo = service._indirizzo(c)
    _manda(
        sessione, c, cliente, (dati.testo or "").strip() or testo_conferma(nome, dati.giorno, dati.ora_inizio, indirizzo),
        MODELLO_CONFERMA, [nome, etichetta_giorno(dati.giorno), _ora(dati.ora_inizio), indirizzo],
        f"cantieri:posa:conferma:{c.can_can_id}:{uscita.id}", utente_id,
    )
    prima = service._riga(c)
    c.can_can_posa_risposta = c.can_can_posa_risposta if c.can_can_posa_risposta == dati.giorno.isoformat() else dati.giorno.isoformat()
    c.can_can_posa_risposta_il = c.can_can_posa_risposta_il or _adesso()
    c.can_can_posa_confermata_il = _adesso()
    c.can_can_posa_can_pia_id = uscita.id
    _salva(sessione, c, prima, utente_id)
    return _info(sessione, c)

