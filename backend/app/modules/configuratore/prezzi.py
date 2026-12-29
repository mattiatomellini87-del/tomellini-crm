"""Calcolo del prezzo di listino di una configurazione (uso interno del modulo Configuratore).

Specifica 03, §4.2 e Allegato B. Tipi di riga del listino (configuratore.prezzi):
- "mq": importo × superficie fatturata (larghezza × altezza, almeno la superficie minima della riga base);
- "ml": importo × perimetro in metri;
- "ml_larghezza": importo × larghezza in metri, almeno il minimo in metri della riga (cassonetto, 14/12/2026);
- "pezzo": importo per pezzo;
- "tabella": prezzo per pezzo dalla tabella larghezza × altezza (la prima riga che contiene le misure);
- "maggiorazione_importo": importo per ogni anta;
- "maggiorazione_percentuale": percentuale sul prezzo della fornitura;
- "formula": importo × quantità calcolata dalla formula della riga su L e H in mm (es. "(L + 300) / 1000"),
  almeno il minimo della riga (listino Tomellini, Allegato P);
- "corpo": prezzo fisso a riga (a corpo); "ore": prezzo all'ora, le ore sono la quantità (sezione Articoli, Allegato R).
Ogni riga può avere anche un prezzo consigliato (stima, Allegato P): si calcola allo stesso modo e dà il
totale consigliato, che è solo un confronto. Dove manca la stima si usa il prezzo di listino.
Una riga senza valore è il prezzo base del prodotto; con un valore vale solo se quel valore è scelto.
Le percentuali si applicano alla fornitura, cioè a tutte le voci tranne quelle dell'opzione POSA
(posa e rimozione non hanno maggiorazioni per finitura o ferramenta).
Complementi (Allegato G: zanzariera, tapparella, cassonetto, scuro): ogni riga usa il proprio minimo fatturato, non quello
della finestra, e non riceve le percentuali della finestra; nel calcolo si scrive "stima da internet".
La veneziana interna (valore VENEZIANA_25 degli accessori, Allegato K) si calcola come un complemento.
Tapparelle e veneziana hanno prezzi da fattura (Allegato K): niente nota "stima da internet".
Una riga con larghezza_da_mm vale solo se la finestra è più larga (rinforzo della tapparella in PVC, Allegato K).
"""

import ast
import operator
from dataclasses import dataclass
from decimal import ROUND_HALF_UP, Decimal
from typing import Any

from app.modules.configuratore import consigliato
from app.modules.configuratore.schemas import ComposizioneTotale, DettaglioPrezzo, MontaggioMedio, VocePrezzo

CENTESIMO = Decimal("0.01")
OPZIONE_SERVIZI = "POSA"
# Trasporto e smaltimento dei serramenti e delle persiane (Allegato P.12, Mattia 18/12/2026): voci a sé, contate come
# i complementi (superficie vera senza minimo, niente percentuali della finestra), senza nota "stima da internet".
OPZIONI_TRASPORTO_SMALTIMENTO = frozenset({"TOM_TRASPORTO", "TOM_SMALTIMENTO"})
OPZIONI_COMPLEMENTI = frozenset({
    "ZANZARIERA", "TAPPARELLA", "CASSONETTO", "SCURO", "ANTE_SCURO", "TIPO_SCURO", "POSA_MONOBLOCCO",
}) | OPZIONI_TRASPORTO_SMALTIMENTO
VALORI_COMPLEMENTI = frozenset({("ACCESSORI", "VENEZIANA_25")})
SENZA_NOTA = frozenset({"TAPPARELLA", "ACCESSORI"}) | OPZIONI_TRASPORTO_SMALTIMENTO
NOTA_COMPLEMENTI = "stima da internet"


def euro(valore: Decimal) -> Decimal:
    return Decimal(valore).quantize(CENTESIMO, rounding=ROUND_HALF_UP)


# Composizione dei prezzi consigliati (Allegato P.13): (materiale + ore × tariffa) + 10% generali, poi + 20% utile.
TARIFFA_ORARIA = Decimal(30)  # Mattia, 23/12/2026 (prima 35)
COSTI_GENERALI = Decimal("0.10")
UTILE = Decimal("0.20")


