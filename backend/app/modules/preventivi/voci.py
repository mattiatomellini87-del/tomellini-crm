"""Voci separate di un prodotto del Configuratore, con i prezzi scorporati (specifica 04, §4.2-quater, 10/12/2026).

Funzioni pure, senza database: ricevono la configurazione prezzata del Configuratore.
Costi, ore e margini sono stati tolti dai preventivi il 10/12/2026 su richiesta di Mattia.
"""

from decimal import Decimal

from app.modules.configuratore.schemas import ConfigurazionePrezzata
from app.modules.preventivi.schemas import DatiRiga, RegimeIva, TipoRiga

SERRAMENTO = "SERRAMENTO"
# Opzioni che fanno il serramento (forma e misure): il loro prezzo resta nella riga del serramento.
PASSI_SERRAMENTO = {"prodotto", "misure"}
OPZIONI_SERRAMENTO = {"TIPOLOGIA", "USO", "FORMA"}


def _nel_serramento(o) -> bool:
    return o.prezzo < 0 or o.opzione_codice in OPZIONI_SERRAMENTO or (o.passo or "prodotto") in PASSI_SERRAMENTO


def ripartisci(cfg: ConfigurazionePrezzata) -> tuple[Decimal, list]:
    """Prezzo unitario di listino del serramento e opzioni da mettere come voci separate (prezzo diverso da zero)."""
    voci = [o for o in cfg.opzioni if o.prezzo != 0 and o.opzione_codice and not _nel_serramento(o)]
    totale = cfg.prezzo_unitario_listino or Decimal("0")
    return totale - sum((o.prezzo for o in voci), Decimal("0")), voci


def voci_prodotto(cfg: ConfigurazionePrezzata, descrizione_serramento: str | None) -> list[DatiRiga]:
    """Righe di un prodotto appena aggiunto: serramento più una voce per ogni opzione con prezzo proprio.

    Prezzi scorporati dal listino del Configuratore. IVA di partenza 22%.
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
        prezzo_listino=base, prezzo_unitario=base, **comuni,
    )]
    for o in opzioni:
        righe.append(DatiRiga(
            tipo=TipoRiga.VOCE_PRODOTTO, voce=o.opzione_codice, codice=cfg.codice,
            descrizione=f"{o.opzione}: {o.valore}", prezzo_listino=o.prezzo, prezzo_unitario=o.prezzo,
            **comuni,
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
