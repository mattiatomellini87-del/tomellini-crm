"""Testo essenziale dei prodotti del Configuratore (specifica 04, decisione 07/12/2026).

Dalla copia della configurazione salvata nella riga ricava due righe brevi:
prodotto, poi misure · ante e apertura · cerniere · colore · vetro.
La descrizione completa resta nella riga e nella copia: qui si sceglie solo cosa mostrare.
"""

NOMI_APERTURE = {"fissa": "fissa", "battente": "battente", "ribalta": "a ribalta", "anta_ribalta": "anta-ribalta"}
COLORI_INTERNI = ("COLORE_INTERNO", "COLORE_INT")
COLORI_ESTERNI = ("COLORE_ESTERNO", "COLORE_EST")


def _mm(valore: int) -> str:
    return f"{valore:,}".replace(",", ".")


def _valori(snapshot: dict, *codici: str) -> list[str]:
    return [
        str(o["valore"]) for o in snapshot.get("opzioni") or []
        if o.get("opzione_codice") in codici and o.get("valore") not in (None, "")
    ]


def _ante(snapshot: dict) -> str | None:
    ante = snapshot.get("ante") or []
    if ante:
        nomi = [NOMI_APERTURE.get(a.get("apertura"), str(a.get("apertura"))) for a in ante]
        if len(set(nomi)) == 1:
            dettaglio = nomi[0]
        else:
            dettaglio = ", ".join(nomi)
        return f"{len(ante)} {'anta' if len(ante) == 1 else 'ante'} {dettaglio}"
    parti = _valori(snapshot, "TIPOLOGIA") + [v.lower() for v in _valori(snapshot, "APERTURA")]
    return " ".join(parti) or None


def _colore(snapshot: dict) -> str | None:
    altro = _valori(snapshot, "COLORE_ALTRO")
    interno = _valori(snapshot, *COLORI_INTERNI)
    esterno = _valori(snapshot, *COLORI_ESTERNI)
    if altro:
        interno = [f"{v} {altro[0]}" if "altro" in v.lower() else v for v in interno]
        esterno = [f"{v} {altro[0]}" if "altro" in v.lower() else v for v in esterno]
    if interno and esterno and interno != esterno:
        return f"Colore: interno {', '.join(interno)}, esterno {', '.join(esterno)}"
    if interno or esterno:
        return f"Colore: {', '.join(interno or esterno)}"
    return None


def _vetro(snapshot: dict) -> str | None:
    vetro = _valori(snapshot, "VETRO")
    if not vetro:
        return None
    spessore = _valori(snapshot, "SPESSORE_VETRO")
    return f"Vetro: {vetro[0]}" + (f" ({spessore[0]} mm)" if spessore else "")


def essenziale(snapshot: dict | None) -> str | None:
    """Due righe con le informazioni essenziali del prodotto, o None se la copia non c'è."""
    if not snapshot:
        return None
    misure = None
    if snapshot.get("larghezza_mm") and snapshot.get("altezza_mm"):
        misure = f"L {_mm(snapshot['larghezza_mm'])} × H {_mm(snapshot['altezza_mm'])} mm"
        if snapshot.get("altezza_sopraluce_mm"):
            misure += f" + sopraluce H {_mm(snapshot['altezza_sopraluce_mm'])} mm"
    cerniere = _valori(snapshot, "CERNIERE")
    dettagli = [
        misure,
        _ante(snapshot),
        f"Cerniere: {cerniere[0]}" if cerniere else None,
        _colore(snapshot),
        _vetro(snapshot),
    ]
    righe = [snapshot.get("prodotto_nome") or "", " · ".join(d for d in dettagli if d)]
    return "\n".join(r for r in righe if r) or None
