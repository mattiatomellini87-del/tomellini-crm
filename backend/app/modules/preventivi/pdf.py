"""PDF del preventivo con impaginazione semplice e PROVVISORIA (specifica 04, §4.4).

Quando arriva il modello grafico aziendale si cambia solo questo file.
Il PDF di una versione bloccata non si rigenera: si genera una volta, al primo invio.
"""

import logging
from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from io import BytesIO
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import PageBreak, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle
from svglib.svglib import svg2rlg

log = logging.getLogger("crm.preventivi")

INTESTAZIONE = "Tomellini Corp"  # provvisoria: logo e dati aziendali arrivano con il modello grafico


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


DISEGNO_LARGHEZZA = 26 * mm
DISEGNO_ALTEZZA = 30 * mm


def _disegno(svg: str | None):
    """SVG del Configuratore → disegno reportlab, in proporzione dentro 26 × 30 mm. None se non si riesce."""
    if not svg:
        return None
    try:
        disegno = svg2rlg(BytesIO(svg.encode("utf-8")))
    except Exception:  # noqa: BLE001 - un disegno illeggibile non deve fermare il PDF
        log.warning("Disegno della finestra non leggibile: PDF senza anteprima")
        return None
    if disegno is None or not disegno.width or not disegno.height:
        return None
    scala = min(DISEGNO_LARGHEZZA / disegno.width, DISEGNO_ALTEZZA / disegno.height)
    disegno.width, disegno.height = disegno.width * scala, disegno.height * scala
    disegno.scale(scala, scala)
    return disegno


def _euro(valore: Decimal | None) -> str:
    if valore is None:
        return ""
    testo = f"{valore:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")
    return f"€ {testo}"


def _numero(valore: Decimal | None) -> str:
    if valore is None:
        return ""
    return f"{valore.normalize():f}".replace(".", ",")


def _data(valore: date | None) -> str:
    return valore.strftime("%d/%m/%Y") if valore else ""


def _testo(valore: str | None) -> str:
    return escape(valore or "").replace("\n", "<br/>")


def _blocco_condizioni(blocco: str) -> str:
    """Un punto delle condizioni: la prima riga (il titolo, es. "1. CONDIZIONI DI PAGAMENTO") in grassetto."""
    titolo, _, resto = blocco.strip().partition("\n")
    return f"<b>{escape(titolo)}</b>" + (f"<br/>{_testo(resto)}" if resto else "")


