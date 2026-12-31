"""PDF del preventivo nel layout aziendale Tomellini (specifica 04, §4.4; modello di Mattia del 14/12/2026).

Layout (Mattia, 23/12/2026): "casa" sta in pdf_casa.py; "privato", con pagina di presentazione, foto e passi dopo la conferma; "azienda",
senza testi di marketing. I testi stanno in vendita.py.
Intestazione compatta con logo, dati aziendali e certificazioni; fascia con numero, oggetto, cantiere, pagamento,
validità e cliente ("Spett."); una tabella
per posizione (prodotto con le sue voci, o riga libera) con "Totale posizione"; sconto e imponibile con la nota
"IVA esclusa", oppure anche IVA e totale se la versione ha "Mostra IVA nel PDF"; note finali; condizioni generali
di vendita in allegato con la firma del cliente; "Pagina x / y" in fondo a ogni pagina.
Il PDF di una versione bloccata non si rigenera: si genera una volta, al primo invio.
"""

import logging
from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal
from functools import lru_cache
from io import BytesIO
from pathlib import Path
from xml.sax.saxutils import escape

from PIL import Image as ImmaginePil
from PIL import ImageOps
from reportlab.lib import colors
from reportlab.lib.enums import TA_RIGHT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen import canvas as canvas_pdf
from reportlab.platypus import (
    Image,
    KeepTogether,
    PageBreak,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)
from svglib.svglib import svg2rlg

from app.modules.preventivi import calcoli, vendita

log = logging.getLogger("crm.preventivi")

RISORSE = Path(__file__).parent / "risorse"
LOGO = RISORSE / "logo-tomellini.png"
LOGO_SOA = RISORSE / "logo-soa.png"  # facoltativo: finché manca si mostra solo la scritta
FOTO = RISORSE / "foto"  # presentazione: realizzazioni Tomellini; una foto che manca non si stampa
FONT = RISORSE / "font"  # Montserrat (SIL OFL, vedi OFL.txt); testi a 7,5 e condizioni a 6,5 (Mattia, 23/12/2026)
CARATTERE, CARATTERE_GRASSETTO, DIMENSIONE, INTERLINEA = "Montserrat", "Montserrat-Bold", 7.5, 9.6
LOGO_ISO = RISORSE / "logo-iso9001.png"  # ISO 9001 TÜV, facoltativo: accanto al SOA dopo una barra

AZIENDA = "Tomellini Corporation Srl"
DATI_AZIENDA = [
    "Via dei Castagni 23, 37141 Verona",
    f"Tel. {vendita.TELEFONO} · commerciale@tomellini.com",
    "P.IVA / C.F. 04906740230 · REA VR-455129",
    "SDI USAL8PV · tomellinicorporation@legalmail.it",
]
SOA = "Certificazione SOA n. 9673/57/01"
MESI = (
    "gennaio", "febbraio", "marzo", "aprile", "maggio", "giugno",
    "luglio", "agosto", "settembre", "ottobre", "novembre", "dicembre",
)
GRIGIO_SCURO = colors.HexColor("#6b6b6b")
GRIGIO_TESTO = colors.HexColor("#555555")
FONDO_CHIARO = colors.HexColor("#F4F3F1")
ROSSO = colors.HexColor("#E30613")
LARGHEZZA = 180 * mm  # A4 meno due margini da 15 mm
BORDO_CORNICE = 6  # spazio che reportlab aggiunge attorno al contenuto della pagina
UNITA_A_PEZZI = {"pz", "nr", "n", "n.", "pezzi"}


@dataclass
class RigaPdf:
    tipo: str
    codice: str | None
    descrizione: str | None
    unita_misura: str | None
    quantita: Decimal | None
    prezzo_unitario: Decimal | None
    sconto_percentuale: Decimal | None
    totale: Decimal | None
    iva: str
    disegno_svg: str | None = None  # finestra del Configuratore (vista interna), solo per i prodotti
    configurazione_id: str | None = None  # serramento e sue voci: stessa posizione
    voce: str | None = None  # SERRAMENTO, POSA, ... (opzione del Configuratore)
    nascosta: bool = False  # non si stampa; il suo importo conta nel totale della posizione (17/12/2026)
    compresa: bool = False  # importo compreso in un'altra riga: si stampa senza prezzo, "compreso"
    pezzi: Decimal | None = None  # righe a mq o ml: numero di pezzi, la quantità sono i metri fatturati
    disegno_png: bytes | None = None  # disegno ritagliato dall'allegato, se il Configuratore non disegna (§4.8)
    # Solo per il layout "casa" (§4.12)
    locale: str | None = None
    gruppo: str | None = None  # gruppo dell'articolo nel listino
    configurazione: dict | None = None  # copia della configurazione
    testo_a_mano: bool = False  # descrizione del prodotto riscritta dall'ufficio
    detraibile: bool | None = None  # vuoto = proposta del CRM


