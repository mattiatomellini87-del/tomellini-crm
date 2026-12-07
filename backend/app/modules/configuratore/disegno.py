"""Disegno SVG della finestra (specifica 03, Allegato C, C.1 e C.6). Funzioni pure, senza database.

Il disegno è in proporzione alle misure: telaio, ante con il simbolo di apertura, maniglia, sopraluce o
sottoluce. Simboli di apertura (vista dall'interno): la punta del triangolo indica il lato della maniglia
(Mattia, 07/12/2026); battente = linee che partono dagli angoli sul lato cerniere e si chiudono sul lato
maniglia, ribalta = punta in alto (cerniere in basso), anta-ribalta = entrambi. Dall'esterno il disegno è
specchiato. Ante e sopraluce hanno lo stesso profilo (ANTA_MM), fisse comprese (Mattia, 07/12/2026).
"""

import math
from dataclasses import dataclass
from xml.sax.saxutils import escape

TELAIO_MM = 70
ANTA_MM = 55
GRIGIO = "#9AA1A6"


@dataclass
class AntaDisegno:
    larghezza_mm: int
    apertura: str  # fissa / battente / ribalta / anta_ribalta
    lato: str | None  # sinistra / destra (cerniere, vista dall'interno)


def _scuro(colore: str) -> bool:
    try:
        r, g, b = (int(colore[i:i + 2], 16) for i in (1, 3, 5))
    except (ValueError, IndexError):
        return False
    return (0.299 * r + 0.587 * g + 0.114 * b) < 110


