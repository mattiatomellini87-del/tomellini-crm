"""Prezzo consigliato a serramento intero e ore di cantiere (specifica 03, Allegato P.17)."""

from decimal import Decimal

import pytest

from app.modules.configuratore import consigliato, service
from app.modules.configuratore.tests.test_listino_tomellini import _dati

D = Decimal
FISSE, SCORREVOLI = ["fissa", "fissa_telaio"], ["scorrevole", "alzante_scorrevole", "traslante"]


def _leggi(nome, aperture=(), altezza=1300):
    return consigliato.leggi_serramento(nome, list(aperture), FISSE, SCORREVOLI, altezza)


def _salva(sessione, articolo, quantita=1, larghezza=900, altezza=1300, cambia=None):
    dati = _dati(sessione, articolo, larghezza=larghezza, altezza=altezza, quantita=quantita, cambia=cambia)
    return service.salva_configurazione(sessione, dati).id


def _ore(sessione, *righe):
    return {v.gruppo: (v.ore, v.ore_lavoro) for v in service.ore_cantiere(sessione, list(righe)).voci}


@pytest.mark.parametrize(("nome", "aperture", "altezza", "tipo", "portafinestra"), [
    ("Finestra 1 anta", ["battente"], 1300, "ante_1", False),
    ("Finestra 2 ante", [], 1300, "ante_2", False),
    ("Porta finestra 1 anta", ["battente"], 2600, "ante_1", True),
    ("Serramento legno", ["battente"], 2300, "ante_1", True),
    ("Finestra fissa", ["fissa"], 1300, "fisso", False),
    ("Porta 2 ante", ["battente", "battente"], 2200, "porta_2", False),
    ("Finestra", ["scorrevole", "fissa"], 1300, "scorrevole", False),
])
def test_tipo_del_serramento(nome, aperture, altezza, tipo, portafinestra):
    s = _leggi(nome, aperture, altezza)
    assert (s.tipo, s.portafinestra) == (tipo, portafinestra)


def test_facciata_resta_al_metro_quadro():
    assert _leggi("Facciata continua") is None


def test_ore_di_officina_del_foglio():
    una = _leggi("Finestra 1 anta", ["battente"])
    assert [consigliato.ore_officina(m, una, "")[0] for m in ("alluminio", "legno", "acciaio")] == [D(5), D(16), D(10)]
    assert consigliato.ore_officina("alluminio", una, "") == (D(5), False)
    assert consigliato.ore_officina("pvc", una, "") == (D("4.5"), True)
    # Un'anta fissa accanto a quella apribile aggiunge le ore del fisso.
    assert consigliato.ore_officina("alluminio", _leggi("Finestra", ["battente", "fissa"]), "") == (D(8), True)


@pytest.mark.parametrize(("pezzi", "ore"), [(1, 4), (2, 4), (3, 8), (4, 8), (5, 12)])
def test_scaglioni_del_foglio(pezzi, ore):
    assert consigliato.ore_per_operatore(consigliato.SERRAMENTI, D(pezzi)) == D(ore)


def test_esempio_approvato(sessione):
    """C77K 900 × 1300 a un'anta: 686,73 € + montaggio medio 158,40 €."""
    prezzo = service.anteprima(sessione, _dati(sessione, "SERR 1 ANTA DK TEST", 900, 1300, 1)).prezzo
    profilo = next(v for v in prezzo.voci if v.opzione_codice == "TOM_PROFILI_NEW")
    assert profilo.importo_consigliato == D("686.73") and profilo.ore_officina == D(5)
    assert not profilo.composizione_stimata
    assert profilo.costo_materiale + profilo.manodopera + profilo.costi_generali + profilo.utile == D("686.73")
    m = prezzo.montaggio_medio
    assert (m.ore_lavoro, m.costo, m.prezzo) == (D(4), D("120.00"), D("158.40"))
    # Il prezzo di listino non cambia: 550 €/m² per il minimo di 1,5 m².
    assert profilo.importo == D("825.00")


def test_ore_cantiere_su_tutto_il_preventivo(sessione):
    a, b = _salva(sessione, "SERR 1 ANTA DK TEST"), _salva(sessione, "SERR 1 ANTA DK PVC")
    assert _ore(sessione, (a, D(1)), (b, D(1))) == {"serramenti": (D(4), D(8))}
    assert _ore(sessione, (a, D(2)), (b, D(1))) == {"serramenti": (D(8), D(16))}
    assert service.ore_cantiere(sessione, []).ore_totali == 0


def test_persiana_sul_serramento(sessione):
    c = _salva(sessione, "SERR 1 ANTA DK TEST")
    persiana = next(o for o in service.get_prodotto(sessione, service.get_configurazione(sessione, c).prodotto_id).opzioni
                    if o.codice == "TOM_PERSIANE_NEW").valori[0]
    famiglie = service._famiglie_cantiere(
        "TOM_SERRAMENTI", "Finestra", [("TOM_PERSIANE_NEW", persiana.codice, persiana.nome), ("TOM_VETRI", "X", "Vetro")])
    assert [f.codice for f in famiglie] == ["serramenti", "scuri"]
    assert service._famiglie_cantiere("TOM_SERRAMENTI", "Finestra", [("POSA", "SOLO_FORNITURA", "Solo fornitura")]) == []