@dataclass
class DatiPdf:
    numero: str
    revisione: int
    data_emissione: date | None
    valida_fino: date | None
    oggetto: str | None
    cliente: dict
    testo_introduttivo: str | None
    condizioni: str | None
    pagamento: str | None
    righe: list[RigaPdf]
    sconto_percentuale: Decimal | None
    riepilogo_iva: list[dict]
    totale_imponibile: Decimal
    totale_iva: Decimal
    totale: Decimal
    mostra_iva: bool = False
    schema_iva_agevolata: bool = False
    quota_manodopera: Decimal = Decimal("20")
    layout: str = vendita.PRIVATO
    nome: str = ""  # come si saluta il cliente
    detrazione_percentuale: Decimal | None = None
    allegati: list = field(default_factory=list)  # pagine in fondo già impaginate (pdf_schede)


DISEGNO_LARGHEZZA = 24 * mm
DISEGNO_ALTEZZA = 28 * mm
# Pos., disegno, Descrizione, Pz, Qtà, U.m., Prezzo, Totale: 180 mm come il resto della pagina.
LARGHEZZE = [12 * mm, 27 * mm, 64 * mm, 10 * mm, 12 * mm, 11 * mm, 22 * mm, 22 * mm]
INTESTAZIONE_TABELLA = ["Pos.", "", "Descrizione", "Pz", "Qtà", "U.m.", "Prezzo", "Totale"]


def _disegno(svg: str | None, larghezza: float = DISEGNO_LARGHEZZA, altezza: float = DISEGNO_ALTEZZA):
    """SVG del Configuratore → disegno reportlab, in proporzione dentro il riquadro. None se non si riesce."""
    if not svg:
        return None
    try:
        disegno = svg2rlg(BytesIO(svg.encode("utf-8")))
    except Exception:  # noqa: BLE001 - un disegno illeggibile non deve fermare il PDF
        log.warning("Disegno della finestra non leggibile: PDF senza anteprima")
        return None
    if disegno is None or not disegno.width or not disegno.height:
        return None
    scala = min(larghezza / disegno.width, altezza / disegno.height)
    disegno.width, disegno.height = disegno.width * scala, disegno.height * scala
    disegno.scale(scala, scala)
    return disegno


def _disegno_immagine(contenuto: bytes | None, larghezza: float = DISEGNO_LARGHEZZA, altezza: float = DISEGNO_ALTEZZA):
    """Disegno preso dall'allegato (PNG) in proporzione dentro il riquadro. None se manca o non si legge."""
    if not contenuto:
        return None
    try:
        immagine = Image(BytesIO(contenuto))
    except Exception:  # noqa: BLE001 - un disegno illeggibile non deve fermare il PDF
        log.warning("Disegno dall'allegato non leggibile: PDF senza anteprima")
        return None
    if not immagine.imageWidth or not immagine.imageHeight:
        return None
    scala = min(larghezza / immagine.imageWidth, altezza / immagine.imageHeight)
    immagine.drawWidth, immagine.drawHeight = immagine.imageWidth * scala, immagine.imageHeight * scala
    return immagine


def _immagine(percorso: Path, larghezza: float, altezza_max: float | None = None):
    """Immagine in proporzione alla larghezza data (e non più alta di altezza_max); None se manca."""
    if not percorso.is_file():
        return None
    try:
        immagine = Image(str(percorso))
    except Exception:  # noqa: BLE001
        log.warning("Immagine %s non leggibile", percorso.name)
        return None
    scala = larghezza / immagine.imageWidth
    if altezza_max and immagine.imageHeight * scala > altezza_max:
        scala = altezza_max / immagine.imageHeight
    immagine.drawWidth, immagine.drawHeight = immagine.imageWidth * scala, immagine.imageHeight * scala
    return immagine


def _euro(valore: Decimal | None) -> str:
    if valore is None:
        return ""
    testo = f"{valore:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")
    return f"{testo} €"


def _numero(valore: Decimal | None) -> str:
    if valore is None:
        return ""
    return f"{valore.normalize():f}".replace(".", ",")


def _data(valore: date | None) -> str:
    return valore.strftime("%d/%m/%Y") if valore else ""


