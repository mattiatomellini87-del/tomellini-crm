"""Eventi del modulo Integrazioni (PUBBLICO).

Integrazioni pubblica gli eventi del Core (es. core.messaggio_aggiornato, specifica 07 §7).
Evento interno (lo ascolta solo Integrazioni):
- CODA_DA_ELABORARE: {} — è arrivato o va inviato qualcosa: si elabora la coda in sottofondo.
Evento pubblicato per Agenti IA (specifica 07, §4.2 e §7):
- CHIAMATA_TRASCRITTA ("integrazioni.chiamata_trascritta"): {ricezione_id, ana_con_id, numero, data_ora},
  SENZA il testo. Il testo si legge con service.trascrizione e si svuota con service.cancella_trascrizione.

All'avvio (l'app importa events.py) registra nel Core le proprie implementazioni:
- core.anteprima_documenti: pagine di PDF come immagini (sempre, non serve nessuna chiave);
- core.modello_ia: Claude di Anthropic, solo se su Railway c'è la variabile INT_IA_CHIAVE;
- core.messaggi: WhatsApp, solo se su Railway ci sono INT_WA_TOKEN e INT_WA_NUMERO_ID.
La coda si elabora a ogni nuovo arrivo o invio e comunque ogni ora (lavori a orario del Core);
ogni ora si svuotano anche i testi trascritti delle chiamate più vecchie di 3 giorni.
"""

import os

from sqlalchemy.orm import Session

from app.core import service as core
from app.modules.integrazioni import centralino, coda
from app.modules.integrazioni.centralino import CHIAMATA_TRASCRITTA
from app.modules.integrazioni.coda import CODA_DA_ELABORARE
from app.modules.integrazioni.pdf import AnteprimaPdf
from app.modules.integrazioni.whatsapp import ClientWhatsApp, ConfigurazioneWhatsApp

__all__ = ["CHIAMATA_TRASCRITTA", "CODA_DA_ELABORARE"]


def _elabora_coda(sessione: Session, _dati: dict | None = None) -> None:
    coda.elabora_coda(sessione)


def _lavoro_orario(sessione: Session) -> None:
    coda.elabora_coda(sessione)
    centralino.cancella_trascrizioni_scadute(sessione)


core.registra_anteprima_documenti(AnteprimaPdf())

if os.environ.get("INT_IA_CHIAVE"):
    from app.modules.integrazioni.modello_ia import ModelloClaude

    core.registra_modello_ia(ModelloClaude.da_ambiente())

_configurazione_wa = ConfigurazioneWhatsApp.da_ambiente()
if _configurazione_wa is not None:
    coda.imposta_client(ClientWhatsApp(_configurazione_wa))
    core.registra_messaggi(coda.MessaggiIntegrazioni())

core.eventi.ascolta(CODA_DA_ELABORARE, _elabora_coda)
for _ora in range(24):
    core.lavori.pianifica(f"integrazioni.coda_{_ora:02d}", f"{_ora:02d}:00", _lavoro_orario)
