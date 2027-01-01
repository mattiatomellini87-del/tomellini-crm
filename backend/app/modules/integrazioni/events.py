"""Eventi del modulo Integrazioni (PUBBLICO).

Integrazioni pubblica gli eventi del Core (es. core.messaggio_aggiornato, specifica 07 §7).
Evento interno (lo ascolta solo Integrazioni):
- CODA_DA_ELABORARE: {} — è arrivato o va inviato qualcosa: si elabora la coda in sottofondo.

All'avvio (l'app importa events.py) registra nel Core le proprie implementazioni:
- core.anteprima_documenti: pagine di PDF come immagini (sempre, non serve nessuna chiave);
- core.modello_ia: Claude di Anthropic, solo se su Railway c'è la variabile INT_IA_CHIAVE;
- core.mappe: Geoapify, solo se su Railway c'è INT_MAPPE_CHIAVE;
- core.messaggi: WhatsApp se su Railway ci sono INT_WA_TOKEN e INT_WA_NUMERO_ID; email se ci sono
  INT_EMAIL_IMAP_HOST, INT_EMAIL_UTENTE, INT_EMAIL_PASSWORD (lettura) e INT_EMAIL_BREVO_CHIAVE o
  INT_EMAIL_SMTP_HOST (invio).
La coda si elabora a ogni nuovo arrivo o invio e comunque ogni ora (lavori a orario del Core).
La casella email si controlla ogni 2 minuti, in sottofondo; se utente o password sono rifiutati i controlli
si fermano fino al riavvio (che Railway fa quando cambiano le variabili).

Evento pubblico:
- RICHIESTA_SITO_RICEVUTA: {ricezione_id, contatto_id, soggetto_id, nome, cognome, ditta, email, telefono,
  comune, provincia, cap, indirizzo, prodotto, messaggio} (solo i campi presenti) — è arrivata una
  richiesta dal modulo "Richiedi preventivo" del sito.
"""

import logging
import os
import threading

from sqlalchemy.orm import Session

from app.core import service as core
from app.core.config import impostazioni
from app.modules.integrazioni import coda
from app.modules.integrazioni.coda import CODA_DA_ELABORARE
from app.modules.integrazioni.email import INTERVALLO_CONTROLLO, RICHIESTA_SITO_RICEVUTA, ConfigurazioneEmail, Posta
from app.modules.integrazioni.mappe import MappeGeoapify
from app.modules.integrazioni.pdf import AnteprimaPdf
from app.modules.integrazioni.whatsapp import ClientWhatsApp, ConfigurazioneWhatsApp

__all__ = ["CODA_DA_ELABORARE", "RICHIESTA_SITO_RICEVUTA"]

log = logging.getLogger("crm.integrazioni.posta")


def _elabora_coda(sessione: Session, _dati: dict | None = None) -> None:
    coda.elabora_coda(sessione)


core.registra_anteprima_documenti(AnteprimaPdf())

if os.environ.get("INT_IA_CHIAVE"):
    from app.modules.integrazioni.modello_ia import ModelloClaude

    core.registra_modello_ia(ModelloClaude.da_ambiente())

_mappe = MappeGeoapify.da_ambiente()
if _mappe is not None:
    core.registra_mappe(_mappe)

_configurazione_wa = ConfigurazioneWhatsApp.da_ambiente()
if _configurazione_wa is not None:
    coda.imposta_client(ClientWhatsApp(_configurazione_wa))

_configurazione_email = ConfigurazioneEmail.da_ambiente()
if _configurazione_email is not None:
    coda.imposta_posta(Posta.da_configurazione(_configurazione_email))

if _configurazione_wa is not None or _configurazione_email is not None:
    core.registra_messaggi(coda.MessaggiIntegrazioni())


def _controlla_posta_sempre(stop: threading.Event) -> None:
    while not stop.wait(INTERVALLO_CONTROLLO.total_seconds()):
        try:
            coda.controlla_posta()
        except Exception as errore:  # noqa: BLE001 - si riprova al giro dopo
            log.warning("Posta: controllo della casella non riuscito (%s: %s)", type(errore).__name__, errore)
            if getattr(errore, "accesso_rifiutato", False):
                log.warning("Posta: controlli fermati per non bloccare la casella. Correggi utente o password su Railway.")
                return


_stop_posta = threading.Event()
if _configurazione_email is not None and impostazioni().elabora_eventi:
    threading.Thread(target=_controlla_posta_sempre, args=(_stop_posta,), daemon=True, name="posta").start()

core.eventi.ascolta(CODA_DA_ELABORARE, _elabora_coda)
for _ora in range(24):
    core.lavori.pianifica(f"integrazioni.coda_{_ora:02d}", f"{_ora:02d}:00", _elabora_coda)
