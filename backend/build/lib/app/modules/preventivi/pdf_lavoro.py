"""PDF "Scheda lavoro" per i tecnici (specifica 04, §4.9): il preventivo firmato senza importi né condizioni.

Riceve solo SchedaLavoro, che non ha campi per prezzi, sconti, IVA, costi, pagamento e note interne.
"""

import base64
from io import BytesIO
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.units import mm
from reportlab.platypus import PageBreak, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from app.modules.preventivi import pdf
from app.modules.preventivi.schemas import ElementoLavoro, SchedaLavoro, TipoElementoLavoro

# Pos., disegno, Descrizione, Qtà, U.m.: 180 mm come la stampa del cliente.
LARGHEZZE = [12 * mm, 27 * mm, 111 * mm, 15 * mm, 15 * mm]
COLONNE = ["Pos.", "", "Descrizione", "Qtà", "U.m."]


def _disegno(data_url: str | None):
    if not data_url:
        return None
    tipo, _, contenuto = data_url.partition(",")
    dati = base64.b64decode(contenuto)
    return pdf._disegno(dati.decode("utf-8")) if "svg" in tipo else pdf._disegno_immagine(dati)


def _posizione(e: ElementoLavoro, stili: dict) -> Table:
    testo = pdf._titolo_in_grassetto(e.descrizione or "")
    if e.locale:
        testo = f"<b>Locale: {escape(e.locale)}</b><br/>{testo}"
    misure = f"L {e.larghezza_mm} × H {e.altezza_mm} mm" if e.larghezza_mm and e.altezza_mm else None
    if misure and misure not in (e.descrizione or "").replace(".", ""):
        testo += f"<br/>{misure}"
    righe = [(testo, e.quantita, e.unita_misura)]
    righe += [(pdf._testo(v.descrizione), v.quantita, v.unita_misura) for v in e.voci]
    dati = [[Paragraph(t, stili["intestazione"]) for t in COLONNE]]
    for i, (descrizione, quantita, unita) in enumerate(righe):
        dati.append([
            Paragraph(f"<b>{e.numero}</b>", stili["cella"]) if i == 0 else "",
            (_disegno(e.disegno) or "") if i == 0 else "",
            Paragraph(descrizione, stili["descrizione"]),
            Paragraph(pdf._numero(quantita), stili["cella"]),
            Paragraph(escape(unita or ""), stili["cella"]),
        ])
    tabella = Table(dati, colWidths=LARGHEZZE, repeatRows=1)
    tabella.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), pdf.GRIGIO_SCURO),
        ("BOX", (0, 0), (-1, -1), 0.6, colors.black),
        ("INNERGRID", (2, 1), (-1, -1), 0.25, colors.grey),
        ("LINEAFTER", (0, 1), (0, -1), 0.25, colors.grey),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("VALIGN", (0, 1), (0, -1), "MIDDLE"),
        ("SPAN", (0, 1), (0, -1)),
        ("SPAN", (1, 1), (1, -1)),
        ("TOPPADDING", (0, 0), (-1, -1), 2),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 2),
        ("LEFTPADDING", (0, 0), (-1, -1), 3),
        ("RIGHTPADDING", (0, 0), (-1, -1), 3),
    ]))
    return tabella


def _intestazione(s: SchedaLavoro, indirizzo_cantiere: str | None, stili: dict) -> list:
    logo = pdf._immagine(pdf.LOGO, 48 * mm) or Paragraph("<b>TOMELLINI</b>", stili["titolo"])
    lavoro = [f"<b>Preventivo N. {escape(s.numero)}</b>" + (f" rev. {s.revisione}" if s.revisione > 1 else "")]
    cliente = [f"<b>{escape(s.cliente or '')}</b>"]
    if s.oggetto:
        lavoro.append(f"<b>Oggetto:</b> {escape(s.oggetto)}")
    if indirizzo_cantiere:
        lavoro.append(f"<b>Cantiere:</b> {escape(indirizzo_cantiere)}")
    if s.referenti:
        if s.telefono and s.telefono not in {r.telefono for r in s.referenti}:
            cliente.append(f"Tel. {escape(s.telefono)}")
        cliente += pdf.righe_referenti([r.model_dump() for r in s.referenti])
    else:
        if s.referente and s.referente != s.cliente:
            cliente.append(f"Rif. {escape(s.referente)}")
        if s.telefono:
            cliente.append(f"Tel. {escape(s.telefono)}")
    fascia = pdf._griglia(
        [[Paragraph("<br/>".join(lavoro), stili["fascia"]), Paragraph("<br/>".join(cliente), stili["fascia"])]],
        [110 * mm, 70 * mm],
        ("BACKGROUND", (0, 0), (-1, -1), pdf.FONDO_CHIARO),
        ("LEFTPADDING", (0, 0), (-1, -1), 3 * mm), ("RIGHTPADDING", (0, 0), (-1, -1), 3 * mm),
        ("TOPPADDING", (0, 0), (-1, -1), 2.5 * mm), ("BOTTOMPADDING", (0, 0), (-1, -1), 2.5 * mm),
    )
    testata = pdf._griglia([[logo, Paragraph("Scheda lavoro", stili["titolone"])]], [110 * mm, 70 * mm],
                           ("VALIGN", (0, 0), (-1, -1), "MIDDLE"))
    return [testata, Spacer(1, 4 * mm), fascia, Spacer(1, 4 * mm)]


def genera(schede: list[SchedaLavoro], indirizzo_cantiere: str | None = None) -> bytes:
    stili = pdf._stili()
    parti = []
    for i, s in enumerate(schede):
        if i:
            parti.append(PageBreak())
        parti += _intestazione(s, indirizzo_cantiere, stili)
        for e in s.elementi:
            if e.tipo == TipoElementoLavoro.POSIZIONE:
                parti.append(_posizione(e, stili))
            else:
                stile = "sezione" if e.tipo == TipoElementoLavoro.SEZIONE else "normale"
                parti.append(Paragraph(pdf._testo(e.descrizione), stili[stile]))
            parti.append(Spacer(1, 2 * mm))
    buffer = BytesIO()
    SimpleDocTemplate(
        buffer, pagesize=A4, topMargin=11 * mm, bottomMargin=14 * mm,
        leftMargin=15 * mm - pdf.BORDO_CORNICE, rightMargin=15 * mm - pdf.BORDO_CORNICE,
        title=f"Scheda lavoro {', '.join(s.numero for s in schede)}",
    ).build(parti, canvasmaker=pdf._CanvasNumerato)
    return buffer.getvalue()