def _data_estesa(valore: date | None) -> str:
    return f"{valore.day} {MESI[valore.month - 1]} {valore.year}" if valore else ""


def _testo(valore: str | None) -> str:
    return escape(valore or "").replace("\n", "<br/>")


def _titolo_in_grassetto(blocco: str) -> str:
    """Prima riga in grassetto: nome del prodotto, titolo di un punto delle condizioni (es. "1. TEMPI DI CONSEGNA")."""
    titolo, _, resto = blocco.strip().partition("\n")
    return f"<b>{escape(titolo)}</b>" + (f"<br/>{_testo(resto)}" if resto else "")


class _CanvasNumerato(canvas_pdf.Canvas):
    """Scrive "Pagina x / y" in fondo a destra: le pagine si contano a documento finito."""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._pagine = []

    def showPage(self):  # noqa: N802 - nome di reportlab
        self._pagine.append(dict(self.__dict__))
        self._startPage()

    def save(self):
        totale = len(self._pagine)
        for stato in self._pagine:
            self.__dict__.update(stato)
            self.setFont(CARATTERE, DIMENSIONE)
            self.drawRightString(A4[0] - 15 * mm, 9 * mm, f"Pagina {self._pageNumber} / {totale}")
            super().showPage()
        super().save()


def raggruppa(righe: list, tipo, configurazione, voce) -> list[tuple[str, list]]:
    """Raggruppa le righe: un prodotto con le sue voci è una posizione; ogni altra riga con importo, la sua.

    Titoli e testi restano fuori dalle posizioni: ("sezione", [riga]) e ("testo", [riga]).
    """
    gruppi: list[tuple[str, list]] = []
    for r in righe:
        if tipo(r) in ("sezione", "testo"):
            gruppi.append((tipo(r), [r]))
        elif (
            tipo(r) == "voce_prodotto" and gruppi and gruppi[-1][0] == "posizione"
            and configurazione(gruppi[-1][1][0]) == configurazione(r)
        ):
            gruppi[-1][1].append(r)
        else:
            gruppi.append(("posizione", [r]))
    # La Posa sempre in fondo alla posizione (Mattia, 15/12/2026); le altre voci restano nel loro ordine.
    return [(t, [g[0]] + sorted(g[1:], key=lambda r: voce(r) == "POSA")) if t == "posizione" else (t, g)
            for t, g in gruppi]


def _posizioni(righe: list[RigaPdf]) -> list[tuple[str, list[RigaPdf]]]:
    return raggruppa(righe, lambda r: r.tipo, lambda r: r.configurazione_id, lambda r: r.voce)


def _tabella_posizione(numero: int, righe: list[RigaPdf], stili: dict) -> Table:
    descrizione, cella, intestazione = stili["descrizione"], stili["cella"], stili["intestazione"]
    dati = [[Paragraph(t, intestazione) for t in INTESTAZIONE_TABELLA]]
    for i, r in enumerate([r for r in righe if not r.nascosta]):
        disegno = (_disegno(r.disegno_svg) or _disegno_immagine(r.disegno_png)) if i == 0 else None
        pezzi = r.quantita if (r.unita_misura or "").strip().lower() in UNITA_A_PEZZI else r.pezzi
        # Varianti del prodotto a 0 € (19/12/2026): solo il testo, senza quantità e prezzi.
        solo_testo = bool(r.configurazione_id) and not r.compresa and not r.totale and not r.prezzo_unitario
        prezzo = "compreso" if r.compresa else ("" if solo_testo else _euro(r.prezzo_unitario))
        if r.sconto_percentuale and not r.compresa and not solo_testo:
            prezzo += f"<br/>sconto {_numero(r.sconto_percentuale)}%"
        dati.append([
            Paragraph(f"<b>{numero}</b>", cella) if i == 0 else "",
            disegno or "",
            Paragraph(_titolo_in_grassetto(r.descrizione or "") if r.tipo == "prodotto_configurato"
                      else _testo(r.descrizione), descrizione),
            Paragraph("" if solo_testo else _numero(pezzi), cella),
            Paragraph("" if solo_testo else _numero(r.quantita), cella),
            Paragraph("" if solo_testo else escape(r.unita_misura or ""), cella),
            Paragraph(prezzo, stili["importo"]),
            Paragraph("compreso" if r.compresa else ("" if solo_testo else _euro(r.totale)), stili["importo"]),
        ])
    # Le righe nascoste contano; le compresse sono già nella loro riga principale.
    totale = sum((r.totale for r in righe if r.totale is not None and not r.compresa), Decimal("0"))
    dati.append(["", "", "", "", Paragraph("<b>Totale posizione</b>", cella), "", "",
                 Paragraph(f"<b>{'compreso' if all(r.compresa for r in righe) else _euro(totale)}</b>", stili["importo"])])
    ultima = len(dati) - 1
    stile = [
        ("BACKGROUND", (0, 0), (-1, 0), GRIGIO_SCURO),
        ("BOX", (0, 0), (-1, -1), 0.6, colors.black),
        ("LINEBELOW", (0, 0), (-1, 0), 0.6, colors.black),
        ("INNERGRID", (2, 1), (-1, ultima - 1), 0.25, colors.grey),
        ("LINEAFTER", (0, 1), (0, ultima - 1), 0.25, colors.grey),
        ("LINEABOVE", (0, ultima), (-1, ultima), 0.6, colors.black),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("VALIGN", (0, 1), (0, ultima - 1), "MIDDLE"),
        ("ALIGN", (0, 1), (0, ultima - 1), "CENTER"),
        ("SPAN", (0, 1), (0, ultima - 1)),
        ("SPAN", (1, 1), (1, ultima - 1)),
        ("SPAN", (4, ultima), (6, ultima)),
        ("LINEBEFORE", (4, ultima), (4, ultima), 0.25, colors.grey),
        ("LINEBEFORE", (7, ultima), (7, ultima), 0.25, colors.grey),
        ("TOPPADDING", (0, 0), (-1, -1), 2),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 2),
        ("LEFTPADDING", (0, 0), (-1, -1), 3),
        ("RIGHTPADDING", (0, 0), (-1, -1), 3),
    ]
    tabella = Table(dati, colWidths=LARGHEZZE, repeatRows=1)
    tabella.setStyle(TableStyle(stile))
    return tabella


