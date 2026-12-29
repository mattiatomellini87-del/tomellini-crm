"""Prezzo consigliato dei serramenti e ore di cantiere (uso interno del modulo Configuratore).

Specifica 03, Allegato P.17 (Mattia, 29/12/2026): consigliato = (costo materiale + ore officina × 30 € + ore cantiere × 30 €)
+ 10% costi generali, poi + 20% margine, per tutti i tipi di serramento. Quello che manca è una stima, segnata a schermo.

- Le ore di officina valgono per il serramento intero, non al m². Alluminio, legno e acciaio dal foglio di Mattia del
  23/12/2026; PVC, REI e 3-4 ante sono stime.
- Le ore di cantiere vengono dal foglio "trasporto e montaggio" del 29/12/2026: i serramenti si contano su tutto il
  preventivo, 2 operatori per 4 ore ogni 2 pezzi. Le famiglie che il foglio non nomina sono stime.
"""

import re
from collections.abc import Iterable
from dataclasses import dataclass
from decimal import ROUND_CEILING, Decimal

from app.modules.configuratore import tapparelle

# ---------- Ore di officina ----------

# Colonne: fisso, finestra a 1, 2, 3 e 4 ante, porta a 1 e 2 ante, scorrevole.
TIPI = ("fisso", "ante_1", "ante_2", "ante_3", "ante_4", "porta_1", "porta_2", "scorrevole")
_ORE = {
    "alluminio": ("3", "5", "7", "9", "11", "8", "10", "24"),
    "legno": ("11", "16", "20", "24", "28", "25", "30", "40"),
    "acciaio": ("5", "10", "20", "30", "40", "20", "30", "30"),
    "pvc": ("3", "4.5", "6.5", "8", "10", "7", "9", "21"),
    "rei": ("4.5", "7.5", "10.5", "13.5", "16.5", "12", "15", "36"),
}
ORE_OFFICINA = {m: dict(zip(TIPI, map(Decimal, ore), strict=True)) for m, ore in _ORE.items()}
MATERIALI_FOGLIO = frozenset({"alluminio", "legno", "acciaio"})
TIPI_STIMATI = frozenset({"ante_3", "ante_4"})  # non sono sul foglio di Mattia
CURVO = Decimal("1.5")  # archi, volti e profili curvi

MATERIALE_DEL_GRUPPO = {
    "TOM_PROFILI_NEW": "alluminio",
    "TOM_PROFI_LEGNO_NEW": "legno",
    "TOM_PROFILI_ACCIAIO": "acciaio",
    "TOM_PROFILI_PVC_NEW": "pvc",
    "TOM_PROFILO_REI": "rei",
}

# Costo del materiale al m² vero degli altri tipi di anta rispetto alla finestra a 1 anta 900 × 1300, dal preventivo AluK
# del 13/10/2026 (C77K: fisso 98,08; 1 anta 316,45; 2 ante 354,87; porta finestra 210,06 e 221,40 €/m²). 3 e 4 ante stimate.
# Vale per l'alluminio: per gli altri materiali le stime al m² non distinguono il tipo di anta.
MATERIALE_ALLUMINIO = {
    "fisso": Decimal("0.3099"), "ante_1": Decimal(1), "ante_2": Decimal("1.1214"),
    "ante_3": Decimal("1.15"), "ante_4": Decimal("1.15"),
}
MATERIALE_ALLUMINIO_PORTAFINESTRA = {
    "ante_1": Decimal("0.6638"), "ante_2": Decimal("0.6996"), "ante_3": Decimal("0.71"), "ante_4": Decimal("0.71"),
}
MATERIALE_ALLUMINIO_PORTA_2 = Decimal("0.9858")  # D77: 288,15 su 292,30 €/m²
ALTEZZA_PORTAFINESTRA_MM = 2000  # per gli articoli senza tipo nel nome ("Serramento legno")

_LEGNO_AGGIUNTO = re.compile(r"RIVESTIMENTO|EUROPR")


@dataclass(frozen=True)
class Serramento:
    """Tipo di un serramento, letto dalle ante disegnate o dal nome dell'articolo."""

    tipo: str  # uno di TIPI
    ante: int = 1  # ante apribili
    fisse: int = 0  # ante fisse accanto a quelle apribili
    portafinestra: bool = False


