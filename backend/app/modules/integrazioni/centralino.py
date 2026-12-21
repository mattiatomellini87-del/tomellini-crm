"""Centralino Yeastar S20 (specifica 07, §4.2).

Il CRM non parla mai direttamente con il centralino: lo fa il **ponte** sul server dell'ufficio
(`ponte_centralino/`), che manda qui gli eventi del centralino così come arrivano:
- CallStatus (chiamata in corso): si salva come ricezione di tipo "squillo", una riga per chiamata,
  aggiornata a ogni evento. Serve solo per la finestra delle chiamate in arrivo.
- NewCdr (fine chiamata): ricezione di tipo "chiamata", che la coda passa ad Anagrafiche.
- Trascrizione (solo chiamate in entrata registrate): il testo va in `int_ric_trascrizione`, che non
  si mostra a nessun utente e si svuota a proposte concluse o comunque dopo 3 giorni.

Le richieste "chiama dal CRM" sono invii con canale "centralino", presi ed eseguiti dal ponte.
"""

import logging
import uuid
from datetime import UTC, datetime, timedelta
from zoneinfo import ZoneInfo

from sqlalchemy.orm import Session

from app.core import service as core
from app.modules.anagrafiche import service as anagrafiche
from app.modules.anagrafiche.schemas import ESITO_PERSA, Canale, Direzione, NuovoContatto
from app.modules.integrazioni import repository
from app.modules.integrazioni.models import Interno, Invio, Ricezione

log = logging.getLogger("crm.integrazioni.centralino")

CANALE = "telefono"
CANALE_CHIAMA = "centralino"
TIPO_SQUILLO = "squillo"
TIPO_CHIAMATA = "chiamata"
CHIAMATA_TRASCRITTA = "integrazioni.chiamata_trascritta"  # {ricezione_id, ana_con_id, numero, data_ora}, senza testo
CONSERVAZIONE_TRASCRIZIONE = timedelta(days=3)
SCADENZA_RICHIESTA_CHIAMA = timedelta(seconds=60)
FINESTRA_SQUILLO = timedelta(minutes=3)  # uno squillo senza notizie da 3 minuti non si mostra più
FINESTRA_NOTA = timedelta(minutes=15)  # a fine chiamata la finestra resta per la nota di esito
MAX_EVENTI_SALVATI = 50
FUSO_CENTRALINO = ZoneInfo("Europe/Rome")

STATI_SQUILLA = {"RING"}
STATI_RISPOSTA = {"ANSWER", "ANSWERED"}
STATO_FINE = "BYE"


class ErroreCentralino(Exception):
    """Dato del ponte non utilizzabile. `codice` è lo stato HTTP da restituire al ponte."""

    def __init__(self, messaggio: str, codice: int = 422):
        super().__init__(messaggio)
        self.codice = codice


def _adesso() -> datetime:
    return datetime.now(UTC)


def normalizza(numero: str | None) -> str | None:
    """Numero esterno in formato E.164; se non si riesce, resta com'è (es. "anonimo")."""
    if not numero:
        return None
    try:
        return anagrafiche.normalizza_telefono(str(numero)) or str(numero)
    except Exception:  # noqa: BLE001 - un numero strano non deve fermare la chiamata
        return str(numero)


# =====================================================================
# Eventi dal ponte
# =====================================================================


def ricevi_eventi(sessione: Session, eventi: list[dict]) -> int:
    """Salva gli eventi mandati dal ponte. Restituisce quanti sono stati usati."""
    usati = 0
    for evento in eventi:
        tipo = evento.get("tipo")
        if tipo == "CallStatus":
            usati += _ricevi_stato(sessione, evento.get("dati") or {})
        elif tipo == "NewCdr":
            usati += _ricevi_cdr(sessione, evento.get("dati") or {})
        elif tipo == "trascrizione":
            usati += ricevi_trascrizione(sessione, str(evento.get("callid") or ""), evento.get("testo") or "")
        else:
            log.info("Centralino: evento %s ignorato", tipo)
    return usati


