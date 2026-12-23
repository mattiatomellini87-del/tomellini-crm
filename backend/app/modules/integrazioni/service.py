"""Funzioni pubbliche del modulo Integrazioni (PUBBLICO).

Nessun modulo di business importa Integrazioni (CLAUDE.md §4.5): queste funzioni servono solo ad
Agenti IA, che può usare i `service` di tutti i moduli (specifica 07, §4.2 e §6).
"""

import uuid

from sqlalchemy.orm import Session

from app.modules.integrazioni import centralino


def trascrizione(sessione: Session, ricezione_id: uuid.UUID) -> str | None:
    """Testo trascritto di una chiamata in entrata (evento integrazioni.chiamata_trascritta).

    None se non c'è o è già stato cancellato. Il testo non va salvato né mostrato a nessun utente.
    """
    return centralino.trascrizione(sessione, ricezione_id)


def cancella_trascrizione(sessione: Session, ricezione_id: uuid.UUID) -> bool:
    """Da chiamare quando tutte le proposte nate dalla chiamata sono confermate o scartate."""
    return centralino.cancella_trascrizione(sessione, ricezione_id)