def leggi_serramento(
    nome_articolo: str | None, aperture: list[str], fisse: Iterable[str], scorrevoli: Iterable[str], altezza_mm: int,
) -> Serramento | None:
    """None per le facciate, che restano a ore al m². `aperture`: una per anta, vuota se non c'è il disegno."""
    n = (nome_articolo or "").upper()
    if "FACCIATA" in n:
        return None
    porta = ("PORTA" in n and "FINESTRA" not in n) or "INGRESSO" in n
    if aperture:
        apribili = [a for a in aperture if a not in set(fisse)]
        n_fisse = len(aperture) - len(apribili)
        if not apribili:
            return Serramento("fisso", ante=0, fisse=max(n_fisse - 1, 0))
        if any(a in set(scorrevoli) for a in apribili):
            return Serramento("scorrevole", ante=len(apribili))
        ante, libro = len(apribili), "libro" in apribili
    else:
        if "SCORR" in n:
            return Serramento("scorrevole", ante=2)
        if "FISS" in n:
            return Serramento("fisso", ante=0)
        numero = re.search(r"(\d+)\s*ANT", n)
        ante, n_fisse, libro = int(numero.group(1)) if numero else 1, 0, "LIBRO" in n
    if libro:
        ante = max(ante, 4)
    if porta:
        return Serramento("porta_1" if ante == 1 else "porta_2", ante=ante, fisse=n_fisse)
    alta = "PORTA FINESTRA" in n or ("FINESTRA" not in n and altezza_mm >= ALTEZZA_PORTAFINESTRA_MM)
    return Serramento(f"ante_{min(ante, 4)}", ante=ante, fisse=n_fisse, portafinestra=alta)


def materiale_profilo(gruppo: str | None, nome_profilo: str | None) -> str | None:
    if "BALISTICO" in (nome_profilo or "").upper():
        return "acciaio"  # sta nel gruppo dei profili in alluminio
    return MATERIALE_DEL_GRUPPO.get(gruppo or "")


def a_serramento_intero(gruppo: str | None, nome_profilo: str | None) -> bool:
    """Falso per facciate, rivestimenti in legno ed Europrofili: restano a ore al m²."""
    n = (nome_profilo or "").upper()
    return gruppo in MATERIALE_DEL_GRUPPO and "FACCIAT" not in n and not _LEGNO_AGGIUNTO.search(n)


def tipo_di_riferimento(nome_profilo: str | None) -> tuple[str, Decimal]:
    """Tipo e m² (misure della simulazione del 23/12/2026) su cui si esprime il consigliato al m² di un profilo."""
    n = (nome_profilo or "").upper()
    if "SCORREVOL" in n:
        return "scorrevole", Decimal("5.28")
    if "LIBRO" in n:
        return "ante_4", Decimal("5.28")
    if "FISS" in n:
        return "fisso", Decimal("1.4")
    if "PORT" in n and "FINESTR" not in n and "FINEST" not in n:
        return "porta_1", Decimal("2.2")
    return "ante_1", Decimal("1.17")


def e_curvo(nome_profilo: str | None) -> bool:
    return re.search("CURV|VOLTO", (nome_profilo or "").upper()) is not None


def ore_officina(materiale: str, s: Serramento, nome_profilo: str | None) -> tuple[Decimal, bool]:
    """Ore per il serramento intero e se sono (anche in parte) stimate."""
    tabella = ORE_OFFICINA[materiale]
    tipo, _ = tipo_di_riferimento(nome_profilo)
    ante = s.ante
    if tipo in ("scorrevole", "ante_4"):  # profili solo scorrevoli o solo a libro
        ante = max(ante, 4)
    else:
        tipo = s.tipo
    ore = tabella[tipo]
    stimata = materiale not in MATERIALI_FOGLIO or tipo in TIPI_STIMATI
    if tipo == "ante_4" and ante > 4:
        ore += (ante - 4) * (tabella["ante_4"] - tabella["ante_3"])
    elif tipo == "porta_2" and ante > 2:
        ore += (ante - 2) * (tabella["porta_2"] - tabella["porta_1"])
        stimata = True
    if s.fisse:
        ore += s.fisse * tabella["fisso"]
        stimata = True
    if e_curvo(nome_profilo):
        ore, stimata = ore * CURVO, True
    return ore, stimata


