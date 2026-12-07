"""Testo essenziale dei prodotti del Configuratore (funzione pura)."""

from app.modules.preventivi.descrizioni import essenziale


def _opz(codice, valore):
    return {"opzione_codice": codice, "valore": valore}


def test_ante_cerniere_colori_e_vetro():
    snapshot = {
        "prodotto_nome": "Finestra",
        "larghezza_mm": 1800, "altezza_mm": 2400, "altezza_sopraluce_mm": 500,
        "ante": [{"apertura": "anta_ribalta"}, {"apertura": "battente"}],
        "opzioni": [
            _opz("CERNIERE", "A scomparsa"), _opz("COLORE_INTERNO", "Bianco RAL 9010"),
            _opz("COLORE_ESTERNO", "Altro RAL"), _opz("COLORE_ALTRO", "7016"),
            _opz("VETRO", "Triplo vetro"), _opz("SPESSORE_VETRO", "48"), _opz("MANIGLIA", "Standard"),
        ],
    }
    assert essenziale(snapshot) == (
        "Finestra\nL 1.800 × H 2.400 mm + sopraluce H 500 mm · 2 ante anta-ribalta, battente · "
        "Cerniere: A scomparsa · Colore: interno Bianco RAL 9010, esterno Altro RAL 7016 · Vetro: Triplo vetro (48 mm)"
    )


def test_stesso_colore_e_copia_assente():
    snapshot = {"prodotto_nome": "Finestra", "ante": [{"apertura": "fissa"}],
                "opzioni": [_opz("COLORE_INTERNO", "Bianco"), _opz("COLORE_ESTERNO", "Bianco")]}
    assert essenziale(snapshot) == "Finestra\n1 anta fissa · Colore: Bianco"
    assert essenziale(None) is None
