"""Testi fissi della Prima risposta (specifica 08, §4.6), approvati da Mattia il 31/12/2026.

Sono gli unici messaggi che partono da soli. Prima di cambiarne uno serve il suo ok.
Regole: Lei, firma dello staff, mai telefonate, mai prezzi, mai detrazioni.
"""

from app.core.schemas import SceltaMessaggio
from app.modules.agenti_ia.informazioni_azienda import ORARI
from app.modules.agenti_ia.schemas import Lavoro

FIRMA = "Lo staff di Tomellini Corporation"
CASA_O_AZIENDA = "È per casa sua o per un'azienda?"

# Elenco sotto al saluto: il cliente può scegliere il lavoro invece di scriverlo.
LAVORI = [
    SceltaMessaggio(titolo="Finestre e porte"),
    SceltaMessaggio(titolo="Ringhiere e cancelli", descrizione="Anche recinzioni"),
    SceltaMessaggio(titolo="Inferriate"),
    SceltaMessaggio(titolo="Scuri e persiane"),
    SceltaMessaggio(titolo="Altro"),
]

DOMANDE = {
    Lavoro.FINESTRE_PORTE: (
        "Quante sono, e quanto misurano in larghezza e altezza? Preferisce alluminio, legno o PVC? "
        "Deve sostituire quelle che ha o è una casa nuova?"
    ),
    Lavoro.RINGHIERE: (
        "Quanti metri sono, e quanto deve essere alta? È per un balcone, una scala o il giardino? "
        "Preferisce ferro, acciaio inox o vetro?"
    ),
    Lavoro.INFERRIATE: "Quante sono, e quanto misurano in larghezza e altezza? Le vuole fisse o apribili?",
    Lavoro.SCURI: (
        "Per quante finestre, e quanto misurano in larghezza e altezza? Preferisce legno, alluminio o PVC? "
        "Ci sono già quelli vecchi da togliere?"
    ),
    Lavoro.ALTRO: "Ci racconta in due righe cosa le serve?",
}
FINE_DOMANDE = (
    "Vanno bene anche misure approssimative. Ci dica in che comune è il lavoro e, se può, ci mandi qui qualche foto."
)


def _con_nome(parola: str, nome: str | None) -> str:
    return f"{parola} {nome}" if nome else parola


def _presentazione(nome: str | None) -> str:
    return (
        f"{_con_nome('Buongiorno', nome)}, siamo lo staff di Tomellini Corporation. Grazie per averci scritto!\n\n"
        "Dal 1981 produciamo e montiamo a Verona, con tre squadre di montaggio."
    )


def saluto(nome: str | None) -> str:
    return f"{_presentazione(nome)}\n\n{CASA_O_AZIENDA} E per quale lavoro le serve un preventivo?"


def domande(lavoro: Lavoro, nome: str | None, *, con_saluto: bool, chiedi_cliente: bool) -> str:
    parti = [_presentazione(nome)] if con_saluto else []
    parti.append(f"{CASA_O_AZIENDA} {DOMANDE[lavoro]}" if chiedi_cliente else DOMANDE[lavoro])
    return "\n\n".join([*parti, FINE_DOMANDE, FIRMA])


def misure(nome: str | None) -> str:
    return (
        f"{_con_nome('Grazie', nome)}. Per preparare il preventivo ci mancano le misure: ci scrive larghezza e altezza, "
        f"anche approssimative? Va bene anche una foto con il metro.\n\n{FIRMA}"
    )


def grazie(nome: str | None) -> str:
    return (
        f"{_con_nome('Grazie', nome)}, abbiamo ricevuto le sue indicazioni. Le prepariamo il preventivo e lo riceverà qui.\n\n"
        f"Se vuole vedere i materiali dal vivo, siamo in Via dei Castagni 23 a Verona, {ORARI[0].replace('venerdì ', 'venerdì, ')}."
        f"\n\n{FIRMA}"
    )