def rapporto_materiale(materiale: str, s: Serramento, nome_profilo: str | None) -> Decimal:
    """Costo al m² del materiale per questo tipo di anta, rispetto al tipo di riferimento del profilo."""
    if materiale != "alluminio":
        return Decimal(1)
    riferimento, _ = tipo_di_riferimento(nome_profilo)
    if riferimento == "porta_1":
        return MATERIALE_ALLUMINIO_PORTA_2 if s.tipo == "porta_2" else Decimal(1)
    if riferimento != "ante_1":
        return Decimal(1)
    if s.portafinestra and s.tipo in MATERIALE_ALLUMINIO_PORTAFINESTRA:
        return MATERIALE_ALLUMINIO_PORTAFINESTRA[s.tipo]
    return MATERIALE_ALLUMINIO.get(s.tipo, Decimal(1))


# ---------- Ore di cantiere ----------


@dataclass(frozen=True)
class Famiglia:
    codice: str
    nome: str
    operatori: int
    ore: Decimal  # per operatore, a pezzo o al metro
    stimata: bool = True
    al_metro: bool = False


SERRAMENTI = Famiglia("serramenti", "Serramenti", 2, Decimal(4), stimata=False)  # ogni 2 pezzi
SERRAMENTI_PER_TURNO = 2
ORE_MEDIE_SERRAMENTO = SERRAMENTI.operatori * SERRAMENTI.ore / SERRAMENTI_PER_TURNO
ZANZARIERE = Famiglia("zanzariere", "Zanzariere", 1, Decimal(1), stimata=False)
SCURI = Famiglia("scuri", "Scuri e persiane", 1, Decimal(2), stimata=False)
BLINDATE = Famiglia("porte_blindate", "Porte blindate", 2, Decimal(4), stimata=False)
PORTE_INTERNE = Famiglia("porte_interne", "Porte interne", 1, Decimal(3))
PORTE_REI = Famiglia("porte_rei", "Porte REI e multiuso", 2, Decimal(3))
PORTONI = Famiglia("portoni", "Portoni e serrande", 2, Decimal(8))
TAPPARELLE = Famiglia("tapparelle", "Tapparelle", 1, Decimal(1))
CASSONETTI = Famiglia("cassonetti", "Cassonetti", 1, Decimal(1))
TENDE = Famiglia("tende", "Tende e frangisole", 1, Decimal(1))
CONTROTELAI = Famiglia("controtelai", "Controtelai", 1, Decimal(1))
IMBOTTI = Famiglia("imbotti", "Imbotti", 1, Decimal(1))
MONOBLOCCHI = Famiglia("monoblocchi", "Monoblocchi", 1, Decimal(1))
INFERRIATE = Famiglia("inferriate", "Inferriate", 2, Decimal(1))
PARAPETTI = Famiglia("parapetti", "Parapetti e recinzioni", 2, Decimal(1), al_metro=True)
CORRIMANO = Famiglia("corrimano", "Corrimano", 1, Decimal("0.5"), al_metro=True)
SCALE = Famiglia("scale", "Scale", 2, Decimal(16))
BANCALI = Famiglia("bancali", "Bancali", 1, Decimal("0.5"))
VETRI = Famiglia("vetri", "Vetri", 1, Decimal("0.5"))
MANIGLIE = Famiglia("maniglie", "Maniglie", 1, Decimal("0.5"))
FAMIGLIE = (
    SERRAMENTI, SCURI, ZANZARIERE, BLINDATE, PORTE_INTERNE, PORTE_REI, PORTONI, TAPPARELLE, CASSONETTI, TENDE,
    CONTROTELAI, IMBOTTI, MONOBLOCCHI, INFERRIATE, PARAPETTI, CORRIMANO, SCALE, BANCALI, VETRI, MANIGLIE,
)
GRUPPI_SERRAMENTI = frozenset({
    "TOM_SERRAMENTI", "TOM_SERRAMENTI_PVC", "TOM_SERRAMENT_LEGNO", "TOM_SERRAMENT_ACCIA", "TOM_SERR_REI",
})
# Gruppo del listino → (famiglia, inizio del nome degli articoli che si montano; vuoto = tutti). Il resto del gruppo
# sono accessori (guide, motori, battiscopa…): la loro posa, se c'è, resta nel prezzo consigliato dell'accessorio.
_FAMIGLIA_DEL_GRUPPO: dict[str, tuple[Famiglia, tuple[str, ...]]] = {
    "TOM_ZANZARIERE_NEW": (ZANZARIERE, ()),
    "TOM_PERSIANE_NEW": (SCURI, ()),
    "TOM_PORTE_BLIND_NEW": (BLINDATE, ("PORTONCINO",)),
    "TOM_PORTE_INT_NEW": (PORTE_INTERNE, ("PORTA",)),
    "TOM_PORTONI_NEW": (PORTONI, ()),
    "TOM_SARACINESCE_NEW": (PORTONI, ()),
    "TOM_CASSONETTI_NEW": (CASSONETTI, ("CASSONETTO",)),
    "TOM_TENDE_NEW": (TENDE, ("TENDA", "OSCURANTE", "FRANGISOLE", "B BOX", "VENEZIANA", "NON USARE TENDA")),
    "TOM_CASSEMORTE_NEW": (CONTROTELAI, ("CONTROTELAIO", "TELAIO")),
    "TOM_IMBOTTI_NEW": (IMBOTTI, ()),
    "TOM_MONOBLOCCHI_NEW": (MONOBLOCCHI, ()),
    "TOM_INFERRIATE_NEW": (INFERRIATE, ()),
    "TOM_PARAPE_E_RECINZ": (PARAPETTI, ()),
    "TOM_CORRIMAN": (CORRIMANO, ()),
    "TOM_SCALE": (SCALE, ("SCALA",)),
    "TOM_BANCALI_NEW": (BANCALI, ()),
    "TOM_VETRI": (VETRI, ()),
    "TOM_MANIGLIE_NEW": (MANIGLIE, ()),
}
# Complementi delle finestre del catalogo precedente (Allegato G).
_FAMIGLIA_COMPLEMENTI = {"ZANZARIERA": ZANZARIERE, "SCURO": SCURI, "TAPPARELLA": TAPPARELLE, "CASSONETTO": CASSONETTI}
VALORI_NESSUNO = frozenset({"", "NESSUNA", "NESSUNO"})
# Scelti come variante si montano insieme al serramento: contano solo se venduti da soli.
SOLO_DA_SOLI = frozenset({VETRI, MANIGLIE, SCALE, SERRAMENTI})


