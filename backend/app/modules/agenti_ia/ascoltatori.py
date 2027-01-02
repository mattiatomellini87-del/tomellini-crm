"""Iscrizione degli agenti agli eventi degli altri moduli e lavoro notturno (specifica 08, §9).

Si importa da events.py, che app/main.py carica all'avvio.
Gli ascoltatori ricevono i dati dell'evento in JSON: gli id arrivano come testo.
"""

import uuid

from sqlalchemy.orm import Session

from app.core import service as core
from app.modules.agenti_ia import (
    contatti_automatici,
    data_quality,
    events,
    prima_risposta,
    repository,
)
from app.modules.agenti_ia.schemas import FonteModifica, StatoModifica
from app.modules.anagrafiche import events as anagrafiche_events
from app.modules.anagrafiche import service as anagrafiche

# Campi della scheda che fanno ripartire il controllo (specifica 08, §4.1).
CAMPI_DA_CONTROLLARE = {"partita_iva", "codice_fiscale", "ragione_sociale"}

LAVORO_DATI_NON_OBBLIGATORI = "agenti_ia.dati_non_obbligatori"
ORARIO_DATI_NON_OBBLIGATORI = "03:00"
LAVORO_CATALOGA = "agenti_ia.cataloga_anagrafiche"
ORARIO_CATALOGA = "03:30"


def _id(valore) -> uuid.UUID:
    return valore if isinstance(valore, uuid.UUID) else uuid.UUID(str(valore))


def _scritti_dall_agente(sessione: Session, soggetto_id: uuid.UUID, campi: set[str]) -> bool:
    """True se tutti i `campi` hanno il valore appena compilato dall'ultima esecuzione dell'agente.

    Evita che l'agente riparta sulle modifiche che ha fatto lui stesso (es. ragione sociale da VIES).
    Se l'operatore ha poi cambiato il valore, il controllo riparte.
    """
    ultima = repository.ultima_esecuzione(sessione, data_quality.AGENTE, data_quality.MODULO, soggetto_id)
    if ultima is None:
        return False
    applicate = {
        m.aia_mod_campo: m.aia_mod_valore_nuovo
        for m in repository.modifiche_di(sessione, ultima.aia_ese_id)
        if m.aia_mod_stato == StatoModifica.APPLICATA.value and m.aia_mod_fonte != FonteModifica.IA.value
    }
    scheda = anagrafiche.get_soggetto(sessione, soggetto_id)
    if scheda is None:
        return True
    return all(
        f"ana_sog_{c}" in applicate and applicate[f"ana_sog_{c}"] == getattr(scheda, c) for c in campi
    )


def soggetto_creato(sessione: Session, dati: dict) -> None:
    data_quality.esegui(sessione, _id(dati["soggetto_id"]), anagrafiche_events.SOGGETTO_CREATO)


def soggetto_modificato(sessione: Session, dati: dict) -> None:
    campi = CAMPI_DA_CONTROLLARE.intersection(dati.get("campi") or [])
    if not campi:
        return  # es. solo stato di validazione, note o ruoli: niente da ricontrollare
    soggetto_id = _id(dati["soggetto_id"])
    if _scritti_dall_agente(sessione, soggetto_id, campi):
        return
    data_quality.esegui(sessione, soggetto_id, anagrafiche_events.SOGGETTO_MODIFICATO)


def email_modificata(sessione: Session, dati: dict) -> None:
    data_quality.esegui(sessione, _id(dati["soggetto_id"]), anagrafiche_events.EMAIL_MODIFICATA)


def telefono_modificato(sessione: Session, dati: dict) -> None:
    data_quality.esegui(sessione, _id(dati["soggetto_id"]), anagrafiche_events.TELEFONO_MODIFICATO)


def numero_abbinato(sessione: Session, dati: dict) -> None:
    prima_risposta.numero_abbinato(sessione, dati.get("dopo"), _id(dati["soggetto_id"]))


def contatto_registrato(sessione: Session, dati: dict) -> None:
    contatti_automatici.esegui(sessione, _id(dati["contatto_id"]))


def prima_risposta_contatto(sessione: Session, dati: dict) -> None:
    prima_risposta.contatto_registrato(sessione, _id(dati["contatto_id"]))


def percorso_da_controllare(sessione: Session, dati: dict) -> None:
    prima_risposta.controlla(sessione, _id(dati["percorso_id"]))


def bozza_preventivo_richiesta(sessione: Session, dati: dict) -> None:
    prima_risposta.crea_bozza(sessione, _id(dati["percorso_id"]))


def percorsi_in_ritardo(sessione: Session) -> None:
    prima_risposta.controlla_in_ritardo(sessione)


def ricontrollo_richiesto(sessione: Session, dati: dict) -> None:
    if dati.get("agente") == data_quality.AGENTE:
        data_quality.esegui(sessione, _id(dati["riferimento_id"]), dati.get("origine") or "ricontrollo")
    elif dati.get("agente") == contatti_automatici.AGENTE:
        if dati.get("origine") == contatti_automatici.DA_ABBINARE:
            contatti_automatici.esegui(sessione, _id(dati["riferimento_id"]))
        else:
            contatti_automatici.cataloga(sessione, _id(dati["riferimento_id"]))


def cataloga_anagrafiche(sessione: Session) -> None:
    contatti_automatici.cataloga_esistenti(sessione)


def ricontrolla_dati_non_obbligatori(sessione: Session) -> None:
    from app.modules.agenti_ia import service  # qui e non in alto: service dipende da events, che carica questo file

    service.ricontrolla_dati_non_obbligatori(sessione)


core.eventi.ascolta(anagrafiche_events.SOGGETTO_CREATO, soggetto_creato)
core.eventi.ascolta(anagrafiche_events.SOGGETTO_MODIFICATO, soggetto_modificato)
core.eventi.ascolta(anagrafiche_events.EMAIL_MODIFICATA, email_modificata)
core.eventi.ascolta(anagrafiche_events.TELEFONO_MODIFICATO, telefono_modificato)
core.eventi.ascolta(anagrafiche_events.TELEFONO_MODIFICATO, numero_abbinato)
core.eventi.ascolta(anagrafiche_events.CONTATTO_REGISTRATO, contatto_registrato)
core.eventi.ascolta(anagrafiche_events.CONTATTO_REGISTRATO, prima_risposta_contatto)  # dopo: la scheda può essere appena nata
core.eventi.ascolta(events.PERCORSO_DA_CONTROLLARE, percorso_da_controllare)
core.eventi.ascolta(events.BOZZA_PREVENTIVO_RICHIESTA, bozza_preventivo_richiesta)
core.eventi.ascolta(events.RICONTROLLO_RICHIESTO, ricontrollo_richiesto)
core.lavori.pianifica(LAVORO_DATI_NON_OBBLIGATORI, ORARIO_DATI_NON_OBBLIGATORI, ricontrolla_dati_non_obbligatori)
core.lavori.pianifica(LAVORO_CATALOGA, ORARIO_CATALOGA, cataloga_anagrafiche)
# I lavori del Core sono giornalieri: uno per ogni ora riprende i percorsi rimasti indietro.
for _ora in range(24):
    core.lavori.pianifica(f"agenti_ia.percorsi_{_ora:02d}", f"{_ora:02d}:20", percorsi_in_ritardo)