def _ricevi_stato(sessione: Session, dati: dict) -> int:
    callid = str(dati.get("callid") or "")
    if not callid:
        return 0
    riga = repository.ricezione(sessione, CANALE, TIPO_SQUILLO, callid, blocca=True)
    if riga is None:
        repository.aggiungi_ricezione(sessione, CANALE, TIPO_SQUILLO, callid, {"eventi": []})
        riga = repository.ricezione(sessione, CANALE, TIPO_SQUILLO, callid, blocca=True)
    stato = dict(riga.int_ric_dati or {})
    stato["eventi"] = (list(stato.get("eventi") or []) + [dati])[-MAX_EVENTI_SALVATI:]
    squillano = set(stato.get("squillano") or [])
    for membro in dati.get("members") or []:
        for chiave, valori in membro.items():
            valori = valori or {}
            stato_membro = str(valori.get("memberstatus") or "").upper()
            if chiave == "inbound":
                stato["direzione"] = Direzione.ENTRATA.value
                stato["numero"] = normalizza(valori.get("from"))
                if stato_membro == STATO_FINE:
                    stato["finita"] = True
            elif chiave == "outbound":
                stato.setdefault("direzione", Direzione.USCITA.value)
                stato.setdefault("numero", normalizza(valori.get("to")))
                if stato_membro == STATO_FINE:
                    stato["finita"] = True
            elif chiave == "ext":
                interno = str(valori.get("number") or "")
                if not interno:
                    continue
                if stato_membro in STATI_SQUILLA:
                    squillano.add(interno)
                else:
                    squillano.discard(interno)
                if stato_membro in STATI_RISPOSTA and not stato.get("risposto"):
                    stato["risposto"] = interno
    stato["squillano"] = sorted(squillano)
    stato.setdefault("inizio", _adesso().isoformat())
    riga.int_ric_dati = stato
    riga.int_ric_stato = "elaborata"  # serve solo alla finestra: niente coda
    riga.int_ric_modificato_il = _adesso()
    sessione.flush()
    return 1


def _ricevi_cdr(sessione: Session, dati: dict) -> int:
    callid = str(dati.get("callid") or "")
    if not callid:
        return 0
    nuova = repository.aggiungi_ricezione(sessione, CANALE, TIPO_CHIAMATA, callid, dati)
    if nuova:
        from app.modules.integrazioni.coda import CODA_DA_ELABORARE

        core.eventi.pubblica(sessione, CODA_DA_ELABORARE, {})
    return 1


def ricevi_trascrizione(sessione: Session, callid: str, testo: str) -> int:
    """Testo di una chiamata in entrata registrata. Lo manda il ponte dopo la fine della chiamata."""
    riga = repository.ricezione(sessione, CANALE, TIPO_CHIAMATA, callid, blocca=True)
    if riga is None:
        raise ErroreCentralino(f"Chiamata {callid} non ancora ricevuta", codice=409)  # il ponte riprova
    if _direzione(riga.int_ric_dati) != Direzione.ENTRATA:
        raise ErroreCentralino("Si trascrivono solo le chiamate in entrata")
    if riga.int_ric_trascrizione is not None or riga.int_ric_trascrizione_cancellata_il is not None:
        return 0  # già ricevuta: il ponte l'ha rimandata
    if not testo.strip():
        return 0
    if riga.int_ric_ricevuto_il and riga.int_ric_ricevuto_il < _adesso() - CONSERVAZIONE_TRASCRIZIONE:
        return 0  # troppo vecchia: si sarebbe già dovuta cancellare
    riga.int_ric_trascrizione = testo.strip()
    if riga.int_ric_ana_con_id is not None:
        _pubblica_trascritta(sessione, riga)
    sessione.flush()
    return 1


def _pubblica_trascritta(sessione: Session, riga: Ricezione) -> None:
    dati = riga.int_ric_dati or {}
    core.eventi.pubblica(
        sessione,
        CHIAMATA_TRASCRITTA,
        {
            "ricezione_id": str(riga.int_ric_id),
            "ana_con_id": str(riga.int_ric_ana_con_id),
            "numero": normalizza(dati.get("callfrom")),
            "data_ora": _data_ora(dati.get("timestart")).isoformat(),
        },
    )


# =====================================================================
# Fine chiamata → Anagrafiche (dalla coda)
# =====================================================================


def _direzione(dati: dict) -> Direzione | None:
    tipo = str((dati or {}).get("type") or "").lower()
    if tipo == "inbound":
        return Direzione.ENTRATA
    if tipo == "outbound":
        return Direzione.USCITA
    return None  # chiamate interne tra colleghi o altro


def _data_ora(valore) -> datetime:
    """Il centralino scrive l'ora locale (es. "2026-12-21 10:15:00")."""
    try:
        return datetime.strptime(str(valore), "%Y-%m-%d %H:%M:%S").replace(tzinfo=FUSO_CENTRALINO).astimezone(UTC)
    except (TypeError, ValueError):
        return _adesso()


def _intero(valore) -> int | None:
    try:
        return max(int(valore), 0)
    except (TypeError, ValueError):
        return None


