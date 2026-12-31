"""Calcoli del preventivo: importi delle righe, sconti, IVA e totali (specifica 04, §4.2-bis e §4.2-ter).

Funzioni pure, senza database: ricevono le righe e restituiscono i numeri. Solo Decimal,
arrotondamento al centesimo "per eccesso dalla metà" (ROUND_HALF_UP).

IVA mista 10/22 (beni significativi negli interventi sulle abitazioni, es. serramenti):
- T = totale dell'intervento al 10% (righe al 10% più righe miste), V = valore dei beni significativi;
- il 10% si applica al valore dei beni fino a T − V; la parte di V che supera va al 22%;
- tutto il resto dell'intervento resta al 10%.

Schema IVA agevolata con quota di manodopera (decisione di Mattia del 14/12/2026): tutto l'imponibile del
preventivo è l'intervento; manodopera = imponibile × quota; il bene significativo (il resto) va al 10% fino al
valore della manodopera e al 22% per la parte che supera. Le aliquote delle singole righe non contano.
"""

from dataclasses import dataclass, field
from datetime import date, timedelta
from decimal import ROUND_HALF_UP, Decimal

from app.modules.preventivi.schemas import SCONTO_MASSIMO, RegimeIva, TipoRiga

CENT = Decimal("0.01")
ZERO = Decimal("0")
CENTO = Decimal("100")
ALIQUOTA = {RegimeIva.ORDINARIA_22: Decimal("22"), RegimeIva.RIDOTTA_10: Decimal("10")}
TIPI_CON_IMPORTO = {TipoRiga.PRODOTTO_CONFIGURATO, TipoRiga.VOCE_PRODOTTO, TipoRiga.LIBERA, TipoRiga.SCONTO}


class ErroreCalcolo(ValueError):
    pass


def tondo(valore: Decimal) -> Decimal:
    return valore.quantize(CENT, rounding=ROUND_HALF_UP)


@dataclass
class RigaDaCalcolare:
    tipo: TipoRiga
    quantita: Decimal | None = None
    prezzo_listino: Decimal | None = None
    prezzo_unitario: Decimal | None = None
    sconto_percentuale: Decimal | None = None
    regime_iva: RegimeIva | None = None
    bene_significativo: bool = False
    valore_bene_significativo: Decimal | None = None


@dataclass
class RisultatoRiga:
    totale: Decimal | None  # imponibile della riga (negativo per le righe di sconto)
    aliquota: Decimal | None  # 22 o 10; vuota per la mista e per le righe senza importo


@dataclass
class Risultato:
    righe: list[RisultatoRiga]
    totale_imponibile: Decimal
    totale_iva: Decimal
    totale: Decimal
    riepilogo_iva: list[dict] = field(default_factory=list)  # [{aliquota, imponibile, imposta}]


def _quantita(r: RigaDaCalcolare) -> Decimal:
    return r.quantita if r.quantita is not None else Decimal("1")


def _netto_riga(r: RigaDaCalcolare) -> Decimal:
    prezzo = r.prezzo_unitario or ZERO
    if r.tipo == TipoRiga.SCONTO:
        return -tondo(_quantita(r) * prezzo)
    sconto = r.sconto_percentuale or ZERO
    return tondo(_quantita(r) * prezzo * (CENTO - sconto) / CENTO)


@dataclass
class SchemaIvaAgevolata:
    manodopera: Decimal
    bene_10: Decimal
    bene_22: Decimal

    @property
    def base_10(self) -> Decimal:
        return self.manodopera + self.bene_10


def schema_iva_agevolata(imponibile: Decimal, quota_manodopera: Decimal) -> SchemaIvaAgevolata:
    manodopera = tondo(imponibile * quota_manodopera / CENTO)
    bene = imponibile - manodopera
    bene_10 = max(ZERO, min(bene, manodopera))
    return SchemaIvaAgevolata(manodopera=manodopera, bene_10=bene_10, bene_22=bene - bene_10)


