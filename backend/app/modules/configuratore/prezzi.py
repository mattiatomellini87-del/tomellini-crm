"""Calcolo del prezzo di listino di una configurazione (uso interno del modulo Configuratore).

Specifica 03, §4.2 e Allegato B. Tipi di riga del listino (configuratore.prezzi):
- "mq": importo × superficie fatturata (larghezza × altezza, almeno la superficie minima della riga base);
- "ml": importo × perimetro in metri;
- "ml_larghezza": importo × larghezza in metri, almeno il minimo in metri della riga (cassonetto, 14/12/2026);
- "pezzo": importo per pezzo;
- "tabella": prezzo per pezzo dalla tabella larghezza × altezza (la prima riga che contiene le misure);
- "maggiorazione_importo": importo per ogni anta;
- "maggiorazione_percentuale": percentuale sul prezzo della fornitura.
Una riga senza valore è il prezzo base del prodotto; con un valore vale solo se quel valore è scelto.
Le percentuali si applicano alla fornitura, cioè a tutte le voci tranne quelle dell'opzione POSA
(posa e rimozione non hanno maggiorazioni per finitura o ferramenta).
Complementi (Allegato G: zanzariera, tapparella, cassonetto, scuro): ogni riga usa il proprio minimo fatturato, non quello
della finestra, e non riceve le percentuali della finestra; nel calcolo si scrive "stima da internet".
La veneziana interna (valore VENEZIANA_25 degli accessori, Allegato K) si calcola come un complemento.
Tapparelle e veneziana hanno prezzi da fattura (Allegato K): niente nota "stima da internet".
Una riga con larghezza_da_mm vale solo se la finestra è più larga (rinforzo della tapparella in PVC, Allegato K).
"""

from dataclasses import dataclass
from decimal import ROUND_HALF_UP, Decimal
from typing import Any

from app.modules.configuratore.schemas import DettaglioPrezzo, VocePrezzo

CENTESIMO = Decimal("0.01")
OPZIONE_SERVIZI = "POSA"
OPZIONI_COMPLEMENTI = frozenset({"ZANZARIERA", "TAPPARELLA", "CASSONETTO", "SCURO", "ANTE_SCURO", "TIPO_SCURO", "POSA_MONOBLOCCO"})
VALORI_COMPLEMENTI = frozenset({("ACCESSORI", "VENEZIANA_25")})
SENZA_NOTA = frozenset({"TAPPARELLA", "ACCESSORI"})
NOTA_COMPLEMENTI = "stima da internet"


def euro(valore: Decimal) -> Decimal:
    return Decimal(valore).quantize(CENTESIMO, rounding=ROUND_HALF_UP)


def _num(valore: Decimal) -> str:
    testo = f"{valore.normalize():f}"
    return testo.replace(".", ",")


@dataclass
class RigaPrezzo:
    valore_id: Any | None
    tipo: str
    importo: Decimal
    larghezza_fino_mm: int | None = None
    altezza_fino_mm: int | None = None
    minimo_mq: Decimal | None = None
    minimo_ml: Decimal | None = None
    larghezza_da_mm: int | None = None


@dataclass
class ValoreScelto:
    opzione_codice: str
    opzione_nome: str
    valore_nome: str
    valore_codice: str | None = None


