"""Controllo delle regole tecniche di un prodotto (uso interno del modulo Configuratore).

Le regole sono dati (tabella configuratore.regole): una condizione e un effetto in JSON.
Una regola "scatta" quando la condizione è vera e l'effetto è violato; un effetto vuoto vuol dire
che la condizione stessa è il problema (es. una misura oltre il limite).

Condizione: {chiave: atteso, ...}, vera se tutte le chiavi sono vere. Le chiavi sono:
- il codice di un'opzione (es. "APERTURA"): si confronta il codice del valore scelto;
- una grandezza calcolata: larghezza_mm, altezza_mm, numero_ante, larghezza_anta_mm, superficie_mq,
  peso_anta_kg (stimato con il parametro "stima_peso" dell'effetto della regola);
  per la finestra ad arco (Allegato D): freccia_arco_mm, arco_sulle_ante (1 senza sopraluce in alto),
  arco_margine_larghezza_mm (metà larghezza − freccia), arco_margine_altezza_mm (altezza della parte ad arco
  − freccia), ante_ribalta (ante a ribalta o anta-ribalta). Senza arco queste grandezze sono vuote;
  per il trapezio (Allegato E): trapezio_dislivello_mm (altezza − altezza minore), trapezio_sulle_ante,
  trapezio_margine_sopraluce_mm (altezza del sopraluce − dislivello), trapezio_inclinazione_gradi.
`atteso` può essere un valore (uguale), una lista (uno tra) o un dizionario di operatori:
">", ">=", "<", "<=", "=", "!=", "in", "non_in", "contiene", "non_contiene", "fuori" ([min, max]).

Effetto:
- {} → la condizione basta;
- {"consenti_solo": {"OPZIONE": [valori]}} → violato se la scelta non è tra quelli;
- {"vieta": {"OPZIONE": [valori]}} → violato se la scelta è tra quelli;
- {"obbligatorie": ["OPZIONE", ...]} → violato se una di quelle opzioni non è compilata.
La chiave "stima_peso" dell'effetto è un parametro (kg/m² del vetro e kg/m del profilo), non un effetto.
"""

import ast
import math
import operator
import re
from dataclasses import dataclass, field
from decimal import Decimal, InvalidOperation
from typing import Any

from app.modules.configuratore.schemas import (
    EsitoTecnico,
    Gravita,
    Problema,
    TipoOpzione,
)

ANTE = re.compile(r"^ANTE_(\d+)$")
ARCHI = ("ARCO_TUTTO_SESTO", "ARCO_RIBASSATO")
SOPRALUCE_IN_ALTO = ("SOPRALUCE_FISSO", "SOPRALUCE_VASISTAS")
SOTTOLUCE = ("SOTTOLUCE_FISSO",)
SPAZIO_SOTTO_ARCO_MM = 300  # parte dritta minima sotto l'arco, se l'arco è sulle ante (Allegato D, R12)
# Grandezze che si correggono in un'opzione: l'avviso porta al passaggio di quell'opzione.
GRANDEZZE_OPZIONE = {"ante_ribalta": "APERTURA"}


@dataclass
class OpzioneCatalogo:
    id: Any
    codice: str
    nome: str
    tipo: str
    obbligatoria: bool
    valori: dict[str, Any]  # codice valore -> id
    nomi_valori: dict[str, str]  # codice valore -> nome


@dataclass
class RegolaCatalogo:
    codice: str
    condizione: dict
    effetto: dict
    gravita: str
    messaggio: str


@dataclass
class Contesto:
    """Scelte e grandezze calcolate di una configurazione."""

    scelte: dict[str, Any] = field(default_factory=dict)  # codice opzione -> str | set[str] | Decimal | None
    grandezze: dict[str, Decimal | None] = field(default_factory=dict)

    def valore(self, chiave: str):
        if chiave in self.grandezze:
            return self.grandezze[chiave]
        return self.scelte.get(chiave)


