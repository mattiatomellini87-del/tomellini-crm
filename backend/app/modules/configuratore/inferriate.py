"""Inferriate del listino Tomellini (specifica 03, Allegato U): com'è fatta si legge dal nome della voce.

Funzioni pure, senza database. Voci del listino: "Inferriata fissa a disegno semplice", "Inferriata apribile a
disegno semplice", "Inferriata apribile a disegno semplice DOPPIO SNODO". Lo stesso nome vale per la voce da
sola (gruppo Inferriate) e per la variante "Inferriate" dei serramenti.
"""

from dataclasses import dataclass

GRUPPO_INFERRIATE = "TOM_INFERRIATE_NEW"  # categoria degli articoli e codice dell'opzione nei serramenti
LARGHEZZA_DUE_ANTE_MM = 1000  # oltre questa larghezza si propongono 2 ante (Allegato U, U.3)


@dataclass(frozen=True)
class Inferriata:
    apribile: bool
    snodo: bool = False  # doppio snodo: ogni anta si piega in due


def leggi_inferriata(nome: str | None) -> Inferriata | None:
    n = (nome or "").upper()
    if "INFERRIAT" not in n:
        return None
    apribile = "APRIBIL" in n
    return Inferriata(apribile=apribile, snodo=apribile and "SNODO" in n)


def ante_proposte(larghezza_mm: int) -> int:
    return 2 if larghezza_mm > LARGHEZZA_DUE_ANTE_MM else 1
