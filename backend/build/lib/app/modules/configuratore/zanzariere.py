"""Zanzariere del listino Tomellini (specifica 03, Allegato Y): com'è fatta si legge dal nome della voce.

Funzioni pure, senza database. Voci del listino (gruppo Zanzariere): verticale apribile, orizzontale apribile
(anche ECOBONUS), verticale motorizzata (anche grandi dimensioni) e fissa. Lo stesso nome vale per la voce da
sola e per la variante "Zanzariere" dei serramenti.
"""

from dataclasses import dataclass

GRUPPO_ZANZARIERE = "TOM_ZANZARIERE_NEW"  # categoria degli articoli e codice dell'opzione nei serramenti
LARGHEZZA_DUE_ANTE_MM = 1600  # orizzontali: oltre questa larghezza si propongono 2 ante (Allegato Y, Y.4)
VERTICALE, ORIZZONTALE, FISSA = "verticale", "orizzontale", "fissa"


@dataclass(frozen=True)
class Zanzariera:
    tipo: str  # VERTICALE, ORIZZONTALE o FISSA
    motorizzata: bool = False

    @property
    def con_ante(self) -> bool:
        """Solo le orizzontali hanno scelte: 1 o 2 ante e lato del cassonetto."""
        return self.tipo == ORIZZONTALE


def leggi_zanzariera(nome: str | None) -> Zanzariera | None:
    n = (nome or "").upper()
    if "ZANZAR" not in n:
        return None
    if "FISS" in n:
        return Zanzariera(FISSA)
    if "ORIZZONT" in n:  # non "ORIZZ": c'è anche in "motORIZZata"
        return Zanzariera(ORIZZONTALE)
    return Zanzariera(VERTICALE, motorizzata="MOTORIZZ" in n)


def ante_proposte(larghezza_mm: int) -> int:
    return 2 if larghezza_mm > LARGHEZZA_DUE_ANTE_MM else 1
