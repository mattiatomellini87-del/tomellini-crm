"""Eventi di altri moduli ascoltati da Anagrafiche.

Si importa da events.py, che app/main.py carica all'avvio. Anagrafiche non importa gli altri moduli
(CLAUDE.md, sezione 4.5): gli eventi si ascoltano per nome e i dati arrivano tutti dentro l'evento.
Gli ascoltatori sono idempotenti, perché lo stesso evento può arrivare più di una volta.
"""

from sqlalchemy.orm import Session

from app.core.service import documenti, eventi, lavori
from app.modules.anagrafiche import events, service

# Eventi pubblicati dal modulo Cantieri (nomi e dati concordati il 26/12/2026).
# cantiere_aperto / cantiere_chiuso: {"cantiere_id", "soggetto_id", "codice", "nome", "indirizzo", "data_ora", "data", ...}
# foto_salvata: {"documento_id", "soggetto_id", "cantiere_id", "codice", "fase", "tipo", "scattata_il", ...}
CANTIERE_APERTO = "cantieri.cantiere_aperto"
CANTIERE_CHIUSO = "cantieri.cantiere_chiuso"
FOTO_SALVATA = "cantieri.foto_salvata"
# Evento di Commesse: {"com_com_id", "numero", "pre_pre_id", "pre_ver_id", "ana_sog_id"}
COMMESSA_CREATA = "commesse.commessa_creata"


def cantiere_aperto(sessione: Session, dati: dict) -> None:
    service.registra_cantiere(sessione, dati, chiuso=False)


def cantiere_chiuso(sessione: Session, dati: dict) -> None:
    service.registra_cantiere(sessione, dati, chiuso=True)


def foto_salvata(sessione: Session, dati: dict) -> None:
    service.collega_foto_cantiere(sessione, dati)


def commessa_creata(sessione: Session, dati: dict) -> None:
    service.segna_cliente(sessione, service._uuid(dati.get("ana_sog_id")))


eventi.ascolta(COMMESSA_CREATA, commessa_creata)
eventi.ascolta(CANTIERE_APERTO, cantiere_aperto)
eventi.ascolta(CANTIERE_CHIUSO, cantiere_chiuso)
eventi.ascolta(FOTO_SALVATA, foto_salvata)

# Quali file il ruolo Cantiere può aprire dal Core: solo le foto dei soggetti (decisione del 18/12/2026).
# La funzione del Core arriva con la sua PR 153: finché non c'è, non si registra niente.
if hasattr(documenti, "registra_visibile_ai_tecnici"):
    # Lambda: qui service può essere ancora a metà caricamento (service → events → ascoltatori).
    documenti.registra_visibile_ai_tecnici("anagrafiche", lambda sessione, d: service.visibile_ai_tecnici(sessione, d))


# Posizione degli indirizzi sulla mappa (spec 01 §5.7): in sottofondo dopo il salvataggio e di notte.
LAVORO_POSIZIONI = "anagrafiche.posizioni_mancanti"
ORARIO_POSIZIONI = "02:30"


def indirizzo_da_cercare(sessione: Session, dati: dict) -> None:
    service.cerca_posizione(sessione, service._uuid(dati.get("indirizzo_id")))


def posizioni_mancanti(sessione: Session) -> None:
    service.cerca_posizioni_mancanti(sessione)


eventi.ascolta(events.INDIRIZZO_DA_CERCARE, indirizzo_da_cercare)
lavori.pianifica(LAVORO_POSIZIONI, ORARIO_POSIZIONI, posizioni_mancanti)
