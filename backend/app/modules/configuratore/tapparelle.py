"""Tapparelle del listino Tomellini (specifica 03, Allegato Z): com'è fatta si legge dal nome della voce.

Funzioni pure, senza database. Nel gruppo "Tapparelle in alluminio e pvc" ci sono i teli (si disegnano),
per esempio "Tapparella in pvc verticale apribile + 150 mm H", e gli accessori (guide, kit, motori), che non
hanno disegno. Lo stesso nome vale per la voce da sola e per la variante "Tapparelle" dei serramenti.
"""

from collections.abc import Iterable
from dataclasses import dataclass

GRUPPO_TAPPARELLE = "TOM_TAPPARELLE"  # categoria degli articoli e codice dell'opzione nei serramenti
LATO_COMANDO_PROPOSTO = "destra"  # vista dall'interno (Mattia, 18/12/2026)
COLORE_TELO_PROPOSTO = "#D5D5D5"  # grigio chiaro se non si sceglie il colore della tapparella


@dataclass(frozen=True)
class Tapparella:
    tipo: str  # "pvc", "alluminio", "blindata", "acciaio"
    passo_mm: int  # altezza della stecca, solo per il disegno


PASSI_MM = {"pvc": 55, "alluminio": 55, "blindata": 40, "acciaio": 80}


def leggi_tapparella(nome: str | None) -> Tapparella | None:
    """Telo descritto dal nome; None per gli accessori (guide, kit, motori) e per gli altri articoli."""
    n = (nome or "").strip().upper()
    if not n.startswith("TAPPARELLA"):
        return None
    if "BLIND" in n or "SECURE" in n:
        tipo = "blindata"
    elif "ELEPHANT" in n or "ACCIAIO" in n:
        tipo = "acciaio"
    elif "ALLUMINIO" in n:
        tipo = "alluminio"
    else:
        tipo = "pvc"
    return Tapparella(tipo=tipo, passo_mm=PASSI_MM[tipo])


def teli(nomi: Iterable[str | None]) -> list[Tapparella]:
    """I teli tra i nomi delle varianti scelte, nell'ordine dato."""
    return [t for t in (leggi_tapparella(n) for n in nomi) if t is not None]


def motorizzata(nomi: Iterable[str | None]) -> bool:
    """Vero se tra le varianti scelte c'è un motore o un kit di motorizzazione."""
    return any("MOTOR" in (n or "").upper() for n in nomi)
