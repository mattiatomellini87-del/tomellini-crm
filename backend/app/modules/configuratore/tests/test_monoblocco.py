"""Monoblocco con cassonetto Alpac e posa Alpac a scelta (specifica 03, Allegato L)."""

from decimal import Decimal

from app.modules.configuratore import service
from app.modules.configuratore.schemas import Gravita
from app.modules.configuratore.tests.test_materiali import BASE, _dati, _prodotto

SCELTE = {**BASE, "FINITURA": ["VERNICIATO"], "TAPPARELLA": ["SERA_PVC"]}


def _prezzo(sessione, prodotto_id, scelte, **misure):
    return service.calcola_prezzo(sessione, _dati(prodotto_id, scelte, **misure))


def _problemi(sessione, prodotto_id, scelte, **misure):
    esito = service.valida_configurazione(sessione, _dati(prodotto_id, scelte, **misure))
    return {p.messaggio: p.gravita for p in esito.problemi}


def test_opzioni(sessione):
    for codice in ("ALU-C77K", "PVC-VEKA76", "LEG-78", "ACC-EBE85"):
        opzioni = {o.codice: o for o in service.get_prodotto(sessione, _prodotto(sessione, codice).id).opzioni}
        assert "MONOBLOCCO" in {v.codice for v in opzioni["CASSONETTO"].valori}
        assert {v.codice for v in opzioni["POSA_MONOBLOCCO"].valori} == {"NOSTRA", "ALPAC"}


def test_prezzo_senza_tapparella_e_senza_percentuali(sessione, c77k):
    senza = _prezzo(sessione, c77k, SCELTE)
    con = _prezzo(sessione, c77k, {**SCELTE, "CASSONETTO": ["MONOBLOCCO"], "POSA_MONOBLOCCO": ["NOSTRA"]})
    assert con.listino_codice == "LIS-2027-06"
    # 402 € + 156 €/m × 1,2 m = 589,20 € (Allegato M); la tapparella resta nella sua voce
    assert con.prezzo_unitario - senza.prezzo_unitario == Decimal("589.20")
    alpac = _prezzo(sessione, c77k, {**SCELTE, "CASSONETTO": ["MONOBLOCCO"], "POSA_MONOBLOCCO": ["ALPAC"]})
    assert alpac.prezzo_unitario - con.prezzo_unitario == Decimal("271.00")
    stretto = _prezzo(sessione, c77k, {**SCELTE, "CASSONETTO": ["MONOBLOCCO"]}, larghezza=600, altezza=800)
    stretto_senza = _prezzo(sessione, c77k, SCELTE, larghezza=600, altezza=800)
    assert stretto.prezzo_unitario - stretto_senza.prezzo_unitario == Decimal("558.00")  # minimo 1 m


def test_regole(sessione, c77k):
    senza_tapparella = {**BASE, "FINITURA": ["VERNICIATO"], "CASSONETTO": ["MONOBLOCCO"]}
    messaggi = _problemi(sessione, c77k, senza_tapparella)
    assert messaggi["Il monoblocco con cassonetto si sceglie solo con la tapparella"] == Gravita.BLOCCA
    messaggi = _problemi(sessione, c77k, {**SCELTE, "CASSONETTO": ["LEGNO"], "POSA_MONOBLOCCO": ["ALPAC"]})
    assert messaggi["La posa Alpac si sceglie solo con il monoblocco"] == Gravita.BLOCCA
    alto = "Monoblocco oltre 1.600 mm di altezza: prezzo da verificare con Alpac"
    assert _problemi(sessione, c77k, {**SCELTE, "CASSONETTO": ["MONOBLOCCO"]}, altezza=2200)[alto] == Gravita.AVVISO
    assert alto not in _problemi(sessione, c77k, {**SCELTE, "CASSONETTO": ["MONOBLOCCO"]}, altezza=1500)


def test_disegno_grigio_intonaco(sessione, c77k):
    svg = service.anteprima(sessione, _dati(c77k, {**SCELTE, "CASSONETTO": ["MONOBLOCCO"]})).disegno_esterno
    assert "#D9D6CF" in svg
