"""Stampa "Interno" del preventivo (specifica 04, §4.4; Mattia, 23-24/12/2026).

Foglio in orizzontale per l'ufficio: ogni voce ha due righe con le stesse colonne, Listino (prezzo del preventivo) e
Consigliato (prezzo di confronto del Configuratore), con composizione e fonte. In fondo i totali e il riassunto per
fonte. Si genera al momento, non si salva tra i documenti e non si invia mai al cliente: i suoi due layout stanno in
pdf.py e non mostrano nulla di quello che c'è qui.
"""

from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal
from io import BytesIO
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.pdfgen import canvas as canvas_pdf
from reportlab.platypus import KeepTogether, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from app.modules.configuratore.schemas import FonteConsigliata
from app.modules.preventivi import calcoli, pdf

PAGINA = landscape(A4)
LARGHEZZA = 267 * mm  # A4 in orizzontale meno due margini da 15 mm
AVVISO = "USO INTERNO · NON INVIARE AL CLIENTE"
ZERO = Decimal("0")

NESSUNO, INCOMPLETO, DIVERSE = "nessuno", "incompleto", "diverse"
# Etichetta e colore di ogni fonte, nell'ordine del riassunto. None = consigliato senza fonte registrata.
FONTI = {
    "listino_fornitore": ("Listino fornitore", "#1B7F3B"),
    "internet": ("Internet", "#1F5FA8"),
    "stima_ia": ("Stima IA", "#B35C00"),
    DIVERSE: ("Fonti diverse", "#333333"),
    None: ("Fonte non indicata", "#6B6B6B"),
    INCOMPLETO: ("Consigliato incompleto", "#6B6B6B"),
    NESSUNO: ("Nessun consigliato", "#6B6B6B"),
}
# Pos., Descrizione, Qtà, Listino/Consigliato, Materiale, Ore off., Ore mont., Manodopera, Generali, Utile, Prezzo,
# Totale, Fonte: 267 mm.
LARGHEZZE = [x * mm for x in (9, 48, 13, 22, 20, 13, 13, 18, 18, 18, 20, 21, 34)]
COMPOSIZIONE = ("costo_materiale", "ore_officina", "ore_montaggio", "manodopera", "costi_generali", "utile")


@dataclass
class Consigliato:
    """Prezzo consigliato di una voce per un'unità: la somma dei prezzi del Configuratore che la formano."""

    importo: Decimal | None = None
    fonte: str | None = NESSUNO  # chiave di FONTI
    dettaglio: str = ""
    composizione: dict[str, Decimal] | None = None  # chiavi di COMPOSIZIONE; vuota se manca anche a un solo prezzo
    stimata: bool = False


@dataclass
class VoceInterna:
    tipo: str
    descrizione: str | None
    unita_misura: str | None = None
    quantita: Decimal | None = None  # pezzi: i prezzi restano a pezzo
    fatturata_per_pezzo: Decimal | None = None  # mq o ml fatturati per un pezzo
    prezzo_unitario: Decimal | None = None
    sconto_percentuale: Decimal | None = None
    totale: Decimal | None = None
    fonte_prezzo: str = ""
    nota: str = ""
    configurazione_id: str | None = None
    voce: str | None = None
    consigliato: Consigliato = field(default_factory=Consigliato)

    @property
    def con_prezzo(self) -> bool:
        """Falso per titoli, testi, sconti in euro e varianti a 0 € senza consigliato: una riga sola."""
        return self.tipo not in ("sezione", "testo", "sconto") and bool(
            self.prezzo_unitario or self.totale or self.consigliato.importo is not None
        )

    @property
    def totale_consigliato(self) -> Decimal:
        """Senza consigliato vale il prezzo di listino, come nel Configuratore: i due totali restano confrontabili."""
        if self.consigliato.importo is None:
            return self.totale or ZERO
        quantita = Decimal("1") if self.quantita is None else self.quantita
        return calcoli.tondo(self.consigliato.importo * quantita)


