"""Eventi pubblicati dal modulo Anagrafiche (PUBBLICO).

Gli altri moduli si iscrivono con `app.core.service.eventi.ascolta(NOME, funzione)`.
Dati di ogni evento:
- SOGGETTO_CREATO, SOGGETTO_MODIFICATO: {"soggetto_id"}
- CONTATTO_REGISTRATO: {"contatto_id", "soggetto_id" (o None se da abbinare), "canale", "direzione"}
- APPUNTAMENTO_FISSATO: {"contatto_id", "soggetto_id", "appuntamento_id"}
"""

SOGGETTO_CREATO = "anagrafiche.soggetto_creato"
SOGGETTO_MODIFICATO = "anagrafiche.soggetto_modificato"
CONTATTO_REGISTRATO = "anagrafiche.contatto_registrato"
APPUNTAMENTO_FISSATO = "anagrafiche.appuntamento_fissato"