def numero_ante(tipologia: str | None) -> int:
    """Le tipologie ANTE_n hanno n ante; fisso e vasistas contano come una."""
    trovato = ANTE.match(tipologia or "")
    return int(trovato.group(1)) if trovato else 1


def freccia_arco(larghezza_mm: int, scelte: dict[str, Any]) -> Decimal | None:
    """Freccia dell'arco in mm: metà larghezza per il tutto sesto, quella scritta per il ribassato."""
    forma = scelte.get("FORMA")
    if forma == "ARCO_TUTTO_SESTO":
        return Decimal(larghezza_mm) / 2
    if forma == "ARCO_RIBASSATO":
        try:
            return Decimal(str(scelte.get("FRECCIA_ARCO"))) if scelte.get("FRECCIA_ARCO") is not None else None
        except InvalidOperation:
            return None
    return None


def _grandezze_arco(
    larghezza_mm: int, altezza_mm: int, scelte: dict[str, Any], aperture_ante: list[str] | None,
    altezza_sopraluce_mm: int | None,
) -> dict[str, Decimal | None]:
    if aperture_ante is not None:
        ribalta = sum(1 for a in aperture_ante if a == "anta_ribalta" or a.startswith("ribalta"))
    else:
        ribalta = numero_ante(scelte.get("TIPOLOGIA")) if scelte.get("APERTURA") in ("ANTA_RIBALTA", "VASISTAS") else 0
    vuote = dict.fromkeys(
        ("freccia_arco_mm", "arco_sulle_ante", "arco_margine_larghezza_mm", "arco_margine_altezza_mm"), None
    )
    freccia = freccia_arco(larghezza_mm, scelte)
    if scelte.get("FORMA") not in ARCHI:
        return {**vuote, "ante_ribalta": Decimal(ribalta)}
    luce = scelte.get("SOPRALUCE")
    sulle_ante = luce not in SOPRALUCE_IN_ALTO
    if sulle_ante:
        sotto = altezza_sopraluce_mm if luce in SOTTOLUCE and altezza_sopraluce_mm else 0
        contenitore = Decimal(altezza_mm - sotto - SPAZIO_SOTTO_ARCO_MM)
    else:
        contenitore = Decimal(altezza_sopraluce_mm) if altezza_sopraluce_mm else None
    return {
        "freccia_arco_mm": freccia,
        "arco_sulle_ante": Decimal(1 if sulle_ante else 0),
        "arco_margine_larghezza_mm": Decimal(larghezza_mm) / 2 - freccia if freccia is not None else None,
        "arco_margine_altezza_mm": contenitore - freccia if freccia is not None and contenitore is not None else None,
        "ante_ribalta": Decimal(ribalta),
    }


def _grandezze_trapezio(
    larghezza_mm: int, altezza_mm: int, scelte: dict[str, Any], altezza_sopraluce_mm: int | None
) -> dict[str, Decimal | None]:
    vuote = dict.fromkeys(
        ("trapezio_dislivello_mm", "trapezio_sulle_ante", "trapezio_margine_sopraluce_mm",
         "trapezio_inclinazione_gradi"), None,
    )
    if scelte.get("FORMA") != "TRAPEZIO" or scelte.get("ALTEZZA_MINORE") is None:
        return vuote
    try:
        dislivello = Decimal(altezza_mm) - Decimal(str(scelte["ALTEZZA_MINORE"]))
    except InvalidOperation:
        return vuote
    sulle_ante = scelte.get("SOPRALUCE") not in SOPRALUCE_IN_ALTO
    margine = None
    if not sulle_ante and altezza_sopraluce_mm:
        margine = Decimal(altezza_sopraluce_mm) - dislivello
    gradi = Decimal(str(math.degrees(math.atan2(float(dislivello), larghezza_mm)))).quantize(Decimal("0.1"))
    return {
        "trapezio_dislivello_mm": dislivello,
        "trapezio_sulle_ante": Decimal(1 if sulle_ante else 0),
        "trapezio_margine_sopraluce_mm": margine,
        "trapezio_inclinazione_gradi": gradi,
    }


