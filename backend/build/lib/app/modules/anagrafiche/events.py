"""Eventi pubblicati dal modulo Anagrafiche (PUBBLICO).

Gli altri moduli si iscrivono con `app.core.service.eventi.ascolta(NOME, funzione)`.
Dati di ogni evento:
- SOGGETTO_CREATO: {"soggetto_id"}
- SOGGETTO_MODIFICATO: {"soggetto_id", "campi": elenco dei campi cambiati}
- EMAIL_MODIFICATA: {"soggetto_id", "recapito_id", "prima" (None se l'email è nuova), "dopo"}
- TELEFONO_MODIFICATO: {"soggetto_id", "recapito_id", "prima" (None se il numero è nuovo), "dopo"}
- SOGGETTO_VERIFICATO: {"soggetto_id"}
- CONTATTO_REGISTRATO: {"contatto_id", "soggetto_id" (o None se da abbinare), "canale", "direzione"}
- APPUNTAMENTO_FISSATO: {"contatto_id", "soggetto_id", "appuntamento_id"}
- INDIRIZZO_DA_CERCARE: {"indirizzo_id"} (lo ascolta Anagrafiche stessa)
"""

SOGGETTO_CREATO = "anagrafiche.soggetto_creato"
SOGGETTO_MODIFICATO = "anagrafiche.soggetto_modificato"
EMAIL_MODIFICATA = "anagrafiche.email_modificata"
TELEFONO_MODIFICATO = "anagrafiche.telefono_modificato"
SOGGETTO_VERIFICATO = "anagrafiche.soggetto_verificato"
CONTATTO_REGISTRATO = "anagrafiche.contatto_registrato"
APPUNTAMENTO_FISSATO = "anagrafiche.appuntamento_fissato"
# Interno ad Anagrafiche: un indirizzo nuovo o cambiato da cercare sulla mappa, in sottofondo.
INDIRIZZO_DA_CERCARE = "anagrafiche.indirizzo_da_cercare"

from app.modules.anagrafiche import (  # noqa: E402
    ascoltatori,  # noqa: F401  (iscrizione agli eventi di Cantieri)
)
