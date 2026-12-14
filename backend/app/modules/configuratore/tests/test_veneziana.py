"""Veneziana interna 25 mm e prezzi delle tapparelle da fattura (specifica 03, Allegato K)."""

from decimal import Decimal

from app.modules.configuratore import service
from app.modules.configuratore.schemas import Gravita
from app.modules.configuratore.tests.test_materiali import BASE, _dati, _prodotto

SCELTE = {**BASE, "FINITURA": ["VERNICIATO"]}


def _prezzo(sessione, prodotto_id, scelte, **misure):
    return service.calcola_prezzo(sessione, _dati(prodotto_id, scelte, **misure))


def test_veneziana_negli_accessori(sessione):
    for codice in ("ALU-C77K", "PVC-VEKA76", "LEG-78", "ACC-EBE85"):
        prodotto = service.get_prodotto(sessione, _prodotto(sessione, codice).id)
        accessori = {o.codice: o for o in prodotto.opzioni}["ACCESSORI"]
        veneziana = next(v for v in accessori.valori if v.codice == "VENEZIANA_25")
        assert veneziana.nome == "Tenda alla veneziana interna 25 mm"
        assert veneziana.maggiorazione == "+45 €/m²"


def test_prezzo_veneziana_come_complemento(sessione, c77k):
    senza = _prezzo(sessione, c77k, SCELTE)
    con = _prezzo(sessione, c77k, {**SCELTE, "ACCESSORI": ["VENEZIANA_25"]})
    assert con.listino_codice == "LIS-2027-05"
    # 45 €/m² × 1,68 m², senza le percentuali della finestra (verniciato)
    assert con.prezzo_unitario - senza.prezzo_unitario == Decimal("75.60")
    piccola_senza = _prezzo(sessione, c77k, SCELTE, larghezza=600, altezza=800)
    piccola = _prezzo(sessione, c77k, {**SCELTE, "ACCESSORI": ["VENEZIANA_25"]}, larghezza=600, altezza=800)
    assert piccola.prezzo_unitario - piccola_senza.prezzo_unitario == Decimal("45.00")  # minimo 1 m²


def test_rinforzo_pvc_oltre_1500(sessione, c77k):
    stretta = {**SCELTE}
    senza = _prezzo(sessione, c77k, stretta, larghezza=1500)
    con = _prezzo(sessione, c77k, {**stretta, "TAPPARELLA": ["SERA_PVC"]}, larghezza=1500)
    assert con.prezzo_unitario - senza.prezzo_unitario == Decimal("92.40")  # 44 × 2,1 m², niente rinforzo
    senza = _prezzo(sessione, c77k, stretta, larghezza=1600)
    con = _prezzo(sessione, c77k, {**stretta, "TAPPARELLA": ["SERA_PVC"]}, larghezza=1600)
    assert con.prezzo_unitario - senza.prezzo_unitario == Decimal("112.00")  # (44 + 6) × 2,24 m²
    assert any("rinforzo oltre 1.500 mm" in v.calcolo for v in con.voci)
    alluminio = _prezzo(sessione, c77k, {**stretta, "TAPPARELLA": ["SERA_ALLUMINIO"]}, larghezza=1600)
    assert alluminio.prezzo_unitario - senza.prezzo_unitario == Decimal("118.72")  # 53 × 2,24 m²
    tapparella = {o.codice: o for o in service.get_prodotto(sessione, c77k).opzioni}["TAPPARELLA"]
    pvc = next(v for v in tapparella.valori if v.codice == "SERA_PVC")
    assert pvc.maggiorazione == "+44 €/m² + +6 €/m² oltre 1.500 mm di larghezza"


def test_veneziana_solo_rettangolare(sessione, c77k):
    esito = service.valida_configurazione(
        sessione, _dati(c77k, {**SCELTE, "FORMA": ["ARCO_TUTTO_SESTO"], "ACCESSORI": ["VENEZIANA_25"]}))
    messaggi = {p.messaggio: p.gravita for p in esito.problemi}
    assert messaggi["La tenda alla veneziana si monta solo sulle finestre rettangolari"] == Gravita.BLOCCA


def test_disegno_veneziana_solo_interno(sessione, c77k):
    dati = _dati(c77k, {**SCELTE, "ACCESSORI": ["VENEZIANA_25"]})
    lamelle = 'stroke-width="3" stroke-opacity="0.6"'
    assert lamelle in service.anteprima(sessione, dati).disegno_interno
    assert lamelle not in service.anteprima(sessione, dati).disegno_esterno
    assert lamelle not in service.anteprima(sessione, _dati(c77k, SCELTE)).disegno_interno
