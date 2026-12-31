"""Disegno SVG della finestra (specifica 03, Allegato C, C.1 e C.6). Funzioni pure, senza database.

Il disegno è in proporzione alle misure: telaio, ante con il simbolo di apertura, maniglia, sopraluce o
sottoluce. Simboli di apertura (vista dall'interno): la punta del triangolo indica il lato della maniglia
(Mattia, 07/12/2026); battente = linee che partono dagli angoli sul lato cerniere e si chiudono sul lato
maniglia, ribalta = punta in alto (cerniere in basso), anta-ribalta = entrambi. Dall'esterno il disegno è
specchiato. Ante e sopraluce hanno lo stesso profilo (ANTA_MM), fisse comprese (Mattia, 07/12/2026).
I simboli di apertura sono sempre neri (Mattia, 09/12/2026). Complementi (Allegato H): tapparella = cassonetto
sopra la finestra con le stecche e guide ai lati; zanzariera = cassonetto sottile in alto (verticale) o sul lato
(orizzontale) e rete sul vetro; scuro = ante aperte ai lati, con le doghe, nel colore esterno.
"""

import dataclasses
import math
import re
import uuid
from dataclasses import dataclass, field
from xml.sax.saxutils import escape

TELAIO_MM = 70
ANTA_MM = 55
GRIGIO = "#9AA1A6"
INTONACO = "#D9D6CF"  # monoblocco da intonacare (Allegato L)
NERO = "#1A1A1A"
CASSONETTO_TAPPARELLA_MM = 250
SPORGENZA_CASSONETTO_MM = 150  # il cassonetto esce di 15 cm a destra e a sinistra (Mattia, 14/12/2026)
GUIDA_MM = 35
CASSONETTO_ZANZARIERA_MM = 70
CASSONETTO_ZANZARIERA_MOTORE_MM = 110  # zanzariera motorizzata (Allegato Y)
DISTACCO_MM = 30


@dataclass
class Complementi:
    tapparella: bool = False
    zanzariera: str | None = None  # "verticale" / "orizzontale"
    scuro: bool = False
    colore_cassonetto: str | None = None  # None = come il serramento (esterno)
    scuro_ante: str | None = None  # "ANTE_1", "ANTE_2", "LIBRO"; None = come la finestra (configurazioni di prima)
    scuro_tipo: str | None = None  # "ANTONE", "LAMELLE_FISSE", "LAMELLE_ORIENTABILI"; None = antone
    monoblocco: bool = False  # cassonetto del monoblocco Alpac (Allegato L): grigio intonaco, non sporge
    veneziana: bool = False  # tenda alla veneziana interna (Allegato K): lamelle sul vetro, solo vista interna
    scuro_pannelli: tuple[int, int] | None = None  # persiana del listino (Allegato W): ante a sinistra e a destra
    # Zanzariera del listino (Allegato Y): anche "fissa" (solo rete); orizzontale a 1 o 2 ante con il lato del
    # cassonetto nella vista che si disegna (1 anta); motorizzata = cassonetto più alto.
    zanzariera_ante: int = 1
    zanzariera_lato: str | None = None
    zanzariera_motorizzata: bool = False
    # Tapparella del listino (Allegato Z): colore del telo abbassato di un terzo (solo vista esterna, altrimenti
    # None), passo delle stecche, motore nel cassonetto o cinghia (solo vista interna) sul lato del comando
    # nella vista disegnata.
    tapparella_telo: str | None = None
    tapparella_passo: int = 55
    tapparella_motore: bool = False
    tapparella_cinghia: bool = False
    tapparella_lato: str | None = None


@dataclass
class AntaDisegno:
    larghezza_mm: int
    apertura: str  # fissa / battente / ribalta / anta_ribalta e le aperture dell'Allegato Q
    lato: str | None  # sinistra / destra: cerniere (battenti) o verso di apertura (scorrevoli), vista dall'interno
    traversi_mm: list[int] = field(default_factory=list)  # altezze dal basso dell'anta (Allegato Q)
    inglesine_righe: int = 0
    inglesine_colonne: int = 0
    antipanico: bool = False
    semifissa: bool = False  # porte a 2 ante (Allegato T): senza maniglia


