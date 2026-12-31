"""Prezzi del listino LIS-2027-01 (Allegato B)."""

from decimal import Decimal

from app.modules.configuratore import service


def test_esempio_allegato_b(sessione, dati):
    # 2 ante 1.200 × 1.400, anta-ribalta, posa con rimozione: 1,68 m² × (681 + 36 + 69,64) = 1.321,56 €
    # (Allegato M: +20% sui prezzi, posa invariata; Allegato N: vetro base 3+3 / 3+3, +57 €/m²).
    prezzo = service.calcola_prezzo(
        sessione, dati(scelte={"APERTURA": ["ANTA_RIBALTA"], "POSA": ["POSA_RIMOZIONE"]})
    )
    assert prezzo.listino_codice == "LIS-2027-06"  # dal 14/12/2026, +20% (Allegato M)
    assert prezzo.superficie_fatturata_mq == Decimal("1.680")
    assert prezzo.prezzo_unitario == Decimal("1321.56")
    assert prezzo.prezzo_totale == Decimal("1321.56")


def test_superficie_minima(sessione, dati):
    # 600 × 600 = 0,36 m², si fattura il minimo di 1,5 m².
    prezzo = service.calcola_prezzo(sessione, dati(larghezza=600, altezza=600, scelte={"TIPOLOGIA": ["ANTE_1"]}))
    assert prezzo.superficie_fatturata_mq == Decimal("1.5")
    assert prezzo.prezzo_unitario == Decimal("1057.50")


def test_percentuale_solo_sulla_fornitura(sessione, dati):
    # Anodizzato +5% su 1.144,08 € di fornitura; la posa (89,11 €) non entra nella percentuale.
    prezzo = service.calcola_prezzo(sessione, dati(scelte={"FINITURA": ["ANODIZZATO"], "POSA": ["POSA"]}))
    importi = {v.descrizione: v.importo for v in prezzo.voci}
    assert importi["Finitura: Anodizzato monocolore"] == Decimal("57.20")
    assert importi["Posa: Fornitura e posa"] == Decimal("89.11")
    assert prezzo.prezzo_unitario == Decimal("1290.39")


def test_importi_per_anta_e_a_pezzo_e_quantita(sessione, dati):
    # Cerniere a scomparsa 72 € × 2 ante, maniglia NOVAE 42 € a pezzo, 3 finestre (Allegato M).
    prezzo = service.calcola_prezzo(
        sessione, dati(scelte={"CERNIERE": ["SCOMPARSA"], "MANIGLIA": ["NOVAE"]}, quantita=3)
    )
    assert prezzo.prezzo_unitario == Decimal("1144.08") + Decimal("144.00") + Decimal("42.00")
    assert prezzo.prezzo_totale == Decimal("3990.24")


def test_anteprima_ha_descrizione(sessione, dati):
    a = service.anteprima(sessione, dati())
    assert "2 ante" in a.descrizione
    assert "L 1.200 × H 1.400 mm" in a.descrizione
    assert a.prezzo.prezzo_unitario == Decimal("1144.08")
