"""Parapetti, recinzioni e cancelli del listino Tomellini (specifica 03, Allegato X): com'è fatto si legge dal
nome della voce.

Funzioni pure, senza database. Esempi di voci: "PARAPETTO VETRO 8+8 CON CORRIMANO ACCIAIO INOX E LED",
"Parapetto INCLINATO in FERRO verniciato h1000mm a disegno semplice, corrimano ACCIAIO INOX, montanti FERRO,
traversi ACCIAIO INOX", "Recinzione in acciaio verniciato a disegno semplice", "Cancello pedonale a DUE ANTE in
bacchettato metallico", "Cancello carraio MANUALE in bacchettato metallico".
"""

import re
from dataclasses import dataclass

GRUPPO_PARAPETTI = "TOM_PARAPE_E_RECINZ"

PARAPETTO = "parapetto"
RECINZIONE = "recinzione"
CANCELLO_PEDONALE = "cancello_pedonale"
CANCELLO_CARRAIO = "cancello_carraio"

FERRO = "ferro"
INOX = "inox"
LEGNO = "legno"

ALTEZZA_PARAPETTO_MM = 1000
ALTEZZA_RECINZIONE_MM = 1500
# Misure proposte per un cancello nuovo (Allegato X, X.4): larghezza × altezza.
MISURE_CANCELLO_MM = {CANCELLO_PEDONALE: (1500, 1800), CANCELLO_CARRAIO: (4000, 1800)}


@dataclass(frozen=True)
class Parapetto:
    tipo: str  # parapetto, recinzione, cancello_pedonale, cancello_carraio
    vetro: bool = False
    materiale: str = FERRO  # ferro (verniciato) o inox
    corrimano: str | None = None  # inox, legno, ferro; None = senza (vetro con profilo di protezione)
    led: bool = False
    inclinato: bool = False
    altezza_mm: int = ALTEZZA_PARAPETTO_MM  # altezza proposta

    @property
    def cancello(self) -> bool:
        return self.tipo in (CANCELLO_PEDONALE, CANCELLO_CARRAIO)


def _materiale(testo: str) -> str:
    return INOX if "INOX" in testo else LEGNO if "LEGNO" in testo else FERRO


def leggi_parapetto(nome: str | None) -> Parapetto | None:
    n = " ".join((nome or "").upper().split())
    if "CANCELLO" in n:
        tipo = CANCELLO_CARRAIO if "CARRAIO" in n else CANCELLO_PEDONALE
        return Parapetto(tipo=tipo, altezza_mm=MISURE_CANCELLO_MM[tipo][1])
    if "RECINZION" in n:
        return Parapetto(tipo=RECINZIONE, altezza_mm=ALTEZZA_RECINZIONE_MM)
    if "PARAPETT" not in n:
        return None
    altezza = re.search(r"\bH\s?(\d{3,4})\s?MM", n)
    altezza_mm = int(altezza.group(1)) if altezza else ALTEZZA_PARAPETTO_MM
    if "VETRO" in n:
        corrimano = INOX if "CORRIMANO" in n else None
        return Parapetto(tipo=PARAPETTO, vetro=True, materiale=INOX, corrimano=corrimano, led="LED" in n,
                         altezza_mm=altezza_mm)
    materiale = re.search(r"\bIN (FERRO|ACCIAIO INOX|ACCIAIO)", n)
    corrimano = re.search(r"CORRIMANO (ACCIAIO INOX|ACCIAIO|LEGNO|FERRO)", n)
    return Parapetto(
        tipo=PARAPETTO,
        materiale=_materiale(materiale.group(1)) if materiale else FERRO,
        corrimano=_materiale(corrimano.group(1)) if corrimano else FERRO,
        inclinato="INCLINAT" in n,
        altezza_mm=altezza_mm,
    )