def grandezze(
    larghezza_mm: int,
    altezza_mm: int,
    scelte: dict[str, Any],
    larghezze_ante: list[int] | None = None,
    aperture_ante: list[str] | None = None,
    altezza_sopraluce_mm: int | None = None,
) -> dict[str, Decimal | None]:
    """Con le larghezze delle ante (Allegato C) la larghezza anta è quella dell'anta più larga."""
    larghezza = Decimal(larghezza_mm)
    if larghezze_ante:
        ante = len(larghezze_ante)
        larghezza_anta = Decimal(max(larghezze_ante))
    else:
        ante = numero_ante(scelte.get("TIPOLOGIA"))
        larghezza_anta = (larghezza / ante).quantize(Decimal("0.1"))
    return {
        "larghezza_mm": larghezza,
        "altezza_mm": Decimal(altezza_mm),
        "numero_ante": Decimal(ante),
        "larghezza_anta_mm": larghezza_anta,
        "superficie_mq": (larghezza * altezza_mm / Decimal(1_000_000)).quantize(Decimal("0.001")),
        **_grandezze_arco(larghezza_mm, altezza_mm, scelte, aperture_ante, altezza_sopraluce_mm),
        **_grandezze_trapezio(larghezza_mm, altezza_mm, scelte, altezza_sopraluce_mm),
    }


def peso_anta_kg(contesto: Contesto, stima: dict) -> Decimal | None:
    """Peso stimato di un'anta: superficie × kg/m² del vetro + perimetro × kg/m del profilo."""
    vetro = contesto.scelte.get("VETRO")
    kg_mq = (stima.get("kg_mq_vetro") or {}).get(vetro) if vetro else None
    if kg_mq is None:
        return None
    larghezza_m = contesto.grandezze["larghezza_anta_mm"] / 1000
    altezza_m = contesto.grandezze["altezza_mm"] / 1000
    profilo = Decimal(str(stima.get("kg_m_profilo_anta", 0)))
    peso = larghezza_m * altezza_m * Decimal(str(kg_mq)) + 2 * (larghezza_m + altezza_m) * profilo
    return peso.quantize(Decimal("0.1"))


# ---------- Peso dell'anta degli articoli del listino Tomellini (Allegato Q, Q.2) ----------

# Opzione del profilo → materiale. L'acciaio viene prima: i suoi articoli hanno anche i profili legno.
PROFILI_MATERIALE = (
    ("TOM_PROFILI_ACCIAIO", "acciaio"),
    ("TOM_PROFILI_PVC_NEW", "pvc"),
    ("TOM_PROFILI_NEW", "alluminio"),
    ("TOM_PROFI_LEGNO_NEW", "legno"),
)
# Profilo obbligatorio sui serramenti (Allegato AC, AC.3, Mattia 18/12/2026): gruppo di articoli → gruppo del
# profilo del suo materiale. Sull'acciaio i profili legno (rivestimento) restano facoltativi.
PROFILO_OBBLIGATORIO = {
    "TOM_SERRAMENTI": "TOM_PROFILI_NEW",
    "TOM_SERRAMENTI_PVC": "TOM_PROFILI_PVC_NEW",
    "TOM_SERRAMENT_LEGNO": "TOM_PROFI_LEGNO_NEW",
    "TOM_SERRAMENT_ACCIA": "TOM_PROFILI_ACCIAIO",
    "TOM_SERR_REI": "TOM_PROFILO_REI",
}


def opzione_obbligatoria(codice_categoria: str | None, codice_opzione: str, obbligatoria: bool) -> bool:
    """Obbligatoria dal catalogo, oppure profilo del materiale di un serramento (Allegato AC, AC.3)."""
    return obbligatoria or PROFILO_OBBLIGATORIO.get(codice_categoria or "") == codice_opzione