def utente_di_interno(sessione: Session, numero: str | None) -> uuid.UUID | None:
    if not numero:
        return None
    interno = repository.interno_per_numero(sessione, str(numero))
    return interno.int_itr_cor_ute_id if interno and interno.int_itr_attivo else None


def registra_chiamata(sessione: Session, r: Ricezione) -> None:
    """Passa una chiamata finita ad Anagrafiche (timeline del soggetto o coda "da abbinare")."""
    d = r.int_ric_dati or {}
    direzione = _direzione(d)
    if direzione is None:
        r.int_ric_stato = "scartata"
        return
    entrata = direzione == Direzione.ENTRATA
    numero = normalizza(d.get("callfrom") if entrata else d.get("callto"))
    interno = d.get("callto") if entrata else d.get("callfrom")
    squillo = repository.ricezione(sessione, CANALE, TIPO_SQUILLO, r.int_ric_id_esterno)
    if entrata and squillo is not None and (squillo.int_ric_dati or {}).get("risposto"):
        interno = squillo.int_ric_dati["risposto"]  # col gruppo di chiamata il CDR indica il gruppo
    risposta = str(d.get("status") or "").upper() == "ANSWERED"
    contatto = anagrafiche.registra_contatto(
        sessione,
        NuovoContatto(
            canale=Canale.TELEFONO,
            direzione=direzione,
            data_ora=_data_ora(d.get("timestart")),
            operatore_id=utente_di_interno(sessione, interno),
            mittente=numero,
            durata_sec=_intero(d.get("talkduraction", d.get("talkduration"))),
            esito=ESITO_PERSA if entrata and not risposta else None,
            id_esterno=f"yeastar:{r.int_ric_id_esterno}",
        ),
    )
    r.int_ric_ana_con_id = contatto.id
    r.int_ric_stato = "elaborata"
    if r.int_ric_trascrizione is not None:
        _pubblica_trascritta(sessione, r)


# =====================================================================
# Trascrizioni: lettura per Agenti IA e cancellazione
# =====================================================================


def trascrizione(sessione: Session, ricezione_id: uuid.UUID) -> str | None:
    r = repository.ricezione_per_id(sessione, ricezione_id)
    return r.int_ric_trascrizione if r is not None else None


def cancella_trascrizione(sessione: Session, ricezione_id: uuid.UUID) -> bool:
    """Svuota il testo (resta la riga della chiamata). Restituisce True se c'era un testo."""
    r = repository.ricezione_per_id(sessione, ricezione_id)
    if r is None or r.int_ric_trascrizione is None:
        return False
    r.int_ric_trascrizione = None
    r.int_ric_trascrizione_cancellata_il = _adesso()
    sessione.flush()
    return True


def cancella_trascrizioni_scadute(sessione: Session, adesso: datetime | None = None) -> int:
    """Lavoro a orario: svuota i testi delle chiamate più vecchie di 3 giorni."""
    adesso = adesso or _adesso()
    righe = repository.trascrizioni_scadute(sessione, adesso - CONSERVAZIONE_TRASCRIZIONE)
    for r in righe:
        r.int_ric_trascrizione = None
        r.int_ric_trascrizione_cancellata_il = adesso
    sessione.flush()
    return len(righe)


# =====================================================================
# Finestra delle chiamate in arrivo
# =====================================================================


def chiamate_in_arrivo(sessione: Session, utente_id: uuid.UUID) -> list[dict]:
    """Chiamate in entrata da mostrare all'utente: a tutti mentre squilla, poi solo a chi risponde."""
    miei = {i.int_itr_numero for i in repository.interni_di(sessione, utente_id) if i.int_itr_avvisi}
    if not miei:
        return []
    adesso = _adesso()
    risultato = []
    for r in repository.ricezioni_dal(sessione, CANALE, TIPO_SQUILLO, adesso - FINESTRA_NOTA):
        s = r.int_ric_dati or {}
        if s.get("direzione") != Direzione.ENTRATA.value:
            continue
        risposto = s.get("risposto")
        finita = bool(s.get("finita"))
        if risposto:
            if risposto not in miei:
                continue
            stato = "finita" if finita else "in_corso"
        else:
            recente = r.int_ric_modificato_il >= adesso - FINESTRA_SQUILLO
            if finita or not recente or not (set(s.get("squillano") or []) & miei):
                continue
            stato = "squilla"
        numero = s.get("numero")
        soggetto = anagrafiche.trova_soggetto_da_telefono(sessione, numero) if numero else None
        chiamata = repository.ricezione(sessione, CANALE, TIPO_CHIAMATA, r.int_ric_id_esterno)
        risultato.append(
            {
                "callid": r.int_ric_id_esterno,
                "numero": numero,
                "stato": stato,
                "interno": risposto,
                "inizio": s.get("inizio"),
                "soggetto_id": soggetto.id if soggetto else None,
                "soggetto_nome": soggetto.denominazione if soggetto else None,
                "contatto_id": chiamata.int_ric_ana_con_id if chiamata else None,
            }
        )
    return risultato


