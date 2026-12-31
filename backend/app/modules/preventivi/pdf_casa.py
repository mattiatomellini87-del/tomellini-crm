"""PDF "Privato - da convincere" (specifica 04, §4.12; Mattia, 31/12/2026).

Tre parti: presentazione con i testi sugli articoli, prezzi con compreso e non compreso, passi dopo la conferma con la
firma; poi le condizioni generali. Il nome del layout non si stampa mai. Le frasi stanno in vendita.py e articoli.py.
"""

import re
from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal
from io import BytesIO
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_RIGHT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.platypus import (
    Flowable,
    KeepTogether,
    PageBreak,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

from app.modules.preventivi import articoli, calcoli, pdf, vendita
from app.modules.preventivi.articoli import Articolo

ZERO = Decimal("0")
NERO = colors.HexColor("#1A1A1A")
LINEA = colors.HexColor("#D9D6D1")
VERDE = colors.HexColor("#2E7D32")
LARGHEZZA = pdf.LARGHEZZA
DISEGNO = 12.5 * mm
SOPRA, SOTTO = 11 * mm, 14 * mm
ALTEZZA_PAGINA = A4[1] - SOPRA - SOTTO - 2 * pdf.BORDO_CORNICE
RIGHE_PREZZI = [20 * mm, 127 * mm, 33 * mm]


# --- Lettura delle posizioni ---


@dataclass
class Posizione:
    righe: list[pdf.RigaPdf]
    numero: int = 0
    articolo: Articolo | None = None
    varianti: list[Articolo] = field(default_factory=list)  # es. zanzariera scelta dentro la finestra
    altre_voci: list[str] = field(default_factory=list)
    vetro: str | None = None
    maniglia: str | None = None
    smontaggio: Decimal | None = None  # importo della voce, None se non c'è
    smaltimento: Decimal | None = None
    solo_servizio: bool = False  # la posizione è lo smontaggio stesso

    @property
    def titolo(self) -> str:
        return (self.righe[0].locale or "").strip() or f"Posizione {self.numero}"

    @property
    def totale(self) -> Decimal:
        """Importo della posizione: le righe nascoste contano, le compresse sono già nella loro riga."""
        return sum((r.totale for r in self.righe if r.totale is not None and not r.compresa), ZERO)

    @property
    def compresa(self) -> bool:
        return all(r.compresa for r in self.righe)


def _pezzi(r: pdf.RigaPdf) -> int:
    pezzi = r.quantita if (r.unita_misura or "").strip().lower() in pdf.UNITA_A_PEZZI else r.pezzi
    return max(1, int(pezzi or 1))


def _opzioni(r: pdf.RigaPdf) -> list[dict]:
    return [o for o in (r.configurazione or {}).get("opzioni") or [] if o.get("opzione_codice")]


def _opzione_della_voce(capo: pdf.RigaPdf, r: pdf.RigaPdf) -> dict | None:
    """Scelta del Configuratore da cui viene la riga (chiave "opzione" oppure "opzione:valore")."""
    codice, _, valore = (r.voce or "").partition(":")
    return next((o for o in _opzioni(capo) if o["opzione_codice"] == codice
                 and (not valore or o.get("valore_codice") == valore)), None)


def _prima_riga(testo: str | None) -> str:
    return (testo or "").strip().partition("\n")[0]


def _e_servizio(r: pdf.RigaPdf, parola: str) -> bool:
    """Riga scritta a mano che nomina il servizio, se non dice che è escluso."""
    testo = (r.descrizione or "").lower()
    return parola in testo and not re.search(r"esclus|non compres|a carico", testo)


def _leggi_voci(p: Posizione, capo: pdf.RigaPdf, a: Articolo) -> None:
    for r in p.righe[1:]:
        o = _opzione_della_voce(capo, r)
        codice = (r.voce or "").partition(":")[0]
        importo = ZERO if r.compresa else r.totale or ZERO
        if codice == articoli.SMALTIMENTO:
            p.smaltimento = (p.smaltimento or ZERO) + (ZERO if r.nascosta else importo)
            continue
        if o and o.get("valore_codice") == articoli.SMONTAGGIO:
            p.smontaggio = (p.smontaggio or ZERO) + (ZERO if r.nascosta else importo)
            continue
        scritto = _prima_riga(r.descrizione)
        uguale = bool(o) and scritto == str(o.get("valore") or "")
        if codice in (articoli.VETRI, "VETRO") and "valvola" not in scritto.lower():
            a.vetro = scritto if uguale else articoli.pulisci(scritto)
            p.vetro = articoli.vetro_leggibile(scritto) if uguale else re.sub(r"^vetro: ", "", scritto, flags=re.IGNORECASE)
            continue
        if codice in (articoli.MANIGLIE, "MANIGLIA"):
            a.maniglia = scritto
            p.maniglia = articoli.maniglia_leggibile(scritto) if uguale else re.sub(
                r"^maniglia: ", "", scritto, flags=re.IGNORECASE)
            continue
        if codice in articoli.PROFILI:
            a.profilo = a.profilo or scritto
        tipo = articoli.riconosci(codice, scritto)
        if tipo != articoli.ALTRO:
            p.varianti.append(Articolo(tipo, scritto, codice, a.locale, a.pezzi, importo, con_posa=a.con_posa))
            a.importo -= importo
        elif codice.startswith("TOM_"):
            a.varianti.append(scritto)
        if scritto and not r.nascosta and codice != "POSA" and not codice.startswith("ANTA_"):
            p.altre_voci.append(articoli.in_minuscolo(articoli.pulisci(scritto)))
    for v in p.varianti:
        v.varianti = a.varianti


def posizioni(righe: list[pdf.RigaPdf]) -> list[tuple[str, Posizione]]:
    """Righe del preventivo come elementi da stampare: ("posizione" / "sezione" / "testo", dati)."""
    elementi, numero = [], 0
    for tipo, gruppo in pdf._posizioni(righe):
        if all(r.nascosta for r in gruppo):
            continue
        capo = gruppo[0]
        p = Posizione(gruppo)
        elementi.append((tipo, p))
        if tipo != "posizione":
            continue
        numero += 1
        p.numero = numero
        if capo.tipo == "sconto":
            continue
        cfg = capo.configurazione or {}
        nome = cfg.get("prodotto_nome") or _prima_riga(capo.descrizione)
        p.articolo = Articolo(
            articoli.riconosci(capo.gruppo, nome), nome, capo.gruppo, capo.locale, _pezzi(capo), p.totale,
            cfg.get("larghezza_mm") or 0, cfg.get("altezza_mm") or 0,
            [x["apertura"] for x in cfg.get("ante") or []],
            con_posa=not any(o["opzione_codice"] == "POSA" and o.get("valore_codice") == "SOLO_FORNITURA"
                             for o in _opzioni(capo)),
        )
        _leggi_voci(p, capo, p.articolo)
        if cfg.get("prodotto_codice") == "TOM-SMONT-SERRAMENT":
            p.smontaggio, p.solo_servizio = ZERO, True
        elif not cfg and any(_e_servizio(r, "smontaggio") for r in gruppo):
            p.smontaggio, p.solo_servizio = ZERO, True
        if not cfg and any(_e_servizio(r, "smaltimento") for r in gruppo):
            p.smaltimento, p.solo_servizio = ZERO, True
    return elementi


def detraibile(p: Posizione) -> bool:
    if p.righe[0].detraibile is not None:
        return p.righe[0].detraibile
    return bool(p.articolo and p.articolo.dati and p.articolo.dati.detraibile)


# --- Riassunto del lavoro, da cui dipendono i testi ---


class Lavoro:
    def __init__(self, dati: pdf.DatiPdf):
        self.elementi = posizioni(dati.righe)
        self.posizioni = [p for t, p in self.elementi if t == "posizione"]
        self.principali = [p.articolo for p in self.posizioni if p.articolo and not p.solo_servizio]
        self.tutti = [a for p in self.posizioni if p.articolo and not p.solo_servizio
                      for a in (p.articolo, *p.varianti)]
        self.noti = [a for a in self.tutti if a.dati]
        self.con_posa = [a for a in self.noti if a.con_posa]
        self.senza_posa = [a for a in self.noti if not a.con_posa]
        self.fatti_da_noi = [a for a in self.noti if a.dati.prodotto_da_noi and a.materiale != "PVC"]
        self.comprati = [a for a in self.noti if a not in self.fatti_da_noi]
        self.ricambi = [a for a in self.noti if a.dati.ricambi]
        self.enea = [a for a in self.noti if a.dati.enea]
        self.enea_compresa = any(re.search(r"\benea\b", (r.descrizione or "").lower()) and _e_servizio(r, "enea")
                                 for r in dati.righe if not r.configurazione_id)
        self.da_togliere = [a for a in self.noti if a.dati.famiglia in ("serramento", "persiana")]

    def solo(self, *famiglie: str) -> bool:
        return bool(self.noti) and all(a.dati.famiglia in famiglie for a in self.noti)

    def servizio(self, quale: str) -> tuple[bool, str]:
        """Se smontaggio o smaltimento sono compresi e, quando valgono solo per alcune posizioni, quali."""
        con = [p for p in self.posizioni if getattr(p, quale) is not None
               or (quale == "smaltimento" and p.smontaggio is not None)]
        if not con:
            return False, ""
        if any(p.solo_servizio for p in con):
            return True, ""
        riguarda = [p for p in self.posizioni
                    if p.articolo and p.articolo.dati and p.articolo.dati.famiglia in ("serramento", "persiana")]
        if all(p in con for p in riguarda):
            return True, ""
        return True, ": " + articoli.elenco(list(dict.fromkeys(p.titolo.lower() for p in con)))


# --- Stili e pezzi comuni ---


def _stili() -> dict:
    base = pdf._stili()
    normale = base["normale"]

    def s(nome: str, corpo: float, interlinea: float, grassetto: bool = False, **altro) -> ParagraphStyle:
        return ParagraphStyle(nome, parent=normale, fontSize=corpo, leading=interlinea,
                              fontName=pdf.CARATTERE_GRASSETTO if grassetto else pdf.CARATTERE, **altro)

    grigio = {"textColor": pdf.GRIGIO_TESTO}
    return base | {
        "titolone": s("c_titolone", 22, 27, True), "saluto": s("c_saluto", 16, 20, True),
        "sotto": s("c_sotto", 9.5, 13, **grigio), "lettera": s("c_lettera", 9.8, 15),
        "titoletto": s("c_titoletto", 10, 13, True), "testo": s("c_testo", 8.5, 12.2),
        "occhiello": s("c_occhiello", 8, 10, True, textColor=pdf.ROSSO),
        "grigio": s("c_grigio", 8, 11.5, **grigio), "luogo": s("c_luogo", 8.3, 11.5, True),
        "voce": s("c_voce", 7.6, 11), "testata": s("c_testata", 8, 11, alignment=TA_RIGHT, **grigio),
        "destra": s("c_destra", 8.8, 12, alignment=TA_RIGHT), "piccola": s("c_piccola", 7, 9.6, **grigio),
        "totale": s("c_totale", 10.5, 13, True, alignment=TA_RIGHT),
        "colonna": s("c_colonna", 8, 10, True, textColor=colors.white),
        "colonna_destra": s("c_colonna_destra", 8, 10, True, textColor=colors.white, alignment=TA_RIGHT),
        "numerone": s("c_numerone", 17, 20, True, textColor=pdf.ROSSO),
        "fatto": s("c_fatto", 12.5, 16, True, textColor=pdf.ROSSO),
        "chi": s("c_chi", 8, 11, alignment=TA_RIGHT, **grigio), "firma": s("c_firma", 10.5, 14, True),
        "centrato": s("c_centrato", 8.5, 12, alignment=TA_CENTER),
    }


def _spazio(millimetri: float) -> Spacer:
    return Spacer(1, millimetri * mm)


def _altezza(parti: list) -> float:
    return sum(_altezza(x._content) if isinstance(x, KeepTogether) else x.wrap(LARGHEZZA, ALTEZZA_PAGINA)[1] for x in parti)


def _testata(testo: str, stili: dict) -> list:
    logo = pdf._immagine(pdf.LOGO, 42 * mm) or Paragraph("<b>TOMELLINI</b>", stili["titolo"])
    return [pdf._griglia([[logo, Paragraph(escape(testo), stili["testata"])]], [LARGHEZZA / 2] * 2,
                         ("VALIGN", (0, 0), (-1, -1), "MIDDLE")), _spazio(5)]


class _Segno(Flowable):
    """Spunta verde o trattino davanti alle voci degli elenchi."""

    def __init__(self, spunta: bool):
        super().__init__()
        self.spunta = spunta
        self.width = self.height = 3 * mm

    def draw(self):
        self.canv.setLineWidth(1.3)
        self.canv.setStrokeColor(VERDE if self.spunta else pdf.GRIGIO_TESTO)
        self.canv.lines([(0, 3.6, 2.8, 0.8), (2.8, 0.8, 8, 7.2)] if self.spunta else [(0.5, 4, 7, 4)])


def _elenco(titolo: str, voci: list[str], spunta: bool, stili: dict) -> list:
    if not voci:
        return []
    return [Paragraph(titolo, stili["titoletto"]), _spazio(2),
            pdf._griglia([[_Segno(spunta), Paragraph(v, stili["testo"])] for v in voci], [6 * mm, 78 * mm],
                         ("BOTTOMPADDING", (0, 0), (-1, -1), 1.1 * mm), ("TOPPADDING", (0, 0), (0, -1), 1 * mm))]


def _due_colonne(riquadri: list[tuple[str, str]], sotto: float, stili: dict) -> list:
    if not riquadri:
        return []
    meta = LARGHEZZA / 2 - 4 * mm
    celle = [[Paragraph(escape(t), stili["titoletto"]), _spazio(0.8), Paragraph(escape(x), stili["testo"]), _spazio(sotto)]
             for t, x in riquadri]
    if len(celle) % 2:
        celle.append("")
    return [pdf._griglia([celle[i:i + 2] for i in range(0, len(celle), 2)], [meta + 8 * mm, meta],
                         ("RIGHTPADDING", (0, 0), (0, -1), 8 * mm)), _spazio(1)]


# --- Pagina 1 ---


def perche(l: Lavoro) -> list[tuple[str, str]]:
    """Sei motivi per scegliere Tomellini; con "solo fornitura" spariscono posa, pulizia e controllo."""
    riquadri = []
    if l.con_posa:
        solo_ferro = all(a.dati.famiglia == "ferro" for a in l.con_posa)
        serramenti = any(a.dati.famiglia == "serramento" for a in l.con_posa)
        riquadri += [
            ("Posa in qualità certificata",
             ("Quello che protegge funziona solo se è fissato bene." if solo_ferro
              else "Una posa fatta male lascia passare aria, acqua e rumore.")
             + " La nostra rientra nel sistema qualità certificato ISO 9001"
             + (", con un caposquadra formato secondo la norma UNI 11673-3." if serramenti else ".")),
            ("Casa pulita a fine lavoro", "Prima di andare via i montatori puliscono dove hanno lavorato. La pulizia "
             "finale è già nel prezzo."),
            ("Controllo insieme a lei", "A lavoro finito si " + ("prova ogni apertura" if l.solo("serramento")
             else "guarda tutto") + " insieme."),
        ]
    if l.ricambi:
        su = "" if len(l.ricambi) == len(l.noti) else f"Vale per {articoli.nomi(l.ricambi)}. "
        riquadri.append(("Ricambi per 10 anni", f"{su}Se tra qualche anno serve un pezzo, lo trova da noi: non deve "
                         "cambiare tutto per un particolare."))
    if l.con_posa:
        riquadri.append(("Un solo responsabile", ("Chi costruisce monta" if l.fatti_da_noi and not l.comprati
                         else "Chi le vende i prodotti li monta") + " e fa assistenza, con tre squadre di montaggio. "
                         "Nessun rimpallo tra ditte diverse."))
    riquadri.append(("Un prezzo chiaro", "Ogni posizione ha il suo importo, e trova scritto anche cosa non è compreso. "
                     "Così può confrontare le offerte alla pari."))
    return riquadri


def _presentazione(dati: pdf.DatiPdf, l: Lavoro, stili: dict) -> list:
    cliente = dati.cliente or {}
    noti = articoli.per_tipo(l.noti)
    ferro = bool(noti) and noti[0][0].dati.famiglia == "ferro"
    numero = f"Preventivo {dati.numero}" + (f" rev. {dati.revisione}" if dati.revisione > 1 else "")
    luogo = " · ".join(x for x in (cliente.get("indirizzo_lavoro"), dati.valida_fino
                       and f"Offerta valida fino al {pdf._data_estesa(dati.valida_fino)}") if x)
    lettera = vendita.riempi(dati.testo_introduttivo or vendita.INTRODUZIONE[vendita.CASA],
                             {"articoli": articoli.saluto(l.principali)})
    fatti = pdf._griglia(
        [[[Paragraph(a, stili["fatto"]), Paragraph(b, stili["piccola"])] for a, b in vendita.FATTI]],
        [LARGHEZZA / len(vendita.FATTI)] * len(vendita.FATTI),
        ("BACKGROUND", (0, 0), (-1, -1), pdf.FONDO_CHIARO), ("LEFTPADDING", (0, 0), (-1, -1), 4 * mm),
        ("RIGHTPADDING", (0, 0), (-1, -1), 2 * mm),
        ("TOPPADDING", (0, 0), (-1, -1), 3 * mm), ("BOTTOMPADDING", (0, 0), (-1, -1), 3 * mm),
    )
    scelte = _due_colonne(articoli.riquadri(l.noti), 4, stili)
    testata = _testata(f"{numero} del {pdf._data_estesa(dati.data_emissione)}" if dati.data_emissione else numero, stili)
    corpo = [
        Paragraph("IL SUO PREVENTIVO", stili["occhiello"]), _spazio(1.5),
        Paragraph(f"Per la casa di {escape(cliente.get('denominazione') or dati.nome)}", stili["titolone"]), _spazio(2),
        Paragraph(escape(luogo), stili["sotto"]), _spazio(6),
        Paragraph(escape(vendita.riempi(vendita.SALUTO_CASA, {"nome": dati.nome})), stili["saluto"]), _spazio(2.5),
        Paragraph(pdf._testo(lettera), stili["lettera"]), _spazio(3),
        Paragraph(vendita.FIRMA_CASA, stili["firma"]),
        Paragraph(f"Tomellini Corporation · {vendita.TELEFONO}", stili["grigio"]), _spazio(5),
        *([Paragraph("COSA PREVEDE LA NOSTRA PROPOSTA", stili["occhiello"]), _spazio(2.5), *scelte] if scelte else []),
        Paragraph("PERCHÉ AFFIDARSI A NOI", stili["occhiello"]), _spazio(2.5), *_due_colonne(perche(l), 3, stili),
        fatti,
    ]
    libero = ALTEZZA_PAGINA - _altezza(testata + corpo) - 6 * mm
    altezza = min(46 * mm, libero)  # la foto si abbassa quanto basta per stare in una pagina
    foto = pdf._foto(vendita.FOTO_FERRO if ferro else vendita.FOTO_GRANDE, LARGHEZZA, altezza) if altezza >= 15 * mm else None
    return [*testata, *([foto, _spazio(5)] if foto else []), *corpo, PageBreak()]


# --- Pagina 2 ---


def detrazione(dati: pdf.DatiPdf, l: Lavoro) -> tuple[Decimal, str] | None:
    """Importo massimo e per quali articoli, sulla spesa IVA compresa delle posizioni detraibili; None se non si mostra."""
    scade = dati.valida_fino or dati.data_emissione
    if not dati.detrazione_percentuale or (scade and scade > date(vendita.ANNO_DETRAZIONE, 12, 31)):
        return None
    scelte = [p for p in l.posizioni if detraibile(p)]
    lordo = sum((p.totale for p in l.posizioni), ZERO)
    parte = sum((p.totale for p in scelte), ZERO)
    if parte <= 0 or lordo <= 0:
        return None
    spesa = dati.totale if len(scelte) == len(l.posizioni) else _spesa_ivata(dati, scelte, parte / lordo)
    importo = calcoli.tondo(min(spesa, Decimal(vendita.SPESA_MASSIMA_DETRAZIONE)) * dati.detrazione_percentuale / 100)
    tipi = [p.articolo for p in scelte if p.articolo and p.articolo.dati]
    if len(scelte) == len(l.posizioni) or not tipi or len(tipi) < len(scelte):
        return importo, "" if len(scelte) == len(l.posizioni) else articoli.elenco([p.titolo.lower() for p in scelte])
    return importo, re.sub(r"(^|, | e )(l’|(il|lo|la|i|gli|le) )", r"\1", articoli.nomi(tipi))


def _spesa_ivata(dati: pdf.DatiPdf, scelte: list[Posizione], quota: Decimal) -> Decimal:
    aliquote = {r.iva for p in scelte for r in p.righe if r.totale}
    if dati.schema_iva_agevolata or not aliquote <= {"10%", "22%"}:
        return dati.totale * quota  # aliquote miste: in proporzione all'imponibile
    netto = 1 - (dati.sconto_percentuale or ZERO) / 100
    return sum((r.totale * netto * (1 + Decimal(r.iva[:-1]) / 100)
                for p in scelte for r in p.righe if r.totale and not r.compresa), ZERO)


def _riga_posizione(p: Posizione, stili: dict) -> list:
    capo, a = p.righe[0], p.articolo
    disegno = pdf._disegno(capo.disegno_svg, DISEGNO, DISEGNO) or pdf._disegno_immagine(capo.disegno_png, DISEGNO, DISEGNO)
    pezzi = _pezzi(capo)
    if not a or not capo.configurazione or capo.testo_a_mano:
        testo = capo.descrizione or ""
        if capo.configurazione is None and capo.quantita and capo.quantita != 1:
            testo += f" · {pdf._numero(capo.quantita)} {capo.unita_misura or 'pz'}"
    else:
        testo = " · ".join(x for x in (
            articoli.descrizione(a), articoli.misure(a.larghezza_mm, a.altezza_mm), f"{pezzi} pezzi" if pezzi > 1 else "",
        ) if x)
        uw = (capo.descrizione or "").rpartition("\n")[2]
        testo += f"\n{uw}" if uw.startswith("Trasmittanza termica") else ""
    scelte = [f"<b>{nome}:</b> {escape(valore)}" for nome, valore in
              (("Vetro", p.vetro), ("Maniglia", p.maniglia), ("Con", " · ".join(p.altre_voci))) if valore]
    celle = [Paragraph(escape(p.titolo), stili["luogo"]), Paragraph(pdf._testo(testo), stili["grigio"])]
    celle += [Paragraph(x, stili["voce"]) for x in scelte]
    if capo.sconto_percentuale:
        celle.append(Paragraph(f"Sconto {pdf._numero(capo.sconto_percentuale)}% già applicato", stili["voce"]))
    importo = p.totale - (p.smontaggio or ZERO) - (p.smaltimento or ZERO)
    return [disegno or "", celle, Paragraph("compreso" if p.compresa else pdf._euro(importo), stili["destra"])]


def _tabella_prezzi(dati: pdf.DatiPdf, l: Lavoro, stili: dict) -> list:
    righe = [[Paragraph("Dove", stili["colonna"]), "", Paragraph("Importo", stili["colonna_destra"])]]
    stile = [("BACKGROUND", (0, 0), (-1, 0), NERO)]

    def aggiungi(testo, importo: str, stile_importo: str = "destra") -> None:
        righe.append(["", testo, Paragraph(importo, stili[stile_importo])])

    for tipo, p in l.elementi:
        if tipo == "posizione":
            righe.append(_riga_posizione(p, stili))
            continue
        righe.append([Paragraph(pdf._testo(p.righe[0].descrizione), stili["luogo" if tipo == "sezione" else "testo"]), "", ""])
        stile.append(("SPAN", (0, len(righe) - 1), (-1, len(righe) - 1)))
    for quale, nome in (("smontaggio", "Smontaggio"), ("smaltimento", "Smaltimento")):
        importo = sum((getattr(p, quale) or ZERO for p in l.posizioni), ZERO)
        if importo:
            aggiungi(Paragraph(f"{nome} {_dei_vecchi(l)}{escape(l.servizio(quale)[1])}", stili["luogo"]), pdf._euro(importo))
    ultima_voce = len(righe) - 1

    if dati.sconto_percentuale:
        lordo = sum((r.totale for r in dati.righe if r.totale is not None and not r.compresa), ZERO)
        aggiungi(Paragraph(f"Sconto {pdf._numero(dati.sconto_percentuale)}%", stili["testo"]),
                 pdf._euro(dati.totale_imponibile - lordo))
    aggiungi(Paragraph("Totale IVA esclusa", stili["testo"]), pdf._euro(dati.totale_imponibile))
    aliquote = [pdf._numero(v["aliquota"]) for v in dati.riepilogo_iva if v["imposta"]]
    iva = {("10",): "IVA agevolata al 10%", ("22",): "IVA al 22%"}.get(tuple(aliquote), "IVA, 10% e 22%")
    aggiungi(Paragraph(iva, stili["testo"]), pdf._euro(dati.totale_iva))
    aggiungi(Paragraph("Totale IVA compresa", stili["titoletto"]), pdf._euro(dati.totale), "totale")
    totale = len(righe) - 1
    stile += [
        ("LINEBELOW", (0, 1), (-1, ultima_voce), 0.5, LINEA),
        ("BACKGROUND", (0, totale), (-1, totale), pdf.FONDO_CHIARO), ("LINEABOVE", (0, totale), (-1, totale), 1.4, pdf.ROSSO),
    ]
    da_detrarre = detrazione(dati, l)
    if da_detrarre:
        importo, su = da_detrarre
        percentuale = int(dati.detrazione_percentuale)
        aggiungi([Paragraph("Detrazione fiscale possibile", stili["luogo"]),
                  Paragraph(f"{percentuale}%{f' su {escape(su)}' if su else ''}, {vendita.CHI_DETRAE[percentuale]}, in 10 "
                            "quote annuali", stili["grigio"])], f"fino a <b>{pdf._euro(importo)}</b>")
    tabella = Table(righe, colWidths=RIGHE_PREZZI, repeatRows=1)
    tabella.setStyle(TableStyle([
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("TOPPADDING", (0, 0), (-1, -1), 1.3 * mm), ("BOTTOMPADDING", (0, 0), (-1, -1), 1.3 * mm),
        ("LEFTPADDING", (0, 0), (-1, -1), 2 * mm), ("RIGHTPADDING", (0, 0), (-1, -1), 2 * mm),
        ("TOPPADDING", (0, totale), (-1, totale), 2 * mm), ("BOTTOMPADDING", (0, totale), (-1, totale), 2 * mm),
        *stile,
    ]))
    parti = [tabella, _spazio(3)]
    if da_detrarre:
        nota = vendita.NOTA_DETRAZIONE[int(dati.detrazione_percentuale)] + vendita.NOTA_DETRAZIONE_FINE
        parti += [Paragraph(nota, stili["piccola"]), _spazio(3)]
    return parti


def _dei_vecchi(l: Lavoro) -> str:
    solo_persiane = bool(l.da_togliere) and all(a.dati.famiglia == "persiana" for a in l.da_togliere)
    return "di quello che c’è ora" if solo_persiane else "dei vecchi serramenti"


def rateazione(totale: Decimal) -> dict:
    """Piano a tasso zero: l'ultima rata assorbe gli arrotondamenti; oltre il massimo il resto si paga direttamente."""
    finanziato = min(totale, Decimal(vendita.COMPASS_MASSIMO))
    rata = calcoli.tondo(finanziato / vendita.COMPASS_RATE)
    return {"finanziato": finanziato, "rata": rata, "ultima": finanziato - rata * (vendita.COMPASS_RATE - 1),
            "diretto": totale - finanziato}


def _riquadro_rate(dati: pdf.DatiPdf, l: Lavoro, stili: dict) -> list:
    if not vendita.COMPASS_ATTIVO or dati.totale <= 0:
        return []
    piano = rateazione(dati.totale)
    n = vendita.COMPASS_RATE
    voci = [("Importo finanziato", pdf._euro(piano["finanziato"])), (f"Rate da 1 a {n - 1}", pdf._euro(piano["rata"])),
            (f"Rata {n}", pdf._euro(piano["ultima"])), ("Totale delle rate", pdf._euro(piano["finanziato"])),
            ("TAN fisso · TAEG", f"0% · {vendita.COMPASS_TAEG}")]
    detratto = detrazione(dati, l)
    frasi = []
    if piano["diretto"]:
        frasi.append(f"I restanti {pdf._euro(piano['diretto'])} si pagano direttamente a Tomellini.")
    if detratto:
        frasi.append(f"<b>La spesa{f' per {escape(detratto[1])}' if detratto[1] else ''} resta detraibile anche a rate.</b>")
    frasi.append("Prima rata un mese dopo la firma del contratto Compass.")
    tabella = Table([[[
        Paragraph(f"Bozza di rateazione: tasso zero in {n} mesi", stili["titoletto"]), _spazio(1.5),
        pdf._griglia([[[Paragraph(a, stili["piccola"]), Paragraph(f"<b>{b}</b>", stili["testo"])] for a, b in voci]],
                     [34.4 * mm] * len(voci)),
        _spazio(1.5), Paragraph(" ".join(frasi), stili["testo"]), _spazio(1), Paragraph(vendita.COMPASS_TESTO, stili["testo"]),
    ]]], colWidths=[LARGHEZZA])
    tabella.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), pdf.FONDO_CHIARO), ("LEFTPADDING", (0, 0), (-1, -1), 4 * mm),
        ("RIGHTPADDING", (0, 0), (-1, -1), 4 * mm), ("TOPPADDING", (0, 0), (-1, -1), 2 * mm),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 2 * mm),
    ]))
    return [KeepTogether([tabella, _spazio(3)])]