def _griglia(celle: list[list], larghezze: list[float], *stile) -> Table:
    """Tabella senza bordi per affiancare testi e immagini."""
    tabella = Table(celle, colWidths=larghezze)
    tabella.setStyle(TableStyle([
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("LEFTPADDING", (0, 0), (-1, -1), 0),
        ("RIGHTPADDING", (0, 0), (-1, -1), 0),
        ("TOPPADDING", (0, 0), (-1, -1), 0),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 0),
        *stile,
    ]))
    return tabella


@lru_cache(maxsize=16)
def _ritaglio(percorso: Path, larghezza: float, altezza: float) -> bytes | None:
    """Foto ritagliata al centro nelle proporzioni date, al massimo a 220 punti per pollice (PDF leggero)."""
    try:
        with ImmaginePil.open(percorso) as originale:
            foto = ImageOps.exif_transpose(originale).convert("RGB")
    except OSError:
        log.warning("Foto %s mancante o non leggibile", percorso.name)
        return None
    scala = min(foto.width / larghezza, foto.height / altezza, 220 / 72)
    foto = ImageOps.fit(foto, (round(larghezza * scala), round(altezza * scala)))
    uscita = BytesIO()
    foto.save(uscita, "JPEG", quality=85)
    return uscita.getvalue()


def _foto(nome: str, larghezza: float, altezza: float):
    contenuto = _ritaglio(FOTO / nome, larghezza, altezza)
    return Image(BytesIO(contenuto), width=larghezza, height=altezza) if contenuto else None


