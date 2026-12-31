"""Voci separate e stime di costo materiale e ore di ogni voce (specifica 04, §4.2-quater, 10/12/2026).

Funzioni pure, senza database: ricevono la configurazione prezzata del Configuratore.
I tempi di riferimento sono quelli approvati in specifica 08 (decisioni 17 e 18), copiati qui perché Preventivi
non legge le tabelle di Agenti IA. Le percentuali sono quelle decise il 03/12/2026.
"""

import math
from decimal import ROUND_HALF_UP, Decimal

from app.modules.configuratore.schemas import ConfigurazionePrezzata
from app.modules.preventivi.schemas import DatiRiga, RegimeIva, TipoRiga

CENT = Decimal("0.01")
TARIFFA_ORARIA = Decimal("30")  # Mattia, 23 e 25/12/2026 (prima 35)
# Costo materiale stimato all'indietro dal listino: listino ÷ 1,32 (generali 10% e utile 20%, decisi il 03/12/2026)
# meno la manodopera. Generali, utile e margine non si mostrano nei preventivi (Mattia, 10/12/2026).
RICARICO = Decimal("1.32")

SERRAMENTO = "SERRAMENTO"  # riga del prodotto fino al 18/12/2026: dentro anche le varianti senza prezzo proprio
# Dal 19/12/2026 (Mattia): riga dell'articolo e una voce per OGNI variante scelta, anche a 0 €, più le ante.
ARTICOLO = "ARTICOLO"
RIGHE_PRODOTTO = {SERRAMENTO, ARTICOLO}
PREFISSO_ANTA = "ANTA_"
# Opzioni che fanno il serramento (forma e misure): il loro prezzo resta nella riga del serramento.
PASSI_SERRAMENTO = {"prodotto", "misure"}
OPZIONI_SERRAMENTO = {"TIPOLOGIA", "USO", "FORMA"}
POSA = "POSA"
SENZA_POSA = {"SOLO_FORNITURA"}

# Ore per pezzo del C77K (officina, montaggio), per numero di ante; "fisso" per la finestra fissa.
ORE_TIPOLOGIA = {
    "fisso": (Decimal("2.0"), Decimal("2.0")),
    1: (Decimal("3.5"), Decimal("3.0")),
    2: (Decimal("5.0"), Decimal("4.0")),
    3: (Decimal("6.5"), Decimal("5.0")),
    4: (Decimal("8.0"), Decimal("6.0")),
}
# Coefficienti del materiale (officina, montaggio) sugli altri prodotti.
COEFFICIENTI = {
    "PVC-VEKA76": (Decimal("0.9"), Decimal("1")),
    "LEG-78": (Decimal("1.2"), Decimal("1")),
    "ACC-EBE85": (Decimal("1.5"), Decimal("1")),
    "REI-ACC": (Decimal("1.5"), Decimal("1.3")),
}
MONTAGGIO_COMPLEMENTI = {"ZANZARIERA": Decimal("0.5"), "TAPPARELLA": Decimal("1.0"), "SCURO": Decimal("1.5")}


def euro(valore: Decimal) -> Decimal:
    return valore.quantize(CENT, rounding=ROUND_HALF_UP)


def _scelta(cfg: ConfigurazionePrezzata, opzione: str) -> str | None:
    return next((o.valore_codice for o in cfg.opzioni if o.opzione_codice == opzione), None)


def _nel_serramento(o) -> bool:
    return o.prezzo < 0 or o.opzione_codice in OPZIONI_SERRAMENTO or (o.passo or "prodotto") in PASSI_SERRAMENTO


def ripartisci(cfg: ConfigurazionePrezzata) -> tuple[Decimal, list]:
    """Prezzo unitario di listino del serramento e opzioni da mettere come voci separate (prezzo diverso da zero)."""
    voci = [o for o in cfg.opzioni if o.prezzo != 0 and o.opzione_codice and not _nel_serramento(o)]
    totale = cfg.prezzo_unitario_listino or Decimal("0")
    return totale - sum((o.prezzo for o in voci), Decimal("0")), voci


def _nell_articolo(o) -> bool:
    """Dal 19/12/2026 restano nella riga dell'articolo solo forma, tipologia e uso, le misure e gli sconti."""
    return o.prezzo < 0 or o.opzione_codice in OPZIONI_SERRAMENTO or o.passo == "misure"


TRASPORTO = "TOM_TRASPORTO"  # voce tolta dai preventivi: è nelle ore di cantiere (Mattia, 29/12/2026)