@dataclass
class DatiInterno:
    numero: str
    revisione: int
    data_emissione: date | None
    oggetto: str | None
    cliente: dict
    voci: list[VoceInterna]
    data_consigliati: date
    sconto_percentuale: Decimal | None = None
    totale_imponibile: Decimal = ZERO
    # Montaggio in cantiere di tutto il preventivo (§4.2-decies): una volta sola, solo nel consigliato.
    ore_montaggio: Decimal = ZERO
    # Senza la parte delle voci contate a listino, che lo comprende già.
    importo_montaggio: Decimal = ZERO
    prezzi_scelti: str = "a listino"


def consigliato_da(fonti: list[FonteConsigliata]) -> Consigliato:
    """Somma dei prezzi consigliati di una voce. Se a uno manca il consigliato la somma sarebbe falsa: non si mostra."""
    if all(f.importo_consigliato is None for f in fonti):
        return Consigliato()
    if any(f.importo_consigliato is None for f in fonti):
        return Consigliato(fonte=INCOMPLETO)
    tipi = {f.tipo_fonte.value if f.tipo_fonte else None for f in fonti}
    completa = all(getattr(f, c) is not None for f in fonti for c in COMPOSIZIONE)
    return Consigliato(
        importo=sum((f.importo_consigliato for f in fonti), ZERO),
        fonte=tipi.pop() if len(tipi) == 1 else DIVERSE,
        # Il tipo è già scritto nell'etichetta: "Internet: sito.it" diventa "sito.it".
        dettaglio=" · ".join(dict.fromkeys(f.fonte_breve.removeprefix("Internet: ") for f in fonti if f.fonte_breve)),
        composizione={c: sum((getattr(f, c) for f in fonti), ZERO) for c in COMPOSIZIONE} if completa else None,
        stimata=any(f.composizione_stimata for f in fonti),
    )


class _CanvasInterno(canvas_pdf.Canvas):
    """Fascia rossa in alto e "Pagina x / y" su ogni pagina."""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._pagine = []

    def showPage(self):  # noqa: N802 - nome di reportlab
        self._pagine.append(dict(self.__dict__))
        self._startPage()

    def save(self):
        larghezza, altezza = PAGINA
        for stato in self._pagine:
            self.__dict__.update(stato)
            self.setFillColor(pdf.ROSSO)
            self.rect(0, altezza - 8 * mm, larghezza, 8 * mm, stroke=0, fill=1)
            self.setFillColor(colors.white)
            self.setFont(pdf.CARATTERE_GRASSETTO, 8.5)
            self.drawCentredString(larghezza / 2, altezza - 5.4 * mm, AVVISO)
            self.setFillColor(colors.black)
            self.setFont(pdf.CARATTERE, pdf.DIMENSIONE)
            self.drawRightString(larghezza - 15 * mm, 9 * mm, f"Pagina {self._pageNumber} / {len(self._pagine)}")
            super().showPage()
        super().save()


def _al_metro(v: VoceInterna, prezzo: Decimal | None) -> str:
    if not v.fatturata_per_pezzo or not prezzo:
        return ""
    return _piccolo(f"{pdf._euro(calcoli.tondo(prezzo / v.fatturata_per_pezzo))}/{v.unita_misura}")


def _piccolo(testo: str) -> str:
    return f'<br/><font size="6.3" color="#555555">{escape(testo)}</font>' if testo else ""


def _etichetta(fonte: str | None) -> str:
    testo, colore = FONTI[fonte]
    return f'<font name="{pdf.CARATTERE_GRASSETTO}" color="{colore}">{testo}</font>'


