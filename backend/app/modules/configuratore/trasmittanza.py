"""Trasmittanza termica Uw del serramento (specifica 03, Allegato AA, 18/12/2026).

Formula della norma UNI EN ISO 10077-1:

    Uw = (Ag·Ug + Af·Uf + lg·ψ) / (Ag + Af)

Il serramento si divide in celle: una per anta e, se c'è, una per il sopraluce/sottoluce. Ogni cella toglie dalla
sua luce i nodi sui quattro lati:
- lato sul perimetro del serramento: nodo "telaio" (anta apribile) o "fisso" (anta fissa e sopraluce);
- lato in comune con un'altra anta: metà del nodo "centrale";
- lato in comune con il sopraluce: metà del nodo "traverso";
- ogni traverso dentro l'anta: un nodo "traverso" intero, che divide il vetro.
Af = area totale − Ag; lg = perimetro di tutti i vetri. Ogni nodo ha la sua Uf; ψ dipende da vetro doppio o triplo.

Dati dei nodi (cfg_val_trasmittanza della variante profilo), per esempio:
    {"telaio": {"uf": 1.38, "mm": 95}, "centrale": {"uf": 1.38, "mm": 152}, "fisso": {"uf": 1.29, "mm": 53},
     "traverso": {"uf": 1.37, "mm": 82}, "psi_doppio": 0.035, "psi_triplo": 0.031, "fonte": "..."}
Un nodo mancante prende i valori di "telaio".
"""

from __future__ import annotations

from dataclasses import dataclass
from decimal import ROUND_HALF_UP, Decimal

NODI = ("telaio", "centrale", "fisso", "traverso")


@dataclass(frozen=True)
class Cella:
    larghezza_mm: float
    altezza_mm: float
    fissa: bool
    traversi: int = 0
    # Lati sul perimetro del serramento (True) o in comune con un'altra cella (False).
    sinistra: bool = True
    destra: bool = True
    sopra: bool = True
    sotto: bool = True


@dataclass(frozen=True)
class Risultato:
    uw: Decimal | None
    nota: str | None = None


def _nodo(dati: dict, nome: str) -> tuple[float, float] | None:
    nodo = dati.get(nome) or dati.get("telaio")
    if not nodo or nodo.get("uf") is None or nodo.get("mm") is None:
        return None
    return float(nodo["uf"]), float(nodo["mm"])


def vetro_triplo(nome_vetro: str) -> bool:
    return "triplo" in (nome_vetro or "").lower()


def calcola_uw(celle: list[Cella], dati_nodi: dict | None, ug: Decimal | float | None, triplo: bool) -> Risultato:
    """Uw in W/m²K arrotondata a due decimali, oppure None con il motivo."""
    if not dati_nodi:
        return Risultato(None, "Uw non calcolabile: il profilo scelto non ha i dati di trasmittanza")
    if ug is None:
        return Risultato(None, "Uw non calcolabile: manca la Ug del vetro scelto")
    if not celle:
        return Risultato(None, "Uw non calcolabile: mancano le ante")
    nodi = {n: _nodo(dati_nodi, n) for n in NODI}
    if nodi["telaio"] is None:
        return Risultato(None, "Uw non calcolabile: mancano Uf e larghezza del nodo del telaio")
    psi = dati_nodi.get("psi_triplo" if triplo else "psi_doppio")
    if psi is None:
        return Risultato(None, "Uw non calcolabile: manca la ψ della canalina")
    psi, ug = float(psi), float(ug)

    area_totale = area_vetro = perimetro_vetro = 0.0
    telaio_uf_area = 0.0  # somma di Uf × area di ogni striscia di telaio
    for c in celle:
        esterno = nodi["fisso"] if c.fissa else nodi["telaio"]
        centrale, traverso = nodi["centrale"], nodi["traverso"]
        lati_v = [esterno if c.sinistra else (centrale[0], centrale[1] / 2),
                  esterno if c.destra else (centrale[0], centrale[1] / 2)]
        lati_o = [esterno if c.sopra else (traverso[0], traverso[1] / 2),
                  esterno if c.sotto else (traverso[0], traverso[1] / 2)]
        w_vetro = c.larghezza_mm - lati_v[0][1] - lati_v[1][1]
        h_luce = c.altezza_mm - lati_o[0][1] - lati_o[1][1]
        h_vetro_tot = h_luce - c.traversi * traverso[1]
        if w_vetro <= 0 or h_vetro_tot <= 0:
            return Risultato(None, "Uw non calcolabile: anta troppo piccola per i nodi del profilo")
        area_cella = c.larghezza_mm * c.altezza_mm
        ag = w_vetro * h_vetro_tot
        pezzi = c.traversi + 1
        lg = 2 * (w_vetro * pezzi + h_vetro_tot)
        # Telaio della cella: strisce verticali per tutta l'altezza, orizzontali tra le verticali, traversi.
        uf_area = (lati_v[0][0] * lati_v[0][1] + lati_v[1][0] * lati_v[1][1]) * c.altezza_mm
        uf_area += (lati_o[0][0] * lati_o[0][1] + lati_o[1][0] * lati_o[1][1]) * w_vetro
        uf_area += traverso[0] * traverso[1] * c.traversi * w_vetro
        area_totale += area_cella
        area_vetro += ag
        perimetro_vetro += lg
        telaio_uf_area += uf_area
    # mm² → m², mm → m
    uw = (area_vetro * ug + telaio_uf_area + perimetro_vetro * 1000 * psi) / area_totale
    return Risultato(Decimal(str(uw)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP))


def celle_serramento(
    ante: list[tuple[float, bool, int]], larghezza_mm: int, altezza_mm: int, altezza_sopraluce_mm: int | None,
    sopraluce_sotto: bool = False,
) -> list[Cella]:
    """Celle da (larghezza, fissa, numero di traversi) di ogni anta, da sinistra, più il sopraluce/sottoluce."""
    h_luce = altezza_sopraluce_mm or 0
    h_ante = altezza_mm - h_luce
    n = len(ante)
    celle = [
        Cella(larghezza_mm=w, altezza_mm=h_ante, fissa=fissa, traversi=traversi,
              sinistra=i == 0, destra=i == n - 1,
              sopra=not h_luce or sopraluce_sotto, sotto=not h_luce or not sopraluce_sotto)
        for i, (w, fissa, traversi) in enumerate(ante)
    ]
    if h_luce:
        celle.append(Cella(larghezza_mm=larghezza_mm, altezza_mm=h_luce, fissa=True,
                           sopra=not sopraluce_sotto, sotto=sopraluce_sotto))
    return celle