def svg(
    larghezza_mm: int,
    altezza_mm: int,
    ante: list[AntaDisegno],
    colore: str | None = None,
    sopraluce: str | None = None,
    altezza_sopraluce_mm: int | None = None,
    lato_vista: str = "interno",
    freccia_arco_mm: float | None = None,
    trapezio: tuple[str, float] | None = None,
) -> str:
    """Restituisce l'SVG. sopraluce: None, "sopra_fisso", "sopra_vasistas" o "sotto_fisso".

    freccia_arco_mm: finestra ad arco (Allegato D), il lato alto è un arco con questa freccia (metà della
    larghezza = tutto sesto). Le parti in alto (telaio, sopraluce o ante, vetri) seguono archi concentrici.
    trapezio: (lato più alto visto dall'interno, altezza del lato più basso in mm) per la finestra a trapezio
    (Allegato E): il lato alto è inclinato e le parti in alto seguono linee parallele.
    """
    colore = colore or "#F1ECE1"
    linea = "#E8E8E8" if _scuro(colore) else "#2B2B2B"
    spessore = max(larghezza_mm, altezza_mm) / 220
    margine = max(larghezza_mm, altezza_mm) * 0.04
    parti: list[str] = []
    freccia = float(freccia_arco_mm) if freccia_arco_mm and 0 < freccia_arco_mm < altezza_mm else None
    if freccia:
        freccia = min(freccia, larghezza_mm / 2)
        raggio = (larghezza_mm ** 2 / 4 + freccia ** 2) / (2 * freccia)
        centro_x = larghezza_mm / 2
    # Trapezio: dislivello tra i due lati; dall'esterno il lato alto è dall'altra parte.
    dislivello, alto_a_sinistra = 0.0, True
    zona_alta = altezza_mm
    if trapezio and not freccia:
        lato_alto, minore = trapezio
        if minore and 0 < float(minore) < altezza_mm:
            dislivello = altezza_mm - float(minore)
            alto_a_sinistra = (lato_alto == "sinistra") == (lato_vista == "interno")
    if sopraluce and sopraluce.startswith("sopra") and altezza_sopraluce_mm and 0 < altezza_sopraluce_mm < altezza_mm:
        zona_alta = altezza_sopraluce_mm
    pendenza = dislivello / larghezza_mm

    def y_arco(x, y):
        """Punto più alto ammesso a quella x per un elemento che parte da y (arco o linea inclinata, paralleli
        al lato alto del telaio)."""
        if dislivello and y < zona_alta:
            base = dislivello * (x / larghezza_mm if alto_a_sinistra else 1 - x / larghezza_mm)
            return max(y, base + y * math.sqrt(1 + pendenza ** 2))
        if not freccia or y >= freccia:
            return y
        r = raggio - y
        return max(y, raggio - math.sqrt(max(0.0, r * r - (x - centro_x) ** 2)))

    def rett(x, y, w, h, riempi, tratto=linea, extra="", arco=True):
        if arco and dislivello and y < zona_alta:
            parti.append(
                f'<path d="M{x:.1f} {y + h:.1f} L{x:.1f} {y_arco(x, y):.1f} L{x + w:.1f} {y_arco(x + w, y):.1f} '
                f'L{x + w:.1f} {y + h:.1f} Z" fill="{riempi}" stroke="{tratto}" stroke-width="{spessore:.2f}" {extra}/>'
            )
            return
        if arco and freccia and y < freccia:
            r = raggio - y
            ys, yd = y_arco(x, y), y_arco(x + w, y)
            parti.append(
                f'<path d="M{x:.1f} {y + h:.1f} L{x:.1f} {ys:.1f} A{r:.1f} {r:.1f} 0 0 1 {x + w:.1f} {yd:.1f} '
                f'L{x + w:.1f} {y + h:.1f} Z" fill="{riempi}" stroke="{tratto}" stroke-width="{spessore:.2f}" {extra}/>'
            )
            return
        parti.append(
            f'<rect x="{x:.1f}" y="{y:.1f}" width="{max(w, 0):.1f}" height="{max(h, 0):.1f}" fill="{riempi}" '
            f'stroke="{tratto}" stroke-width="{spessore:.2f}" {extra}/>'
        )

    def segmento(x1, y1, x2, y2, tratteggio=False):
        dash = f' stroke-dasharray="{spessore * 4:.1f} {spessore * 3:.1f}"' if tratteggio else ""
        parti.append(
            f'<line x1="{x1:.1f}" y1="{y1:.1f}" x2="{x2:.1f}" y2="{y2:.1f}" stroke="{linea}" '
            f'stroke-width="{spessore * 0.8:.2f}"{dash}/>'
        )

    vetro = "#CFE3EC"
    # Telaio esterno.
    rett(0, 0, larghezza_mm, altezza_mm, colore)

    # Sopraluce o sottoluce: una fascia in alto o in basso.
    y0, h0 = 0, altezza_mm
    if sopraluce and altezza_sopraluce_mm and 0 < altezza_sopraluce_mm < altezza_mm:
        if sopraluce.startswith("sopra"):
            y_luce, h_luce = 0, altezza_sopraluce_mm
            y0, h0 = altezza_sopraluce_mm, altezza_mm - altezza_sopraluce_mm
        else:
            y_luce, h_luce = altezza_mm - altezza_sopraluce_mm, altezza_sopraluce_mm
            h0 = altezza_mm - altezza_sopraluce_mm
        # Il sopraluce ha lo stesso profilo delle ante.
        ly = y_luce + (TELAIO_MM if sopraluce.startswith("sopra") else TELAIO_MM / 2)
        lh = h_luce - 1.5 * TELAIO_MM
        in_alto = sopraluce.startswith("sopra")
        rett(TELAIO_MM, ly, larghezza_mm - 2 * TELAIO_MM, lh, colore, arco=in_alto)
        xa, xb = TELAIO_MM + ANTA_MM, larghezza_mm - TELAIO_MM - ANTA_MM
        ya, yb = ly + ANTA_MM, ly + lh - ANTA_MM
        rett(xa, ya, xb - xa, yb - ya, vetro, arco=in_alto)
        if sopraluce == "sopra_vasistas":
            # Cerniere in basso, punta in alto.
            segmento(xa, yb, (xa + xb) / 2, y_arco((xa + xb) / 2, ya))
            segmento(xb, yb, (xa + xb) / 2, y_arco((xa + xb) / 2, ya))
        # Traverso tra luce e finestra.
        y_trav = y0 if sopraluce.startswith("sopra") else h0
        rett(0, y_trav - TELAIO_MM / 2, larghezza_mm, TELAIO_MM, colore, arco=False)

    # Ante: dall'esterno l'ordine e i lati sono specchiati.
    elenco = list(ante) or [AntaDisegno(larghezza_mm, "fissa", None)]
    if lato_vista == "esterno":
        elenco = [
            AntaDisegno(a.larghezza_mm, a.apertura, {"sinistra": "destra", "destra": "sinistra"}.get(a.lato or ""))
            for a in reversed(elenco)
        ]
    totale = sum(a.larghezza_mm for a in elenco) or larghezza_mm
    scala = (larghezza_mm - 2 * TELAIO_MM) / totale
    x = TELAIO_MM
    y_in, h_in = y0 + TELAIO_MM, h0 - 2 * TELAIO_MM
    if sopraluce and altezza_sopraluce_mm and 0 < altezza_sopraluce_mm < altezza_mm:
        if sopraluce.startswith("sopra"):
            y_in, h_in = y0 + TELAIO_MM / 2, h0 - 1.5 * TELAIO_MM
        else:
            h_in = h0 - 1.5 * TELAIO_MM
    for anta in elenco:
        w = anta.larghezza_mm * scala
        apribile = anta.apertura != "fissa"
        bordo = ANTA_MM
        rett(x, y_in, w, h_in, colore)
        vx, vy, vw, vh = x + bordo, y_in + bordo, w - 2 * bordo, h_in - 2 * bordo
        rett(vx, vy, vw, vh, vetro)
        tratteggio = lato_vista == "esterno"
        if anta.apertura in ("battente", "anta_ribalta") and anta.lato in ("sinistra", "destra"):
            cerniera_x = vx if anta.lato == "sinistra" else vx + vw
            maniglia_x = vx + vw if anta.lato == "sinistra" else vx
            segmento(cerniera_x, y_arco(cerniera_x, vy), maniglia_x, vy + vh / 2, tratteggio)
            segmento(cerniera_x, vy + vh, maniglia_x, vy + vh / 2, tratteggio)
            # Maniglia sul lato opposto alle cerniere.
            mx = x + (w - bordo / 2 - bordo * 0.18 if anta.lato == "sinistra" else bordo / 2 - bordo * 0.18)
            rett(mx, y_in + h_in / 2 - bordo * 1.2, bordo * 0.36, bordo * 2.4, linea, arco=False)
        if anta.apertura in ("ribalta", "anta_ribalta"):
            punta = y_arco(vx + vw / 2, vy)
            segmento(vx, vy + vh, vx + vw / 2, punta, tratteggio)
            segmento(vx + vw, vy + vh, vx + vw / 2, punta, tratteggio)
            if anta.apertura == "ribalta":
                rett(x + w / 2 - bordo * 1.2, punta - bordo / 2 - bordo * 0.18, bordo * 2.4, bordo * 0.36, linea,
                     arco=False)
        if not apribile:
            dimensione = min(vw, vh) * 0.12
            parti.append(
                f'<text x="{vx + vw / 2:.1f}" y="{vy + vh / 2:.1f}" font-size="{dimensione:.1f}" '
                f'text-anchor="middle" dominant-baseline="middle" fill="{GRIGIO}" '
                f'font-family="sans-serif">F</text>'
            )
        x += w

    # Quote in basso e a destra.
    quota = margine * 0.6
    testo = max(larghezza_mm, altezza_mm) * 0.035
    parti.append(
        f'<text x="{larghezza_mm / 2:.1f}" y="{altezza_mm + quota + testo:.1f}" font-size="{testo:.1f}" '
        f'text-anchor="middle" fill="{GRIGIO}" font-family="sans-serif">{larghezza_mm} mm</text>'
    )
    parti.append(
        f'<text x="{larghezza_mm + quota:.1f}" y="{altezza_mm / 2:.1f}" font-size="{testo:.1f}" '
        f'text-anchor="middle" fill="{GRIGIO}" font-family="sans-serif" '
        f'transform="rotate(90 {larghezza_mm + quota:.1f} {altezza_mm / 2:.1f})">{altezza_mm} mm</text>'
    )
    titolo = escape(f"Finestra {larghezza_mm} × {altezza_mm} mm, vista {lato_vista}")
    vista = f"{-margine:.1f} {-margine:.1f} {larghezza_mm + 2.5 * margine:.1f} {altezza_mm + 2.5 * margine:.1f}"
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="{vista}" role="img" aria-label="{titolo}">'
        f"<title>{titolo}</title>{''.join(parti)}</svg>"
    )