SCORREVOLI = ("scorrevole", "alzante_scorrevole", "traslante")
TRAVERSO_MM = 40
INGLESINA_MM = 22
ALTEZZA_ANTIPANICO_MM = 1000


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
    complementi: Complementi | None = None,
    colore_esterno: str | None = None,
    inferriata: tuple[bool, bool, int, str | None] | None = None,
) -> str:
    """Restituisce l'SVG. sopraluce: None, "sopra_fisso", "sopra_vasistas" o "sotto_fisso".

    freccia_arco_mm: finestra ad arco (Allegato D), il lato alto è un arco con questa freccia (metà della
    larghezza = tutto sesto). Le parti in alto (telaio, sopraluce o ante, vetri) seguono archi concentrici.
    trapezio: (lato più alto visto dall'interno, altezza del lato più basso in mm) per la finestra a trapezio
    (Allegato E): il lato alto è inclinato e le parti in alto seguono linee parallele.
    complementi: tapparella, zanzariera e scuro da disegnare attorno alla finestra (Allegato H), con il colore
    esterno.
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
            f'<line x1="{x1:.1f}" y1="{y1:.1f}" x2="{x2:.1f}" y2="{y2:.1f}" stroke="{NERO}" '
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
            dataclasses.replace(a, lato={"sinistra": "destra", "destra": "sinistra"}.get(a.lato or ""))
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
    posizioni = []  # (x, larghezza) di ogni anta, per le quote
    for numero, anta in enumerate(elenco):
        w = anta.larghezza_mm * scala
        posizioni.append((x, w))
        apribile = anta.apertura not in ("fissa", "fissa_telaio")
        # Fisso nel telaio (Allegato Q): il vetro sta nel telaio, senza il profilo dell'anta.
        bordo = 0 if anta.apertura == "fissa_telaio" else ANTA_MM
        if bordo:
            rett(x, y_in, w, h_in, colore)
        vx, vy, vw, vh = x + bordo, y_in + bordo, w - 2 * bordo, h_in - 2 * bordo
        rett(vx, vy, vw, vh, vetro)
        forma_vetro = parti[-1]
        if complementi and complementi.veneziana and lato_vista == "interno":
            # Veneziana interna (Allegato K): lamelle orizzontali sottili sul vetro.
            passo = 50
            ly = vy + passo
            while ly < vy + vh - passo / 2:
                parti.append(
                    f'<line x1="{vx:.1f}" y1="{ly:.1f}" x2="{vx + vw:.1f}" y2="{ly:.1f}" '
                    f'stroke="{GRIGIO}" stroke-width="3" stroke-opacity="0.6"/>'
                )
                ly += passo
        _traversi_inglesine(parti, anta, numero, forma_vetro, vx, vy, vw, vh, y_in + h_in, colore, linea, spessore,
                            testo_piccolo=max(larghezza_mm, altezza_mm) * 0.022)
        # Verso l'esterno (porte a spingere) le linee sono tratteggiate dall'interno e piene dall'esterno.
        tratteggio = (lato_vista == "esterno") != (anta.apertura == "battente_esterna")
        if anta.apertura in ("battente", "anta_ribalta", "battente_esterna") and anta.lato in ("sinistra", "destra"):
            cerniera_x = vx if anta.lato == "sinistra" else vx + vw
            maniglia_x = vx + vw if anta.lato == "sinistra" else vx
            segmento(cerniera_x, y_arco(cerniera_x, vy), maniglia_x, vy + vh / 2, tratteggio)
            segmento(cerniera_x, vy + vh, maniglia_x, vy + vh / 2, tratteggio)
            # Maniglia sul lato opposto alle cerniere.
            mx = x + (w - bordo / 2 - bordo * 0.18 if anta.lato == "sinistra" else bordo / 2 - bordo * 0.18)
            rett(mx, y_in + h_in / 2 - bordo * 1.2, bordo * 0.36, bordo * 2.4, linea, arco=False)
            if anta.antipanico:
                ya = max(vy + vh - ALTEZZA_ANTIPANICO_MM, vy + vh / 3)
                rett(vx + vw * 0.1, ya - bordo * 0.3, vw * 0.8, bordo * 0.6, NERO, arco=False)
        tratteggio = lato_vista == "esterno"
        if anta.apertura in ("ribalta", "anta_ribalta", "ribalta_maniglia_destra", "ribalta_maniglia_sinistra",
                             "traslante"):
            punta = y_arco(vx + vw / 2, vy)
            segmento(vx, vy + vh, vx + vw / 2, punta, tratteggio)
            segmento(vx + vw, vy + vh, vx + vw / 2, punta, tratteggio)
            if anta.apertura == "ribalta":
                rett(x + w / 2 - bordo * 1.2, punta - bordo / 2 - bordo * 0.18, bordo * 2.4, bordo * 0.36, linea,
                     arco=False)
            elif anta.apertura.startswith("ribalta_maniglia_"):
                destra = anta.apertura.endswith("destra") == (lato_vista == "interno")
                mx = x + (w - bordo / 2 - bordo * 0.18 if destra else bordo / 2 - bordo * 0.18)
                rett(mx, y_in + h_in / 2 - bordo * 1.2, bordo * 0.36, bordo * 2.4, linea, arco=False)
        if anta.apertura == "ribalta_maniglia_basso":
            # Cerniere in alto, punta in basso verso la maniglia.
            segmento(vx, y_arco(vx, vy), vx + vw / 2, vy + vh, tratteggio)
            segmento(vx + vw, y_arco(vx + vw, vy), vx + vw / 2, vy + vh, tratteggio)
            rett(x + w / 2 - bordo * 1.2, vy + vh + bordo / 2 - bordo * 0.18, bordo * 2.4, bordo * 0.36, linea,
                 arco=False)
        if anta.apertura in SCORREVOLI and anta.lato in ("sinistra", "destra"):
            _freccia_scorrevole(parti, anta, vx, vy, vw, vh, spessore)
            # Maniglia sul lato da cui si tira l'anta (opposto al verso di apertura).
            mx = x + (bordo / 2 - bordo * 0.18 if anta.lato == "destra" else w - bordo / 2 - bordo * 0.18)
            rett(mx, y_in + h_in / 2 - bordo * 1.2, bordo * 0.36, bordo * 2.4, linea, arco=False)
        if anta.apertura in ("bilico_orizzontale", "bilico_verticale"):
            cx, cy = vx + vw / 2, vy + vh / 2
            if anta.apertura == "bilico_orizzontale":
                segmento(vx, cy, vx + vw, cy, True)
                punti = [(vx, cy), (cx, vy), (vx + vw, cy), (cx, vy + vh)]
            else:
                segmento(cx, vy, cx, vy + vh, True)
                punti = [(cx, vy), (vx + vw, cy), (cx, vy + vh), (vx, cy)]
            for k in range(4):
                (x1, y1), (x2, y2) = punti[k], punti[(k + 1) % 4]
                segmento(x1, y1, x2, y2, tratteggio)
        if not apribile:
            dimensione = min(vw, vh) * 0.12
            parti.append(
                f'<text x="{vx + vw / 2:.1f}" y="{vy + vh / 2:.1f}" font-size="{dimensione:.1f}" '
                f'text-anchor="middle" dominant-baseline="middle" fill="{GRIGIO}" '
                f'font-family="sans-serif">F</text>'
            )
        x += w

    # Inferriata scelta come variante (Allegato U): (apribile, snodo, ante, cerniere viste dall'esterno).
    # Dall'esterno sta davanti alla finestra; dall'interno si vede in grigio chiaro dietro il vetro.
    if inferriata:
        apribile, snodo, n_ante, lato_inf = inferriata
        if lato_vista == "interno":
            lato_inf = {"sinistra": "destra", "destra": "sinistra"}.get(lato_inf or "")
        _inferriata(parti, 0, 0, larghezza_mm, altezza_mm, apribile, snodo, n_ante, lato_inf, spessore,
                    FERRO if lato_vista == "esterno" else GRIGIO, 1.0 if lato_vista == "esterno" else 0.35)

    # Complementi attorno alla finestra (Allegato H).
    sinistra, destra, sopra = _complementi(
        parti, complementi or Complementi(), larghezza_mm, altezza_mm, elenco, colore_esterno or colore, spessore,
        freccia or dislivello,
    )

    # Quote in basso e a destra; con più ante, sotto ogni anta la sua larghezza (Allegato Q).
    quota = margine * 0.6
    testo = max(larghezza_mm, altezza_mm) * 0.035
    extra_sotto = 0.0
    if len(elenco) > 1:
        piccolo = testo * 0.75
        extra_sotto = piccolo * 1.4
        for (xa, wa), anta in zip(posizioni, elenco, strict=True):
            parti.append(
                f'<text x="{xa + wa / 2:.1f}" y="{altezza_mm + quota + piccolo:.1f}" font-size="{piccolo:.1f}" '
                f'text-anchor="middle" fill="{GRIGIO}" font-family="sans-serif">{anta.larghezza_mm}</text>'
            )
    parti.append(
        f'<text x="{larghezza_mm / 2:.1f}" y="{altezza_mm + quota + testo + extra_sotto:.1f}" font-size="{testo:.1f}" '
        f'text-anchor="middle" fill="{GRIGIO}" font-family="sans-serif">{larghezza_mm} mm</text>'
    )
    if sopraluce and altezza_sopraluce_mm and 0 < altezza_sopraluce_mm < altezza_mm:
        # Altezza del sopraluce o sottoluce a sinistra.
        in_alto = sopraluce.startswith("sopra")
        centro = altezza_sopraluce_mm / 2 if in_alto else altezza_mm - altezza_sopraluce_mm / 2
        xq = -sinistra - quota
        parti.append(
            f'<text x="{xq:.1f}" y="{centro:.1f}" font-size="{testo * 0.75:.1f}" text-anchor="middle" '
            f'fill="{GRIGIO}" font-family="sans-serif" transform="rotate(-90 {xq:.1f} {centro:.1f})">'
            f'{altezza_sopraluce_mm}</text>'
        )
    parti.append(
        f'<text x="{larghezza_mm + destra + quota:.1f}" y="{altezza_mm / 2:.1f}" font-size="{testo:.1f}" '
        f'text-anchor="middle" fill="{GRIGIO}" font-family="sans-serif" '
        f'transform="rotate(90 {larghezza_mm + destra + quota:.1f} {altezza_mm / 2:.1f})">{altezza_mm} mm</text>'
    )
    titolo = escape(f"Finestra {larghezza_mm} × {altezza_mm} mm, vista {lato_vista}")
    vista = (f"{-margine - sinistra:.1f} {-margine - sopra:.1f} {larghezza_mm + sinistra + destra + 2.5 * margine:.1f} "
             f"{altezza_mm + sopra + 2.5 * margine + extra_sotto:.1f}")
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="{vista}" role="img" aria-label="{titolo}">'
        f"<title>{titolo}</title>{''.join(parti)}</svg>"
    )


def _traversi_inglesine(
    parti: list[str], anta: AntaDisegno, numero: int, forma_vetro: str, vx: float, vy: float, vw: float, vh: float,
    fondo: float, colore: str, linea: str, spessore: float, testo_piccolo: float,
) -> None:
    """Traversi orizzontali e inglesine dentro il vetro, tagliati sulla sua forma (arco, trapezio)."""
    if not (anta.traversi_mm or anta.inglesine_righe or anta.inglesine_colonne):
        return
    # Id unico: nella stessa pagina ci sono più disegni (vista interna ed esterna, righe del preventivo).
    clip = f"vetro{numero}-{uuid.uuid4().hex[:8]}"
    parti.append(f'<clipPath id="{clip}">{forma_vetro}</clipPath>')
    dentro: list[str] = []

    def barra(x, y, w, h):
        dentro.append(
            f'<rect x="{x:.1f}" y="{y:.1f}" width="{w:.1f}" height="{h:.1f}" fill="{colore}" stroke="{linea}" '
            f'stroke-width="{spessore * 0.6:.2f}"/>'
        )

    righe, colonne = max(anta.inglesine_righe, 1), max(anta.inglesine_colonne, 1)
    if anta.inglesine_righe or anta.inglesine_colonne:
        for r in range(1, righe):
            barra(vx, vy + vh * r / righe - INGLESINA_MM / 2, vw, INGLESINA_MM)
        for c in range(1, colonne):
            barra(vx + vw * c / colonne - INGLESINA_MM / 2, vy - vh, INGLESINA_MM, 2 * vh)
    for t in anta.traversi_mm:
        y = fondo - t
        barra(vx - ANTA_MM, y - TRAVERSO_MM / 2, vw + 2 * ANTA_MM, TRAVERSO_MM)
    parti.append(f'<g clip-path="url(#{clip})">{"".join(dentro)}</g>')
    for t in anta.traversi_mm:
        parti.append(
            f'<text x="{vx + testo_piccolo * 0.4:.1f}" y="{fondo - t - TRAVERSO_MM:.1f}" font-size="{testo_piccolo:.1f}" '
            f'fill="{GRIGIO}" font-family="sans-serif">{t}</text>'
        )


def _freccia_scorrevole(parti: list[str], anta: AntaDisegno, vx: float, vy: float, vw: float, vh: float,
                        spessore: float) -> None:
    """Freccia orizzontale verso cui scorre l'anta; con il gradino per l'alzante, con la punta per il traslante."""
    verso = 1 if anta.lato == "destra" else -1
    y = vy + vh * (0.62 if anta.apertura == "traslante" else 0.5)
    lunghezza = vw * 0.55
    x0 = vx + vw / 2 - verso * lunghezza / 2
    x1 = x0 + verso * lunghezza
    punta = min(vw, vh) * 0.06
    d = f"M{x0:.1f} {y:.1f} L{x1:.1f} {y:.1f}"
    if anta.apertura == "alzante_scorrevole":
        d = f"M{x0:.1f} {y + punta * 1.6:.1f} L{x0:.1f} {y:.1f} L{x1:.1f} {y:.1f}"
    parti.append(f'<path d="{d}" fill="none" stroke="{NERO}" stroke-width="{spessore * 0.9:.2f}"/>')
    parti.append(
        f'<path d="M{x1:.1f} {y:.1f} L{x1 - verso * punta * 1.6:.1f} {y - punta:.1f} '
        f'L{x1 - verso * punta * 1.6:.1f} {y + punta:.1f} Z" fill="{NERO}"/>'
    )


def _complementi(
    parti: list[str], c: Complementi, larghezza: float, altezza: float, ante: list[AntaDisegno], colore: str,
    spessore: float, sagoma: float,
) -> tuple[float, float, float]:
    """Disegna tapparella, zanzariera e scuro; restituisce lo spazio occupato a sinistra, a destra e sopra."""
    if not (c.tapparella or c.zanzariera or c.scuro):
        return 0.0, 0.0, 0.0
    linea = "#E8E8E8" if _scuro(colore) else "#2B2B2B"

    def rett(x, y, w, h, riempi, extra=""):
        parti.append(
            f'<rect x="{x:.1f}" y="{y:.1f}" width="{w:.1f}" height="{h:.1f}" fill="{riempi}" stroke="{linea}" '
            f'stroke-width="{spessore:.2f}" {extra}/>'
        )

    def riga(x1, y1, x2, y2, colore_riga=None, fine=0.5):
        parti.append(
            f'<line x1="{x1:.1f}" y1="{y1:.1f}" x2="{x2:.1f}" y2="{y2:.1f}" stroke="{colore_riga or linea}" '
            f'stroke-width="{spessore * fine:.2f}"/>'
        )

    sinistra = destra = sopra = 0.0
    # Zanzariera: rete sul vetro (sotto la sagoma di arco o trapezio non si disegna) e cassonetto.
    if c.zanzariera:
        y_rete = TELAIO_MM + sagoma
        if altezza - TELAIO_MM - y_rete > 0:
            passo = max(larghezza, altezza) / 45
            parti.append(
                f'<defs><pattern id="rete" width="{passo:.1f}" height="{passo:.1f}" patternUnits="userSpaceOnUse">'
                f'<path d="M0 0 L{passo:.1f} {passo:.1f} M{passo:.1f} 0 L0 {passo:.1f}" stroke="{GRIGIO}" '
                f'stroke-width="{spessore * 0.6:.2f}"/></pattern></defs>'
            )
            parti.append(
                f'<rect x="{TELAIO_MM:.1f}" y="{y_rete:.1f}" width="{larghezza - 2 * TELAIO_MM:.1f}" '
                f'height="{altezza - TELAIO_MM - y_rete:.1f}" fill="url(#rete)" opacity="0.8"/>'
            )
        cas = CASSONETTO_ZANZARIERA_MOTORE_MM if c.zanzariera_motorizzata else CASSONETTO_ZANZARIERA_MM
        if c.zanzariera == "orizzontale":
            # Allegato Y: 2 ante = un cassonetto per lato; 1 anta = cassonetto sul lato scelto (prima: sinistra).
            if c.zanzariera_ante == 2 or c.zanzariera_lato != "destra":
                sinistra += cas
                rett(-sinistra, 0, cas, altezza, colore)
            if c.zanzariera_ante == 2 or c.zanzariera_lato == "destra":
                destra += cas
                rett(larghezza + destra - cas, 0, cas, altezza, colore)
        elif c.zanzariera != "fissa":  # la fissa è solo un telaio con la rete
            sopra += cas
            rett(0, -sopra, larghezza, cas, colore)
    # Tapparella: cassonetto sopra, con le stecche, che esce di 15 cm per lato; niente guide verticali
    # (Mattia, 14/12/2026). Colore del cassonetto scelto, altrimenti come il serramento.
    sporge_sx = sporge_dx = 0.0
    if c.tapparella:
        sopra += CASSONETTO_TAPPARELLA_MM
        sporgenza = 0 if c.monoblocco else SPORGENZA_CASSONETTO_MM
        x0 = -sinistra - sporgenza
        x1 = larghezza + destra + sporgenza
        colore_cas = INTONACO if c.monoblocco else c.colore_cassonetto or colore
        # Cassonetto pieno, senza righe orizzontali (Mattia, 14/12/2026).
        rett(x0, -sopra, x1 - x0, CASSONETTO_TAPPARELLA_MM, colore_cas)
        sporge_sx = sinistra + sporgenza
        sporge_dx = destra + sporgenza
        # Tapparella del listino (Allegato Z): telo abbassato di un terzo davanti alla finestra, guide escluse
        # (Mattia, 14/12/2026), e comando sul lato scelto.
        if c.tapparella_telo:
            _telo(parti, 0, 0, larghezza, altezza / 3, c.tapparella_telo, c.tapparella_passo, spessore)
        lato_cmd = c.tapparella_lato or "destra"
        if c.tapparella_motore:
            _motore(parti, x0, x1, -sopra, lato_cmd, spessore)
        if c.tapparella_cinghia:
            xc = -CINGHIA_FUORI_MM if lato_cmd == "sinistra" else larghezza + CINGHIA_FUORI_MM
            _cinghia(parti, xc, -sopra + CASSONETTO_TAPPARELLA_MM, altezza, spessore)
            if lato_cmd == "sinistra":
                sporge_sx = max(sporge_sx, CINGHIA_FUORI_MM + AVVOLGITORE_MM)
            else:
                sporge_dx = max(sporge_dx, CINGHIA_FUORI_MM + AVVOLGITORE_MM)
    # Scuro: ante aperte ai lati. 1 anta dal lato delle cerniere, 2 ante una per lato, a libro due ante per lato
    # piegate una accanto all'altra. Antone a doghe verticali, lamelle a righe orizzontali (14/12/2026).
    if c.scuro:
        if c.scuro_pannelli:
            # Persiana del listino (Allegato W): ante per lato lette dal nome, tutte larghe uguali.
            per_lato = {"sinistra": c.scuro_pannelli[0], "destra": c.scuro_pannelli[1]}
        else:
            if c.scuro_ante == "ANTE_1" or (c.scuro_ante is None and len(ante) == 1):
                lati = [(ante[0].lato if len(ante) == 1 else None) or "sinistra"]
            else:
                lati = ["sinistra", "destra"]
            per_lato = {lato: 2 if c.scuro_ante == "LIBRO" else 1 for lato in lati}
        totale = sum(per_lato.values()) or 1
        larghezza_pannello = larghezza / totale
        for lato, pannelli in per_lato.items():
            for k in range(pannelli):
                if lato == "sinistra":
                    x = -sinistra - DISTACCO_MM - larghezza_pannello * (k + 1)
                else:
                    x = larghezza + destra + DISTACCO_MM + larghezza_pannello * k
                _anta_scuro(rett, riga, x, larghezza_pannello, altezza, colore, c.scuro_tipo)
        occupato = {lato: DISTACCO_MM + larghezza_pannello * n for lato, n in per_lato.items() if n}
        sinistra += occupato.get("sinistra", 0.0)
        destra += occupato.get("destra", 0.0)
    return max(sinistra, sporge_sx), max(destra, sporge_dx), sopra


def _anta_scuro(rett, riga, x: float, larghezza: float, altezza: float, colore: str, tipo: str | None) -> None:
    """Un'anta dello scuro: antone a doghe con traversi, oppure persiana a lamelle (con asta se orientabili)."""
    rett(x, 0, larghezza, altezza, colore)
    if tipo in ("LAMELLE_FISSE", "LAMELLE_ORIENTABILI"):
        bordo = min(60.0, larghezza * 0.12)
        lamelle = max(6, round(altezza / 60))
        for i in range(1, lamelle):
            y = altezza * i / lamelle
            riga(x + bordo, y, x + larghezza - bordo, y)
        riga(x + bordo, 0, x + bordo, altezza, fine=0.8)
        riga(x + larghezza - bordo, 0, x + larghezza - bordo, altezza, fine=0.8)
        if tipo == "LAMELLE_ORIENTABILI":
            riga(x + larghezza / 2, altezza * 0.05, x + larghezza / 2, altezza * 0.95, fine=1.2)
        return
    doghe = max(2, round(larghezza / 120))
    for i in range(1, doghe):
        xi = x + larghezza * i / doghe
        riga(xi, 0, xi, altezza)
    for y in (altezza * 0.15, altezza * 0.85):
        riga(x, y, x + larghezza, y, fine=0.8)