def _intestazione(dati: DatiInterno, stili: dict) -> list:
    cliente = dati.cliente or {}
    righe = [f"<b>Preventivo N. {escape(dati.numero)}</b>"
             + (f" rev. {dati.revisione}" if dati.revisione > 1 else "")
             + (f" del {pdf._data_estesa(dati.data_emissione)}" if dati.data_emissione else "")]
    if dati.oggetto:
        righe.append(f"<b>Oggetto:</b> {escape(dati.oggetto)}")
    destra = [f"Cliente: <b>{escape(cliente.get('denominazione') or '')}</b>"]
    if cliente.get("indirizzo_lavoro"):
        destra.append(f"<b>Cantiere:</b> {escape(cliente['indirizzo_lavoro'])}")
    destra += pdf.righe_referenti(cliente.get("referenti") or [])
    logo = pdf._immagine(pdf.LOGO, 44 * mm) or Paragraph("<b>TOMELLINI</b>", stili["titolo"])
    fascia = pdf._griglia(
        [[logo, Paragraph("<br/>".join(righe), stili["fascia"]), Paragraph("<br/>".join(destra), stili["fascia"])]],
        [57 * mm, 105 * mm, 105 * mm],
        ("BACKGROUND", (0, 0), (-1, -1), pdf.FONDO_CHIARO), ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("LEFTPADDING", (0, 0), (-1, -1), 3 * mm), ("RIGHTPADDING", (0, 0), (-1, -1), 3 * mm),
        ("TOPPADDING", (0, 0), (-1, -1), 2.5 * mm), ("BOTTOMPADDING", (0, 0), (-1, -1), 2.5 * mm),
    )
    legenda = (
        f"Listino = prezzo Tomellini. Consigliato = prezzo di confronto al "
        f"{pdf._data(dati.data_consigliati)}. Composizione: materiale e manodopera, più 10% di costi generali e 20% "
        "di utile. Il listino Tomellini comprende già tutto e non si divide: le sue colonne restano con il trattino. "
        "Il montaggio in cantiere si conta una volta sola, nel riassunto in fondo. "
        "Importi IVA esclusa."
    )
    return [fascia, Spacer(1, 3 * mm), Paragraph(legenda, stili["mini"]), Spacer(1, 2 * mm)]


NOMI_PRODOTTO = {"ARTICOLO": "Articolo", "SERRAMENTO": "Serramento", None: "Prodotto intero"}


def _tariffa(voci: list[VoceInterna]) -> str:
    """Tariffa oraria delle composizioni ricevute (la decide il Configuratore), per il titolo della colonna."""
    for v in voci:
        c = v.consigliato.composizione or {}
        ore = c.get("ore_officina", ZERO) + c.get("ore_montaggio", ZERO)
        if ore:
            return f"Manod. {c['manodopera'] / ore:.0f} €/h"
    return "Manod."