def famiglia_articolo(gruppo: str | None, nome: str | None) -> Famiglia | None:
    """Che cosa si monta in cantiere, dal gruppo del listino e dal nome. None = niente ore di cantiere."""
    n = (nome or "").strip().upper()
    if gruppo in GRUPPI_SERRAMENTI:
        return SERRAMENTI
    if gruppo == "TOM_TAPPARELLE":
        return TAPPARELLE if tapparelle.leggi_tapparella(nome) else None
    if gruppo == "TOM_PORTE_REI":
        return PORTONI if n.startswith("PORTONE") else PORTE_REI if n.startswith("PORTA") else None
    famiglia, inizi = _FAMIGLIA_DEL_GRUPPO.get(gruppo or "", (None, ()))
    return famiglia if famiglia and (not inizi or n.startswith(inizi)) else None


def famiglia_variante(gruppo: str | None, codice: str | None, nome: str | None) -> Famiglia | None:
    """Come famiglia_articolo, per una variante scelta su un altro articolo."""
    if gruppo in _FAMIGLIA_COMPLEMENTI:
        return None if (codice or "") in VALORI_NESSUNO else _FAMIGLIA_COMPLEMENTI[gruppo]
    famiglia = famiglia_articolo(gruppo, nome)
    return None if famiglia in SOLO_DA_SOLI else famiglia


def ore_per_operatore(famiglia: Famiglia, pezzi: Decimal) -> Decimal:
    """`pezzi`: metri per le famiglie al metro. I serramenti si contano a coppie, arrotondando in su."""
    if famiglia is SERRAMENTI:
        turni = (pezzi / SERRAMENTI_PER_TURNO).to_integral_value(rounding=ROUND_CEILING)
        return turni * famiglia.ore
    return (pezzi * famiglia.ore).quantize(Decimal("0.01"))