# =====================================================================
# Porte (specifica 03, Allegato T): com'è fatta la porta arriva dal nome della voce (porte.py).
# =====================================================================

CASSA_PORTA_MM = 70
ALTEZZA_MANIGLIA_MM = 1050


def svg_porta(
    larghezza_mm: int,
    altezza_mm: int,
    porta,  # porte.Porta
    ante: list[AntaDisegno],
    colore: str | None = None,
    lato_vista: str = "interno",
) -> str:
    """Disegno della porta: cassa senza traverso in basso, ante con pannello, vetro o oblò, maniglia e simboli.

    Battente: linee dagli angoli delle cerniere al lato maniglia (tratteggiate se la porta si apre verso
    l'altra parte, come per le finestre). Scorrevole a scomparsa: controtelaio tratteggiato nel muro dal lato in
    cui scorre; a ridosso: binario sopra. Libro e soffietto: linee di piega; rototraslante: asse tratteggiato.
    """
    colore = colore or "#F1ECE1"
    linea = "#E8E8E8" if _scuro(colore) else "#2B2B2B"
    spessore = max(larghezza_mm, altezza_mm) / 220
    margine = max(larghezza_mm, altezza_mm) * 0.04
    parti: list[str] = []
    C = CASSA_PORTA_MM
    vetro = "#CFE3EC"

    def rett(x, y, w, h, riempi, tratto=linea, extra=""):
        parti.append(
            f'<rect x="{x:.1f}" y="{y:.1f}" width="{max(w, 0):.1f}" height="{max(h, 0):.1f}" fill="{riempi}" '
            f'stroke="{tratto}" stroke-width="{spessore:.2f}" {extra}/>'
        )

    def segmento(x1, y1, x2, y2, tratteggio=False, colore_linea=NERO):
        dash = f' stroke-dasharray="{spessore * 4:.1f} {spessore * 3:.1f}"' if tratteggio else ""
        parti.append(
            f'<line x1="{x1:.1f}" y1="{y1:.1f}" x2="{x2:.1f}" y2="{y2:.1f}" stroke="{colore_linea}" '
            f'stroke-width="{spessore * 0.8:.2f}"{dash}/>'
        )

    elenco = list(ante) or [AntaDisegno(larghezza_mm, "battente", "sinistra")]
    if lato_vista == "esterno":
        elenco = [
            dataclasses.replace(a, lato={"sinistra": "destra", "destra": "sinistra"}.get(a.lato or ""))
            for a in reversed(elenco)
        ]
    luce_x, luce_w = C, larghezza_mm - 2 * C
    luce_y, luce_h = C, altezza_mm - C
    w_anta = luce_w / len(elenco)
    sinistra = destra = sopra = 0.0

    # Scorrevoli: controtelaio nel muro o binario sopra, dal lato in cui scorre ogni anta.
    if porta.scorrevole:
        for i, a in enumerate(elenco):
            verso = a.lato or ("sinistra" if i == 0 else "destra")
            if porta.tipo == "scorrevole_scomparsa":
                x = -w_anta if verso == "sinistra" else larghezza_mm
                rett(x, luce_y, w_anta, luce_h, "none", GRIGIO,
                     f'stroke-dasharray="{spessore * 4:.1f} {spessore * 3:.1f}"')
            else:
                sopra = C * 0.9
            if verso == "sinistra":
                sinistra = max(sinistra, w_anta - (C if porta.tipo == "scorrevole_ridosso" else 0))
            else:
                destra = max(destra, w_anta - (C if porta.tipo == "scorrevole_ridosso" else 0))

    if porta.tipo == "scorrevole_ridosso":
        # Binario sopra la porta, lungo tutta la corsa delle ante.
        rett(-sinistra, -sopra, larghezza_mm + sinistra + destra, C * 0.6, GRIGIO, GRIGIO)
    # Cassa (coprifilo) su tre lati e pavimento.
    rett(0, 0, larghezza_mm, C, colore)
    rett(0, 0, C, altezza_mm, colore)
    rett(larghezza_mm - C, 0, C, altezza_mm, colore)
    if porta.blindata:
        rett(C, altezza_mm - C * 0.25, luce_w, C * 0.25, GRIGIO, GRIGIO)  # soglia
    segmento(-sinistra - margine * 0.5, altezza_mm, larghezza_mm + destra + margine * 0.5, altezza_mm,
             colore_linea=GRIGIO)

    for i, a in enumerate(elenco):
        # A ridosso l'anta copre anche la cassa (sta davanti al muro).
        sporge = C if porta.tipo == "scorrevole_ridosso" else 0
        x, w = luce_x + i * w_anta, w_anta
        if i == 0:
            x, w = x - sporge, w + sporge
        if i == len(elenco) - 1:
            w += sporge
        y, h = luce_y - sporge / 2, luce_h - 10 + sporge / 2
        rett(x, y, w, h, colore)
        # Pannello: riquadri della lavorata, vetro, oblò.
        if porta.lavorata:
            rett(x + w * 0.15, y + h * 0.08, w * 0.7, h * 0.38, colore)
            rett(x + w * 0.15, y + h * 0.52, w * 0.7, h * 0.4, colore)
        if porta.vetro:
            rett(x + w * 0.18, y + h * (0.11 if porta.lavorata else 0.1), w * 0.64, h * 0.32 if porta.lavorata else h * 0.5,
                 vetro)
        if porta.oblo:
            r = min(w * 0.22, 180)
            parti.append(f'<circle cx="{x + w / 2:.1f}" cy="{y + h * 0.3:.1f}" r="{r:.1f}" fill="{vetro}" '
                         f'stroke="{linea}" stroke-width="{spessore:.2f}"/>')
        if porta.sigla:
            t = min(w, h) * 0.07
            parti.append(f'<text x="{x + w / 2:.1f}" y="{y + h * 0.06 + t:.1f}" font-size="{t:.1f}" text-anchor="middle" '
                         f'fill="{GRIGIO}" font-family="sans-serif">{escape(porta.sigla)}</text>')
        ym = altezza_mm - ALTEZZA_MANIGLIA_MM
        maniglia_w, maniglia_h = max(w * 0.025, 18), 140

        def maniglia(lato_maniglia: str):
            mx = x + w - 60 - maniglia_w if lato_maniglia == "destra" else x + 60
            rett(mx, ym - maniglia_h / 2, maniglia_w, maniglia_h, linea)
            if porta.blindata and lato_vista == "esterno":
                parti.append(f'<circle cx="{mx + maniglia_w / 2:.1f}" cy="{ym - maniglia_h:.1f}" r="{maniglia_w:.1f}" '
                             f'fill="{linea}"/>')

        if a.apertura in ("battente", "battente_esterna") and a.lato in ("sinistra", "destra"):
            tratteggio = (lato_vista == "esterno") != (a.apertura == "battente_esterna")
            cerniera_x = x if a.lato == "sinistra" else x + w
            maniglia_x = x + w if a.lato == "sinistra" else x
            segmento(cerniera_x, y, maniglia_x, y + h / 2, tratteggio)
            segmento(cerniera_x, y + h, maniglia_x, y + h / 2, tratteggio)
            if not a.semifissa:
                maniglia("destra" if a.lato == "sinistra" else "sinistra")
        elif a.apertura == "scorrevole" and a.lato in ("sinistra", "destra"):
            _freccia_scorrevole(parti, a, x, y + h * 0.1, w, h * 0.5, spessore)
            maniglia("sinistra" if a.lato == "destra" else "destra")
        elif a.apertura == "libro" and a.lato in ("sinistra", "destra"):
            pieghe = 4 if porta.tipo == "soffietto" else 1
            for k in range(1, pieghe + 1):
                segmento(x + w * k / (pieghe + 1), y, x + w * k / (pieghe + 1), y + h, True)
            _freccia_scorrevole(parti, AntaDisegno(0, "scorrevole", a.lato), x, y + h * 0.1, w, h * 0.5, spessore)
            maniglia("sinistra" if a.lato == "destra" else "destra")
        elif a.apertura == "rototraslante" and a.lato in ("sinistra", "destra"):
            asse = x + (w * 0.33 if a.lato == "sinistra" else w * 0.67)
            segmento(asse, y, asse, y + h, True)
            _freccia_scorrevole(parti, AntaDisegno(0, "scorrevole", a.lato), x, y + h * 0.1, w, h * 0.5, spessore)
            maniglia("sinistra" if a.lato == "destra" else "destra")

    # Quote come per le finestre.
    quota = margine * 0.6
    testo = max(larghezza_mm, altezza_mm) * 0.035
    parti.append(
        f'<text x="{larghezza_mm / 2:.1f}" y="{altezza_mm + quota + testo:.1f}" font-size="{testo:.1f}" '
        f'text-anchor="middle" fill="{GRIGIO}" font-family="sans-serif">{larghezza_mm} mm</text>'
    )
    xq = larghezza_mm + destra + quota
    parti.append(
        f'<text x="{xq:.1f}" y="{altezza_mm / 2:.1f}" font-size="{testo:.1f}" text-anchor="middle" fill="{GRIGIO}" '
        f'font-family="sans-serif" transform="rotate(90 {xq:.1f} {altezza_mm / 2:.1f})">{altezza_mm} mm</text>'
    )
    titolo = escape(f"Porta {larghezza_mm} × {altezza_mm} mm, vista {lato_vista}")
    vista = (f"{-margine - sinistra:.1f} {-margine - sopra:.1f} {larghezza_mm + sinistra + destra + 2.5 * margine:.1f} "
             f"{altezza_mm + sopra + 2.5 * margine:.1f}")
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="{vista}" role="img" aria-label="{titolo}">'
        f"<title>{titolo}</title>{''.join(parti)}</svg>"
    )


