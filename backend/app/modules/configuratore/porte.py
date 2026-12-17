"""Porte del listino Tomellini (specifica 03, Allegato T): com'è fatta la porta si legge dal nome della voce.

Funzioni pure, senza database. Esempi: "Porta interna lavorata scorrevole 2 ante A RIDOSSO",
"Porta interna REI 60 1 anta con oblò", "Portoncino blindato 1 anta CON VETRO LISCIA".
"""

import re
from dataclasses import dataclass

# Gruppi del listino con le porte (Allegato T, T.1).
GRUPPI_PORTE = frozenset({"TOM_PORTE_INT_NEW", "TOM_PORTE_BLIND_NEW", "TOM_PORTE_REI"})

BATTENTE = "battente"
SCOMPARSA = "scorrevole_scomparsa"
RIDOSSO = "scorrevole_ridosso"
LIBRO = "libro"
SOFFIETTO = "soffietto"
ROTOTRASLANTE = "rototraslante"


@dataclass(frozen=True)
class Porta:
    ante: int  # 1 o 2
    tipo: str  # BATTENTE, SCOMPARSA, RIDOSSO, LIBRO, SOFFIETTO, ROTOTRASLANTE
    lavorata: bool = False  # pannello con due riquadri (bugne); altrimenti liscio
    vetro: bool = False
    oblo: bool = False
    blindata: bool = False
    sigla: str | None = None  # "REI 60", "REI 120", "Multiuso"

    @property
    def scorrevole(self) -> bool:
        return self.tipo in (SCOMPARSA, RIDOSSO)


def leggi_porta(nome: str | None) -> Porta | None:
    """Porta descritta dal nome della voce; None se la voce non è una porta (battiscopa, serrature...)."""
    n = (nome or "").upper()
    if not re.search(r"\b(PORTA|PORTONCINO|PORTONE)\b", n):
        return None
    ante = 2 if re.search(r"\b2\s*ANTE\b", n) else 1
    if "SOFFIETTO" in n:
        tipo = SOFFIETTO
    elif "LIBRO" in n:
        tipo = LIBRO
    elif "ROTOTRASLANTE" in n:
        tipo = ROTOTRASLANTE
    elif "SCORR" in n:
        # Il portone scorre lungo il muro; le porte senza "a ridosso" sono a scomparsa (Mattia, 17/12/2026).
        tipo = RIDOSSO if ("RIDOSSO" in n or "PORTONE" in n) else SCOMPARSA
    else:
        tipo = BATTENTE
    rei = re.search(r"\bREI\s*(\d+)", n)
    sigla = f"REI {rei.group(1)}" if rei else ("Multiuso" if "MULTIUSO" in n else None)
    return Porta(
        ante=ante,
        tipo=tipo,
        lavorata="LAVORAT" in n,
        vetro=("CON VETRO" in n) and "NO VETRO" not in n,
        oblo="OBL" in n,
        blindata="BLIND" in n,
        sigla=sigla,
    )
