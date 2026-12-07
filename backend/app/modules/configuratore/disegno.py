"""Disegno SVG della finestra (specifica 03, Allegato C, C.1 e C.6). Funzioni pure, senza database.

Il disegno è in proporzione alle misure: telaio, ante con il simbolo di apertura, maniglia, sopraluce o
sottoluce. Simboli di apertura (vista dall'interno): la punta del triangolo indica il lato delle cerniere;
battente = triangolo con la punta sul lato cerniere, ribalta = triangolo con la punta in basso,
anta-ribalta = entrambi. Dall'esterno il disegno è specchiato.
"""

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
) -> str:
    """Restituisce l'SVG. sopraluce: None, "sopra_fisso", "sopra_vasistas" o "sotto_fisso"."""
    colore = colore or "#F1ECE1"
    linea = "#E8E8E8" if _scuro(colore) else "#2B2B2B"
    spessore = max(larghezza_mm, altezza_mm) / 220
    margine = max(larghezza_mm, altezza_mm) * 0.04
    parti: list[str] = []

    def rett(x, y, w, h, riempi, tratto=linea, extra=""):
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
        rett(TELAIO_MM, y_luce + TELAIO_MM, larghezza_mm - 2 * TELAIO_MM, h_luce - 1.5 * TELAIO_MM, vetro)
        if sopraluce == "sopra_vasistas":
            xa, xb = TELAIO_MM, larghezza_mm - TELAIO_MM
            ya, yb = y_luce + TELAIO_MM, y_luce + h_luce - TELAIO_MM / 2
            segmento(xa, ya, (xa + xb) / 2, yb)
            segmento(xb, ya, (xa + xb) / 2, yb)
        # Traverso tra luce e finestra.
        y_trav = y0 if sopraluce.startswith("sopra") else h0
        rett(0, y_trav - TELAIO_MM / 2, larghezza_mm, TELAIO_MM, colore)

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
        bordo = ANTA_MM if apribile else ANTA_MM / 3
        rett(x, y_in, w, h_in, colore)
        vx, vy, vw, vh = x + bordo, y_in + bordo, w - 2 * bordo, h_in - 2 * bordo
        rett(vx, vy, vw, vh, vetro)
        tratteggio = lato_vista == "esterno"
        if anta.apertura in ("battente", "anta_ribalta") and anta.lato in ("sinistra", "destra"):
            cerniera_x = vx if anta.lato == "sinistra" else vx + vw
            maniglia_x = vx + vw if anta.lato == "sinistra" else vx
            segmento(maniglia_x, vy, cerniera_x, vy + vh / 2, tratteggio)
            segmento(maniglia_x, vy + vh, cerniera_x, vy + vh / 2, tratteggio)
            # Maniglia sul lato opposto alle cerniere.
            mx = x + (w - bordo / 2 - bordo * 0.18 if anta.lato == "sinistra" else bordo / 2 - bordo * 0.18)
            rett(mx, y_in + h_in / 2 - bordo * 1.2, bordo * 0.36, bordo * 2.4, linea)
        if anta.apertura in ("ribalta", "anta_ribalta"):
            segmento(vx, vy, vx + vw / 2, vy + vh, tratteggio)
            segmento(vx + vw, vy, vx + vw / 2, vy + vh, tratteggio)
            if anta.apertura == "ribalta":
                rett(x + w / 2 - bordo * 1.2, y_in + bordo / 2 - bordo * 0.18, bordo * 2.4, bordo * 0.36, linea)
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
