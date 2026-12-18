"""Persiane del listino Tomellini scelte come variante del serramento (specifica 03, Allegato W).

Funzioni pure, senza database: com'è fatta la persiana si legge dal nome della voce, per esempio
"Persiana porta finestra a 3 ante LIBRO" o "Persiana finestra a 2 ante A LAMELLE APRIBILI E BUGNE".
"""

import re
from dataclasses import dataclass

GRUPPO_PERSIANE = "TOM_PERSIANE_NEW"  # codice dell'opzione "Persiane" nei serramenti


@dataclass(frozen=True)
class Persiana:
    principale: int  # ante disegnate dal lato principale (scelto con "Lato persiana" se diverse dall'altro)
    altro: int  # ante disegnate dall'altro lato
    tipo: str  # "ANTONE", "LAMELLE_FISSE", "LAMELLE_ORIENTABILI" (come disegno.Complementi.scuro_tipo)
    interna: bool = False  # monegina interna: si vede solo dall'interno

    @property
    def con_lato(self) -> bool:
        """Ante diverse sui due lati: si sceglie da che parte stanno quelle in più."""
        return self.principale != self.altro


def leggi_persiana(nome: str | None, ante_finestra: int = 2) -> Persiana | None:
    """Ante per lato e tipo dal nome della voce; None se il nome non è di una persiana.

    1 anta: tutta da un lato; 2 ante: una per lato; 3 ante: due da un lato e una dall'altro.
    A libro ogni anta si piega in due pannelli: 1 anta (anche "e mezza") = 2 pannelli da un lato,
    2 ante = 2 per lato, 3 ante = 2 + 1, 4 ante = 2 per lato. Senza numero: come le ante della finestra.
    """
    n = (nome or "").upper()
    if "PERSIAN" not in n:
        return None
    trovato = re.search(r"(\d)\s+ANT", n)
    numero = int(trovato.group(1)) if trovato else (1 if ante_finestra == 1 else 2)
    if "LIBRO" in n:
        principale, altro = {1: (2, 0), 2: (2, 2), 3: (2, 1)}.get(numero, (2, 2))
    else:
        principale, altro = {1: (1, 0), 2: (1, 1), 3: (2, 1)}.get(numero, (2, 2))
    if "LAMELLE" in n:
        tipo = "LAMELLE_ORIENTABILI" if "APRIBIL" in n or "ORIENTABIL" in n else "LAMELLE_FISSE"
    else:
        tipo = "ANTONE"  # antone, doghe, bugnata, monegina
    return Persiana(principale=principale, altro=altro, tipo=tipo, interna="INTERN" in n)


def pannelli(persiana: Persiana, lato_esterno: str | None, lato_vista: str) -> tuple[int, int]:
    """(ante a sinistra, ante a destra) nel disegno; lato_esterno = lato principale visto dall'esterno."""
    lato = lato_esterno or "sinistra"
    if lato_vista == "interno":
        lato = "destra" if lato == "sinistra" else "sinistra"
    if lato == "sinistra":
        return persiana.principale, persiana.altro
    return persiana.altro, persiana.principale
