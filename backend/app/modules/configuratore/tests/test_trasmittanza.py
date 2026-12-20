"""Trasmittanza termica Uw dei serramenti (specifica 03, Allegato AA)."""

from decimal import Decimal

from app.modules.configuratore import service, trasmittanza
from app.modules.configuratore.schemas import Anta
from app.modules.configuratore.tests.test_aperture_disegno import _tom

# Nodi del C77K dal catalogo AluK (come nella migrazione 0031).
C77K = {
    "telaio": {"uf": 1.38, "mm": 95}, "centrale": {"uf": 1.38, "mm": 152}, "fisso": {"uf": 1.29, "mm": 53},
    "traverso": {"uf": 1.37, "mm": 82}, "psi_doppio": 0.035, "psi_triplo": 0.031,
}


def _uw(ante, larghezza, altezza, ug, triplo=False, sopraluce=None):
    celle = trasmittanza.celle_serramento(ante, larghezza, altezza, sopraluce)
    return trasmittanza.calcola_uw(celle, C77K, ug, triplo).uw


def test_finestre_campione_aluk():
    # Catalogo AluK C77K pag. 1.37: L 1230 × H 1480 a 1 anta, Uw 1,19 (doppio) e 0,88 (triplo).
    assert _uw([(1230, False, 0)], 1230, 1480, 1.0) == Decimal("1.19")
    assert _uw([(1230, False, 0)], 1230, 1480, 0.6, triplo=True) == Decimal("0.88")
    # L 1540 × H 1480 a 2 ante: AluK 1,23 e 0,94 (il nodo centrale del catalogo cambia di poco).
    assert _uw([(770, False, 0), (770, False, 0)], 1540, 1480, 1.0) == Decimal("1.24")
    assert _uw([(770, False, 0), (770, False, 0)], 1540, 1480, 0.6, triplo=True) == Decimal("0.95")


def test_fisso_sopraluce_e_traversi():
    apribile = _uw([(1230, False, 0)], 1230, 1480, 1.0)
    assert _uw([(1230, True, 0)], 1230, 1480, 1.0) < apribile  # telaio fisso più stretto: più vetro
    assert _uw([(1230, False, 1)], 1230, 1480, 1.0) > apribile  # un traverso toglie vetro
    assert _uw([(1230, False, 0)], 1230, 2000, 1.0, sopraluce=500) is not None


def test_dati_mancanti():
    celle = trasmittanza.celle_serramento([(1230, False, 0)], 1230, 1480, None)
    assert trasmittanza.calcola_uw(celle, None, 1.0, False).nota.startswith("Uw non calcolabile")
    assert "Ug" in trasmittanza.calcola_uw(celle, C77K, None, False).nota
    piccola = trasmittanza.celle_serramento([(150, False, 0)], 150, 1480, None)
    assert trasmittanza.calcola_uw(piccola, C77K, 1.0, False).uw is None
    assert trasmittanza.vetro_triplo("Triplo vetro 3+3 / camera") and not trasmittanza.vetro_triplo("Doppio vetro")


def test_uw_del_serramento_salvata(sessione):
    d = _tom(sessione, "SERR 1 ANTA DK TEST", 1230, 1480, [Anta(apertura="anta_ribalta", lato="sinistra")],
             {"TOM_PROFILI_NEW": ["C77K_TEST"], "TOM_VETRI": ["VETRO_33_NOR_CC_TEST"]})
    anteprima = service.anteprima(sessione, d)
    assert anteprima.uw == Decimal("1.19") and anteprima.uw_nota is None
    c = service.salva_configurazione(sessione, d)
    assert c.uw == Decimal("1.19")
    assert service.get_configurazione(sessione, c.id).uw == Decimal("1.19")
    # Vetro triplo Ug 0,6.
    triplo = d.model_copy(update={"scelte": [
        s if s.opzione != "TOM_VETRI" else s.model_copy(update={"valori": ["VETRO_33_C_4_C_33"]}) for s in d.scelte
    ]})
    assert service.anteprima(sessione, triplo).uw == Decimal("0.88")


def test_profilo_senza_dati(sessione):
    d = _tom(sessione, "SERR 1 ANTA DK TEST", 1230, 1480, [Anta(apertura="anta_ribalta", lato="sinistra")],
             {"TOM_PROFILI_NEW": ["SC70_TEST"], "TOM_VETRI": ["VETRO_33_NOR_CC_TEST"]})
    anteprima = service.anteprima(sessione, d)
    assert anteprima.uw is None and "profilo" in anteprima.uw_nota


def test_niente_uw_fuori_dai_serramenti(sessione):
    p = next(x for x in service.elenca_prodotti(sessione) if x.codice_esterno == "PAN LEGNO LAVORA")
    from app.modules.configuratore.schemas import DatiConfigurazione
    anteprima = service.anteprima(sessione, DatiConfigurazione(prodotto_id=p.id, larghezza_mm=1000, altezza_mm=1000))
    assert anteprima.uw is None and anteprima.uw_nota is None


def test_uw_legno_e_rei_dalla_migrazione_0033(sessione):
    # Legno lamellare abete 68x90: Uf 1,82 (UNI EN ISO 10077-1), nodo 90 mm, ψ 0,08.
    d = _tom(sessione, "SERR 1 ANTA DK LEGNO", 1230, 1480, [Anta(apertura="anta_ribalta", lato="sinistra")],
             {"TOM_PROFI_LEGNO_NEW": ["LAMELL_ABETE"], "TOM_VETRI": ["VETRO_33_NOR_CC_TEST"]})
    assert service.anteprima(sessione, d).uw == Decimal("1.41")
    rovere = d.model_copy(update={"scelte": [
        s if s.opzione != "TOM_PROFI_LEGNO_NEW" else s.model_copy(update={"valori": ["LAMELL_ROVERE"]})
        for s in d.scelte
    ]})
    assert service.anteprima(sessione, rovere).uw == Decimal("1.49")
    # REI alluminio a taglio termico: Uf 2,2, nodo 125 mm, ψ 0,05.
    rei = {"telaio": {"uf": 2.2, "mm": 125}, "psi_doppio": 0.05, "psi_triplo": 0.05}
    celle = trasmittanza.celle_serramento([(1230, False, 0)], 1230, 1480, None)
    assert trasmittanza.calcola_uw(celle, rei, 1.0, False).uw == Decimal("1.53")
    profili_rei = service._varianti(sessione, "TOM_PROFILO_REI")
    assert profili_rei and all(v.trasmittanza is not None for v in profili_rei)