# =====================================================================
# Inferriate (specifica 03, Allegato U): "disegno semplice" del listino, da sola o sopra la finestra.
# =====================================================================

FERRO = "#3A3D40"
PIATTO_MM = 40  # telaio e traversi in piatto
TONDO_MM = 16  # barre verticali
PASSO_BARRE_MM = 120


def _inferriata(parti: list[str], x0: float, y0: float, w: float, h: float, apribile: bool, snodo: bool,
                ante: int, lato: str | None, spessore: float, colore: str = FERRO, opacita: float = 1.0) -> None:
    """Inferriata nel riquadro: telaio, barre verticali a circa 120 mm, 2 traversi a 1/3 e 2/3, e per le apribili
    cerniere, serratura e snodi. lato = lato delle cerniere (1 anta) nella vista che si sta disegnando."""
    op = f' fill-opacity="{opacita}" stroke-opacity="{opacita}"' if opacita < 1 else ""

    def piena(x, y, ww, hh, riempi=colore):
        parti.append(f'<rect x="{x:.1f}" y="{y:.1f}" width="{max(ww, 0):.1f}" height="{max(hh, 0):.1f}" '
                     f'fill="{riempi}"{op}/>')

    n = ante if apribile and ante in (1, 2) else 1
    lw = w / n
    for k in range(n):
        ax = x0 + k * lw
        # Telaio dell'anta (o dell'inferriata fissa).
        piena(ax, y0, lw, PIATTO_MM)
        piena(ax, y0 + h - PIATTO_MM, lw, PIATTO_MM)
        piena(ax, y0, PIATTO_MM, h)
        piena(ax + lw - PIATTO_MM, y0, PIATTO_MM, h)
        for frazione in (1 / 3, 2 / 3):
            piena(ax, y0 + h * frazione - PIATTO_MM * 0.4, lw, PIATTO_MM * 0.8)
        interno = lw - 2 * PIATTO_MM
        barre = max(int(round(interno / PASSO_BARRE_MM)) - 1, 1)
        passo = interno / (barre + 1)
        for b in range(1, barre + 1):
            piena(ax + PIATTO_MM + b * passo - TONDO_MM / 2, y0, TONDO_MM, h)
        if apribile:
            if snodo:
                # Snodo a metà anta: montante doppio con le cerniere della piega e linea tratteggiata.
                xs = ax + lw / 2
                piena(xs - PIATTO_MM / 2, y0, PIATTO_MM, h)
                for frazione in (0.15, 0.85):
                    piena(xs - PIATTO_MM * 0.75, y0 + h * frazione - PIATTO_MM, PIATTO_MM * 1.5, PIATTO_MM * 2, NERO)
                dash = f' stroke-dasharray="{spessore * 4:.1f} {spessore * 3:.1f}"'
                parti.append(f'<line x1="{xs:.1f}" y1="{y0:.1f}" x2="{xs:.1f}" y2="{y0 + h:.1f}" stroke="#FFFFFF" '
                             f'stroke-width="{spessore * 0.8:.2f}"{dash}{op}/>')
            cerniere = (("sinistra" if k == 0 else "destra") if n == 2 else (lato or "sinistra"))
            xc = ax - PIATTO_MM * 0.5 if cerniere == "sinistra" else ax + lw - PIATTO_MM * 0.5
            for frazione in (0.15, 0.85):
                piena(xc, y0 + h * frazione - PIATTO_MM, PIATTO_MM, PIATTO_MM * 2, NERO)
        if apribile and n == 1:
            xs = ax + lw - PIATTO_MM * 2.2 if (lato or "sinistra") == "sinistra" else ax + PIATTO_MM * 1.2
            piena(xs, y0 + h / 2 - PIATTO_MM * 1.5, PIATTO_MM, PIATTO_MM * 3, NERO)
    if apribile and n == 2:
        piena(x0 + w / 2 - PIATTO_MM * 0.5, y0 + h / 2 - PIATTO_MM * 1.5, PIATTO_MM, PIATTO_MM * 3, NERO)


def svg_inferriata(larghezza_mm: int, altezza_mm: int, apribile: bool, snodo: bool, ante: int,
                   lato: str | None, lato_vista: str = "esterno") -> str:
    """Inferriata da sola (Allegato U). lato = cerniere viste dall'esterno; dall'interno è specchiata."""
    if lato_vista == "interno":
        lato = {"sinistra": "destra", "destra": "sinistra"}.get(lato or "")
    spessore = max(larghezza_mm, altezza_mm) / 220
    margine = max(larghezza_mm, altezza_mm) * 0.04
    parti: list[str] = []
    _inferriata(parti, 0, 0, larghezza_mm, altezza_mm, apribile, snodo, ante, lato, spessore)
    quota = margine * 0.6
    testo = max(larghezza_mm, altezza_mm) * 0.035
    parti.append(
        f'<text x="{larghezza_mm / 2:.1f}" y="{altezza_mm + quota + testo:.1f}" font-size="{testo:.1f}" '
        f'text-anchor="middle" fill="{GRIGIO}" font-family="sans-serif">{larghezza_mm} mm</text>'
    )
    xq = larghezza_mm + quota
    parti.append(
        f'<text x="{xq:.1f}" y="{altezza_mm / 2:.1f}" font-size="{testo:.1f}" text-anchor="middle" fill="{GRIGIO}" '
        f'font-family="sans-serif" transform="rotate(90 {xq:.1f} {altezza_mm / 2:.1f})">{altezza_mm} mm</text>'
    )
    titolo = escape(f"Inferriata {larghezza_mm} × {altezza_mm} mm, vista {lato_vista}")
    vista = f"{-margine:.1f} {-margine:.1f} {larghezza_mm + 2.5 * margine:.1f} {altezza_mm + 2.5 * margine:.1f}"
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="{vista}" role="img" aria-label="{titolo}">'
        f"<title>{titolo}</title>{''.join(parti)}</svg>"
    )


