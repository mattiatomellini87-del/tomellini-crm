"""Calcoli del preventivo: importi delle righe, sconti, IVA e totali (specifica 04, §4.2-bis e §4.2-ter).

Funzioni pure, senza database: ricevono le righe e restituiscono i numeri. Solo Decimal,
arrotondamento al centesimo "per eccesso dalla metà" (ROUND_HALF_UP).

IVA mista 10/22 (beni significativi negli interventi sulle abitazioni, es. serramenti):
- T = totale dell'intervento al 10% (righe al 10% più righe miste), V = valore dei beni significativi;
- il 10% si applica al valore dei beni fino a T − V; la parte di V che supera va al 22%;
- tutto il resto dell'intervento resta al 10%.
"""

from dataclasses import dataclass, field
from decimal import ROUND_HALF_UP, Decimal

from app.modules.preventivi.schemas import SCONTO_MASSIMO, RegimeIva, TipoRiga

CENT = Decimal("0.01")
ZERO = Decimal("0")
CENTO = Decimal("100")
ALIQUOTA = {RegimeIva.ORDINARIA_22: Decimal("22"), RegimeIva.RIDOTTA_10: Decimal("10")}
TIPI_CON_IMPORTO = {TipoRiga.PRODOTTO_CONFIGURATO, TipoRiga.LIBERA, TipoRiga.SCONTO}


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


def calcola(righe: list[RigaDaCalcolare], sconto_versione: Decimal | None = None) -> Risultato:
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