def e_trasporto(voce: str | None) -> bool:
    return (voce or "").partition(":")[0] == TRASPORTO


def voci_scelte(cfg: ConfigurazionePrezzata) -> list[tuple[str, object]]:
    """Varianti scelte da mettere come voci, con la loro chiave: il codice dell'opzione, oppure codice:valore se
    nella stessa opzione sono scelti più valori (es. vetro e valvola altimetrica)."""
    scelte = [o for o in cfg.opzioni if o.opzione_codice and not _nell_articolo(o)]
    quante: dict[str, int] = {}
    for o in scelte:
        quante[o.opzione_codice] = quante.get(o.opzione_codice, 0) + 1
    return [
        (o.opzione_codice if quante[o.opzione_codice] == 1 else f"{o.opzione_codice}:{o.valore_codice}", o)
        for o in scelte
    ]


NOMI_ANTE = {
    "fissa": "Fissa", "fissa_telaio": "Fissa nel telaio", "battente": "Battente", "battente_esterna": "Porta a spingere",
    "ribalta": "A ribalta", "anta_ribalta": "Anta-ribalta", "scorrevole": "Scorrevole",
    "alzante_scorrevole": "Alzante scorrevole", "traslante": "Traslante",
}
SCORREVOLI = {"scorrevole", "alzante_scorrevole", "traslante"}


def testo_anta(numero: int, anta) -> str:
    apertura = str(getattr(anta.apertura, "value", anta.apertura))
    testo = NOMI_ANTE.get(apertura, apertura.replace("_", " ").capitalize())
    if anta.lato:
        lato = str(getattr(anta.lato, "value", anta.lato))
        testo += f", verso {lato}" if apertura in SCORREVOLI else f", cerniere a {lato}"
    return f"Anta {numero}: {testo}"


def ripartisci_articolo(cfg: ConfigurazionePrezzata) -> tuple[Decimal, list[tuple[str, object]]]:
    """Prezzo unitario dell'articolo e varianti come voci (19/12/2026); il totale resta il listino del Configuratore."""
    voci = voci_scelte(cfg)
    totale = cfg.prezzo_unitario_listino or Decimal("0")
    return totale - sum((o.prezzo for _, o in voci), Decimal("0")), voci


def ha_posa(cfg: ConfigurazionePrezzata) -> bool:
    """Montaggio in cantiere: sempre, tranne quando è scelto "solo fornitura" (Mattia, 12/12/2026)."""
    return _scelta(cfg, POSA) not in SENZA_POSA


RIMOZIONE = Decimal("1.5")  # ore cantiere per togliere il vecchio serramento, sulla voce Posa


def _tipologia(cfg: ConfigurazionePrezzata) -> str | int:
    if cfg.ante:
        if all(a.apertura.value == "fissa" for a in cfg.ante):
            return "fisso"
        return min(len(cfg.ante), 4)
    tipologia = _scelta(cfg, "TIPOLOGIA") or ""
    if tipologia == "FISSO":
        return "fisso"
    if tipologia.startswith("ANTE_") and tipologia[5:].isdigit():
        return min(int(tipologia[5:]), 4)
    return 1


def ore_serramento(cfg: ConfigurazionePrezzata) -> tuple[Decimal, Decimal]:
    """Ore di officina e di cantiere (montaggio del serramento) per pezzo, con coefficienti e correzioni
    (specifica 08, decisioni 17-18). La rimozione del vecchio serramento è a parte, sulla voce Posa."""
    officina, montaggio = ORE_TIPOLOGIA[_tipologia(cfg)]
    c_off, c_mon = COEFFICIENTI.get(cfg.prodotto_codice, (Decimal("1"), Decimal("1")))
    officina, montaggio = officina * c_off, montaggio * c_mon
    if _scelta(cfg, "USO") == "PORTAFINESTRA":
        officina += Decimal("0.5")
        montaggio += Decimal("1.0")
    altezza = cfg.altezza_mm + (cfg.altezza_sopraluce_mm or 0)
    superficie = Decimal(cfg.larghezza_mm * altezza) / Decimal(1_000_000)
    if superficie > Decimal("2.5"):
        officina += Decimal("0.5") * math.ceil(superficie - Decimal("2.5"))
    if cfg.ante:
        officina += Decimal("0.5") * sum(1 for a in cfg.ante if a.apertura.value == "anta_ribalta")
    elif _scelta(cfg, "APERTURA") == "ANTA_RIBALTA":
        officina += Decimal("0.5")
    return officina, montaggio


