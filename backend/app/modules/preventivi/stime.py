"""Voci separate, stime di costo e ore, conti di ogni riga (specifica 04, §4.2-quater, 10/12/2026).

Funzioni pure, senza database: ricevono la configurazione prezzata del Configuratore o i numeri della riga.
I tempi di riferimento sono quelli approvati in specifica 08 (decisioni 17 e 18), copiati qui perché Preventivi
non legge le tabelle di Agenti IA. Tariffa e percentuali sono quelle decise il 03/12/2026.
"""

import math
from decimal import ROUND_HALF_UP, Decimal

from app.modules.configuratore.schemas import ConfigurazionePrezzata
from app.modules.preventivi.schemas import ContiRiga, DatiRiga, RegimeIva, TipoRiga

CENT = Decimal("0.01")
TARIFFA_ORARIA = Decimal("35")
COSTI_GENERALI = Decimal("0.10")
UTILE = Decimal("0.20")
# Prezzo = costo diretto × 1,10 × 1,20: il costo diretto stimato è il listino ÷ 1,32.
RICARICO = (1 + COSTI_GENERALI) * (1 + UTILE)

SERRAMENTO = "SERRAMENTO"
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


def ha_posa(cfg: ConfigurazionePrezzata) -> bool:
    valore = _scelta(cfg, POSA)
    return valore is not None and valore not in SENZA_POSA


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
    """Ore di officina e di montaggio per pezzo, con coefficienti e correzioni (specifica 08, decisioni 17-18)."""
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
    if _scelta(cfg, POSA) == "POSA_RIMOZIONE":
        montaggio += Decimal("1.5")
    return officina, montaggio


def _ore_voce(cfg: ConfigurazionePrezzata, voce: str) -> tuple[Decimal, Decimal]:
    officina, montaggio = ore_serramento(cfg)
    if voce == SERRAMENTO:
        return officina, Decimal("0")
    if voce == POSA:
        return Decimal("0"), montaggio
    if voce in MONTAGGIO_COMPLEMENTI and ha_posa(cfg):
        return Decimal("0"), MONTAGGIO_COMPLEMENTI[voce]
    return Decimal("0"), Decimal("0")


def stima(listino: Decimal, officina: Decimal, montaggio: Decimal) -> dict:
    """Costo materiale stimato all'indietro dal listino: al prezzo di listino il margine è il 20%."""
    manodopera = (officina + montaggio) * TARIFFA_ORARIA
    materiale = max(Decimal("0"), listino / RICARICO - manodopera)
    return {
        "costo_materiale": euro(materiale),
        "ore_officina": officina.quantize(CENT),
        "ore_montaggio": montaggio.quantize(CENT),
        "costi_stimati": True,
    }


def stima_voce(cfg: ConfigurazionePrezzata, voce: str | None, listino: Decimal) -> dict:
    """Stima per una riga del gruppo. voce vuota: riga di prima, con tutto il prodotto in una riga sola."""
    if voce is None:
        officina, montaggio = ore_serramento(cfg)
        complementi = sum(
            (MONTAGGIO_COMPLEMENTI[o.opzione_codice] for o in cfg.opzioni
             if o.opzione_codice in MONTAGGIO_COMPLEMENTI and o.prezzo != 0),
            Decimal("0"),
        )
        montaggio = montaggio + complementi if ha_posa(cfg) else Decimal("0")
        return stima(listino, officina, montaggio)
    return stima(listino, *_ore_voce(cfg, voce))


def voci_prodotto(cfg: ConfigurazionePrezzata, descrizione_serramento: str | None) -> list[DatiRiga]:
    """Righe di un prodotto appena aggiunto: serramento più una voce per ogni opzione con prezzo proprio.

    Prezzi scorporati dal listino del Configuratore e stime di costo e ore. IVA di partenza 22%.
    """
    base, opzioni = ripartisci(cfg)
    comuni = {
        "configurazione_id": cfg.id,
        "unita_misura": cfg.unita_misura,
        "quantita": cfg.quantita,
        "regime_iva": RegimeIva.ORDINARIA_22,
    }
    righe = [DatiRiga(
        tipo=TipoRiga.PRODOTTO_CONFIGURATO, voce=SERRAMENTO, codice=cfg.codice, descrizione=descrizione_serramento,
        prezzo_listino=base, prezzo_unitario=base, **comuni, **stima_voce(cfg, SERRAMENTO, base),
    )]
    for o in opzioni:
        righe.append(DatiRiga(
            tipo=TipoRiga.VOCE_PRODOTTO, voce=o.opzione_codice, codice=cfg.codice,
            descrizione=f"{o.opzione}: {o.valore}", prezzo_listino=o.prezzo, prezzo_unitario=o.prezzo,
            **comuni, **stima_voce(cfg, o.opzione_codice, o.prezzo),
        ))
    return righe


def listino_voce(cfg: ConfigurazionePrezzata, voce: str | None) -> Decimal | None:
    """Listino unitario di una riga del gruppo; None se la voce non è più nella configurazione."""
    if voce is None:
        return cfg.prezzo_unitario_listino
    base, opzioni = ripartisci(cfg)
    if voce == SERRAMENTO:
        return base
    return next((o.prezzo for o in opzioni if o.opzione_codice == voce), None)


def conti(
    costo_materiale: Decimal | None,
    ore_officina: Decimal | None,
    ore_montaggio: Decimal | None,
    prezzo_unitario: Decimal | None,
    sconto_percentuale: Decimal | None,
) -> ContiRiga | None:
    """Conti per unità: manodopera, generali 10%, utile 20%, prezzo calcolato e margine sul prezzo applicato."""
    if costo_materiale is None and ore_officina is None and ore_montaggio is None:
        return None
    manodopera = euro(((ore_officina or 0) + (ore_montaggio or 0)) * TARIFFA_ORARIA)
    diretto = euro((costo_materiale or 0) + manodopera)
    generali = euro(diretto * COSTI_GENERALI)
    totale = diretto + generali
    utile = euro(totale * UTILE)
    margine = percentuale = None
    if prezzo_unitario is not None:
        netto = prezzo_unitario * (100 - (sconto_percentuale or Decimal("0"))) / 100
        margine = euro(netto - totale)
        percentuale = euro(margine / totale * 100) if totale else None
    return ContiRiga(
        manodopera=manodopera,
        costo_diretto=diretto,
        costi_generali=generali,
        costo_totale=totale,
        utile=utile,
        prezzo_calcolato=totale + utile,
        margine=margine,
        margine_percentuale=percentuale,
        # Un centesimo di tolleranza: le stime al prezzo di listino danno il 20% esatto, salvo arrotondamenti.
        sotto_utile=margine is not None and margine < euro(totale * UTILE) - CENT,
    )