def compreso(l: Lavoro) -> tuple[list[str], list[str]]:
    """Elenchi "Già compreso nel prezzo" e "Non compreso", dalle voci del preventivo."""
    si, no = [], []
    if l.noti:
        if l.con_posa:
            si.append("Rilievo delle misure in cantiere prima di produrre" if l.fatti_da_noi else "Rilievo delle misure in cantiere")
        if l.fatti_da_noi:
            si.append("Produzione su misura" if not l.comprati else f"Produzione su misura per {articoli.nomi(l.fatti_da_noi)}")
        for quale, nome in (("smontaggio", "Smontaggio"), ("smaltimento", "Smaltimento")):
            c_e, dove = l.servizio(quale)
            if c_e:
                si.append(f"{nome} {_dei_vecchi(l)}{escape(dove)}")
            elif l.da_togliere:
                no.append(f"{nome} {_dei_vecchi(l)}")
        if l.con_posa:
            parte = f" per {articoli.nomi(l.con_posa)}" if l.senza_posa else ""
            si.append(f"Posa in opera{parte} con le nostre squadre di montaggio")
            if any(a.dati.famiglia == "serramento" for a in l.con_posa):
                si.append("Coprifili" if l.solo("serramento") else "Coprifili dei serramenti")
            si.append("Pulizia finale e prova di tutte le aperture con lei" if l.solo("serramento")
                      else "Pulizia finale e controllo del lavoro con lei")
        if l.senza_posa:
            no.append("Posa in opera: il preventivo è di sola fornitura" if not l.con_posa
                      else f"Posa per {articoli.nomi(l.senza_posa)}: sola fornitura")
        if l.ricambi:
            su = "Ricambi" if len(l.ricambi) == len(l.noti) else f"Ricambi per {articoli.nomi(l.ricambi)}"
            si.append(f"{su} disponibili per 10 anni {'dalla posa' if l.con_posa else 'dalla consegna'}")
    else:
        si.append("Quello che trova descritto nelle posizioni qui sopra")
        for quale, nome in (("smontaggio", "Smontaggio"), ("smaltimento", "Smaltimento")):
            if l.servizio(quale)[0]:
                si.append(nome)
    if l.enea_compresa:
        si.append("Pratica ENEA per la detrazione")
    no += ["Opere murarie, elettriche e idrauliche", "Pratiche edilizie e direzione lavori"]
    if l.enea and not l.enea_compresa:
        per = "" if len(l.enea) == len(l.noti) else f" per {articoli.nomi(l.enea)}"
        no.append(f"Pratica ENEA per la detrazione{per}: a richiesta, 250&nbsp;€ più IVA")
    return si, no