# ---------- Tapparelle (Allegato Z) ----------

CINGHIA_FUORI_MM = 60  # la cinghia scende accanto alla finestra, sul muro
AVVOLGITORE_MM = 50
CASSONETTO_DA_SOLO = "#E4E1DA"
GUIDE_TAPPARELLA = "#B8B8B8"


def _telo(parti: list[str], x0: float, y0: float, w: float, h: float, colore: str, passo: int,
          spessore: float) -> None:
    """Telo a stecche orizzontali con il terminale in basso più spesso."""
    if w <= 0 or h <= 0:
        return
    linea = "#E8E8E8" if _scuro(colore) else "#555555"
    terminale = min(passo * 1.2, h / 3)
    parti.append(f'<rect x="{x0:.1f}" y="{y0:.1f}" width="{w:.1f}" height="{h:.1f}" fill="{colore}" '
                 f'stroke="{linea}" stroke-width="{spessore * 0.6:.2f}"/>')
    y = y0 + passo
    while y < y0 + h - terminale:
        parti.append(f'<line x1="{x0:.1f}" y1="{y:.1f}" x2="{x0 + w:.1f}" y2="{y:.1f}" stroke="{linea}" '
                     f'stroke-width="{spessore * 0.35:.2f}"/>')
        y += passo
    parti.append(f'<rect x="{x0:.1f}" y="{y0 + h - terminale:.1f}" width="{w:.1f}" height="{terminale:.1f}" '
                 f'fill="{linea}" fill-opacity="0.55"/>')


def _motore(parti: list[str], x0: float, x1: float, y_cassonetto: float, lato: str, spessore: float) -> None:
    """Simbolo del motore nel cassonetto, dal lato del comando."""
    h = CASSONETTO_TAPPARELLA_MM * 0.5
    w = h * 1.6
    x = x0 + CASSONETTO_TAPPARELLA_MM * 0.3 if lato == "sinistra" else x1 - CASSONETTO_TAPPARELLA_MM * 0.3 - w
    y = y_cassonetto + (CASSONETTO_TAPPARELLA_MM - h) / 2
    parti.append(f'<rect x="{x:.1f}" y="{y:.1f}" width="{w:.1f}" height="{h:.1f}" rx="{h * 0.2:.1f}" fill="{NERO}"/>')
    parti.append(f'<text x="{x + w / 2:.1f}" y="{y + h / 2:.1f}" font-size="{h * 0.7:.1f}" text-anchor="middle" '
                 f'dominant-baseline="middle" fill="#FFFFFF" font-family="sans-serif">M</text>')


def _cinghia(parti: list[str], x: float, y0: float, altezza: float, spessore: float) -> None:
    """Cinghia che scende dal cassonetto fino all'avvolgitore, a circa metà altezza."""
    y1 = altezza * 0.55
    parti.append(f'<line x1="{x:.1f}" y1="{y0:.1f}" x2="{x:.1f}" y2="{y1:.1f}" stroke="{NERO}" '
                 f'stroke-width="{spessore * 0.8:.2f}"/>')
    parti.append(f'<rect x="{x - AVVOLGITORE_MM / 2:.1f}" y="{y1:.1f}" width="{AVVOLGITORE_MM:.1f}" '
                 f'height="{AVVOLGITORE_MM * 3:.1f}" rx="{AVVOLGITORE_MM * 0.2:.1f}" fill="{NERO}"/>')


def svg_tapparella(larghezza_mm: int, altezza_mm: int, passo_mm: int, colore_telo: str | None, motore: bool,
                   lato_comando: str | None, lato_vista: str = "esterno") -> str:
    """Tapparella da sola (Allegato Z): cassonetto, guide, telo tutto abbassato, motore o cinghia.

    lato_comando è visto dall'interno; dall'esterno il disegno è specchiato e la cinghia non si vede."""
    lato = lato_comando or "destra"
    if lato_vista == "esterno":
        lato = "sinistra" if lato == "destra" else "destra"
    spessore = max(larghezza_mm, altezza_mm) / 220
    margine = max(larghezza_mm, altezza_mm) * 0.04
    parti: list[str] = []
    cas = CASSONETTO_TAPPARELLA_MM
    parti.append(f'<rect x="0" y="{-cas}" width="{larghezza_mm}" height="{cas}" fill="{CASSONETTO_DA_SOLO}" '
                 f'stroke="#2B2B2B" stroke-width="{spessore:.2f}"/>')
    for x in (0, larghezza_mm - GUIDA_MM):
        parti.append(f'<rect x="{x}" y="0" width="{GUIDA_MM}" height="{altezza_mm}" fill="{GUIDE_TAPPARELLA}" '
                     f'stroke="#2B2B2B" stroke-width="{spessore * 0.6:.2f}"/>')
    _telo(parti, GUIDA_MM, 0, larghezza_mm - 2 * GUIDA_MM, altezza_mm,
          colore_telo or "#D5D5D5", passo_mm, spessore)
    sinistra = destra = 0.0
    if motore:
        _motore(parti, 0, larghezza_mm, -cas, lato, spessore)
    elif lato_vista == "interno":
        xc = -CINGHIA_FUORI_MM if lato == "sinistra" else larghezza_mm + CINGHIA_FUORI_MM
        _cinghia(parti, xc, 0, altezza_mm, spessore)
        if lato == "sinistra":
            sinistra = CINGHIA_FUORI_MM + AVVOLGITORE_MM
        else:
            destra = CINGHIA_FUORI_MM + AVVOLGITORE_MM
    quota = margine * 0.6
    testo = max(larghezza_mm, altezza_mm) * 0.035
    parti.append(
        f'<text x="{larghezza_mm / 2:.1f}" y="{altezza_mm + quota + testo:.1f}" font-size="{testo:.1f}" '
        f'text-anchor="middle" fill="{GRIGIO}" font-family="sans-serif">{larghezza_mm} mm</text>'
    )
    xq = larghezza_mm + destra + quota
    parti.append(
        f'<text x="{xq:.1f}" y="{altezza_mm / 2:.1f}" font-size="{testo:.1f}" text-anchor="middle" fill="{GRIGIO}" '
        f'font-family="sans-serif" transform="rotate(90 {xq:.1f} {altezza_mm / 2:.1f})">{altezza_mm} mm</text>'
    )
    titolo = escape(f"Tapparella {larghezza_mm} × {altezza_mm} mm, vista {lato_vista}")
    vista = (f"{-margine - sinistra:.1f} {-margine - cas:.1f} {larghezza_mm + sinistra + destra + 2.5 * margine:.1f} "
             f"{altezza_mm + cas + 2.5 * margine:.1f}")
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="{vista}" role="img" aria-label="{titolo}">'
        f"<title>{titolo}</title>{''.join(parti)}</svg>"
    )


# =====================================================================
# Parapetti, recinzioni e cancelli (specifica 03, Allegato X): vista di fronte, "disegno semplice" del listino.
# =====================================================================

COLORI_PARAPETTO = {"ferro": FERRO, "inox": "#B8BEC4", "legno": "#8B5A2B"}
VETRO_PARAPETTO = "#BFE3F2"
LED = "#FFD400"
PENDENZA_GRADI = 30  # parapetti inclinati: pendenza fissa di una scala normale (Allegato X, X.3)
PASSO_MONTANTI_MM = 1000
PASSO_MONTANTI_RECINZIONE_MM = 2000
MODULO_VETRO_MM = 1000
LUCE_BACCHETTE_MM = 100
BACCHETTA_MM = 14
MONTANTE_MM = 50
CORRIMANO_MM = 50


def _linea(parti: list[str], x1, y1, x2, y2, colore: str, larghezza: float, extra: str = "") -> None:
    parti.append(f'<line x1="{x1:.1f}" y1="{y1:.1f}" x2="{x2:.1f}" y2="{y2:.1f}" stroke="{colore}" '
                 f'stroke-width="{larghezza:.1f}"{extra}/>')


def _quote_e_svg(parti: list[str], w: float, h: float, testo_l: str, testo_h: str, titolo: str) -> str:
    margine = max(w, h) * 0.04
    quota = margine * 0.6
    testo = max(w, h) * 0.035
    parti.append(
        f'<text x="{w / 2:.1f}" y="{h + quota + testo:.1f}" font-size="{testo:.1f}" '
        f'text-anchor="middle" fill="{GRIGIO}" font-family="sans-serif">{testo_l}</text>'
    )
    xq = w + quota
    parti.append(
        f'<text x="{xq:.1f}" y="{h / 2:.1f}" font-size="{testo:.1f}" text-anchor="middle" fill="{GRIGIO}" '
        f'font-family="sans-serif" transform="rotate(90 {xq:.1f} {h / 2:.1f})">{testo_h}</text>'
    )
    titolo = escape(titolo)
    vista = f"{-margine:.1f} {-margine:.1f} {w + 2.5 * margine:.1f} {h + 2.5 * margine:.1f}"
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="{vista}" role="img" aria-label="{titolo}">'
        f"<title>{titolo}</title>{''.join(parti)}</svg>"
    )