def _presentazione(dati: DatiPdf, stili: dict) -> list:
    """Prima pagina del layout privato: foto, vantaggi e dati dell'azienda."""
    meta = LARGHEZZA / 2
    cliente = (dati.cliente or {}).get("denominazione")
    logo = _immagine(LOGO, 50 * mm) or Paragraph("<b>TOMELLINI</b>", stili["titolo"])
    parti = [
        _griglia([[logo, Paragraph(f"Proposta per <b>{escape(cliente)}</b>" if cliente else "", stili["importo"])]],
                 [meta, meta], ("VALIGN", (0, 0), (-1, -1), "MIDDLE")),
        Spacer(1, 5 * mm),
    ]
    grande = _foto(vendita.FOTO_GRANDE, LARGHEZZA, 72 * mm)
    if grande:
        parti += [grande, Spacer(1, 6 * mm)]
    parti += [
        Paragraph(_testo(vendita.TITOLO), stili["titolone"]), Spacer(1, 2.5 * mm),
        Paragraph(_testo(vendita.SOTTOTITOLO), stili["sottotitolone"]), Spacer(1, 6 * mm),
    ]
    vantaggi = [[Paragraph(_testo(t), stili["capitolo"]), Spacer(1, 1 * mm), Paragraph(_testo(x), stili["corpo"]),
                 Spacer(1, 5 * mm)] for t, x in vendita.VANTAGGI]
    parti.append(_griglia([vantaggi[i:i + 2] for i in range(0, len(vantaggi), 2)], [meta, meta],
                          ("RIGHTPADDING", (0, 0), (-1, -1), 5 * mm)))
    spazio = 4 * mm
    larga = (LARGHEZZA - 2 * spazio) / 3
    piccole = [_foto(nome, larga, 34 * mm) for nome in vendita.FOTO_PICCOLE]
    if all(piccole):
        parti += [_griglia([piccole], [larga + spazio, larga + spazio, larga], ("ALIGN", (0, 0), (-1, -1), "LEFT")),
                  Spacer(1, 5 * mm)]
    fatti = _griglia(
        [[[Paragraph(a, stili["numerone"]), Paragraph(b, stili["mini"])] for a, b in vendita.FATTI]],
        [LARGHEZZA / len(vendita.FATTI)] * len(vendita.FATTI),
        ("BACKGROUND", (0, 0), (-1, -1), FONDO_CHIARO), ("LEFTPADDING", (0, 0), (-1, -1), 4 * mm),
        ("RIGHTPADDING", (0, 0), (-1, -1), 2 * mm),
        ("TOPPADDING", (0, 0), (-1, -1), 3 * mm), ("BOTTOMPADDING", (0, 0), (-1, -1), 3 * mm),
    )
    return parti + [fatti, PageBreak()]


def righe_referenti(referenti: list[dict]) -> list[str]:
    """Titolo e due righe per referente (nome con ruolo, poi recapiti), uguali in tutte le stampe."""
    righe = []
    for r in referenti:
        righe.append(escape(", ".join(x for x in (r["nome"], r.get("ruolo")) if x)))
        recapiti = " · ".join(x for x in (r.get("telefono"), r.get("email")) if x)
        if recapiti:
            righe.append(escape(recapiti))
    return [f"<b>{'Referenti' if len(referenti) > 1 else 'Referente'}</b>", *righe] if righe else []


def _intestazione(dati: DatiPdf, stili: dict) -> list:
    normale = stili["normale"]
    cliente = dati.cliente or {}
    logo = _immagine(LOGO, 48 * mm) or Paragraph("<b>TOMELLINI</b>", stili["titolo"])
    azienda = Paragraph(f"<b>{escape(AZIENDA)}</b><br/>" + "<br/>".join(DATI_AZIENDA), stili["tenue"])
    loghi = [x for x in (_immagine(LOGO_SOA, 24 * mm), _immagine(LOGO_ISO, 24 * mm, altezza_max=9 * mm)) if x]
    certificazioni = [Paragraph(escape(SOA), stili["mini"])]
    if loghi:
        certificazioni = [_griglia([loghi], [28 * mm, 14 * mm][:len(loghi)], ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                                   ("ALIGN", (0, 0), (-1, -1), "LEFT")), Spacer(1, 1 * mm), *certificazioni]
    testata = _griglia([[logo, azienda, certificazioni]], [58 * mm, 78 * mm, 44 * mm])

    dettagli = [f"<b>Preventivo N. {escape(dati.numero)}</b>"
                + (f" rev. {dati.revisione}" if dati.revisione > 1 else "")
                + (f" del {_data_estesa(dati.data_emissione)}" if dati.data_emissione else "")]
    if dati.oggetto:
        dettagli.append(f"<b>Oggetto:</b> {escape(dati.oggetto)}")
    if cliente.get("indirizzo_lavoro"):
        dettagli.append(f"<b>Cantiere:</b> {escape(cliente['indirizzo_lavoro'])}")
    if dati.pagamento:  # in alto (decisione 09/12/2026)
        dettagli.append(f"<b>Pagamento:</b> {_testo(dati.pagamento)}")
    if dati.valida_fino:
        dettagli.append(f"<b>Valido fino al:</b> {_data(dati.valida_fino)}")

    spett = [f"Spett. <b>{escape(cliente.get('denominazione') or '')}</b>"]
    if cliente.get("indirizzo"):
        spett += [escape(x) for x in cliente["indirizzo"].split("\n") if x]
    if dati.layout == vendita.AZIENDA and cliente.get("partita_iva"):
        spett.append(f"P.IVA {escape(cliente['partita_iva'])}")
    referenti = righe_referenti(cliente.get("referenti") or [])
    if not referenti and cliente.get("referente") and cliente["referente"] != cliente.get("denominazione"):
        spett.append(f"Rif. {escape(cliente['referente'])}")  # versioni inviate prima del 29/12/2026
    spett += [escape(cliente[k]) for k in ("telefono", "email") if cliente.get(k)]
    spett += referenti

    fascia = _griglia(
        [[Paragraph("<br/>".join(dettagli), stili["fascia"]), Paragraph("<br/>".join(spett), stili["fascia"])]],
        [110 * mm, 70 * mm],
        ("BACKGROUND", (0, 0), (-1, -1), FONDO_CHIARO), ("LEFTPADDING", (0, 0), (-1, -1), 3 * mm),
        ("RIGHTPADDING", (0, 0), (-1, -1), 3 * mm),
        ("TOPPADDING", (0, 0), (-1, -1), 2.5 * mm), ("BOTTOMPADDING", (0, 0), (-1, -1), 2.5 * mm),
    )
    introduzione = dati.testo_introduttivo or vendita.INTRODUZIONE[vendita.AZIENDA]
    return [testata, Spacer(1, 4 * mm), fascia, Spacer(1, 4 * mm), Paragraph(_testo(introduzione), normale),
            Spacer(1, 3 * mm)]