# --- Pagina 3 ---


def _anticipo(dati: pdf.DatiPdf) -> str | None:
    """Percentuale di anticipo scritta nel pagamento o, se manca, nelle condizioni."""
    for testo in (dati.pagamento, None if dati.pagamento else dati.condizioni):
        trovato = re.search(r"(\d{1,2})\s*%[^.%\n]{0,25}(?:anticipo|acconto)|(?:anticipo|acconto)[^.%\n]{0,25}?(\d{1,2})\s*%",
                            testo or "", re.IGNORECASE)
        if trovato:
            return trovato[1] or trovato[2]
    return None


def passi(dati: pdf.DatiPdf, l: Lavoro) -> list[tuple[str, str, str]]:
    """I sei passi dopo la conferma: (titolo, testo, chi se ne occupa)."""
    anticipo = _anticipo(dati)
    giorni = re.search(r"(\d+)\s+giorni lavorativi", dati.condizioni or "", re.IGNORECASE)
    saldo_alla_fine = "fine lavori" in (dati.pagamento or dati.condizioni or "").lower()
    if anticipo:
        paga = f"Poi versa l’anticipo del {anticipo}% con bonifico: da quel giorno partono i tempi di consegna e non si " \
               "possono più cambiare modelli, colori e quantità."
    else:
        paga = "Tempi e pagamento sono quelli scritti nelle condizioni. Da quando la produzione parte non si possono più " \
               "cambiare modelli, colori e quantità."
    if vendita.COMPASS_ATTIVO:
        paga += " Se sceglie le rate, firma anche il contratto Compass."
    cosa = ("i suoi serramenti" if l.solo("serramento") else articoli.nomi(l.noti)) if l.noti else "quello che ha scelto"
    if l.fatti_da_noi and l.comprati:
        lavoro = f"Realizziamo {articoli.nomi(l.fatti_da_noi)} e prepariamo {articoli.nomi(l.comprati)}."
    else:
        lavoro = f"{'Realizziamo' if l.fatti_da_noi else 'Ordiniamo e prepariamo'} {cosa}."
    tempo = f" Tempo indicativo: {giorni[1]} giorni lavorativi{' dall’anticipo' if anticipo else ''}." if giorni else ""
    esito = [
        ("Conferma e anticipo" if anticipo else "Conferma",
         f"Firma qui sotto e ci rimanda il preventivo, oppure risponde all’email. {paga}", "Lei"),
        ("Produzione su misura" if l.fatti_da_noi else "Ordine e preparazione", lavoro + tempo, "Noi"),
    ]
    saldo = " A lavoro finito versa il saldo." if saldo_alla_fine else ""
    if l.con_posa or not l.noti:
        smontaggio = l.servizio("smontaggio")[0]
        smaltimento = l.servizio("smaltimento")[0]
        prima = " Per quel giorno quello che c’è ora deve essere già smontato." if l.da_togliere and not smontaggio else ""
        if smontaggio:
            posa = f"I nostri montatori smontano {'i vecchi serramenti' if _dei_vecchi(l).startswith('dei') else 'quello che c’è ora'}" \
                   " e li portano via, montano i nuovi, "
        else:
            posa = "I nostri montatori fanno la posa, " + ("portano via i vecchi serramenti, " if smaltimento and l.da_togliere else "")
        prova = "provano tutto" if l.solo("serramento") else "controllano il lavoro"
        spazi = "intorno alle aperture" if l.solo("serramento", "persiana") else "dove si lavora"
        esito.insert(1, ("Rilievo delle misure", "Veniamo da lei a prendere le misure definitive e a controllare i "
                         "dettagli della posa.", "Noi, da lei"))
        esito += [
            ("Appuntamento per la posa", "Quando il lavoro è pronto si fissa insieme il giorno. Prima dell’arrivo dei "
             f"montatori vanno liberati gli spazi {spazi}.{prima}", "Insieme"),
            ("Posa e pulizia", f"{posa}{prova} con lei e puliscono.{saldo}", "Noi, da lei"),
        ]
    else:
        esito.append(("Consegna o ritiro", f"Quando tutto è pronto si fissa insieme il giorno della consegna o del ritiro.{saldo}",
                      "Insieme"))
    ricambi = ""
    if l.ricambi:
        ricambi = "Ricambi" + ("" if len(l.ricambi) == len(l.noti) else f" per {articoli.nomi(l.ricambi)}") + \
            " disponibili per 10 anni. "
    enea = " Prepariamo la pratica ENEA." if l.enea_compresa else \
        " Se l’ha richiesta, prepariamo la pratica ENEA." if l.enea else ""
    esito.append(("Assistenza", f"{ricambi}Per regolazioni o domande può scriverci o telefonare allo "
                  f"{vendita.TELEFONO.replace(' ', '&nbsp;')}.{enea}", "Sempre"))
    return esito


