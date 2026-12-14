"""Maniglia predefinita del C77K e maggiorazioni mostrate accanto alle scelte (Mattia, 12/12/2026)."""

from decimal import Decimal

from app.modules.configuratore import prezzi, service


def _opzione(prodotto, codice):
    return next(o for o in prodotto.opzioni if o.codice == codice)


def test_maniglia_predefinita_novae(sessione, c77k):
    maniglia = _opzione(service.get_prodotto(sessione, c77k), "MANIGLIA")
    predefinita = next(v for v in maniglia.valori if v.id == maniglia.predefinito_id)
    assert predefinita.codice == "NOVAE"


def test_maggiorazioni_accanto_alle_scelte(sessione, c77k):
    prodotto = service.get_prodotto(sessione, c77k)
    valori = {(o.codice, v.codice): v.maggiorazione for o in prodotto.opzioni for v in o.valori}
    assert valori[("MANIGLIA", "NOVAE")] == "+42 € a pezzo"
    assert valori[("MANIGLIA", "STANDARD")] is None
    assert valori[("CERNIERE", "SCOMPARSA")] == "+72 € ad anta"
    assert valori[("FINITURA", "ANODIZZATO")] == "+5%"
    assert valori[("POSA", "POSA")] == "+53,04 €/m²"


def test_testo_maggiorazione():
    def riga(tipo, importo):
        return prezzi.RigaPrezzo(valore_id=None, tipo=tipo, importo=Decimal(importo))

    assert prezzi.testo_maggiorazione([riga("mq", "-30")]) == "−30 €/m²"
    assert prezzi.testo_maggiorazione([riga("pezzo", "0")]) is None
    assert prezzi.testo_maggiorazione([riga("tabella", "100"), riga("tabella", "120")]) == "prezzo a tabella"


def test_maggiorazione_cassonetto():
    riga = prezzi.RigaPrezzo(valore_id=None, tipo="ml_larghezza", importo=Decimal("100"))
    assert prezzi.testo_maggiorazione([riga]) == "+100 € al metro di larghezza"