def _totali(dati: DatiPdf, stili: dict) -> list:
    righe = []
    lordo = sum((r.totale for r in dati.righe if r.totale is not None and not r.compresa), Decimal("0"))
    if dati.sconto_percentuale:
        righe.append([f"Sconto {_numero(dati.sconto_percentuale)}%", _euro(lordo - dati.totale_imponibile)])
    righe.append(["Imponibile", _euro(dati.totale_imponibile)])
    if dati.mostra_iva and not dati.schema_iva_agevolata:  # con lo schema IVA e totale stanno nello schema
        for voce in dati.riepilogo_iva:
            righe.append([f"IVA {_numero(voce['aliquota'])}%", _euro(voce["imposta"])])
        righe.append(["Totale", _euro(dati.totale)])
    # Larga quanto le posizioni, così gli importi finiscono sotto la colonna Totale.
    riquadro = Table(
        [["", Paragraph(f"<b>{a}</b>", stili["normale"]), Paragraph(f"<b>{b}</b>", stili["importo_grande"])]
         for a, b in righe],
        colWidths=[sum(LARGHEZZE) - 70 * mm, 35 * mm, 35 * mm],
    )
    riquadro.setStyle(TableStyle([
        ("LINEBELOW", (2, 0), (2, -1), 0.6, colors.black),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 2),
    ]))
    parti = [riquadro, Spacer(1, 6 * mm)]
    if dati.schema_iva_agevolata:
        parti += _schema_iva(dati, stili)
    return parti + [Spacer(1, 4 * mm)]


def _schema_iva(dati: DatiPdf, stili: dict) -> list:
    """Schema dell'IVA agevolata con i beni significativi (decisione di Mattia del 14/12/2026)."""
    s = calcoli.schema_iva_agevolata(dati.totale_imponibile, dati.quota_manodopera)
    dieci, ventidue = Decimal("10"), Decimal("22")
    voci = [
        (f"Manodopera e posa ({_numero(dati.quota_manodopera)}% del totale)", s.manodopera, dieci),
        ("Beni significativi, quota al 10%", s.bene_10, dieci),
        ("Beni significativi, quota al 22%", s.bene_22, ventidue),
    ]
    c, n, imp = stili["cella"], stili["descrizione"], stili["importo"]
    righe = [[Paragraph(f"<b>{t}</b>", stili["intestazione"]) for t in
              ("Schema IVA agevolata", "Imponibile", "Aliq.", "IVA", "Totale")]]
    # IVA al 10% arrotondata una volta sola sul totale (come nel riepilogo), così le righe tornano col totale.
    iva_manodopera = calcoli.tondo(s.manodopera * dieci / 100)
    imposte = [iva_manodopera, calcoli.tondo(s.base_10 * dieci / 100) - iva_manodopera,
               calcoli.tondo(s.bene_22 * ventidue / 100)]
    for (etichetta, base, aliquota), iva in zip(voci, imposte, strict=True):
        righe.append([Paragraph(etichetta, n), Paragraph(_euro(base), imp), Paragraph(f"{aliquota:.0f}%", c),
                      Paragraph(_euro(iva), imp), Paragraph(_euro(base + iva), imp)])
    righe.append([Paragraph("<b>Totale IVA compresa</b>", n), Paragraph(f"<b>{_euro(dati.totale_imponibile)}</b>", imp),
                  "", Paragraph(f"<b>{_euro(dati.totale_iva)}</b>", imp),
                  Paragraph(f"<b>{_euro(dati.totale)}</b>", imp)])
    # Stessa larghezza e bordi della tabella delle posizioni; colonne sui bordi di Prezzo e Totale (15/12/2026).
    l = LARGHEZZE
    tabella = Table(righe, colWidths=[sum(l[:3]), l[3] + l[4], l[5], l[6], l[7]])
    tabella.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), GRIGIO_SCURO),
        ("BOX", (0, 0), (-1, -1), 0.6, colors.black),
        ("LINEBELOW", (0, 0), (-1, 0), 0.6, colors.black),
        ("INNERGRID", (0, 1), (-1, -1), 0.25, colors.grey),
        ("LINEABOVE", (0, -1), (-1, -1), 0.6, colors.black),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("TOPPADDING", (0, 0), (-1, -1), 2),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 2),
        ("LEFTPADDING", (0, 0), (-1, -1), 3),
        ("RIGHTPADDING", (0, 0), (-1, -1), 3),
    ]))
    nota = Paragraph(
        "Beni significativi (es. serramenti) negli interventi sulle abitazioni: l'IVA al 10% si applica al valore "
        "del bene fino all'importo della manodopera; la parte che supera va al 22%.",
        stili["piccolo"],
    )
    return [KeepTogether([tabella, Spacer(1, 2 * mm), nota])]


