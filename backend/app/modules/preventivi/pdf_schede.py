"""Pagina "Schede tecniche" del PDF per i privati (specifica 04, §4.4; Mattia, 31/12/2026).

Una riga per scheda: anteprima, pulsante che apre il PDF e codice QR per chi legge il preventivo su carta.
"""

from dataclasses import dataclass, field
from io import BytesIO
from xml.sax.saxutils import escape, quoteattr

from PIL import Image as Immagine
from PIL import ImageOps
from reportlab.graphics.barcode.qr import QrCodeWidget
from reportlab.graphics.shapes import Drawing
from reportlab.lib import colors
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.platypus import Image, PageBreak, Paragraph, Spacer, Table, TableStyle

from app.modules.preventivi import pdf

ANTEPRIMA = (32 * mm, 45 * mm)
LATO_QR = 25 * mm
COLONNE = [40 * mm, 106 * mm, 34 * mm]
INVITO = "Clicca qui per vedere<br/>la scheda tecnica"


@dataclass
class SchedaPdf:
    titolo: str
    indirizzo: str
    anteprima: bytes | None = None  # prima pagina come immagine
    voci: list[str] = field(default_factory=list)


def _anteprima(contenuto: bytes | None) -> Image | str:
    """Prima pagina in JPEG dentro il riquadro: le immagini PNG appesantirebbero il PDF."""
    if not contenuto:
        return ""
    with Immagine.open(BytesIO(contenuto)) as immagine:
        rapporto = immagine.width / immagine.height
        jpeg = BytesIO()
        ImageOps.expand(immagine.convert("RGB"), 2, "#D9D6D1").save(jpeg, "JPEG", quality=80)
    jpeg.seek(0)
    larghezza = min(ANTEPRIMA[0], ANTEPRIMA[1] * rapporto)
    return Image(jpeg, width=larghezza, height=larghezza / rapporto)


def _qr(indirizzo: str) -> Drawing:
    codice = QrCodeWidget(indirizzo, barLevel="M")
    x0, y0, x1, y1 = codice.getBounds()
    disegno = Drawing(LATO_QR, LATO_QR, transform=[LATO_QR / (x1 - x0), 0, 0, LATO_QR / (y1 - y0), 0, 0])
    disegno.add(codice)
    return disegno


def pagina(schede: list[SchedaPdf]) -> list:
    if not schede:
        return []
    pdf._registra_caratteri()  # la pagina si prepara prima del resto del PDF

    def s(nome: str, corpo: float, interlinea: float, grassetto: bool = False, **altro) -> ParagraphStyle:
        return ParagraphStyle(nome, fontSize=corpo, leading=interlinea,
                              fontName=pdf.CARATTERE_GRASSETTO if grassetto else pdf.CARATTERE, **altro)

    titoletto, voci = s("s_titoletto", 10, 13, True), s("s_voci", 8, 11.5, textColor=pdf.GRIGIO_TESTO)
    nota = s("s_nota", 7, 9.6, textColor=pdf.GRIGIO_TESTO)
    invito = s("s_invito", 12.5, 16, True, textColor=colors.white, alignment=1)
    righe = []
    for scheda in schede:
        pulsante = Table([[Paragraph(f"<a href={quoteattr(scheda.indirizzo)}>{INVITO}</a>", invito)]], colWidths=[88 * mm],
                         hAlign="LEFT")
        pulsante.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, -1), pdf.ROSSO), ("TOPPADDING", (0, 0), (-1, -1), 2.8 * mm),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 3.5 * mm),
        ]))
        righe.append([
            _anteprima(scheda.anteprima),
            [Paragraph(escape(scheda.titolo), titoletto), Paragraph(escape(" · ".join(scheda.voci)), voci),
             Spacer(1, 3 * mm), pulsante],
            [_qr(scheda.indirizzo), Paragraph("Dalla carta: inquadri con il telefono", nota)],
        ])
    tabella = Table(righe, colWidths=COLONNE)
    tabella.setStyle(TableStyle([
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"), ("LINEBELOW", (0, 0), (-1, -1), 0.5, colors.HexColor("#D9D6D1")),
        ("LEFTPADDING", (0, 0), (-1, -1), 0), ("TOPPADDING", (0, 0), (-1, -1), 3.5 * mm),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 3.5 * mm),
    ]))
    return [
        PageBreak(), Paragraph("I MATERIALI SCELTI", s("s_occhiello", 8, 10, True, textColor=pdf.ROSSO)),
        Spacer(1, 1.5 * mm), Paragraph("Schede tecniche", s("s_titolone", 22, 27, True)), Spacer(1, 3 * mm), tabella,
    ]