def _dopo_la_conferma(dati: pdf.DatiPdf, l: Lavoro, stili: dict, stretta: bool = False) -> list:
    bordo = (2.3 if stretta else 3) * mm
    righe = [[Paragraph(str(i), stili["numerone"]),
              [Paragraph(t, stili["titoletto"]), _spazio(0.6), Paragraph(x, stili["testo"])], Paragraph(chi, stili["chi"])]
             for i, (t, x, chi) in enumerate(passi(dati, l), start=1)]
    tabella = pdf._griglia(
        righe, [14 * mm, 138 * mm, 28 * mm],
        ("LINEBELOW", (0, 0), (-1, -1), 0.5, LINEA), ("LINEABOVE", (0, 0), (-1, 0), 1.4, pdf.ROSSO),
        ("TOPPADDING", (0, 0), (-1, -1), bordo), ("BOTTOMPADDING", (0, 0), (-1, -1), bordo + 0.2 * mm),
    )
    allegati = " e le condizioni generali di vendita" if dati.condizioni else ""
    firma = Table([[[
        Paragraph("Per confermare", stili["titoletto"]), _spazio(1.5),
        Paragraph(f"Accetto il preventivo {escape(dati.numero)}"
                  f"{f' rev. {dati.revisione}' if dati.revisione > 1 else ''}{allegati}.", stili["testo"]),
        *([Paragraph(f"Pagamento: {pdf._testo(dati.pagamento)}", stili["testo"])] if dati.pagamento else []),
        _spazio(6),
        Paragraph("Data ____________________ &nbsp;&nbsp;&nbsp;&nbsp;&nbsp; Firma ________________________________",
                  stili["testo"]),
    ]]], colWidths=[LARGHEZZA])
    firma.setStyle(TableStyle([
        ("BOX", (0, 0), (-1, -1), 1, NERO), ("TOPPADDING", (0, 0), (-1, -1), 4 * mm),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 4 * mm), ("LEFTPADDING", (0, 0), (-1, -1), 4 * mm),
    ]))
    note = ("Può anche rispondere all’email. Per l’IVA agevolata servono i documenti che ne danno diritto. Dopo il rilievo "
            "delle misure il preventivo può essere adeguato insieme a lei. I disegni sono indicativi.")
    return [
        Paragraph("DOPO LA SUA CONFERMA", stili["occhiello"]), _spazio(1.5),
        Paragraph("Cosa succede, passo per passo", stili["titolone"]), _spazio(2),
        *([_spazio(1)] if stretta else [Paragraph("Da quando ci dice sì a quando il lavoro è finito, e dopo.", stili["sotto"]), _spazio(5)]),
        tabella, _spazio(4 if stretta else 7),
        KeepTogether([firma, _spazio(2), Paragraph(note, stili["piccola"]), _spazio(3),
                      Paragraph(f"{escape(pdf.AZIENDA)} · " + " · ".join(pdf.DATI_AZIENDA), stili["piccola"])]),
    ]