def calcola(
    righe: list[RigaDaCalcolare],
    sconto_versione: Decimal | None = None,
    quota_manodopera: Decimal | None = None,
) -> Risultato:
    """Con quota_manodopera (schema IVA agevolata attivo) l'IVA segue lo schema sul totale."""
    fattore = (CENTO - (sconto_versione or ZERO)) / CENTO
    risultati: list[RisultatoRiga] = []
    basi = {RegimeIva.ORDINARIA_22: ZERO, RegimeIva.RIDOTTA_10: ZERO, RegimeIva.MISTA_10_22: ZERO}
    valore_beni = ZERO

    for r in righe:
        if r.tipo not in TIPI_CON_IMPORTO:
            risultati.append(RisultatoRiga(totale=None, aliquota=None))
            continue
        regime = r.regime_iva or RegimeIva.ORDINARIA_22
        netto = _netto_riga(r)
        basi[regime] += netto
        if regime == RegimeIva.MISTA_10_22 and r.bene_significativo and netto > 0:
            valore_beni += min(r.valore_bene_significativo or ZERO, netto)
        risultati.append(RisultatoRiga(totale=netto, aliquota=ALIQUOTA.get(regime)))

    for regime, base in basi.items():
        if base < 0:
            raise ErroreCalcolo(f"Gli sconti superano l'importo delle righe con IVA {regime.value}")

    intervento = (basi[RegimeIva.RIDOTTA_10] + basi[RegimeIva.MISTA_10_22]) * fattore
    beni = valore_beni * fattore
    eccedenza = max(ZERO, beni - (intervento - beni))
    base_10 = tondo(intervento - eccedenza)
    base_22 = tondo(basi[RegimeIva.ORDINARIA_22] * fattore + eccedenza)
    if quota_manodopera is not None:
        schema = schema_iva_agevolata(base_10 + base_22, quota_manodopera)
        base_10, base_22 = schema.base_10, schema.bene_22

    riepilogo = []
    for aliquota, base in ((Decimal("22"), base_22), (Decimal("10"), base_10)):
        if base != 0:
            riepilogo.append(
                {"aliquota": aliquota, "imponibile": base, "imposta": tondo(base * aliquota / CENTO)}
            )
    imponibile = base_10 + base_22
    iva = sum((v["imposta"] for v in riepilogo), ZERO)
    return Risultato(
        righe=risultati,
        totale_imponibile=imponibile,
        totale_iva=iva,
        totale=imponibile + iva,
        riepilogo_iva=riepilogo,
    )


def sconti_oltre_il_limite(
    righe: list[RigaDaCalcolare], sconto_versione: Decimal | None, limite: Decimal = SCONTO_MASSIMO
) -> list[str]:
    """Elenco dei superamenti del limite di sconto (vuoto se tutto è in regola).

    - Riga: prezzo applicato e sconto della riga insieme, rispetto al prezzo del Configuratore;
      per le righe senza prezzo di listino conta solo lo sconto percentuale della riga.
    - Totale: righe, righe di sconto e sconto sul totale insieme, rispetto al valore di listino.
    """
    problemi = []
    lordo = ZERO
    netto = ZERO
    for posizione, r in enumerate(righe, start=1):
        if r.tipo not in TIPI_CON_IMPORTO:
            continue
        valore = _netto_riga(r)
        netto += valore
        if r.tipo == TipoRiga.SCONTO:
            continue
        sconto_riga = r.sconto_percentuale or ZERO
        if r.prezzo_listino:
            lordo += _quantita(r) * r.prezzo_listino
            effettivo = CENTO - (r.prezzo_unitario or ZERO) * (CENTO - sconto_riga) / r.prezzo_listino
        else:
            lordo += _quantita(r) * (r.prezzo_unitario or ZERO)
            effettivo = sconto_riga
        if effettivo > limite:
            problemi.append(f"Riga {posizione}: sconto {tondo(effettivo)}% oltre il {limite}%")
    if lordo > 0:
        finale = netto * (CENTO - (sconto_versione or ZERO)) / CENTO
        totale = CENTO - finale * CENTO / lordo
        if totale > limite:
            problemi.append(f"Sconto complessivo {tondo(totale)}% oltre il {limite}%")
    return problemi


# ---------- Giorni lavorativi (validità del preventivo) ----------

# Festività nazionali fisse (mese, giorno); Pasquetta si calcola ogni anno.
FESTIVITA_FISSE = {(1, 1), (1, 6), (4, 25), (5, 1), (6, 2), (8, 15), (11, 1), (12, 8), (12, 25), (12, 26)}


def pasqua(anno: int) -> date:
    """Domenica di Pasqua (calendario gregoriano, algoritmo di Meeus/Jones/Butcher)."""
    a, b, c = anno % 19, anno // 100, anno % 100
    d, e = b // 4, b % 4
    f = (b + 8) // 25
    g = (b - f + 1) // 3
    h = (19 * a + b - d - g + 15) % 30
    i, k = c // 4, c % 4
    l = (32 + 2 * e + 2 * i - h - k) % 7
    m = (a + 11 * h + 22 * l) // 451
    mese = (h + l - 7 * m + 114) // 31
    giorno = (h + l - 7 * m + 114) % 31 + 1
    return date(anno, mese, giorno)


def lavorativo(giorno: date) -> bool:
    """Da lunedì a venerdì, escluse le festività nazionali e Pasquetta."""
    if giorno.weekday() >= 5 or (giorno.month, giorno.day) in FESTIVITA_FISSE:
        return False
    return giorno != pasqua(giorno.year) + timedelta(days=1)


def aggiungi_giorni_lavorativi(inizio: date, giorni: int) -> date:
    """Data che cade dopo `giorni` giorni lavorativi a partire dal giorno successivo a `inizio`."""
    giorno = inizio
    contati = 0
    while contati < giorni:
        giorno += timedelta(days=1)
        if lavorativo(giorno):
            contati += 1
    return giorno


def scadenza_validita(data_preventivo: date, giorni: int) -> date:
    """Validità del preventivo: `giorni` giorni di calendario dalla data del preventivo (decisione 18/12/2026)."""
    return data_preventivo + timedelta(days=giorni)
