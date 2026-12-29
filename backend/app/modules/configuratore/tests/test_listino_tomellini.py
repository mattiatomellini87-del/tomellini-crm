"""Listino Tomellini caricato dal programma preventivi (specifica 03, Allegato P)."""

from decimal import Decimal

import pytest

from app.modules.configuratore import prezzi, service
from app.modules.configuratore.schemas import DatiConfigurazione, Scelta


def _prodotto(sessione, codice_esterno):
    return next(p for p in service.elenca_prodotti(sessione) if p.codice_esterno == codice_esterno)


def _dati(sessione, codice_esterno, larghezza=980, altezza=1260, quantita=3, cambia=None):
    p = service.get_prodotto(sessione, _prodotto(sessione, codice_esterno).id)
    scelte = {o.codice: [v.codice for v in o.valori if v.id == o.predefinito_id] for o in p.opzioni}
    scelte.update(cambia or {})
    return DatiConfigurazione(prodotto_id=p.id, quantita=quantita, larghezza_mm=larghezza, altezza_mm=altezza,
                              scelte=[{"opzione": k, "valori": v} for k, v in scelte.items()])


def test_caricati_articoli_e_varianti(sessione):
    tomellini = [p for p in service.elenca_prodotti(sessione) if p.codice_esterno]
    assert len(tomellini) == 350  # 350 dal listino + 2 portoni a battente (0034) − 2 Bandalux archiviati (0035)
    serramento = service.get_prodotto(sessione, _prodotto(sessione, "SERR 1 ANTA DK TEST").id)
    opzioni = {o.codice: o for o in serramento.opzioni}
    assert {"TOM_PROFILI_NEW", "TOM_VETRI", "TOM_TINTA_NEW", "TOM_TAPPARELLE"} <= set(opzioni)
    profilo = opzioni["TOM_PROFILI_NEW"]
    assert profilo.obbligatoria
    assert next(v for v in profilo.valori if v.id == profilo.predefinito_id).codice == "C77K_TEST"


def test_prezzo_come_nel_programma(sessione):
    # 3 finestre 980 × 1260: minimo 1,5 m² a pezzo dalla voce (le varianti usano il minimo della voce).
    esito = service.anteprima(sessione, _dati(sessione, "SERR 1 ANTA DK TEST"))
    # Solo il nome della variante, senza il gruppo davanti (Mattia, 17/12/2026).
    voci = {v.descrizione: v for v in esito.prezzo.voci}
    assert all(":" not in d.split(" ")[0] for d in voci) and not any(d.startswith("Profili alluminio") for d in voci)
    profilo = next(v for d, v in voci.items() if "C77K" in d)
    assert profilo.importo == Decimal("825.00")  # 550 €/m² × 1,5 m²
    assert esito.prezzo.superficie_fatturata_mq == Decimal("1.5")
    assert not esito.validazione.bloccante


def test_prezzo_consigliato_affiancato(sessione):
    esito = service.anteprima(sessione, _dati(sessione, "SERR 1 ANTA DK TEST"))
    profilo = next(v for v in esito.prezzo.voci if "C77K" in v.descrizione)
    assert profilo.stima and profilo.importo_consigliato == Decimal("988.50")  # 659 €/m² × 1,5 m² (tornata 2026-12-d)
    assert esito.prezzo.prezzo_totale_consigliato is not None
    assert esito.prezzo.prezzo_totale_consigliato != esito.prezzo.prezzo_totale


def test_quantita_da_formula(sessione):
    # Tapparella: L × (H + 150) / 1.000.000 m², come nel programma.
    esito = service.anteprima(sessione, _dati(sessione, "TAPP ALL COIB", larghezza=1000, altezza=1850, quantita=1))
    assert esito.prezzo.voci[0].importo == Decimal("240.00")  # 120 €/m² × 2,0 m²


def test_formula_sicura():
    assert prezzi.quantita_da_formula("(L + 300) / 1000", 1200, 0) == Decimal("1.5")
    with pytest.raises(ValueError):
        prezzi.quantita_da_formula("__import__('os')", 1, 1)


def test_incompatibilita_blocca(sessione):
    # Nel programma l'alzante scorrevole non va con il profilo 77IW.
    p = service.get_prodotto(sessione, _prodotto(sessione, "SCOR 2 ANTE 1 FISSA").id)
    if "TOM_ACCES_FERR" not in {o.codice for o in p.opzioni}:
        pytest.skip("variante non collegata a questo prodotto")
    esito = service.valida_configurazione(sessione, _dati(sessione, "SCOR 2 ANTE 1 FISSA", cambia={
        "TOM_PROFILI_NEW": ["77IW"], "TOM_ACCES_FERR": ["ALZANTE_SCORREVOLE"]}))
    assert esito.bloccante


def test_descrizione_con_i_testi_delle_varianti(sessione):
    esito = service.anteprima(sessione, _dati(sessione, "SERR 1 ANTA DK TEST"))
    assert esito.descrizione.startswith("Serramento in alluminio 1 anta")
    assert "AluK C77K" in esito.descrizione


