"""Eventi pubblicati dal modulo Preventivi (PUBBLICO, specifica 04, sezione 7).

Gli altri moduli si iscrivono con `app.core.service.eventi.ascolta(NOME, funzione)`.
Dati di ogni evento (gli id arrivano come testo):
- PREVENTIVO_CREATO: {"preventivo_id", "soggetto_id", "agente_id", "variante_di_id"}
- PREVENTIVO_INVIATO: {"preventivo_id", "versione_id", "canali", "totale"} (importi come testo, es. "1220.00")
- PREVENTIVO_FIRMATO: {"preventivo_id", "versione_id", "soggetto_id", "agente_id", "variante_di_id",
  "metodo" (anche "conferma_ufficio" dal 28/12/2026), "totale_imponibile", "totale", "documento_id", "titolo" (oggetto),
  "indirizzo_id" (indirizzo dei lavori)}
- PREVENTIVO_RIFIUTATO: {"preventivo_id", "versione_id", "motivo"}
- PREVENTIVO_SCADUTO: {"preventivo_id", "versione_id"}

In fondo al file il modulo si iscrive agli eventi del Core e registra il lavoro notturno
(l'app importa events.py all'avvio).
"""

PREVENTIVO_CREATO = "preventivi.preventivo_creato"
PREVENTIVO_INVIATO = "preventivi.preventivo_inviato"
PREVENTIVO_FIRMATO = "preventivi.preventivo_firmato"
PREVENTIVO_RIFIUTATO = "preventivi.preventivo_rifiutato"
PREVENTIVO_SCADUTO = "preventivi.preventivo_scaduto"

from app.modules.preventivi import (  # noqa: E402
    ascoltatori,  # noqa: F401  (iscrizione agli eventi e lavoro notturno)
)