def _tabella(numero: int, voci: list[VoceInterna], stili: dict, manodopera: str) -> Table:
    cella, testo, importo, mini = stili["cella"], stili["descrizione"], stili["importo"], stili["mini"]
    dati: list[list] = [
        ["", "", "", "", Paragraph("Composizione del prezzo, per unità", stili["intestazione"])] + [""] * 8,
        [Paragraph(t, stili["intestazione"]) for t in (
            "Pos.", "Descrizione", "Qtà", "", "Materiale", "Ore off.", "Ore mont.", manodopera, "Generali 10%",
            "Utile 20%", "Prezzo", "Totale", "Fonte")],
    ]
    stile: list[tuple] = []
    for v in voci:
        i = len(dati)
        descrizione = pdf._testo(v.descrizione)
        if v.tipo == "prodotto_configurato":
            dati.append(["", Paragraph(pdf._titolo_in_grassetto(v.descrizione or "") + _piccolo(v.nota), testo)]
                        + [""] * 11)
            stile += [("SPAN", (1, i), (-1, i)), ("BACKGROUND", (1, i), (-1, i), pdf.FONDO_CHIARO)]
            if not v.con_prezzo:
                continue
            i += 1
            descrizione = NOMI_PRODOTTO.get(v.voce, "Prodotto")
        if v.fatturata_per_pezzo and v.quantita is not None:
            metri = f"{pdf._numero(v.quantita * v.fatturata_per_pezzo)} {v.unita_misura}"
            quantita = Paragraph(f"{pdf._numero(v.quantita)} pz" + _piccolo(metri), cella)
        else:
            quantita = Paragraph(escape(f"{pdf._numero(v.quantita)} {v.unita_misura or ''}".strip()), cella)
        prima = Paragraph(descrizione + (_piccolo(v.nota) if v.tipo != "prodotto_configurato" else ""), testo)
        stile.append(("LINEABOVE", (1, i), (-1, i), 0.5, colors.grey))
        if not v.con_prezzo:
            dati.append(["", prima, "" if v.tipo == "sconto" else quantita] + [""] * 8
                        + [Paragraph(pdf._euro(v.totale), importo), ""])
            stile.append(("SPAN", (3, i), (10, i)))
            continue
        prezzo = f"<b>{pdf._euro(v.prezzo_unitario) or '–'}</b>" + _al_metro(v, v.prezzo_unitario)
        if v.sconto_percentuale:
            prezzo += _piccolo(f"sconto {pdf._numero(v.sconto_percentuale)}%")
        dati.append(["", prima, quantita, Paragraph("<b>Listino</b>", testo)]
                    + [Paragraph("–", cella) for _ in COMPOSIZIONE]
                    + [Paragraph(prezzo, importo), Paragraph(pdf._euro(v.totale) or "–", importo),
                       Paragraph(escape(v.fonte_prezzo), testo)])
        c = v.consigliato
        if c.composizione:
            valori = [Paragraph(pdf._numero(x) if x else "–", cella) if nome.startswith("ore_")
                      else Paragraph(pdf._euro(x), importo) for nome, x in c.composizione.items()]
        else:
            valori = [Paragraph("Composizione non disponibile" if c.importo is not None else "–", mini)] + [""] * 5
            stile.append(("SPAN", (4, i + 1), (9, i + 1)))
        etichetta = "Consigliato" + _piccolo("composiz. stimata" if c.composizione and c.stimata else "")
        dati.append(["", "", "", Paragraph(etichetta, testo), *valori,
                     Paragraph((pdf._euro(c.importo) or "–") + _al_metro(v, c.importo), importo),
                     Paragraph(pdf._euro(v.totale_consigliato) if c.importo is not None else "–", importo),
                     Paragraph(_etichetta(c.fonte) + _piccolo(c.dettaglio), testo)])
        # Le due righe di una voce stanno sempre nella stessa pagina.
        stile += [("SPAN", (1, i), (1, i + 1)), ("SPAN", (2, i), (2, i + 1)), ("NOSPLIT", (0, i), (-1, i + 1))]
    ultima = len(dati)
    dati[2][0] = Paragraph(f"<b>{numero}</b>", cella)
    senza = sum(1 for v in voci if v.con_prezzo and v.consigliato.importo is None)
    nota = f"{senza} {'voce' if senza == 1 else 'voci'} senza consigliato, a prezzo di listino" if senza else ""
    for etichetta, valore, accanto in (
        ("Listino", sum((v.totale or ZERO for v in voci), ZERO), ""),
        ("Consigliato, senza montaggio", sum((v.totale_consigliato for v in voci), ZERO), nota),
    ):
        dati.append(["", "", "", Paragraph(f"<b>Totale posizione · {etichetta}</b>", importo)] + [""] * 7
                    + [Paragraph(f"<b>{pdf._euro(valore)}</b>", importo), Paragraph(accanto, mini)])
    tabella = Table(dati, colWidths=LARGHEZZE, repeatRows=2)
    tabella.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 1), pdf.GRIGIO_SCURO),
        ("SPAN", (4, 0), (9, 0)),
        ("LINEBELOW", (4, 0), (9, 0), 0.25, colors.white),
        ("INNERGRID", (3, 2), (-1, ultima - 1), 0.25, colors.lightgrey),
        ("LINEAFTER", (0, 2), (2, ultima - 1), 0.25, colors.grey),
        ("BOX", (0, 0), (-1, -1), 0.6, colors.black),
        ("LINEABOVE", (0, ultima), (-1, ultima), 0.6, colors.black),
        ("SPAN", (3, ultima), (10, ultima)),
        ("SPAN", (3, ultima + 1), (10, ultima + 1)),
        ("NOSPLIT", (0, ultima - 1), (-1, ultima + 1)),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("TOPPADDING", (0, 0), (-1, -1), 1.2),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 1.8),
        ("LEFTPADDING", (0, 0), (-1, -1), 2.5),
        ("RIGHTPADDING", (0, 0), (-1, -1), 2.5),
        *stile,
    ]))
    return tabella


