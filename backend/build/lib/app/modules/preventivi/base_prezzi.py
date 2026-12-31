"""Prezzo di listino o consigliato per il cliente (specifica 04, §4.2-terdecies; Mattia, 29/12/2026).

Il listino comprende già il montaggio in cantiere, il consigliato no: alle voci che passano al consigliato si aggiunge
la loro quota delle ore di cantiere, a quelle che restano a listino mai. Funzioni pure, senza database.
"""

from dataclasses import dataclass
from decimal import Decimal

from app.modules.preventivi import calcoli, stime

ZERO = Decimal("0")
UNO = Decimal("1")


@dataclass
class VoceBase:
    quantita: Decimal
    listino: Decimal
    consigliato: Decimal | None  # per unità, senza montaggio; None = la voce resta a listino
    a_mano: bool = False  # prezzo scritto a mano: non si tocca e non riceve montaggio

    @property
    def passa(self) -> bool:
        return self.consigliato is not None and not self.a_mano


@dataclass
class PosizioneBase:
    voci: list[VoceBase]
    ore: Decimal = ZERO  # ore di lavoro in cantiere per tutti i pezzi della posizione

    @property
    def parte(self) -> Decimal:
        """Parte del listino della posizione che passa al consigliato: la stessa parte di montaggio va aggiunta."""
        listino = sum((v.quantita * v.listino for v in self.voci), ZERO)
        passati = sum((v.quantita * v.listino for v in self.voci if v.passa), ZERO)
        if listino:
            return passati / listino
        return UNO if any(v.passa for v in self.voci) else ZERO

    @property
    def importo(self) -> Decimal:
        """Consigliato delle voci che passano, senza montaggio."""
        return sum((v.quantita * v.consigliato for v in self.voci if v.passa), ZERO)


def montaggi(posizioni: list[PosizioneBase], altro_lavoro: Decimal = ZERO) -> list[Decimal]:
    """Montaggio di ogni posizione a consigliato, in euro. Le ore di "Altro lavoro" si dividono in base all'importo."""
    totale = sum((p.importo for p in posizioni), ZERO)
    esito = []
    for p in posizioni:
        ore = p.ore * p.parte
        if totale:
            ore += altro_lavoro * p.importo / totale
        esito.append(stime.importo_montaggio(ore))
    return esito


def prezzi(p: PosizioneBase, montaggio: Decimal) -> list[Decimal | None]:
    """Consigliato per unità di ogni voce con la sua parte di montaggio; None per le voci che restano a listino.
    Per le voci a mano è il prezzo che avrebbero avuto: serve a riconoscerle."""
    # Consigliati tutti a zero: il montaggio si divide per quantità, per non perderlo.
    base = p.importo or sum((v.quantita for v in p.voci if v.passa), ZERO)
    esito: list[Decimal | None] = []
    for v in p.voci:
        if v.consigliato is None:
            esito.append(None)
            continue
        quota = ZERO
        if v.passa and base:
            quota = montaggio * (v.consigliato if p.importo else UNO) / base
        esito.append(calcoli.tondo(v.consigliato + quota))
    return esito