# Limiti in kg per tipo di anta. Fonti: C77K (Allegato A, kit peso compreso), Secco EBE (Serramenti News 2015
# e scheda EBE 65); PVC, legno e scorrevoli in alluminio sono STIME (portata della ferramenta standard).
LIMITI_PESO_ANTA = {
    "alluminio": {"battente": 180, "porta": 180, "scorrevole": 300},
    "acciaio": {"battente": 150, "porta": 300, "scorrevole": 400},
    "pvc": {"battente": 130, "porta": 130, "scorrevole": 300},
    "legno": {"battente": 130, "porta": 130, "scorrevole": 300},
}
KG_M_PROFILO = {"alluminio": Decimal("3"), "acciaio": Decimal("3"), "pvc": Decimal("2.5"), "legno": Decimal("2")}
KG_MQ_PER_MM_VETRO = Decimal("2.5")
PROFILI_SCORREVOLI = ("SC70", "SC140", "SCOR", "MOVE", "MOTION")


def materiale_listino(opzioni: set[str]) -> str | None:
    """Materiale di un articolo del listino Tomellini, dall'opzione del profilo (None: REI e altri, nessun limite)."""
    return next((m for codice, m in PROFILI_MATERIALE if codice in opzioni), None)


def limite_peso_anta(materiale: str, tipo: str, valori_scelti: set[str]) -> int | None:
    """Limite in kg dell'anta. tipo: battente, porta o scorrevole. D77: 150 kg; acciaio con cerniere a scomparsa:
    130 kg; un profilo scorrevole (es. SC70, Veka Motion) usa il limite delle scorrevoli."""
    limiti = LIMITI_PESO_ANTA.get(materiale)
    if not limiti:
        return None
    codici = {v.upper() for v in valori_scelti if v}
    if any(x in c for c in codici for x in PROFILI_SCORREVOLI):
        tipo = "scorrevole"
    if materiale == "alluminio" and tipo != "scorrevole" and any("D77" in c for c in codici):
        return 150
    if materiale == "acciaio" and tipo == "battente" and any("SCOMPARSA" in c for c in codici):
        return 130
    return limiti[tipo]


def peso_anta_stimato(larghezza_mm: int, altezza_mm: int, vetro_mm: int, materiale: str) -> Decimal:
    """Superficie × 2,5 kg/m² per mm di vetro + perimetro × kg/m del profilo (Allegato Q, Q.2)."""
    larghezza_m, altezza_m = Decimal(larghezza_mm) / 1000, Decimal(altezza_mm) / 1000
    peso = larghezza_m * altezza_m * KG_MQ_PER_MM_VETRO * vetro_mm + 2 * (larghezza_m + altezza_m) * KG_M_PROFILO[materiale]
    return peso.quantize(Decimal("0.1"))


def spessore_vetro_mm(nome: str) -> int:
    """mm di vetro dal nome della variante: "Doppio vetro 3+3 camera con gas 3+3" = 12; "/4/" in un triplo è una
    lastra da 4 mm; camere, PVB e classi (EI 60) non contano. 0 se il nome non dice nulla (es. valvola)."""
    t = nome.lower()
    t = re.sub(r"(camera\s+\d+|argon\s+\d+(\s*mm)?|\d+\s*lati)", " ", t)
    t = re.sub(r"(pvb\s*[\d.,]+|ei\s*\d+|br\d|p\d[a-z]|\d+[.,]\d+)", " ", t)
    totale = 0
    for a, b in re.findall(r"(\d+)\s*(?:mm)?\s*\+\s*(\d+)", t):
        totale += int(a) + int(b)
    t = re.sub(r"(\d+)\s*(?:mm)?\s*\+\s*(\d+)", " ", t)
    for n in re.findall(r"(?<![\w-])(\d{1,2})(?=\s|mm|/|$)", t):
        if 2 <= int(n) <= 12:
            totale += int(n)
    return totale


def _numero(v):
    return Decimal(str(v))