def svg_parapetto(lunghezza_mm: int, altezza_mm: int, parapetto, sale_verso: str | None = None) -> str:
    """Parapetto o recinzione (Allegato X). `parapetto` è un parapetti.Parapetto; per gli inclinati la lunghezza è
    misurata lungo la pendenza e `sale_verso` (sinistra/destra) dice da che parte sale. Uguale dalle due viste."""
    inclinato = parapetto.inclinato
    angolo = math.radians(PENDENZA_GRADI) if inclinato else 0.0
    w = lunghezza_mm * math.cos(angolo)
    salita = lunghezza_mm * math.sin(angolo)
    destra = (sale_verso or "destra") == "destra"

    def pavimento(x: float) -> float:
        """Quota del pavimento (o della linea dei gradini) alla distanza x da sinistra."""
        if not inclinato:
            return altezza_mm
        return altezza_mm + salita * ((1 - x / w) if destra else (x / w))

    h_tot = altezza_mm + salita
    parti: list[str] = []
    # Pavimento o linea della scala.
    _linea(parti, -w * 0.03, pavimento(-w * 0.03) if inclinato else altezza_mm, w * 1.03,
           pavimento(w * 1.03) if inclinato else altezza_mm, GRIGIO, max(w, h_tot) / 300)
    corrimano = COLORI_PARAPETTO.get(parapetto.corrimano or "", None)
    struttura = COLORI_PARAPETTO.get(parapetto.materiale, FERRO)

    if parapetto.vetro:
        base = 100
        moduli = max(round(lunghezza_mm / MODULO_VETRO_MM), 1)
        fuga = 20
        passo = w / moduli
        for k in range(moduli):
            x0, x1 = k * passo + fuga / 2, (k + 1) * passo - fuga / 2
            y_top = altezza_mm * 0.04
            parti.append(f'<rect x="{x0:.1f}" y="{y_top:.1f}" width="{x1 - x0:.1f}" '
                         f'height="{altezza_mm - base - y_top:.1f}" fill="{VETRO_PARAPETTO}" fill-opacity="0.7" '
                         f'stroke="#7FB8CF" stroke-width="{max(w, h_tot) / 400:.1f}"/>')
        parti.append(f'<rect x="0" y="{altezza_mm - base:.1f}" width="{w:.1f}" height="{base}" fill="{GRIGIO}"/>')
        if corrimano:
            _linea(parti, 0, CORRIMANO_MM / 2, w, CORRIMANO_MM / 2, corrimano, CORRIMANO_MM,
                   ' stroke-linecap="round"')
            if parapetto.led:
                _linea(parti, 0, CORRIMANO_MM + 12, w, CORRIMANO_MM + 12, LED, 18)
        else:
            _linea(parti, 0, altezza_mm * 0.04, w, altezza_mm * 0.04, GRIGIO, 20)
        return _quote_e_svg(parti, w, h_tot, f"{lunghezza_mm} mm", f"{altezza_mm} mm",
                            f"Parapetto in vetro {lunghezza_mm} × {altezza_mm} mm")

    recinzione = parapetto.tipo == "recinzione"
    passo_montanti = PASSO_MONTANTI_RECINZIONE_MM if recinzione else PASSO_MONTANTI_MM
    campate = max(round(lunghezza_mm / passo_montanti), 1)
    alto = CORRIMANO_MM * 1.5  # traverso alto, sotto il corrimano
    basso = 100  # traverso basso, sopra il pavimento

    def cima(x: float) -> float:
        return pavimento(x) - altezza_mm

    # Bacchette verticali a luce di circa 100 mm.
    passo = LUCE_BACCHETTE_MM + BACCHETTA_MM
    bacchette = max(int(w / passo), 1)
    for b in range(1, bacchette):
        x = b * w / bacchette
        _linea(parti, x, cima(x) + alto, x, pavimento(x) - basso, struttura, BACCHETTA_MM)
    # Traversi alto e basso.
    _linea(parti, 0, cima(0) + alto, w, cima(w) + alto, struttura, 30)
    _linea(parti, 0, pavimento(0) - basso, w, pavimento(w) - basso, struttura, 30)
    # Montanti.
    for k in range(campate + 1):
        x = min(max(k * w / campate, MONTANTE_MM / 2), w - MONTANTE_MM / 2)
        _linea(parti, x, cima(x) + (0 if recinzione else CORRIMANO_MM / 2), x, pavimento(x), struttura, MONTANTE_MM)
    if corrimano and not recinzione:
        _linea(parti, 0, cima(0) + CORRIMANO_MM / 2, w, cima(w) + CORRIMANO_MM / 2, corrimano, CORRIMANO_MM,
               ' stroke-linecap="round"')
    nome = "Recinzione" if recinzione else ("Parapetto inclinato" if inclinato else "Parapetto")
    return _quote_e_svg(parti, w, h_tot, f"{lunghezza_mm} mm", f"{altezza_mm} mm",
                        f"{nome} {lunghezza_mm} × {altezza_mm} mm")


def svg_cancello(larghezza_mm: int, altezza_mm: int, scorrevole: bool, lato: str | None,
                 lato_vista: str = "esterno") -> str:
    """Cancello (Allegato X): 2 ante battenti con cerniere ai lati, oppure scorrevole con binario a terra.
    lato = verso di apertura dello scorrevole visto dall'esterno; dall'interno è specchiato."""
    if lato_vista == "interno":
        lato = {"sinistra": "destra", "destra": "sinistra"}.get(lato or "")
    spessore = max(larghezza_mm, altezza_mm) / 220
    parti: list[str] = []
    w, h = larghezza_mm, altezza_mm
    piede = 60  # luce da terra

    def anta(x0: float, lw: float) -> None:
        y0, y1 = 0, h - piede
        for x1, ya, x2, yb in ((x0, y0, x0 + lw, y0), (x0, y1, x0 + lw, y1), (x0, y0, x0, y1),
                               (x0 + lw, y0, x0 + lw, y1)):
            _linea(parti, x1, ya, x2, yb, FERRO, PIATTO_MM)
        _linea(parti, x0, (y0 + y1) * 0.75, x0 + lw, (y0 + y1) * 0.75, FERRO, PIATTO_MM)
        bacchette = max(int(lw / (LUCE_BACCHETTE_MM + BACCHETTA_MM)), 1)
        for b in range(1, bacchette):
            x = x0 + b * lw / bacchette
            _linea(parti, x, y0, x, y1, FERRO, BACCHETTA_MM * 1.2)

    if scorrevole:
        anta(0, w)
        verso = -1 if lato == "sinistra" else 1
        # Binario a terra, che prosegue dal lato verso cui si apre.
        x_fine = w + w * 0.9 if verso > 0 else -w * 0.9
        _linea(parti, min(0, x_fine), h - piede / 3, max(w, x_fine), h - piede / 3, GRIGIO, piede / 2,
               ' stroke-dasharray="60 30"')
        _freccia_scorrevole(parti, AntaDisegno(0, "scorrevole", lato or "destra"), 0, h * 0.15, w, h * 0.4,
                            spessore)
        xs = w - PIATTO_MM * 3 if verso < 0 else PIATTO_MM * 2
        parti.append(f'<rect x="{xs:.1f}" y="{h / 2 - PIATTO_MM * 2:.1f}" width="{PIATTO_MM:.1f}" '
                     f'height="{PIATTO_MM * 4:.1f}" fill="{NERO}"/>')
    else:
        anta(0, w / 2)
        anta(w / 2, w / 2)
        for xc in (-PIATTO_MM * 0.4, w - PIATTO_MM * 0.6):
            for frazione in (0.15, 0.8):
                parti.append(f'<rect x="{xc:.1f}" y="{h * frazione:.1f}" width="{PIATTO_MM:.1f}" '
                             f'height="{PIATTO_MM * 2.5:.1f}" fill="{NERO}"/>')
        parti.append(f'<rect x="{w / 2 - PIATTO_MM * 0.6:.1f}" y="{h / 2 - PIATTO_MM * 2:.1f}" '
                     f'width="{PIATTO_MM * 1.2:.1f}" height="{PIATTO_MM * 4:.1f}" fill="{NERO}"/>')
    if scorrevole:
        x_a, x_b = (-w * 0.93, w * 1.03) if lato == "sinistra" else (-w * 0.03, w * 1.93)
    else:
        x_a, x_b = -w * 0.03, w * 1.03
    _linea(parti, x_a, h, x_b, h, GRIGIO, max(w, h) / 300)
    svg_ = _quote_e_svg(parti, w, h, f"{larghezza_mm} mm", f"{altezza_mm} mm",
                        f"Cancello {larghezza_mm} × {altezza_mm} mm, vista {lato_vista}")
    if scorrevole:
        # Il binario esce dal riquadro del cancello: si allarga il viewBox verso il lato di apertura.
        margine = max(w, h) * 0.04
        x0 = -margine - (w * 0.95 if lato == "sinistra" else 0)
        larghezza_vista = w + 2.5 * margine + w * 0.95
        svg_ = re.sub(r'viewBox="[^"]+"', f'viewBox="{x0:.1f} {-margine:.1f} {larghezza_vista:.1f} '
                      f'{h + 2.5 * margine:.1f}"', svg_, count=1)
    return svg_


# =====================================================================
# Zanzariere (specifica 03, Allegato Y): da sola; sopra la finestra si disegna con i complementi.
# =====================================================================

ALLUMINIO = "#C9CDD1"  # "colore da campionario": il disegno resta neutro
TELAIO_ZANZARIERA_MM = 25
CASSONETTO_ZAN_MM = 50  # squadrato 50 mm (100 mm le motorizzate), dalla descrizione del listino
CASSONETTO_ZAN_MOTORE_MM = 100
BARRA_ZANZARIERA_MM = 40