def _passi(stili: dict) -> list:
    """Cosa succede dopo la conferma (solo layout privato)."""
    passi = [[Paragraph(str(i), stili["numerone"]), Paragraph(f"<b>{_testo(t)}</b>", stili["normale"]),
              Paragraph(_testo(x), stili["mini"])] for i, (t, x) in enumerate(vendita.PASSI, start=1)]
    tabella = _griglia(
        [passi], [LARGHEZZA / len(passi)] * len(passi),
        ("LINEABOVE", (0, 0), (-1, 0), 1, ROSSO), ("TOPPADDING", (0, 0), (-1, -1), 2 * mm),
        ("RIGHTPADDING", (0, 0), (-1, -1), 3 * mm),
    )
    return [KeepTogether([Paragraph("Cosa succede dopo la sua conferma", stili["capitolo"]), Spacer(1, 2 * mm),
                          tabella, Spacer(1, 5 * mm)])]


def _note(dati: DatiPdf, stili: dict) -> list:
    parti = []
    if not dati.mostra_iva and not dati.schema_iva_agevolata:
        parti += [Paragraph("<b>NB. Tutti gli importi sono da considerarsi IVA esclusa</b>", stili["normale"]),
                  Spacer(1, 1.5 * mm)]
    note = [
        "Contestualmente alla conferma d'ordine dovranno essere forniti i dati anagrafici per intestazione documenti "
        "fiscali, nonché eventuale documentazione attestante il diritto all'applicazione aliquota IVA agevolata.",
        "Le immagini hanno solo scopo illustrativo.",
        f"Il preventivo è valido fino al {_data(dati.valida_fino)}." if dati.valida_fino
        else "Il preventivo ha durata 30 giorni dalla data di intestazione.",
        "Ci riserviamo la facoltà di eventuale modifica al preventivo dopo sopralluogo.",
    ]
    chiusura = (f"{vendita.CHIUSURA_AZIENDA}<br/><b>{escape(AZIENDA)}</b>" if dati.layout == vendita.AZIENDA
                else vendita.CHIUSURA_PRIVATO)
    parti += [Paragraph(" ".join(note), stili["mini"]), Spacer(1, 3 * mm), Paragraph(chiusura, stili["normale"])]
    return [KeepTogether(parti)]


def _condizioni(dati: DatiPdf, stili: dict) -> list:
    normale, piccolo = stili["normale"], stili["piccolo"]
    firma = Paragraph(
        "Il sottoscritto: _________________________ &nbsp;&nbsp; Timbro, data e firma: _________________________",
        normale,
    )
    if not dati.condizioni:
        return [Spacer(1, 12 * mm), firma]
    # Allegato: condizioni generali di vendita su pagina a parte, con la firma del cliente (decisione 07/12/2026).
    condizioni = ParagraphStyle("condizioni", parent=normale, fontSize=6.5, leading=8.2, spaceAfter=4)
    return [
        PageBreak(),
        Paragraph(f"Allegato al preventivo N. {escape(dati.numero)} — rev. {dati.revisione}", piccolo),
        Paragraph("CONDIZIONI GENERALI DI VENDITA", stili["sottotitolo"]),
        *[Paragraph(_titolo_in_grassetto(b), condizioni) for b in dati.condizioni.split("\n\n") if b.strip()],
        Spacer(1, 12 * mm),
        firma,
    ]