def _confronta(valore, atteso) -> bool:
    multiplo = isinstance(valore, set)
    if isinstance(atteso, dict):
        return all(_operatore(valore, op, arg) for op, arg in atteso.items())
    if isinstance(atteso, list):
        if multiplo:
            return bool(valore & set(atteso))
        return valore in atteso
    if multiplo:
        return atteso in valore
    return valore == atteso


def _operatore(valore, op: str, arg) -> bool:
    multiplo = isinstance(valore, set)
    if op == "non_contiene":
        return arg not in (valore or set())
    if op == "contiene":
        return arg in (valore or set())
    if valore is None or valore == set():
        return False
    if op == "in":
        return bool(valore & set(arg)) if multiplo else valore in arg
    if op == "non_in":
        return not (valore & set(arg)) if multiplo else valore not in arg
    if op in ("=", "!="):
        uguale = valore == arg
        return uguale if op == "=" else not uguale
    try:
        numero = _numero(valore)
    except (InvalidOperation, ValueError):
        return False
    if op == "fuori":
        return numero < _numero(arg[0]) or numero > _numero(arg[1])
    confronti = {">": operator.gt, ">=": operator.ge, "<": operator.lt, "<=": operator.le}
    if op not in confronti:
        raise ValueError(f"Operatore sconosciuto nella regola: {op}")
    return confronti[op](numero, _numero(arg))


def _vuoto(v) -> bool:
    return v is None or v == "" or v == set()


def _effetto_violato(effetto: dict, contesto: Contesto) -> bool:
    attivi = {k: v for k, v in effetto.items() if k != "stima_peso"}
    if not attivi:
        return True
    for opzione, consentiti in (attivi.get("consenti_solo") or {}).items():
        scelta = contesto.scelte.get(opzione)
        scelte = scelta if isinstance(scelta, set) else ({scelta} if not _vuoto(scelta) else set())
        if scelte - set(consentiti):
            return True
    for opzione, vietati in (attivi.get("vieta") or {}).items():
        scelta = contesto.scelte.get(opzione)
        scelte = scelta if isinstance(scelta, set) else {scelta}
        if scelte & set(vietati):
            return True
    return any(_vuoto(contesto.scelte.get(opzione)) for opzione in attivi.get("obbligatorie") or [])


def applica_regole(regole: list[RegolaCatalogo], contesto: Contesto) -> list[Problema]:
    problemi = []
    for regola in regole:
        stima = (regola.effetto or {}).get("stima_peso")
        locale = contesto
        if stima is not None:
            locale = Contesto(scelte=contesto.scelte, grandezze=dict(contesto.grandezze))
            locale.grandezze["peso_anta_kg"] = peso_anta_kg(contesto, stima)
        if all(_confronta(locale.valore(k), atteso) for k, atteso in regola.condizione.items()):
            if _effetto_violato(regola.effetto or {}, locale):
                problemi.append(Problema(regola=regola.codice, gravita=Gravita(regola.gravita), messaggio=regola.messaggio))
    return problemi