def svg_zanzariera(larghezza_mm: int, altezza_mm: int, tipo: str, motorizzata: bool = False, ante: int = 1,
                   lato: str | None = None, lato_vista: str = "esterno") -> str:
    """Zanzariera da sola (Allegato Y). tipo: "verticale", "orizzontale" o "fissa".

    Verticale: cassonetto in alto, guide ai lati, barra maniglia in basso, freccia verso il basso.
    Orizzontale: cassonetto sul lato (lato = visto dall'esterno; 2 ante = un cassonetto per lato e chiusura al
    centro), guide sopra e sotto, barra maniglia dall'altra parte. Fissa: telaio e rete. Dall'interno è specchiata.
    """
    if lato_vista == "interno":
        lato = {"sinistra": "destra", "destra": "sinistra"}.get(lato or "sinistra")
    w, h = float(larghezza_mm), float(altezza_mm)
    spessore = max(w, h) / 220
    margine = max(w, h) * 0.04
    linea = "#2B2B2B"
    parti: list[str] = []

    def rett(x, y, ww, hh, riempi=ALLUMINIO):
        parti.append(f'<rect x="{x:.1f}" y="{y:.1f}" width="{max(ww, 0):.1f}" height="{max(hh, 0):.1f}" '
                     f'fill="{riempi}" stroke="{linea}" stroke-width="{spessore * 0.7:.2f}"/>')

    def freccia(x1, y1, x2, y2):
        lunghezza = math.hypot(x2 - x1, y2 - y1) or 1
        ux, uy = (x2 - x1) / lunghezza, (y2 - y1) / lunghezza
        punta = max(w, h) * 0.03
        parti.append(f'<line x1="{x1:.1f}" y1="{y1:.1f}" x2="{x2 - ux * punta:.1f}" y2="{y2 - uy * punta:.1f}" '
                     f'stroke="{NERO}" stroke-width="{spessore * 0.9:.2f}"/>')
        bx, by = x2 - ux * punta * 1.6, y2 - uy * punta * 1.6
        parti.append(f'<path d="M{x2:.1f} {y2:.1f} L{bx - uy * punta:.1f} {by + ux * punta:.1f} '
                     f'L{bx + uy * punta:.1f} {by - ux * punta:.1f} Z" fill="{NERO}"/>')

    def motore(cx, cy, r):
        parti.append(f'<circle cx="{cx:.1f}" cy="{cy:.1f}" r="{r:.1f}" fill="#FFFFFF" stroke="{NERO}" '
                     f'stroke-width="{spessore * 0.6:.2f}"/>')
        parti.append(f'<text x="{cx:.1f}" y="{cy:.1f}" font-size="{r * 1.3:.1f}" text-anchor="middle" '
                     f'dominant-baseline="central" fill="{NERO}" font-family="sans-serif">M</text>')

    # Rete su tutta la luce.
    passo = max(w, h) / 60
    parti.append(
        f'<defs><pattern id="rete-zanzariera" width="{passo:.1f}" height="{passo:.1f}" patternUnits="userSpaceOnUse">'
        f'<path d="M0 0 L{passo:.1f} 0 M0 0 L0 {passo:.1f}" stroke="{GRIGIO}" stroke-width="{spessore * 0.5:.2f}"/>'
        f'</pattern></defs>'
    )
    parti.append(f'<rect x="0" y="0" width="{w:.1f}" height="{h:.1f}" fill="url(#rete-zanzariera)" '
                 f'stroke="{linea}" stroke-width="{spessore * 0.7:.2f}"/>')
    t = TELAIO_ZANZARIERA_MM
    cas = CASSONETTO_ZAN_MOTORE_MM if motorizzata else CASSONETTO_ZAN_MM
    if tipo == "orizzontale":
        rett(0, 0, w, t)  # guida sopra
        rett(0, h - t, w, t)  # guida sotto
        if ante == 2:
            rett(0, 0, cas, h)
            rett(w - cas, 0, cas, h)
            rett(w / 2 - BARRA_ZANZARIERA_MM, t, BARRA_ZANZARIERA_MM, h - 2 * t)
            rett(w / 2, t, BARRA_ZANZARIERA_MM, h - 2 * t)
            freccia(cas * 1.5, h / 2, w / 2 - BARRA_ZANZARIERA_MM * 2, h / 2)
            freccia(w - cas * 1.5, h / 2, w / 2 + BARRA_ZANZARIERA_MM * 3, h / 2)
        elif (lato or "sinistra") == "sinistra":
            rett(0, 0, cas, h)
            rett(w - t - BARRA_ZANZARIERA_MM, t, BARRA_ZANZARIERA_MM, h - 2 * t)
            rett(w - t, 0, t, h)
            freccia(cas * 1.5, h / 2, w - t - BARRA_ZANZARIERA_MM * 2, h / 2)
        else:
            rett(w - cas, 0, cas, h)
            rett(t, t, BARRA_ZANZARIERA_MM, h - 2 * t)
            rett(0, 0, t, h)
            freccia(w - cas * 1.5, h / 2, t + BARRA_ZANZARIERA_MM * 2, h / 2)
    elif tipo == "verticale":
        rett(0, 0, t, h)  # guide ai lati
        rett(w - t, 0, t, h)
        rett(0, 0, w, cas)  # cassonetto in alto
        rett(t, h - t - BARRA_ZANZARIERA_MM, w - 2 * t, BARRA_ZANZARIERA_MM)  # barra maniglia
        rett(0, h - t, w, t)
        freccia(w / 2, cas * 1.5 + h * 0.05, w / 2, h - t - BARRA_ZANZARIERA_MM * 2)
        if motorizzata:
            motore(w - t - cas * 0.6, cas / 2, cas * 0.35)
    else:  # fissa: telaio perimetrale
        rett(0, 0, w, t)
        rett(0, h - t, w, t)
        rett(0, 0, t, h)
        rett(w - t, 0, t, h)
    quota = margine * 0.6
    testo = max(w, h) * 0.035
    parti.append(
        f'<text x="{w / 2:.1f}" y="{h + quota + testo:.1f}" font-size="{testo:.1f}" '
        f'text-anchor="middle" fill="{GRIGIO}" font-family="sans-serif">{larghezza_mm} mm</text>'
    )
    xq = w + quota
    parti.append(
        f'<text x="{xq:.1f}" y="{h / 2:.1f}" font-size="{testo:.1f}" text-anchor="middle" fill="{GRIGIO}" '
        f'font-family="sans-serif" transform="rotate(90 {xq:.1f} {h / 2:.1f})">{altezza_mm} mm</text>'
    )
    titolo = escape(f"Zanzariera {larghezza_mm} × {altezza_mm} mm, vista {lato_vista}")
    vista = f"{-margine:.1f} {-margine:.1f} {w + 2.5 * margine:.1f} {h + 2.5 * margine:.1f}"
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="{vista}" role="img" aria-label="{titolo}">'
        f"<title>{titolo}</title>{''.join(parti)}</svg>"
    )


# =====================================================================
# Persiana da sola (specifica 03, Allegato AB): chiusa, con le ante lette dal nome della voce (persiane.py).
# =====================================================================

COLORE_PERSIANA = "#B9C4B1"  # verde-grigio chiaro: la tinta da campionario non cambia il disegno
TELAIO_PERSIANA_MM = 30
CARDINE_MM = 40


def svg_persiana(larghezza_mm: int, altezza_mm: int, sinistra: int, destra: int, tipo: str | None,
                 libro: bool = False, lato_vista: str = "esterno") -> str:
    """Persiana da sola chiusa (Allegato AB). sinistra/destra = pannelli per lato già nella vista (persiane.pannelli).

    Ogni pannello è un'anta disegnata come nel serramento (doghe o lamelle, `_anta_scuro`); a libro i pannelli
    dello stesso lato si piegano (linea tratteggiata), cardini sui lati esterni, spagnoletta dove si chiude.
    """
    w, h = float(larghezza_mm), float(altezza_mm)
    spessore = max(w, h) / 220
    margine = max(w, h) * 0.04
    linea = "#2B2B2B"
    parti: list[str] = []

    def rett(x, y, ww, hh, riempi, extra=""):
        parti.append(f'<rect x="{x:.1f}" y="{y:.1f}" width="{max(ww, 0):.1f}" height="{max(hh, 0):.1f}" '
                     f'fill="{riempi}" stroke="{linea}" stroke-width="{spessore * 0.7:.2f}" {extra}/>')

    def riga(x1, y1, x2, y2, colore_riga=None, fine=0.5, extra=""):
        parti.append(f'<line x1="{x1:.1f}" y1="{y1:.1f}" x2="{x2:.1f}" y2="{y2:.1f}" stroke="{colore_riga or linea}" '
                     f'stroke-width="{spessore * fine:.2f}" {extra}/>')

    t = TELAIO_PERSIANA_MM
    rett(-t, -t, w + 2 * t, h + 2 * t, ALLUMINIO)  # telaio lungo il perimetro
    totale = max(sinistra + destra, 1)
    largo = w / totale
    for k in range(totale):
        _anta_scuro(rett, riga, largo * k, largo, h, COLORE_PERSIANA, tipo)
    # Separazioni tra i pannelli: piega a libro tratteggiata, altrimenti battuta tra due ante.
    tratteggio = f'stroke-dasharray="{spessore * 4:.1f} {spessore * 3:.1f}"'
    for k in range(1, totale):
        x = largo * k
        stesso_lato = k < sinistra or k > sinistra
        if libro and stesso_lato:
            riga(x, 0, x, h, NERO, 1.2, tratteggio)
        else:
            riga(x, 0, x, h, NERO, 1.6)
    # Cardini sui lati esterni, a 15% e 85% dell'altezza.
    for x, n in ((0.0, sinistra), (w - CARDINE_MM / 2, destra)):
        if n:
            for y in (h * 0.15, h * 0.85):
                rett(x - CARDINE_MM / 4, y - CARDINE_MM / 2, CARDINE_MM / 2, CARDINE_MM, NERO)
    # Spagnoletta: dove si incontrano le ante, o sul lato opposto ai cardini se le ante sono da un lato solo.
    xs = largo * sinistra if sinistra and destra else (w - CARDINE_MM if sinistra else CARDINE_MM)
    rett(xs - CARDINE_MM / 4, h * 0.2, CARDINE_MM / 2, h * 0.6, ALLUMINIO)
    rett(xs - CARDINE_MM * 0.6, h * 0.5 - CARDINE_MM, CARDINE_MM * 1.2, CARDINE_MM * 0.5, NERO)
    quota = margine * 0.6 + t
    testo = max(w, h) * 0.035
    parti.append(
        f'<text x="{w / 2:.1f}" y="{h + quota + testo:.1f}" font-size="{testo:.1f}" '
        f'text-anchor="middle" fill="{GRIGIO}" font-family="sans-serif">{larghezza_mm} mm</text>'
    )
    xq = w + quota
    parti.append(
        f'<text x="{xq:.1f}" y="{h / 2:.1f}" font-size="{testo:.1f}" text-anchor="middle" fill="{GRIGIO}" '
        f'font-family="sans-serif" transform="rotate(90 {xq:.1f} {h / 2:.1f})">{altezza_mm} mm</text>'
    )
    titolo = escape(f"Persiana {larghezza_mm} × {altezza_mm} mm, vista {lato_vista}")
    m = margine + t
    vista = f"{-m:.1f} {-m:.1f} {w + 2.5 * m:.1f} {h + 2.5 * m:.1f}"
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="{vista}" role="img" aria-label="{titolo}">'
        f"<title>{titolo}</title>{''.join(parti)}</svg>"
    )


# =====================================================================
# Portoni e serrande (specifica 03, Allegato AD): vista esterna; dall'interno i lati sono specchiati.
# =====================================================================

PANNELLO_PORTONE = "#D5D5D5"
LAMIERA_PORTONE = "#C9CDD1"
TELO_RAPIDA = "#7A8794"
FINESTRATURA = "#BFE3F2"
CASSONETTO_PORTONE_MM = 300
GUIDA_PORTONE_MM = 60
PORTA_PEDONALE_MM = 900
GRECA_MM = 120  # passo delle greche verticali della lamiera
DOGA_MM = 120  # passo delle doghe orizzontali
TUBOLARE_MM = 77  # passo delle serrande a tubolari (dal listino: D 14 passo 77)


def _specchia(lato: str | None, lato_vista: str) -> str | None:
    if lato_vista == "interno" and lato in ("sinistra", "destra"):
        return "destra" if lato == "sinistra" else "sinistra"
    return lato