def componi(importo: Decimal, ore_officina: Decimal, ore_montaggio: Decimal) -> dict[str, Decimal] | None:
    """Divide un prezzo consigliato nelle sue parti: la somma è sempre il prezzo, al centesimo.

    None se non c'è nulla da dividere o se le ore costano più del prezzo.
    """
    importo, ore_officina, ore_montaggio = euro(importo), euro(ore_officina), euro(ore_montaggio)
    manodopera = euro((ore_officina + ore_montaggio) * TARIFFA_ORARIA)
    base = euro(importo / (1 + COSTI_GENERALI) / (1 + UTILE))
    if importo <= 0 or base < manodopera:
        return None
    generali = euro(base * COSTI_GENERALI)
    return {
        "costo_materiale": base - manodopera, "ore_officina": ore_officina, "ore_montaggio": ore_montaggio,
        "manodopera": manodopera, "costi_generali": generali, "utile": importo - base - generali,
    }


# Composizione dei profili dei serramenti (Allegato P.17): materiale al m² vero, ore di officina per il serramento intero.
A_SERRAMENTO = frozenset({"serramento_calcolata", "serramento_stimata"})


def componi_da_costi(costo_materiale: Decimal, ore_officina: Decimal) -> tuple[Decimal, dict[str, Decimal]]:
    """Prezzo consigliato dal materiale e dalle ore, con le sue parti (la somma è sempre il prezzo)."""
    materiale, manodopera = euro(costo_materiale), euro(ore_officina * TARIFFA_ORARIA)
    base = materiale + manodopera
    importo, generali = prezzo_da_costi(base), euro(base * COSTI_GENERALI)
    return importo, {
        "costo_materiale": materiale, "ore_officina": euro(ore_officina), "ore_montaggio": euro(Decimal(0)),
        "manodopera": manodopera, "costi_generali": generali, "utile": importo - base - generali,
    }


def prezzo_da_costi(costo: Decimal) -> Decimal:
    return euro(costo * (1 + COSTI_GENERALI) * (1 + UTILE))


def montaggio_medio(ore: Decimal) -> MontaggioMedio:
    return MontaggioMedio(ore_lavoro=ore, costo=euro(ore * TARIFFA_ORARIA), prezzo=prezzo_da_costi(ore * TARIFFA_ORARIA))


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
    importo_consigliato: Decimal | None = None
    formula_quantita: str | None = None
    minimo_quantita: Decimal | None = None
    # Provenienza e ore del prezzo consigliato (Allegato P.13), per unità di prezzo.
    fonte: str | None = None
    tipo_fonte: str | None = None
    fonte_breve: str | None = None
    ore_officina: Decimal | None = None
    ore_montaggio: Decimal | None = None
    composizione: str | None = None
    costo_materiale: Decimal | None = None


_OPERAZIONI = {ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul, ast.Div: operator.truediv}


def unita_da_formula(formula: str) -> str | None:
    """Le formule del listino Tomellini danno m² se dividono per 1.000.000 e metri se dividono per 1.000."""
    divisore = formula.replace(" ", "").rpartition("/")[2]
    return {"1000000": "mq", "1000": "ml"}.get(divisore)


