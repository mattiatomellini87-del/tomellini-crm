"""Portoni e serrande del listino Tomellini (specifica 03, Allegato AD): com'è fatto si legge dal nome della voce.

Funzioni pure, senza database. Gruppi "Portoni sezionali - basculanti - scorrevoli" e "Serrande", più il
"Portone scorrevole REI 120" del gruppo Porte REI (AD.9). Esempi: "Portone sezionale CON PORTA MOTORIZZATO NO VETRI",
"Basculante MANUALE IN LAMIERA ZINCATA", "Serranda zincata avvolgibile A TUBOLARI motorizzata".
Si vendono solo da soli: nessun portone è variante di un serramento.
"""

import re
from dataclasses import dataclass

GRUPPO_PORTONI = "TOM_PORTONI_NEW"
GRUPPO_SERRANDE = "TOM_SARACINESCE_NEW"
GRUPPI = frozenset({GRUPPO_PORTONI, GRUPPO_SERRANDE})

SEZIONALE = "sezionale"
BASCULANTE = "basculante"
SCORREVOLE = "scorrevole"
RAPIDA = "rapida"
SERRANDA = "serranda"
BATTENTE = "battente"

# Scelte proposte (AD.3 e AD.8, approvate da Mattia il 20/12/2026), viste dall'esterno.
PORTA_PEDONALE_PROPOSTA = "sinistra"
VERSO_SCORREVOLE_PROPOSTO = "sinistra"
LATO_MOTORE_PROPOSTO = "destra"
CERNIERE_PROPOSTE = "sinistra"  # battente a 1 anta
ALTEZZA_SEZIONE_MM = 550  # pannelli del sezionale, solo per il disegno


@dataclass(frozen=True)
class Portone:
    tipo: str  # SEZIONALE, BASCULANTE, SCORREVOLE, RAPIDA, SERRANDA, BATTENTE
    ante: int = 1  # solo battente: 1 o 2
    porta_pedonale: bool = False  # sezionale "CON PORTA"
    motorizzato: bool = False
    finitura: str = "lamiera"  # "lamiera" (greche verticali), "doghe" (coibentato o perlinato), "cieca", "tubolari"
    sigla: str | None = None  # "REI 120"

    @property
    def scelta(self) -> str | None:
        """Cosa si sceglie nel configuratore (AD.3): porta pedonale, verso di scorrimento, lato motore, battente."""
        if self.tipo == SEZIONALE and self.porta_pedonale:
            return "porta_pedonale"
        return {SCORREVOLE: "verso", RAPIDA: "lato_motore", BATTENTE: "battente"}.get(self.tipo)


def leggi_portone(nome: str | None) -> Portone | None:
    """Portone o serranda descritti dal nome; None se la voce non lo è."""
    n = (nome or "").upper()
    rei = re.search(r"\bREI\s*(\d+)", n)
    sigla = f"REI {rei.group(1)}" if rei else None
    motore = "MOTORIZ" in n and "NO MOTOR" not in n
    if "SERRANDA" in n or "SARACINESC" in n:
        return Portone(SERRANDA, motorizzato=motore, finitura="tubolari" if "TUBOLAR" in n else "cieca")
    if "BASCULANT" in n:
        lamiera = "MANUALE" in n or "ACCIAIO" in n
        return Portone(BASCULANTE, motorizzato=motore, finitura="lamiera" if lamiera else "doghe")
    if "RAPID" in n:
        return Portone(RAPIDA, motorizzato=True, finitura="telo")
    if "SEZIONAL" in n:
        # I sezionali del listino sono motorizzati (descrizione: "n.1 motorizzazione").
        return Portone(SEZIONALE, porta_pedonale="CON PORTA" in n, motorizzato="NO MOTOR" not in n, finitura="doghe")
    if "PORTONE" in n and "SCORR" in n:
        return Portone(SCORREVOLE, motorizzato=motore, finitura="lamiera", sigla=sigla)
    if "PORTONE" in n and "BATTENTE" in n:
        return Portone(BATTENTE, ante=2 if re.search(r"\b2\s*ANTE\b", n) else 1, finitura="lamiera")
    return None


def e_portone(codice_categoria: str | None, nome: str | None) -> bool:
    """Vero per le voci dei gruppi portoni e serrande e per il portone scorrevole REI (AD.9)."""
    if codice_categoria in GRUPPI:
        return leggi_portone(nome) is not None
    n = (nome or "").upper()
    return "PORTONE" in n and "SCORR" in n


def sezioni(altezza_mm: int) -> int:
    """Pannelli orizzontali del sezionale: circa 550 mm l'uno, almeno 3."""
    return max(round(altezza_mm / ALTEZZA_SEZIONE_MM), 3)