def _maniglia(parti: list[str], x: float, y: float, misura: float) -> None:
    parti.append(f'<rect x="{x - misura / 2:.1f}" y="{y - misura * 1.5:.1f}" width="{misura:.1f}" '
                 f'height="{misura * 3:.1f}" rx="{misura * 0.3:.1f}" fill="{NERO}"/>')


def _greche(parti: list[str], x0: float, y0: float, w: float, h: float, spessore: float) -> None:
    x = x0 + GRECA_MM
    while x < x0 + w - GRECA_MM / 3:
        _linea(parti, x, y0, x, y0 + h, "#7D8287", spessore * 0.35)
        x += GRECA_MM


def _doghe(parti: list[str], x0: float, y0: float, w: float, h: float, spessore: float) -> None:
    y = y0 + DOGA_MM
    while y < y0 + h - DOGA_MM / 3:
        _linea(parti, x0, y, x0 + w, y, "#7D8287", spessore * 0.3)
        y += DOGA_MM


def _rett(parti: list[str], x, y, w, h, riempi: str, spessore: float, extra: str = "") -> None:
    parti.append(f'<rect x="{x:.1f}" y="{y:.1f}" width="{w:.1f}" height="{h:.1f}" fill="{riempi}" '
                 f'stroke="#2B2B2B" stroke-width="{spessore:.2f}"{extra}/>')


def svg_portone(larghezza_mm: int, altezza_mm: int, portone, scelta: dict | None = None,
                lato_vista: str = "esterno") -> str:
    """Portone o serranda da solo (Allegato AD). `portone` è un portoni.Portone; `scelta` porta i lati visti
    dall'esterno: porta_pedonale (sinistra/centro/destra), verso (scorrevole), lato_motore (porta rapida),
    cerniere e verso_apertura (interno/esterno) per il battente."""
    scelta = scelta or {}
    w, h = larghezza_mm, altezza_mm
    spessore = max(w, h) / 220
    misura = max(w, h) * 0.015
    parti: list[str] = []
    sopra = 0.0  # spazio occupato sopra (cassonetti)
    lato_extra = 0.0  # spazio occupato da un lato (guida dello scorrevole)
    tipo = portone.tipo
    nome = {"sezionale": "Portone sezionale", "basculante": "Basculante", "scorrevole": "Portone scorrevole",
            "rapida": "Porta rapida", "serranda": "Serranda", "battente": "Portone a battente"}[tipo]

    if tipo == "sezionale":
        _rett(parti, 0, 0, w, h, PANNELLO_PORTONE, spessore)
        n = max(round(h / 550), 3)
        for k in range(1, n):
            _linea(parti, 0, h * k / n, w, h * k / n, "#555555", spessore * 0.8)
        for k in range(n):  # due scanalature per pannello
            for f in (1 / 3, 2 / 3):
                y = h * (k + f) / n
                _linea(parti, 0, y, w, y, "#8A8F94", spessore * 0.25)
        if portone.porta_pedonale:
            pw = min(PORTA_PEDONALE_MM, w * 0.4)
            ph = min(2000, h - 150)
            pos = _specchia(scelta.get("porta_pedonale") or "sinistra", lato_vista)
            x = {"sinistra": w * 0.08, "centro": (w - pw) / 2}.get(pos, w * 0.92 - pw)
            _rett(parti, x, h - ph, pw, ph, "none", spessore * 1.6)
            _maniglia(parti, x + pw * 0.85, h - ph * 0.5, misura)
        else:
            _maniglia(parti, w / 2, h - h / max(round(h / 550), 3) / 2, misura)
    elif tipo == "basculante":
        _rett(parti, 0, 0, w, h, LAMIERA_PORTONE if portone.finitura == "lamiera" else PANNELLO_PORTONE, spessore)
        (_greche if portone.finitura == "lamiera" else _doghe)(parti, 0, 0, w, h, spessore)
        _maniglia(parti, w / 2, h * 0.55, misura * 1.2)
    if tipo in ("sezionale", "basculante") and portone.motorizzato:
        # Motore a soffitto, dietro il portone: simbolo in alto al centro.
        _motore(parti, w / 2 - CASSONETTO_TAPPARELLA_MM, w / 2 + CASSONETTO_TAPPARELLA_MM, 0, "destra", spessore)
    if tipo == "scorrevole":
        verso = _specchia(scelta.get("verso") or "sinistra", lato_vista)
        _rett(parti, 0, 0, w, h, LAMIERA_PORTONE, spessore)
        _greche(parti, 0, 0, w, h, spessore)
        _linea(parti, 0, h * 0.5, w, h * 0.5, FERRO, PIATTO_MM)  # traverso
        lato_extra = w * 0.95
        x_g0, x_g1 = (-lato_extra, w) if verso == "sinistra" else (0, w + lato_extra)
        _rett(parti, x_g0, -GUIDA_PORTONE_MM * 1.5, x_g1 - x_g0, GUIDA_PORTONE_MM, GRIGIO, spessore * 0.6)
        _freccia_scorrevole(parti, AntaDisegno(0, "scorrevole", verso), 0, h * 0.15, w, h * 0.4, spessore * 1.5)
        _maniglia(parti, w * 0.95 if verso == "sinistra" else w * 0.05, h * 0.5, misura)
        if portone.sigla:
            testo = max(w, h) * 0.05
            parti.append(f'<text x="{w / 2:.1f}" y="{h * 0.8:.1f}" font-size="{testo:.1f}" text-anchor="middle" '
                         f'fill="{NERO}" font-family="sans-serif">{escape(portone.sigla)}</text>')
        sopra = GUIDA_PORTONE_MM * 1.5
    elif tipo in ("sezionale", "basculante"):
        pass
    elif tipo in ("rapida", "serranda"):
        cas = CASSONETTO_PORTONE_MM
        g = GUIDA_PORTONE_MM
        _rett(parti, 0, -cas, w, cas, CASSONETTO_DA_SOLO, spessore)
        for x in (0, w - g):
            _rett(parti, x, 0, g, h, GUIDE_TAPPARELLA, spessore * 0.6)
        x0, tw = g, w - 2 * g
        if tipo == "rapida":
            _rett(parti, x0, 0, tw, h, TELO_RAPIDA, spessore * 0.6)
            n = max(int(tw / 600), 2)
            for f in (0.3, 0.45):  # due file di finestrature
                for k in range(n):
                    _rett(parti, x0 + tw / n * (k + 0.15), h * f, tw / n * 0.7, h * 0.08, FINESTRATURA,
                          spessore * 0.4)
            lato = _specchia(scelta.get("lato_motore") or "destra", lato_vista)
            _motore(parti, 0, w, -cas * 0.92, lato, spessore)
        elif portone.finitura == "tubolari":
            _rett(parti, x0, 0, tw, h, "#FFFFFF", spessore * 0.6)
            y = TUBOLARE_MM
            while y < h - TUBOLARE_MM / 2:
                _linea(parti, x0, y, x0 + tw, y, FERRO, 14)
                y += TUBOLARE_MM
            x = x0 + TUBOLARE_MM * 2
            while x < x0 + tw:
                _linea(parti, x, 0, x, h, FERRO, 10)
                x += TUBOLARE_MM * 2
            _linea(parti, x0, h - 30, x0 + tw, h - 30, FERRO, 60)
        else:
            _telo(parti, x0, 0, tw, h, LAMIERA_PORTONE, 100, spessore)
        if tipo == "serranda" and portone.motorizzato:
            _motore(parti, 0, w, -cas * 0.92, "destra", spessore)
        sopra = cas
    else:  # battente
        ante = 2 if portone.ante == 2 else 1
        lw = w / ante
        verso_interno = (scelta.get("verso_apertura") or "interno") == "interno"
        verso_disegno = "lontano" if verso_interno == (lato_vista == "esterno") else "vicino"
        cerniere = _specchia(scelta.get("cerniere") or "sinistra", lato_vista)
        for i in range(ante):
            x0 = i * lw
            _rett(parti, x0, 0, lw, h, LAMIERA_PORTONE, spessore)
            _greche(parti, x0, 0, lw, h, spessore)
            lato_cerniere = cerniere if ante == 1 else ("sinistra" if i == 0 else "destra")
            xc = x0 if lato_cerniere == "sinistra" else x0 + lw
            xm = x0 + lw if lato_cerniere == "sinistra" else x0
            for f in (0.12, 0.5, 0.88):
                parti.append(f'<rect x="{xc - misura * 0.6:.1f}" y="{h * f - misura * 1.5:.1f}" '
                             f'width="{misura * 1.2:.1f}" height="{misura * 3:.1f}" fill="{NERO}"/>')
            # Simbolo di apertura: tratteggiato se l'anta si apre lontano da chi guarda.
            extra = f' stroke-dasharray="{spessore * 4:.1f} {spessore * 3:.1f}"' if verso_disegno == "lontano" else ""
            parti.append(f'<path d="M{xc:.1f} 0 L{xm:.1f} {h / 2:.1f} L{xc:.1f} {h:.1f}" fill="none" '
                         f'stroke="{NERO}" stroke-width="{spessore * 0.8:.2f}"{extra}/>')
            principale = ante == 1 or i == 1
            if principale:
                _maniglia(parti, xm - misura * 2 if lato_cerniere == "sinistra" else xm + misura * 2, h * 0.5, misura)
    _linea(parti, -w * 0.03 - (lato_extra if tipo == "scorrevole" and _specchia(scelta.get("verso") or "sinistra",
           lato_vista) == "sinistra" else 0), h, w * 1.03 + (lato_extra if tipo == "scorrevole" and _specchia(
           scelta.get("verso") or "sinistra", lato_vista) == "destra" else 0), h, GRIGIO, max(w, h) / 300)
    svg_ = _quote_e_svg(parti, w, h, f"{larghezza_mm} mm", f"{altezza_mm} mm",
                        f"{nome} {larghezza_mm} × {altezza_mm} mm, vista {lato_vista}")
    margine = max(w, h) * 0.04
    sinistra = lato_extra if tipo == "scorrevole" and _specchia(scelta.get("verso") or "sinistra",
                                                                lato_vista) == "sinistra" else 0.0
    destra_extra = lato_extra - sinistra if tipo == "scorrevole" else 0.0
    x0 = -margine - sinistra
    y0 = -margine - sopra
    larghezza_vista = w + 2.5 * margine + sinistra + max(destra_extra, 0.0)
    altezza_vista = h + 2.5 * margine + sopra
    return re.sub(r'viewBox="[^"]+"', f'viewBox="{x0:.1f} {y0:.1f} {larghezza_vista:.1f} {altezza_vista:.1f}"',
                  svg_, count=1)