def leggi_scelte(
    opzioni: dict[str, OpzioneCatalogo], scelte_inviate: list
) -> tuple[dict[str, Any], list[Problema]]:
    """Trasforma le scelte inviate in valori per le regole e controlla codici e opzioni obbligatorie."""
    valori: dict[str, Any] = {}
    problemi: list[Problema] = []
    for scelta in scelte_inviate:
        opzione = opzioni.get(scelta.opzione)
        if opzione is None:
            problemi.append(Problema(gravita=Gravita.BLOCCA, messaggio=f"Opzione sconosciuta: {scelta.opzione}"))
            continue
        if opzione.tipo in (TipoOpzione.NUMERO, TipoOpzione.TESTO):
            testo = (scelta.testo or "").strip()
            if not testo:
                continue
            if opzione.tipo == TipoOpzione.NUMERO:
                try:
                    valori[opzione.codice] = Decimal(testo.replace(",", "."))
                except InvalidOperation:
                    problemi.append(Problema(gravita=Gravita.BLOCCA, messaggio=f"{opzione.nome}: serve un numero", opzione=opzione.codice))
            else:
                valori[opzione.codice] = testo
            continue
        sconosciuti = [v for v in scelta.valori if v not in opzione.valori]
        if sconosciuti:
            problemi.append(
                Problema(
                    gravita=Gravita.BLOCCA, messaggio=f"{opzione.nome}: valore sconosciuto {', '.join(sconosciuti)}",
                    opzione=opzione.codice,
                )
            )
            continue
        if opzione.tipo == TipoOpzione.SCELTA_MULTIPLA:
            valori[opzione.codice] = set(scelta.valori)
        elif len(scelta.valori) > 1:
            problemi.append(Problema(gravita=Gravita.BLOCCA, messaggio=f"{opzione.nome}: si sceglie un solo valore", opzione=opzione.codice))
        elif scelta.valori:
            valori[opzione.codice] = scelta.valori[0]
    for opzione in opzioni.values():
        if opzione.tipo == TipoOpzione.SCELTA_MULTIPLA:
            valori.setdefault(opzione.codice, set())
        if opzione.obbligatoria and _vuoto(valori.get(opzione.codice)):
            problemi.append(Problema(gravita=Gravita.BLOCCA, messaggio=f"Manca la scelta: {opzione.nome}", opzione=opzione.codice))
    return valori, problemi


def esito(problemi: list[Problema]) -> tuple[EsitoTecnico, bool]:
    """Esito delle sole regole. Le regole che bloccano impediscono il salvataggio."""
    gravita = {p.gravita for p in problemi}
    bloccante = Gravita.BLOCCA in gravita
    if bloccante or Gravita.RICHIEDE_REVISIONE in gravita:
        return EsitoTecnico.RICHIEDE_REVISIONE, bloccante
    if Gravita.FUORI_STANDARD in gravita:
        return EsitoTecnico.FUORI_STANDARD, False
    # Nessun problema dalle regole: il controllo completo lo fa l'agente tecnico.
    return EsitoTecnico.DA_CONTROLLARE, False


# ---------- Formule della distinta ----------

_OPERAZIONI = {ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul, ast.Div: operator.truediv}


def valuta_formula(formula: str, variabili: dict[str, Decimal]) -> Decimal:
    """Calcola una formula della distinta (es. "2*(larghezza_m+altezza_m)"): solo numeri, variabili e + - * /."""

    def calcola(nodo):
        if isinstance(nodo, ast.Expression):
            return calcola(nodo.body)
        if isinstance(nodo, ast.Constant) and isinstance(nodo.value, (int, float)):
            return Decimal(str(nodo.value))
        if isinstance(nodo, ast.Name):
            if nodo.id not in variabili:
                raise ValueError(f"Variabile sconosciuta nella formula: {nodo.id}")
            return variabili[nodo.id]
        if isinstance(nodo, ast.BinOp) and type(nodo.op) in _OPERAZIONI:
            return _OPERAZIONI[type(nodo.op)](calcola(nodo.left), calcola(nodo.right))
        if isinstance(nodo, ast.UnaryOp) and isinstance(nodo.op, ast.USub):
            return -calcola(nodo.operand)
        raise ValueError(f"Formula non valida: {formula}")

    return calcola(ast.parse(formula, mode="eval"))


def opzioni_da_correggere(condizione: dict, effetto: dict) -> list[str]:
    """Codici delle opzioni di una regola, prima quelle dell'effetto (cosa cambiare) poi quelle della condizione."""
    chiavi: list[str] = []
    for nome, valore in (effetto or {}).items():
        if nome in ("consenti_solo", "vieta") and isinstance(valore, dict):
            chiavi += list(valore)
        elif nome == "obbligatorie" and isinstance(valore, list):
            chiavi += valore
    chiavi += [GRANDEZZE_OPZIONE[c] for c in (condizione or {}) if c in GRANDEZZE_OPZIONE]
    chiavi += list(condizione or {})
    return [c for c in chiavi if c.isupper()]
