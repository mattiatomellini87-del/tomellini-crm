"""Eventi del modulo Commesse (PUBBLICO).

Gli altri moduli si iscrivono con `app.core.service.eventi.ascolta(NOME, funzione)`.
Dati di ogni evento (gli id arrivano come testo):
- COMMESSA_CREATA: {"com_com_id", "numero", "pre_pre_id", "pre_ver_id", "ana_sog_id"}
- COMMESSA_STATO_CAMBIATO: {"com_com_id", "prima", "dopo"}
- COMMESSA_CHIUSA: {"com_com_id", "pre_pre_id", "ana_sog_id", "data_chiusura"}
- COMMESSA_PRONTA: {"com_com_id", "ana_sog_id", "pronta_il"}

In fondo al file il modulo si iscrive agli eventi degli altri moduli (l'app importa events.py all'avvio).
"""

COMMESSA_CREATA = "commesse.commessa_creata"
COMMESSA_STATO_CAMBIATO = "commesse.commessa_stato_cambiato"
COMMESSA_CHIUSA = "commesse.commessa_chiusa"
COMMESSA_PRONTA = "commesse.commessa_pronta"

from app.modules.commesse import (  # noqa: E402
    ascoltatori,  # noqa: F401  (iscrizione agli eventi)
)