def quantita_da_formula(formula: str, larghezza_mm: int, altezza_mm: int) -> Decimal:
    """Valuta una formula con solo numeri, L, H, + − × ÷ e parentesi (niente eval)."""
    def valuta(nodo):
        if isinstance(nodo, ast.Expression):
            return valuta(nodo.body)
        if isinstance(nodo, ast.BinOp) and type(nodo.op) in _OPERAZIONI:
            return _OPERAZIONI[type(nodo.op)](valuta(nodo.left), valuta(nodo.right))
        if isinstance(nodo, ast.UnaryOp) and isinstance(nodo.op, ast.USub):
            return -valuta(nodo.operand)
        if isinstance(nodo, ast.Constant) and isinstance(nodo.value, (int, float)):
            return Decimal(str(nodo.value))
        if isinstance(nodo, ast.Name) and nodo.id in ("L", "H"):
            return Decimal(larghezza_mm if nodo.id == "L" else altezza_mm)
        raise ValueError(f"Formula non ammessa: {formula}")

    return valuta(ast.parse(formula, mode="eval")).quantize(Decimal("0.001"))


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
    serramento: consigliato.Serramento | None = None,
    ore_cantiere_medie: Decimal = Decimal(0),
) -> tuple[DettaglioPrezzo, dict[Any, Decimal]]:
    """Restituisce il dettaglio del prezzo e la maggiorazione di ogni valore scelto.

    serramento: tipo del serramento, per il consigliato a serramento intero (Allegato P.17); None = consigliato al m².
    ore_cantiere_medie: ore di lavoro medie in cantiere per un pezzo, mostrate a parte dal totale consigliato.
    """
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
    fornitura_consigliata = Decimal(0)
    officina_contata = False
    con_stime = any(r.importo_consigliato is not None for r in applicabili)
    avviso = None

    def nome(r: RigaPrezzo) -> str:
        if r.valore_id is None:
            return "Prezzo base"
        s = scelti[r.valore_id]
        # Articoli del listino Tomellini: solo il nome della variante, senza il gruppo davanti (Mattia, 17/12/2026).
        if s.opzione_codice.startswith("TOM_"):
            return s.valore_nome
        return f"{s.opzione_nome}: {s.valore_nome}"

    def profilo_intero(r: RigaPrezzo) -> tuple[Decimal, dict[str, Any]] | None:
        """Consigliato di un profilo sul serramento intero (Allegato P.17). None = si calcola sull'importo al m²."""
        nonlocal officina_contata
        if serramento is None or r.composizione not in A_SERRAMENTO or r.costo_materiale is None or r.valore_id is None:
            return None
        s = scelti[r.valore_id]
        materiale = consigliato.materiale_profilo(s.opzione_codice, s.valore_nome)
        if materiale is None:
            return None
        costo = r.costo_materiale * superficie * consigliato.rapporto_materiale(materiale, serramento, s.valore_nome)
        ore, stimate = consigliato.ore_officina(materiale, serramento, s.valore_nome)
        if officina_contata:  # secondo profilo sullo stesso serramento: le ore ci sono già
            ore = Decimal(0)
        officina_contata = True
        importo, parti = componi_da_costi(costo, ore)
        return importo, parti | {"composizione_stimata": stimate or r.composizione != "serramento_calcolata"}

    def aggiungi(r: RigaPrezzo, calcolo: str, quantita_riga: Decimal, base_consigliata: Decimal | None = None,
                 unita: str | None = None):
        """quantita_riga moltiplica l'importo della riga (per le percentuali: la base in euro / 100)."""
        nonlocal fornitura, fornitura_consigliata
        importo = euro(r.importo * quantita_riga)
        unitario_cons = r.importo if r.importo_consigliato is None else r.importo_consigliato
        intero = profilo_intero(r) if r.importo_consigliato is not None else None
        importo_cons = intero[0] if intero else euro(
            unitario_cons * (quantita_riga if base_consigliata is None else base_consigliata))
        if r.valore_id is None and importo == 0 and importo_cons == 0:
            # Prezzo base a 0 (voci del listino Tomellini: il prezzo viene dalle varianti): non si mostra (Mattia, 17/12/2026).
            return
        provenienza: dict[str, Any] = {}
        if r.importo_consigliato is not None:
            provenienza = {"fonte": r.fonte, "tipo_fonte": r.tipo_fonte, "fonte_breve": r.fonte_breve}
            # Le percentuali non hanno materiale né ore.
            if intero:
                provenienza |= intero[1]
            elif r.composizione and base_consigliata is None:
                parti = componi(importo_cons, (r.ore_officina or Decimal(0)) * quantita_riga,
                                (r.ore_montaggio or Decimal(0)) * quantita_riga)
                if parti:
                    provenienza |= parti
                    provenienza["composizione_stimata"] = r.composizione not in ("calcolata", "serramento_calcolata")
        scelto = scelti[r.valore_id] if r.valore_id is not None else None
        voci.append(VocePrezzo(
            descrizione=nome(r), calcolo=calcolo, importo=importo,
            importo_consigliato=importo_cons if con_stime else None,
            stima=r.importo_consigliato is not None,
            opzione_codice=scelto.opzione_codice if scelto else None,
            valore_codice=scelto.valore_codice if scelto else None,
            unita=unita,
            quantita=(Decimal(1) if unita == "pz" else quantita_riga) if unita else None,
            **provenienza,
        ))
        if r.valore_id is not None:
            per_valore[r.valore_id] = per_valore.get(r.valore_id, Decimal(0)) + importo
        servizio = r.valore_id is not None and scelti[r.valore_id].opzione_codice == OPZIONE_SERVIZI
        if not servizio and not complemento(r):
            fornitura += importo
            fornitura_consigliata += importo_cons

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
            aggiungi(r, f"{_num(r.importo)} €/m² × {_num(mq)} m²{nota}", mq, unita="mq")
        elif r.tipo == "mq":
            aggiungi(r, f"{_num(r.importo)} €/m² × {_num(fatturata)} m²", fatturata, unita="mq")
        elif r.tipo == "ml":
            aggiungi(r, f"{_num(r.importo)} €/m × {_num(perimetro)} m", perimetro, unita="ml")
        elif r.tipo == "ml_larghezza":
            metri = max((Decimal(larghezza_mm) / 1000).quantize(Decimal("0.001")), r.minimo_ml or Decimal(0))
            aggiungi(r, f"{_num(r.importo)} €/m × {_num(metri)} m", metri, unita="ml")
        elif r.tipo == "pezzo":
            aggiungi(r, f"{_num(r.importo)} € a pezzo", Decimal(1), unita="pz")
        elif r.tipo == "corpo":
            aggiungi(r, f"{_num(r.importo)} € a corpo", Decimal(1), unita="pz")
        elif r.tipo == "ore":
            aggiungi(r, f"{_num(r.importo)} € all'ora", Decimal(1), unita="pz")
        elif r.tipo == "maggiorazione_importo":
            aggiungi(r, f"{_num(r.importo)} € × {numero_ante} ante", Decimal(numero_ante), unita="pz")
        elif r.tipo == "formula" and r.formula_quantita:
            q = max(quantita_da_formula(r.formula_quantita, larghezza_mm, altezza_mm), r.minimo_quantita or Decimal(0))
            aggiungi(r, f"{_num(r.importo)} € × {_num(q)} ({r.formula_quantita}, L e H in mm)", q,
                     unita=unita_da_formula(r.formula_quantita))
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
        aggiungi(r, f"tabella fino a {r.larghezza_fino_mm} × {r.altezza_fino_mm} mm", Decimal(1))

    base_percentuali, base_consigliata = fornitura, fornitura_consigliata
    for r in applicabili:
        if r.tipo == "maggiorazione_percentuale":
            aggiungi(r, f"{_num(r.importo)}% di {_num(euro(base_percentuali))} €", base_percentuali / 100,
                     base_consigliata / 100)

    unitario = euro(sum((v.importo for v in voci), Decimal(0)))
    unitario_consigliato = euro(sum((v.importo_consigliato for v in voci), Decimal(0))) if con_stime else None
    dettaglio = DettaglioPrezzo(
        listino_id=listino_id,
        listino_codice=listino_codice,
        superficie_mq=superficie,
        superficie_fatturata_mq=fatturata,
        voci=voci,
        prezzo_unitario=unitario,
        prezzo_totale=euro(unitario * quantita),
        avviso=avviso,
        prezzo_unitario_consigliato=unitario_consigliato,
        prezzo_totale_consigliato=euro(unitario_consigliato * quantita) if unitario_consigliato is not None else None,
        composizione=_composizione_totale(voci, unitario_consigliato, quantita) if con_stime else None,
        montaggio_medio=montaggio_medio(ore_cantiere_medie * quantita) if con_stime and ore_cantiere_medie else None,
    )
    return dettaglio, per_valore