def _ore_voce(cfg: ConfigurazionePrezzata, voce: str) -> tuple[Decimal, Decimal]:
    officina, montaggio = ore_serramento(cfg)
    if voce in RIGHE_PRODOTTO:  # assemblaggio in officina e montaggio in cantiere (12/12/2026)
        return officina, montaggio if ha_posa(cfg) else Decimal("0")
    if voce == POSA:
        return Decimal("0"), RIMOZIONE if _scelta(cfg, POSA) == "POSA_RIMOZIONE" else Decimal("0")
    if voce in MONTAGGIO_COMPLEMENTI and ha_posa(cfg):
        return Decimal("0"), MONTAGGIO_COMPLEMENTI[voce]
    return Decimal("0"), Decimal("0")


def stima(listino: Decimal, officina: Decimal, montaggio: Decimal) -> dict:
    """Stima di partenza di una voce: costo materiale = listino ÷ 1,32 − manodopera (non sotto zero)."""
    manodopera = (officina + montaggio) * TARIFFA_ORARIA
    materiale = max(Decimal("0"), listino / RICARICO - manodopera)
    return {
        "costo_materiale": euro(materiale),
        "ore_officina": officina.quantize(CENT),
        "ore_montaggio": montaggio.quantize(CENT),
        "costi_stimati": True,
    }


# Articoli del listino Tomellini (.LST): niente ore né costo automatici (Mattia, 22/12/2026). Il costo materiale si
# ricaverebbe togliendo le ore, quindi resta vuoto anche lui; si possono scrivere a mano.
SENZA_STIMA = {"costo_materiale": None, "ore_officina": None, "ore_montaggio": None, "costi_stimati": False}


def importo_montaggio(ore_lavoro: Decimal) -> Decimal:
    """Montaggio in cantiere nel consigliato: ore × tariffa, più 10% di costi generali e 20% di utile."""
    return euro(ore_lavoro * TARIFFA_ORARIA * RICARICO)


def stima_voce(cfg: ConfigurazionePrezzata, voce: str | None, listino: Decimal, dal_listino: bool = False) -> dict:
    """Stima per una riga del gruppo. voce vuota: riga di prima, con tutto il prodotto in una riga sola.
    dal_listino: articolo del listino Tomellini, senza stime."""
    if dal_listino:
        return dict(SENZA_STIMA)
    if voce is None:
        officina, montaggio = ore_serramento(cfg)
        complementi = sum(
            (MONTAGGIO_COMPLEMENTI[o.opzione_codice] for o in cfg.opzioni
             if o.opzione_codice in MONTAGGIO_COMPLEMENTI and o.prezzo != 0),
            Decimal("0"),
        )
        rimozione = RIMOZIONE if _scelta(cfg, POSA) == "POSA_RIMOZIONE" else Decimal("0")
        montaggio = montaggio + complementi + rimozione if ha_posa(cfg) else Decimal("0")
        return stima(listino, officina, montaggio)
    return stima(listino, *_ore_voce(cfg, voce))


def testo_voce(o) -> str:
    """Testo della voce: le varianti del listino Tomellini (codice TOM_) senza il nome del gruppo davanti
    (Mattia, 17/12/2026); le opzioni degli altri prodotti restano "Opzione: valore"."""
    if (o.opzione_codice or "").startswith("TOM_"):
        return o.valore
    return f"{o.opzione}: {o.valore}"


# Articoli del listino Tomellini: stesso ordine delle righe del Configuratore (Allegato P.6, Mattia 18/12/2026):
# profili, vetri, pannelli, colore, poi gli altri gruppi in ordine alfabetico; colore tapparella sotto la
# tapparella; smaltimento in fondo.
PRIMI_TOMELLINI = [
    {"TOM_PROFILI_NEW", "TOM_PROFI_LEGNO_NEW", "TOM_PROFILI_PVC_NEW", "TOM_PROFILI_ACCIAIO", "TOM_PROFILO_REI",
     "TOM_PROFILO_PERSIAN"},
    {"TOM_VETRI"},
    {"TOM_PANNELLI_NEW"},
    {"TOM_TINTA_NEW", "TOM_TINTA_SCURI_NEW"},
]
COLORE_TAPPARELLA = {"COLORE_TAPPARELLA", "COLORE_TAPPARELLA_RAL"}
IN_FONDO = ["TOM_SMALTIMENTO"]