def _riassunto(dati: DatiInterno, stili: dict) -> list:
    """Quante voci e quali importi vengono da ogni fonte, i due totali e lo sconto sul preventivo."""
    normale, cella, importo = stili["normale"], stili["cella"], stili["importo"]
    righe = [[Paragraph(t, stili["intestazione"]) for t in
              ("Da dove vengono i consigliati", "Voci", "Listino", "Consigliato")]]
    prezzate = [v for v in dati.voci if v.con_prezzo]
    for fonte in FONTI:
        gruppo = [v for v in prezzate if v.consigliato.fonte == fonte]
        if gruppo:
            righe.append([
                Paragraph(_etichetta(fonte), normale), Paragraph(str(len(gruppo)), cella),
                Paragraph(pdf._euro(sum((v.totale or ZERO for v in gruppo), ZERO)), importo),
                Paragraph(pdf._euro(sum((v.totale_consigliato for v in gruppo), ZERO)), importo),
            ])
    sconti = [v for v in dati.voci if v.tipo == "sconto" and v.totale]
    if sconti:
        totale = Paragraph(pdf._euro(sum((v.totale for v in sconti), ZERO)), importo)
        righe.append([Paragraph("Sconti in euro", normale), Paragraph(str(len(sconti)), cella), totale, totale])
    if dati.ore_montaggio:
        righe.append([
            Paragraph(f"Montaggio in cantiere ({pdf._numero(dati.ore_montaggio)} ore di lavoro)", normale),
            Paragraph("–", cella), Paragraph("compreso", importo), Paragraph(pdf._euro(dati.importo_montaggio), importo),
        ])
    listino = sum((v.totale or ZERO for v in dati.voci), ZERO)
    consigliato = sum((v.totale_consigliato for v in dati.voci), ZERO) + dati.importo_montaggio
    righe.append([Paragraph(f"<b>{t}</b>", s) for t, s in (
        ("Totale", normale), (str(len(prezzate) + len(sconti)), cella), (pdf._euro(listino), importo),
        (pdf._euro(consigliato), importo))])
    tabella = Table(righe, colWidths=[90 * mm, 20 * mm, 40 * mm, 40 * mm])
    tabella.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), pdf.GRIGIO_SCURO),
        ("BOX", (0, 0), (-1, -1), 0.6, colors.black),
        ("INNERGRID", (0, 1), (-1, -1), 0.25, colors.grey),
        ("LINEABOVE", (0, -1), (-1, -1), 0.6, colors.black),
        ("TOPPADDING", (0, 0), (-1, -1), 2.5),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 2.5),
    ]))
    centrato = ParagraphStyle("mini_centrato", parent=stili["mini"], alignment=1)
    parti = [Spacer(1, 3 * mm), tabella, Spacer(1, 1.5 * mm)]
    if any(v.consigliato.importo is None for v in prezzate):
        parti.append(Paragraph("Le voci senza consigliato sono contate al prezzo di listino, così i due totali si "
                               "possono confrontare.", centrato))
    parti.append(Paragraph(f"Prezzi per il cliente: <b>{dati.prezzi_scelti}</b>, imponibile "
                           f"{pdf._euro(dati.totale_imponibile)}.", centrato))
    if dati.sconto_percentuale:
        parti.append(Paragraph(f"Sconto sul preventivo {pdf._numero(dati.sconto_percentuale)}%: imponibile per il "
                               f"cliente {pdf._euro(dati.totale_imponibile)}.", centrato))
    return [KeepTogether(parti)]


def genera(dati: DatiInterno) -> bytes:
    stili = pdf._stili()
    buffer = BytesIO()
    documento = SimpleDocTemplate(
        buffer, pagesize=PAGINA, topMargin=13 * mm, bottomMargin=14 * mm,
        leftMargin=15 * mm - pdf.BORDO_CORNICE, rightMargin=15 * mm - pdf.BORDO_CORNICE,
        title=f"INTERNO {dati.numero} rev. {dati.revisione}",
    )
    parti = _intestazione(dati, stili)
    numero, manodopera = 0, _tariffa(dati.voci)
    for tipo, voci in pdf._posizioni(dati.voci):
        if tipo in ("sezione", "testo"):
            parti.append(Paragraph(pdf._testo(voci[0].descrizione), stili["sezione" if tipo == "sezione" else "normale"]))
        else:
            numero += 1
            parti.append(_tabella(numero, voci, stili, manodopera))
        parti.append(Spacer(1, 2 * mm))
    parti += _riassunto(dati, stili)
    documento.build(parti, canvasmaker=_CanvasInterno)
    return buffer.getvalue()