def _composizione_totale(voci: list[VocePrezzo], unitario: Decimal, quantita: Decimal) -> ComposizioneTotale | None:
    """Somma delle voci con la composizione, per tutta la quantità. None se nessuna voce ce l'ha."""
    composte = [v for v in voci if v.costo_materiale is not None]
    if not composte:
        return None

    def somma(campo: str) -> Decimal:
        return sum((getattr(v, campo) for v in composte), Decimal(0)) * quantita

    totale = euro(unitario * quantita)
    parte_composta = euro(somma("importo_consigliato"))
    materiale, generali = euro(somma("costo_materiale")), euro(somma("costi_generali"))
    manodopera = euro(somma("manodopera"))
    officina = euro(somma("ore_officina") * TARIFFA_ORARIA)
    return ComposizioneTotale(
        costo_materiale=materiale, ore_officina=somma("ore_officina"), ore_montaggio=somma("ore_montaggio"),
        costo_officina=officina, costo_montaggio=manodopera - officina, costi_generali=generali,
        # L'utile chiude il conto al centesimo.
        utile=parte_composta - materiale - manodopera - generali,
        senza_composizione=totale - parte_composta,
        stimata=any(v.composizione_stimata for v in composte),
    )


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
            "corpo": " € a corpo",
            "ore": " € all'ora",
            "maggiorazione_importo": " € ad anta",
            "maggiorazione_percentuale": "%",
            "formula": " € a unità (quantità dalle misure)",
        }.get(r.tipo)
        if unita is not None:
            oltre = f" oltre {r.larghezza_da_mm:,} mm di larghezza".replace(",", ".") if r.larghezza_da_mm else ""
            parti.append(f"{segno}{numero}{unita}{oltre}")
    return " + ".join(parti) or None
