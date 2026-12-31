"""Calcoli di importi, IVA e sconti (funzioni pure, senza database)."""

from decimal import Decimal as D

import pytest

from app.modules.preventivi import calcoli
from app.modules.preventivi.schemas import RegimeIva, TipoRiga


def r(prezzo, regime=RegimeIva.ORDINARIA_22, **altro):
    return calcoli.RigaDaCalcolare(
        tipo=altro.pop("tipo", TipoRiga.LIBERA), prezzo_unitario=D(str(prezzo)), regime_iva=regime, **altro
    )


def test_iva_22_e_10_separate():
    ris = calcoli.calcola([r(1000), r(500, RegimeIva.RIDOTTA_10)])
    assert ris.totale_imponibile == D("1500.00")
    assert ris.totale_iva == D("270.00")
    assert ris.totale == D("1770.00")
    assert [v["aliquota"] for v in ris.riepilogo_iva] == [D("22"), D("10")]


def test_iva_mista_bene_significativo():
    # Serramenti 6000 (bene significativo) + posa 2000: 4000 al 10% e 4000 al 22%.
    ris = calcoli.calcola([
        r(6000, RegimeIva.MISTA_10_22, bene_significativo=True, valore_bene_significativo=D("6000")),
        r(2000, RegimeIva.MISTA_10_22),
    ])
    voci = {v["aliquota"]: v["imponibile"] for v in ris.riepilogo_iva}
    assert voci == {D("22"): D("4000.00"), D("10"): D("4000.00")}
    assert ris.totale == D("9280.00")


def test_iva_mista_bene_sotto_la_meta_tutto_al_10():
    ris = calcoli.calcola([
        r(3000, RegimeIva.MISTA_10_22, bene_significativo=True, valore_bene_significativo=D("3000")),
        r(5000, RegimeIva.MISTA_10_22),
    ])
    assert ris.riepilogo_iva == [{"aliquota": D("10"), "imponibile": D("8000.00"), "imposta": D("800.00")}]


def test_sconto_sul_totale_e_riga_di_sconto():
    ris = calcoli.calcola([r(1000), r(100, tipo=TipoRiga.SCONTO)], D("10"))
    assert ris.totale_imponibile == D("810.00")


def test_titoli_e_testi_senza_importo():
    ris = calcoli.calcola([calcoli.RigaDaCalcolare(tipo=TipoRiga.SEZIONE), r(100)])
    assert ris.righe[0].totale is None
    assert ris.totale_imponibile == D("100.00")


def test_sconti_che_superano_le_righe():
    with pytest.raises(calcoli.ErroreCalcolo):
        calcoli.calcola([r(100), r(200, tipo=TipoRiga.SCONTO)])


def test_limite_sconto_20():
    assert calcoli.sconti_oltre_il_limite([r(100, sconto_percentuale=D("20"))], None) == []
    assert calcoli.sconti_oltre_il_limite([r(100, sconto_percentuale=D("21"))], None)
    assert calcoli.sconti_oltre_il_limite([r(100)], D("25"))
    # Prezzo ritoccato rispetto al listino + sconto di riga: 85 scontato 10% su listino 100 = 23,5%.
    righe = [r(85, quantita=D("2"), prezzo_listino=D("100"), sconto_percentuale=D("10"))]
    assert any("23.5" in p for p in calcoli.sconti_oltre_il_limite(righe, None))