def genera(dati: DatiPdf) -> bytes:
    stili = getSampleStyleSheet()
    normale, titolo, piccolo = stili["Normal"], stili["Title"], stili["BodyText"]
    buffer = BytesIO()
    documento = SimpleDocTemplate(
        buffer, pagesize=A4, leftMargin=15 * mm, rightMargin=15 * mm, topMargin=15 * mm, bottomMargin=15 * mm,
        title=f"Preventivo {dati.numero} rev. {dati.revisione}",
    )
    parti = [
        Paragraph(escape(INTESTAZIONE), stili["Heading2"]),
        Paragraph(f"Preventivo n. {escape(dati.numero)} — rev. {dati.revisione}", titolo),
        Paragraph(
            f"Data: {_data(dati.data_emissione)} &nbsp;&nbsp; Valido fino al: {_data(dati.valida_fino)}", normale
        ),
        Spacer(1, 4 * mm),
    ]
    cliente = dati.cliente or {}
    righe_cliente = [f"<b>Cliente:</b> {escape(cliente.get('denominazione') or '')}"]
    for etichetta, chiave in (("P. IVA", "partita_iva"), ("C.F.", "codice_fiscale")):
        if cliente.get(chiave):
            righe_cliente.append(f"{etichetta}: {escape(cliente[chiave])}")
    if cliente.get("referente"):
        righe_cliente.append(f"Alla c.a. di: {escape(cliente['referente'])}")
    if cliente.get("indirizzo_lavoro"):
        righe_cliente.append(f"Luogo dei lavori: {escape(cliente['indirizzo_lavoro'])}")
    parti.append(Paragraph("<br/>".join(righe_cliente), normale))
    if dati.oggetto:
        parti += [Spacer(1, 3 * mm), Paragraph(f"<b>Oggetto:</b> {escape(dati.oggetto)}", normale)]
    if dati.pagamento:  # in alto, sotto l'oggetto (decisione 09/12/2026)
        parti += [Spacer(1, 2 * mm), Paragraph(f"<b>Pagamento:</b> {_testo(dati.pagamento)}", normale)]
    if dati.testo_introduttivo:
        parti += [Spacer(1, 3 * mm), Paragraph(_testo(dati.testo_introduttivo), normale)]
    parti.append(Spacer(1, 5 * mm))

    tabella = [["Codice", "Descrizione", "U.M.", "Q.tà", "Prezzo", "Sc. %", "Importo", "IVA"]]
    stile = [
        ("GRID", (0, 0), (-1, -1), 0.25, colors.grey),
        ("BACKGROUND", (0, 0), (-1, 0), colors.lightgrey),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("ALIGN", (3, 1), (6, -1), "RIGHT"),
        ("FONTSIZE", (0, 0), (-1, -1), 8),
        ("FONTSIZE", (0, 1), (0, -1), 7),  # codici lunghi dei prodotti (CFG-2026-000001)
    ]
    for r in dati.righe:
        descrizione = Paragraph(_testo(r.descrizione), piccolo)
        if r.tipo in ("sezione", "testo"):
            indice = len(tabella)
            tabella.append(["", descrizione, "", "", "", "", "", ""])
            stile.append(("SPAN", (1, indice), (-1, indice)))
            continue
        disegno = _disegno(r.disegno_svg)
        if disegno is not None:
            accanto = Table([[disegno, descrizione]], colWidths=[DISEGNO_LARGHEZZA + 2 * mm, None])
            accanto.setStyle(TableStyle([
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("LEFTPADDING", (0, 0), (-1, -1), 0),
                ("RIGHTPADDING", (0, 0), (0, 0), 2 * mm),
            ]))
            descrizione = accanto
        tabella.append([
            r.codice or "", descrizione, r.unita_misura or "", _numero(r.quantita),
            _euro(r.prezzo_unitario), _numero(r.sconto_percentuale), _euro(r.totale), r.iva,
        ])
    larghezze = [26 * mm, 68 * mm, 10 * mm, 12 * mm, 22 * mm, 12 * mm, 24 * mm, 10 * mm]
    griglia = Table(tabella, colWidths=larghezze, repeatRows=1)
    griglia.setStyle(TableStyle(stile))
    parti += [griglia, Spacer(1, 5 * mm)]

    totali = []
    if dati.sconto_percentuale:
        totali.append(["Sconto sul totale", f"{_numero(dati.sconto_percentuale)} %"])
    for voce in dati.riepilogo_iva:
        totali.append([f"Imponibile IVA {_numero(voce['aliquota'])}%", _euro(voce["imponibile"])])
        totali.append([f"IVA {_numero(voce['aliquota'])}%", _euro(voce["imposta"])])
    totali += [
        ["Totale imponibile", _euro(dati.totale_imponibile)],
        ["Totale IVA", _euro(dati.totale_iva)],
        ["TOTALE", _euro(dati.totale)],
    ]
    riquadro = Table(totali, colWidths=[50 * mm, 35 * mm], hAlign="RIGHT")
    riquadro.setStyle(TableStyle([
        ("ALIGN", (1, 0), (1, -1), "RIGHT"),
        ("FONTNAME", (0, -1), (-1, -1), "Helvetica-Bold"),
        ("LINEABOVE", (0, -1), (-1, -1), 0.5, colors.black),
    ]))
    parti += [riquadro, Spacer(1, 5 * mm)]

    if not dati.condizioni:
        parti += [
            Spacer(1, 12 * mm),
            Paragraph("Per accettazione: ____________________________ &nbsp;&nbsp; Data: ______________", normale),
        ]
    else:
        # Allegato: condizioni generali di vendita su pagina a parte, con la firma del cliente (decisione 07/12/2026).
        condizioni = ParagraphStyle("condizioni", parent=normale, fontSize=8, leading=10, spaceAfter=4)
        parti += [
            PageBreak(),
            Paragraph(f"Allegato al preventivo n. {escape(dati.numero)} — rev. {dati.revisione}", piccolo),
            Paragraph("CONDIZIONI GENERALI DI VENDITA", stili["Heading2"]),
            *[Paragraph(_blocco_condizioni(b), condizioni) for b in dati.condizioni.split("\n\n") if b.strip()],
            Spacer(1, 12 * mm),
            Paragraph(
                "Il sottoscritto: _________________________ &nbsp;&nbsp; Timbro, data e firma: _________________________",
                normale,
            ),
        ]
    documento.build(parti)
    return buffer.getvalue()