def _riferimento(dati: pdf.DatiPdf) -> str:
    cliente = (dati.cliente or {}).get("denominazione")
    return " · ".join(x for x in (cliente, f"Preventivo {dati.numero}") if x)


def genera(dati: pdf.DatiPdf) -> bytes:
    stili = _stili()
    l = Lavoro(dati)
    si, no = compreso(l)
    buffer = BytesIO()
    documento = SimpleDocTemplate(
        buffer, pagesize=A4, topMargin=SOPRA, bottomMargin=SOTTO,
        leftMargin=15 * mm - pdf.BORDO_CORNICE, rightMargin=15 * mm - pdf.BORDO_CORNICE,
        title=f"Preventivo {dati.numero} rev. {dati.revisione}",
    )
    prezzi = [
        *_testata(_riferimento(dati), stili),
        Paragraph("STANZA PER STANZA" if l.solo("serramento") else "PUNTO PER PUNTO", stili["occhiello"]), _spazio(1.5),
        Paragraph("Cosa facciamo e quanto costa", stili["titolone"]), _spazio(4),
        *_tabella_prezzi(dati, l, stili),
        *_riquadro_rate(dati, l, stili),
    ]
    elenchi = [KeepTogether([pdf._griglia([[_elenco("Già compreso nel prezzo", si, True, stili),
                                            _elenco("Non compreso", no, False, stili)]], [LARGHEZZA / 2] * 2)])]
    altra_pagina = [PageBreak(), *_testata(_riferimento(dati), stili)]
    # Se gli elenchi non stanno sotto i prezzi si stampano sopra i passi, invece che da soli in una pagina.
    insieme = [*altra_pagina[1:], *elenchi, _spazio(4), *_dopo_la_conferma(dati, l, stili, stretta=True)]
    if _altezza(prezzi) <= ALTEZZA_PAGINA < _altezza(prezzi + elenchi) and _altezza(insieme) <= ALTEZZA_PAGINA:
        seguito = [PageBreak(), *insieme]
    else:
        seguito = [*elenchi, *altra_pagina, *_dopo_la_conferma(dati, l, stili)]
    parti = [
        *_presentazione(dati, l, stili),
        *prezzi,
        *seguito,
        *(pdf._condizioni(dati, stili) if dati.condizioni else []),
        *dati.allegati,
    ]
    documento.build(parti, canvasmaker=pdf._CanvasNumerato)
    return buffer.getvalue()


# --- Avvisi per l'ufficio ---


def avvisi(righe: list[pdf.RigaPdf]) -> list[str]:
    """Cosa controllare prima di inviare questo layout: non blocca niente."""
    elenco = [p for t, p in posizioni(righe) if t == "posizione" and p.articolo]
    esito = [f"{p.titolo}: maniglia non scelta, nel PDF non compare" for p in elenco if articoli.senza_maniglia(p.articolo)]
    if elenco and not any(p.articolo.dati for p in elenco):
        esito.append("Nessun articolo riconosciuto: il PDF usa solo testi generali")
    return esito