def calcola(
    righe: list[RigaPrezzo],
    scelti: dict[Any, ValoreScelto],
    larghezza_mm: int,
    altezza_mm: int,
    numero_ante: int,
    quantita: Decimal,
    listino_id=None,
    listino_codice: str | None = None,
) -> tuple[DettaglioPrezzo, dict[Any, Decimal]]:
    """Restituisce il dettaglio del prezzo e la maggiorazione di ogni valore scelto."""
    superficie = (Decimal(larghezza_mm) * altezza_mm / Decimal(1_000_000)).quantize(Decimal("0.001"))
    perimetro = (Decimal(2) * (larghezza_mm + altezza_mm) / 1000).quantize(Decimal("0.001"))
    applicabili = [
        r for r in righe
        if (r.valore_id is None or r.valore_id in scelti)
        and (r.larghezza_da_mm is None or larghezza_mm > r.larghezza_da_mm)
    ]

    def complemento(r: RigaPrezzo) -> bool:
        if r.valore_id is None:
            return False
        s = scelti[r.valore_id]
        return s.opzione_codice in OPZIONI_COMPLEMENTI or (s.opzione_codice, s.valore_codice) in VALORI_COMPLEMENTI

    if listino_id is None:
        vuoto = DettaglioPrezzo(
            listino_id=None, listino_codice=None, superficie_mq=superficie, superficie_fatturata_mq=superficie,
            voci=[], prezzo_unitario=None, prezzo_totale=None, avviso="Nessun listino in vigore per questo prodotto",
        )
        return vuoto, {}

    minimi = [r.minimo_mq for r in applicabili if r.minimo_mq is not None and not complemento(r)]
    fatturata = max([superficie, *minimi])
    voci: list[VocePrezzo] = []
    per_valore: dict[Any, Decimal] = {}
    fornitura = Decimal(0)
    avviso = None

    def nome(r: RigaPrezzo) -> str:
        if r.valore_id is None:
            return "Prezzo base"
        s = scelti[r.valore_id]
        return f"{s.opzione_nome}: {s.valore_nome}"

    def aggiungi(r: RigaPrezzo, calcolo: str, importo: Decimal):
        nonlocal fornitura
        importo = euro(importo)
        voci.append(VocePrezzo(descrizione=nome(r), calcolo=calcolo, importo=importo))
        if r.valore_id is not None:
            per_valore[r.valore_id] = per_valore.get(r.valore_id, Decimal(0)) + importo
        servizio = r.valore_id is not None and scelti[r.valore_id].opzione_codice == OPZIONE_SERVIZI
        if not servizio and not complemento(r):
            fornitura += importo

    tabelle: dict[Any, list[RigaPrezzo]] = {}
    for r in applicabili:
        if r.tipo == "mq" and complemento(r):
            mq = max(superficie, r.minimo_mq or Decimal(0))
            note = []
            if r.larghezza_da_mm is not None:
                note.append(f"rinforzo oltre {r.larghezza_da_mm:,} mm".replace(",", "."))
            if scelti[r.valore_id].opzione_codice not in SENZA_NOTA:
                note.append(NOTA_COMPLEMENTI)
            nota = f" ({', '.join(note)})" if note else ""
            aggiungi(r, f"{_num(r.importo)} €/m² × {_num(mq)} m²{nota}", r.importo * mq)
        elif r.tipo == "mq":
            aggiungi(r, f"{_num(r.importo)} €/m² × {_num(fatturata)} m²", r.importo * fatturata)
        elif r.tipo == "ml":
            aggiungi(r, f"{_num(r.importo)} €/m × {_num(perimetro)} m", r.importo * perimetro)
        elif r.tipo == "ml_larghezza":
            metri = max((Decimal(larghezza_mm) / 1000).quantize(Decimal("0.001")), r.minimo_ml or Decimal(0))
            aggiungi(r, f"{_num(r.importo)} €/m × {_num(metri)} m", r.importo * metri)
        elif r.tipo == "pezzo":
            aggiungi(r, f"{_num(r.importo)} € a pezzo", r.importo)
        elif r.tipo == "maggiorazione_importo":
            aggiungi(r, f"{_num(r.importo)} € × {numero_ante} ante", r.importo * numero_ante)
        elif r.tipo == "tabella":
            tabelle.setdefault(r.valore_id, []).append(r)
    for righe_tabella in tabelle.values():
        adatte = [
            r for r in righe_tabella
            if (r.larghezza_fino_mm or 0) >= larghezza_mm and (r.altezza_fino_mm or 0) >= altezza_mm
        ]
        if not adatte:
            avviso = "Misure oltre la tabella prezzi del listino: prezzo da definire con l'ufficio"
            continue
        r = min(adatte, key=lambda x: (x.larghezza_fino_mm, x.altezza_fino_mm))
        aggiungi(r, f"tabella fino a {r.larghezza_fino_mm} × {r.altezza_fino_mm} mm", r.importo)

    base_percentuali = fornitura
    for r in applicabili:
        if r.tipo == "maggiorazione_percentuale":
            aggiungi(r, f"{_num(r.importo)}% di {_num(euro(base_percentuali))} €", base_percentuali * r.importo / 100)

    unitario = euro(sum((v.importo for v in voci), Decimal(0)))
    dettaglio = DettaglioPrezzo(
        listino_id=listino_id,
        listino_codice=listino_codice,
        superficie_mq=superficie,
        superficie_fatturata_mq=fatturata,
        voci=voci,
        prezzo_unitario=unitario,
        prezzo_totale=euro(unitario * quantita),
        avviso=avviso,
    )
    return dettaglio, per_valore


def testo_maggiorazione(righe: list[RigaPrezzo]) -> str | None:
    """Maggiorazione di un valore in parole, da mostrare accanto alla scelta (es. "+35 € a pezzo")."""
    parti = []
    for r in righe:
        if r.tipo == "tabella":
            if "prezzo a tabella" not in parti:
                parti.append("prezzo a tabella")
            continue
        if r.importo == 0:
            continue
        segno = "+" if r.importo > 0 else "−"
        numero = _num(abs(Decimal(r.importo)))
        unita = {
            "mq": " €/m²",
            "ml": " €/m",
            "ml_larghezza": " € al metro di larghezza",
            "pezzo": " € a pezzo",
            "maggiorazione_importo": " € ad anta",
            "maggiorazione_percentuale": "%",
        }.get(r.tipo)
        if unita is not None:
            oltre = f" oltre {r.larghezza_da_mm:,} mm di larghezza".replace(",", ".") if r.larghezza_da_mm else ""
            parti.append(f"{segno}{numero}{unita}{oltre}")
    return " + ".join(parti) or None