def _registra_caratteri() -> None:
    if CARATTERE in pdfmetrics.getRegisteredFontNames():
        return
    pdfmetrics.registerFont(TTFont(CARATTERE, str(FONT / "Montserrat-Regular.ttf")))
    pdfmetrics.registerFont(TTFont(CARATTERE_GRASSETTO, str(FONT / "Montserrat-Bold.ttf")))
    pdfmetrics.registerFontFamily(
        CARATTERE, normal=CARATTERE, bold=CARATTERE_GRASSETTO, italic=CARATTERE, boldItalic=CARATTERE_GRASSETTO
    )


def _stili() -> dict:
    """Tutti i testi in Montserrat (Mattia, 15/12/2026), a 7,5; più grandi solo i titoli della presentazione."""
    _registra_caratteri()
    base = getSampleStyleSheet()
    normale = ParagraphStyle(
        "normale", parent=base["Normal"], fontName=CARATTERE, fontSize=DIMENSIONE, leading=INTERLINEA
    )
    grassetto = ParagraphStyle("grassetto", parent=normale, fontName=CARATTERE_GRASSETTO)
    mini = ParagraphStyle("mini", parent=normale, fontSize=6.8, leading=9, textColor=GRIGIO_TESTO)
    return {
        "normale": normale,
        "mini": mini,
        "fascia": ParagraphStyle("fascia", parent=normale, leading=13),  # più interlinea (Mattia, 23/12/2026)
        "tenue": ParagraphStyle("tenue", parent=normale, textColor=GRIGIO_TESTO),
        "titolone": ParagraphStyle("titolone", parent=grassetto, fontSize=19, leading=23),
        "sottotitolone": ParagraphStyle("sottotitolone", parent=normale, fontSize=9, leading=13.5,
                                        textColor=GRIGIO_TESTO),
        "capitolo": ParagraphStyle("capitolo", parent=grassetto, fontSize=9.5, leading=12),
        "corpo": ParagraphStyle("corpo", parent=normale, fontSize=7.8, leading=11),
        "numerone": ParagraphStyle("numerone", parent=grassetto, fontSize=14, leading=17, textColor=ROSSO),
        "piccolo": normale,
        "titolo": grassetto,
        "sottotitolo": ParagraphStyle("sottotitolo", parent=grassetto, spaceBefore=6, spaceAfter=6),
        "sezione": ParagraphStyle("sezione", parent=grassetto, spaceBefore=4),
        "descrizione": normale,
        "cella": ParagraphStyle("cella", parent=normale, alignment=1),
        "intestazione": ParagraphStyle("intestazione", parent=grassetto, alignment=1, textColor=colors.white),
        "importo": ParagraphStyle("importo", parent=normale, alignment=TA_RIGHT),
        "importo_grande": ParagraphStyle("importo_grande", parent=normale, alignment=TA_RIGHT),
    }


def genera(dati: DatiPdf) -> bytes:
    stili = _stili()
    buffer = BytesIO()
    documento = SimpleDocTemplate(
        buffer, pagesize=A4, topMargin=11 * mm, bottomMargin=14 * mm,
        leftMargin=15 * mm - BORDO_CORNICE, rightMargin=15 * mm - BORDO_CORNICE,
        title=f"Preventivo {dati.numero} rev. {dati.revisione}",
    )
    privato = dati.layout != vendita.AZIENDA
    parti = (_presentazione(dati, stili) if privato else []) + _intestazione(dati, stili)
    numero = 0
    for tipo, righe in _posizioni(dati.righe):
        if all(r.nascosta for r in righe):
            continue
        if tipo == "sezione":
            parti.append(Paragraph(_testo(righe[0].descrizione), stili["sezione"]))
        elif tipo == "testo":
            parti.append(Paragraph(_testo(righe[0].descrizione), stili["normale"]))
        else:
            numero += 1
            parti.append(_tabella_posizione(numero, righe, stili))
        parti.append(Spacer(1, 2 * mm))
    parti.append(Spacer(1, 4 * mm))
    parti += _totali(dati, stili)
    if privato:
        parti += _passi(stili)
    parti += _note(dati, stili)
    parti += _condizioni(dati, stili) + dati.allegati
    documento.build(parti, canvasmaker=_CanvasNumerato)
    return buffer.getvalue()