def test_colore_tapparella(sessione):
    # Allegato P.7: con la tapparella si sceglie il colore, senza sovrapprezzo, e va nella descrizione.
    p = service.get_prodotto(sessione, _prodotto(sessione, "SERR 1 ANTA DK TEST").id)
    colore = next(o for o in p.opzioni if o.codice == "COLORE_TAPPARELLA")
    assert not colore.obbligatoria and len(colore.valori) == 8
    tapparella = next(o for o in p.opzioni if o.codice == "TOM_TAPPARELLE").valori[0].codice
    senza = service.anteprima(sessione, _dati(sessione, "SERR 1 ANTA DK TEST", cambia={"TOM_TAPPARELLE": [tapparella]}))
    dati = _dati(sessione, "SERR 1 ANTA DK TEST", cambia={"TOM_TAPPARELLE": [tapparella], "COLORE_TAPPARELLA": ["ALTRO"]})
    dati.scelte = [s for s in dati.scelte if s.opzione != "COLORE_TAPPARELLA_RAL"] + [
        Scelta(opzione="COLORE_TAPPARELLA_RAL", testo="RAL 3003")]
    con = service.anteprima(sessione, dati)
    assert con.prezzo.prezzo_totale == senza.prezzo.prezzo_totale
    assert "Colore tapparella: Altro RAL" in con.descrizione
    assert "Codice RAL tapparella: RAL 3003" in con.descrizione


def test_unita_di_misura_dal_listino(sessione):
    # Allegato P.10: la porta interna è a pezzo (non al m²), il parapetto in vetro al metro di larghezza.
    porta = service.anteprima(sessione, _dati(sessione, "PORTA INT STD", larghezza=800, altezza=2100, quantita=1))
    voce = porta.prezzo.voci[0]
    assert voce.importo == Decimal("450.00")
    assert voce.stima and voce.importo_consigliato == Decimal("410.00")  # stima a pezzo (Allegato P.8 punto 10)
    parapetto = service.anteprima(sessione, _dati(sessione, "PARAP VETRO", larghezza=3000, altezza=1000, quantita=1))
    assert parapetto.prezzo.voci[0].importo == Decimal("2400.00")  # 800 €/m × 3 m


def test_persiana_sulla_finestra(sessione):
    # Allegato P.11: la persiana su una finestra chiede profilo e tinta, e il profilo porta il prezzo.
    p = service.get_prodotto(sessione, _prodotto(sessione, "SERR 2 ANTE DK TEST").id)
    opzioni = {o.codice: o for o in p.opzioni}
    assert {"TOM_PROFILO_PERSIAN", "TOM_TINTA_SCURI_NEW"} <= set(opzioni)
    assert opzioni["TOM_PROFILO_PERSIAN"].predefinito_id is None
    persiana = {"TOM_PERSIANE_NEW": ["PERS_2_ANTE_TEST"]}
    senza = service.valida_configurazione(sessione, _dati(sessione, "SERR 2 ANTE DK TEST", cambia=persiana))
    assert senza.bloccante
    con = service.anteprima(sessione, _dati(sessione, "SERR 2 ANTE DK TEST", larghezza=1200, altezza=1400, quantita=1, cambia={
        **persiana, "TOM_PROFILO_PERSIAN": ["T34_TEST"], "TOM_TINTA_SCURI_NEW": ["LACC_RAL_SCURI"]}))
    assert not con.validazione.bloccante
    profilo = next(v for v in con.prezzo.voci if "T34" in v.descrizione)
    assert profilo.importo == Decimal("900.00")  # 450 €/m² × 2 m² (minimo della voce)


def test_quantita_fatturate_come_nel_prezzo(sessione):
    """Allegato P.16: stessi importi del prezzo, con unità e quantità di ogni voce; vuote per gli articoli a pezzo."""
    dati = _dati(sessione, "SERR 1 ANTA DK TEST", cambia={"TOM_TRASPORTO": ["TRASPORTO"]})
    prezzo = service.calcola_prezzo(sessione, dati)
    q = service.quantita_fatturate(sessione, service.salva_configurazione(sessione, dati).id)
    assert (q.unita, q.quantita) == ("mq", Decimal("1.5"))  # 980 × 1260, minimo della voce
    assert sorted((v.valore_codice or "", v.importo) for v in q.voci) == sorted(
        (v.valore_codice or "", v.importo) for v in prezzo.voci)
    per_valore = {v.opzione_codice: (v.unita, v.quantita) for v in q.voci}
    assert per_valore["TOM_PROFILI_NEW"] == ("mq", Decimal("1.5"))
    assert per_valore["TOM_TRASPORTO"] == ("pz", Decimal("1"))
    a_pezzo = next(p for p in service.elenca_prodotti(sessione) if p.codice_esterno and p.unita_misura == "pz"
                   and not service.get_prodotto(sessione, p.id).opzioni)
    c = service.salva_configurazione(sessione, DatiConfigurazione(
        prodotto_id=a_pezzo.id, quantita=1, larghezza_mm=900, altezza_mm=2100))
    assert service.quantita_fatturate(sessione, c.id) is None


@pytest.mark.parametrize(("formula", "unita"), [
    ("(L * (H + 150)) / 1000000", "mq"), ("(L + 300) / 1000", "ml"), ("L / 1000", "ml"), ("L", None),
])
def test_unita_dalla_formula(formula, unita):
    assert prezzi.unita_da_formula(formula) == unita
