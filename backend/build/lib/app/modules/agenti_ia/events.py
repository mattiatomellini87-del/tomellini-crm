"""Eventi del modulo Agenti IA (PUBBLICO).

Nessun modulo importa agenti_ia: questi nomi servono al Core e alle API.
Dati di ogni evento:
- ESECUZIONE_COMPLETATA: {"esecuzione_id", "agente", "modulo", "riferimento_id", "esito"}
- RICONTROLLO_RICHIESTO (interno): {"agente", "riferimento_id", "origine"} — una scheda da ricontrollare,
  elaborata in sottofondo dal Core (pulsante "rilancia" e ricontrollo una tantum).
- PERCORSO_DA_CONTROLLARE e BOZZA_PREVENTIVO_RICHIESTA (interni): {"percorso_id"} — prima risposta (§4.6).

In fondo al file il modulo si iscrive agli eventi degli altri moduli (l'app importa events.py all'avvio).
"""

ESECUZIONE_COMPLETATA = "agenti_ia.esecuzione_completata"
RICONTROLLO_RICHIESTO = "agenti_ia.ricontrollo_richiesto"
PERCORSO_DA_CONTROLLARE = "agenti_ia.percorso_da_controllare"
BOZZA_PREVENTIVO_RICHIESTA = "agenti_ia.bozza_preventivo_richiesta"

from app.modules.agenti_ia import (
    ascoltatori,  # noqa: F401  (iscrizione agli eventi)
)