# =====================================================================
# Chiama dal CRM
# =====================================================================


def richiedi_chiamata(sessione: Session, utente_id: uuid.UUID, numero: str) -> Invio:
    interni = repository.interni_di(sessione, utente_id)
    if not interni:
        raise ErroreCentralino("Nessun interno telefonico abbinato al tuo utente", codice=409)
    destinatario = normalizza(numero)
    if not destinatario or not any(c.isdigit() for c in destinatario):
        raise ErroreCentralino("Numero non valido")
    invio = Invio(
        int_inv_canale=CANALE_CHIAMA,
        int_inv_destinatario=destinatario,
        int_inv_modello_parametri={"interno": interni[0].int_itr_numero},
        int_inv_modulo_origine="integrazioni",
        int_inv_chiave_idempotenza=str(uuid.uuid4()),
        int_inv_stato="in_coda",
        int_inv_tentativi=0,
        int_inv_creato_da=utente_id,
        int_inv_modificato_da=utente_id,
    )
    sessione.add(invio)
    sessione.flush()
    return invio


def richieste_per_il_ponte(sessione: Session) -> list[dict]:
    """Le richieste "chiama" nuove. Quelle più vecchie di un minuto scadono: nessuno aspetta più."""
    adesso = _adesso()
    da_fare = []
    for invio in repository.richieste_chiama(sessione):
        invio.int_inv_tentativi += 1
        if invio.int_inv_creato_il < adesso - SCADENZA_RICHIESTA_CHIAMA:
            invio.int_inv_stato = "errore"
            invio.int_inv_errore = "Richiesta scaduta: il ponte non l'ha presa in tempo"
            continue
        invio.int_inv_stato = "inviato"  # preso dal ponte: non si ripete
        invio.int_inv_inviato_il = adesso
        da_fare.append(
            {
                "id": str(invio.int_inv_id),
                "interno": (invio.int_inv_modello_parametri or {}).get("interno"),
                "numero": invio.int_inv_destinatario,
            }
        )
    sessione.flush()
    return da_fare


def esito_richiesta(sessione: Session, invio_id: uuid.UUID, riuscita: bool, errore: str | None) -> None:
    invio = repository.invio(sessione, invio_id)
    if invio is None or invio.int_inv_canale != CANALE_CHIAMA:
        raise ErroreCentralino("Richiesta non trovata", codice=404)
    if not riuscita:
        invio.int_inv_stato = "errore"
        invio.int_inv_errore = (errore or "chiamata non partita")[:2000]
    sessione.flush()


# =====================================================================
# Interni (pagina dell'Amministratore)
# =====================================================================


def salva_interno(
    sessione: Session,
    dati: dict,
    autore_id: uuid.UUID,
    interno_id: uuid.UUID | None = None,
) -> Interno:
    if interno_id is None:
        numero = str(dati.get("numero") or "").strip()
        if not numero:
            raise ErroreCentralino("Numero dell'interno obbligatorio")
        if repository.interno_per_numero(sessione, numero):
            raise ErroreCentralino(f"L'interno {numero} esiste già", codice=409)
        interno = Interno(int_itr_numero=numero, int_itr_avvisi=True, int_itr_attivo=True, int_itr_creato_da=autore_id)
        sessione.add(interno)
    else:
        interno = repository.interno(sessione, interno_id)
        if interno is None:
            raise ErroreCentralino("Interno non trovato", codice=404)
    if "utente_id" in dati:
        utente_id = dati["utente_id"]
        if utente_id is not None and core.get_utente(sessione, utente_id) is None:
            raise ErroreCentralino("Utente non trovato", codice=404)
        interno.int_itr_cor_ute_id = utente_id
    for campo, colonna in (("descrizione", "int_itr_descrizione"), ("avvisi", "int_itr_avvisi"), ("attivo", "int_itr_attivo")):
        if campo in dati and dati[campo] is not None:
            setattr(interno, colonna, dati[campo])
    interno.int_itr_modificato_da = autore_id
    sessione.flush()
    return interno