def _ordine_tomellini(o) -> tuple:
    codice = o.opzione_codice or ""
    if codice in IN_FONDO:
        return (len(PRIMI_TOMELLINI) + 1, IN_FONDO.index(codice), "", 0)
    if codice in COLORE_TAPPARELLA:
        return (len(PRIMI_TOMELLINI), 0, "tapparelle in alluminio e pvc", 1)
    gruppo = next((i for i, g in enumerate(PRIMI_TOMELLINI) if codice in g), len(PRIMI_TOMELLINI))
    return (gruppo, 0, (o.opzione or "").lower(), 0)


def voci_prodotto(
    cfg: ConfigurazionePrezzata, descrizione_serramento: str | None, ordine: list[str] | None = None,
    dal_listino: bool = False,
) -> list[DatiRiga]:
    """Righe di un prodotto appena aggiunto: articolo, una riga per anta e una voce per ogni variante scelta, anche
    a 0 € (Mattia, 19/12/2026), nell'ordine del Configuratore. Prezzi scorporati dal listino, stime di costo e ore.
    IVA di partenza 22%.
    """
    base, voci = ripartisci_articolo(cfg)
    voci = [v for v in voci if not e_trasporto(v[0])]
    if any((o.opzione_codice or "").startswith("TOM_") for _, o in voci):
        voci = sorted(voci, key=lambda v: _ordine_tomellini(v[1]))
    elif ordine:  # come nel Configuratore: ordine delle opzioni nel catalogo del prodotto (14/12/2026)
        posizione = {codice: i for i, codice in enumerate(ordine)}
        voci = sorted(voci, key=lambda v: posizione.get(v[1].opzione_codice, len(posizione)))
    comuni = {
        "configurazione_id": cfg.id,
        "unita_misura": cfg.unita_misura,
        "quantita": cfg.quantita,
        "regime_iva": RegimeIva.ORDINARIA_22,
    }
    righe = [DatiRiga(
        tipo=TipoRiga.PRODOTTO_CONFIGURATO, voce=ARTICOLO, codice=cfg.codice, descrizione=descrizione_serramento,
        prezzo_listino=base, prezzo_unitario=base, **comuni, **stima_voce(cfg, ARTICOLO, base, dal_listino),
    )]
    zero = Decimal("0")
    for n, anta in enumerate(cfg.ante, start=1):
        righe.append(DatiRiga(
            tipo=TipoRiga.VOCE_PRODOTTO, voce=f"{PREFISSO_ANTA}{n}", codice=cfg.codice, descrizione=testo_anta(n, anta),
            prezzo_listino=zero, prezzo_unitario=zero, **comuni,
            **(SENZA_STIMA if dal_listino else stima(zero, zero, zero)),
        ))
    for chiave, o in voci:
        righe.append(DatiRiga(
            tipo=TipoRiga.VOCE_PRODOTTO, voce=chiave, codice=cfg.codice,
            descrizione=testo_voce(o), prezzo_listino=o.prezzo, prezzo_unitario=o.prezzo,
            **comuni, **stima_voce(cfg, o.opzione_codice, o.prezzo, dal_listino),
        ))
    return righe


def testo_di(cfg: ConfigurazionePrezzata, voce: str | None) -> str | None:
    """Testo di partenza di una voce del prodotto (vuoto se la voce non c'è più)."""
    if voce and voce.startswith(PREFISSO_ANTA) and voce[len(PREFISSO_ANTA):].isdigit():
        n = int(voce[len(PREFISSO_ANTA):])
        return testo_anta(n, cfg.ante[n - 1]) if 0 < n <= len(cfg.ante) else None
    o = dict(voci_scelte(cfg)).get(voce) or next((o for o in cfg.opzioni if o.opzione_codice == voce), None)
    return testo_voce(o) if o else None


def listino_voce(cfg: ConfigurazionePrezzata, voce: str | None) -> Decimal | None:
    """Listino unitario di una riga del gruppo; None se la voce non è più nella configurazione."""
    if voce is None:
        return cfg.prezzo_unitario_listino
    if voce == SERRAMENTO:  # righe fatte prima del 19/12/2026: il serramento comprende le varianti senza voce
        return ripartisci(cfg)[0]
    base, voci = ripartisci_articolo(cfg)
    if voce == ARTICOLO:
        return base
    if voce.startswith(PREFISSO_ANTA) and voce[len(PREFISSO_ANTA):].isdigit():
        return Decimal("0") if 0 < int(voce[len(PREFISSO_ANTA):]) <= len(cfg.ante) else None
    scelta = dict(voci).get(voce)
    if scelta is not None:
        return scelta.prezzo
    # Voci di prima: chiave = codice dell'opzione con prezzo proprio.
    return next((o.prezzo for o in ripartisci(cfg)[1] if o.opzione_codice == voce), None)
