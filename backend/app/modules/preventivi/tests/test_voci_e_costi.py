"""Prodotti divisi in voci, prezzi scorporati, stime e conti (specifica 04, §4.2-quater). Catalogo C77K reale."""

from decimal import Decimal as D

import pytest
from sqlalchemy import text

from app.core.db import motore
from app.modules.configuratore import service as configuratore
from app.modules.configuratore.schemas import DatiConfigurazione, Scelta
from app.modules.preventivi import service, stime
from app.modules.preventivi.schemas import RegimeIva, TipoRiga

SCELTE = {
    "TIPOLOGIA": ["ANTE_2"], "APERTURA": ["ANTA_RIBALTA"], "USO": ["PORTAFINESTRA"], "ESTETICA": ["PIANO"],
    "CERNIERE": ["VISTA"], "VETRO": ["DOPPIO"], "FINITURA": ["VERNICIATO"], "MANIGLIA": ["STANDARD"],
    "POSA": ["POSA_RIMOZIONE"], "TAPPARELLA": ["SERA_PVC"], "ZANZARIERA": ["NEOSCENICA_VERTICALE"],
}


@pytest.fixture(autouse=True)
def pulizia_configurazioni():
    yield
    with motore().begin() as conn:
        conn.execute(text(
            "TRUNCATE configuratore.configurazioni_distinte, configuratore.configurazioni_righe, "
            "configuratore.configurazioni CASCADE"
        ))


@pytest.fixture
def cfg(sessione):
    c77k = next(p.id for p in configuratore.elenca_prodotti(sessione) if p.codice == "ALU-C77K")
    return configuratore.salva_configurazione(sessione, DatiConfigurazione(
        prodotto_id=c77k, larghezza_mm=1600, altezza_mm=2300, quantita=2,
        scelte=[Scelta(opzione=k, valori=v) for k, v in SCELTE.items()],
    ))


def test_prodotto_diviso_in_voci_con_prezzi_scorporati(sessione, cfg):
    righe = service.voci_configurazione(sessione, cfg.id)
    assert righe[0].tipo == TipoRiga.PRODOTTO_CONFIGURATO and righe[0].voce == "SERRAMENTO"
    voci = {r.voce: r for r in righe[1:]}
    assert set(voci) == {"APERTURA", "POSA", "TAPPARELLA", "ZANZARIERA"}
    assert all(r.tipo == TipoRiga.VOCE_PRODOTTO and r.configurazione_id == cfg.id for r in voci.values())
    assert voci["TAPPARELLA"].descrizione == "Tapparella: Seraplastic PVC"
    # Tipologia e porta-finestra (prezzo negativo) restano nel serramento; la somma è il listino.
    assert righe[0].prezzo_listino == D("1913.60") - D("110.40")
    assert sum(r.prezzo_listino for r in righe) == cfg.prezzo_unitario_listino
    assert all(r.quantita == 2 for r in righe)


def test_stime_di_ore_e_costo(sessione, cfg):
    voci = {r.voce: r for r in service.voci_configurazione(sessione, cfg.id)}
    # 2 ante: 5,0 officina + portafinestra 0,5 + 2 m² oltre i 2,5 (3,68 m²) 1,0 + anta-ribalta 0,5.
    assert (voci["SERRAMENTO"].ore_officina, voci["SERRAMENTO"].ore_montaggio) == (D("7.00"), D("0.00"))
    # Montaggio sulla posa: 4,0 + portafinestra 1,0 + rimozione 1,5.
    assert (voci["POSA"].ore_officina, voci["POSA"].ore_montaggio) == (D("0.00"), D("6.50"))
    assert voci["TAPPARELLA"].ore_montaggio == D("1.00") and voci["ZANZARIERA"].ore_montaggio == D("0.50")
    s = voci["SERRAMENTO"]
    assert s.costi_stimati and s.costo_materiale == stime.euro(s.prezzo_listino / D("1.32") - 7 * 35)
    assert voci["POSA"].costo_materiale == 0  # la manodopera supera già il listino/1,32
    c = stime.conti(s.costo_materiale, s.ore_officina, s.ore_montaggio, s.prezzo_listino, None)
    assert not c.sotto_utile and abs(c.margine_percentuale - 20) < D("0.1")  # al listino il margine stimato è il 20%


def test_conti_di_una_voce():
    c = stime.conti(D("100"), D("2"), D("1"), D("400"), D("10"))
    assert c.manodopera == D("105.00") and c.costo_diretto == D("205.00")
    assert c.costi_generali == D("20.50") and c.costo_totale == D("225.50")
    assert c.utile == D("45.10") and c.prezzo_calcolato == D("270.60")
    assert c.margine == D("134.50") and c.margine_percentuale == D("59.65") and not c.sotto_utile
    assert stime.conti(D("300"), None, None, D("330"), None).sotto_utile
    assert stime.conti(None, None, None, D("10"), None) is None


def test_righe_salvate_con_listino_della_voce(sessione, preventivo, cfg):
    righe = service.voci_configurazione(sessione, cfg.id)
    for r in righe:
        r.regime_iva = RegimeIva.RIDOTTA_10
    righe[1].prezzo_listino = D("1")  # il listino si ricalcola sempre dal Configuratore
    v = service.imposta_righe(sessione, preventivo.versione_corrente_id, righe)
    assert [r.prezzo_listino for r in v.righe] == [r.prezzo_listino for r in service.voci_configurazione(sessione, cfg.id)]
    assert v.totale_imponibile == cfg.prezzo_totale_listino
    tapparella = next(r for r in v.righe if r.voce == "TAPPARELLA")
    assert tapparella.conti is not None and tapparella.configurazione_snapshot is None
    # Sconto oltre il 20% su una sola voce.
    righe[1].prezzo_unitario = righe[1].prezzo_listino * D("0.7")
    with pytest.raises(service.ScontoOltreLimite):
        service.imposta_righe(sessione, preventivo.versione_corrente_id, righe)


def test_voce_senza_serramento_o_tolta_dalla_configurazione(sessione, preventivo, cfg):
    righe = service.voci_configurazione(sessione, cfg.id)
    with pytest.raises(service.ErrorePreventivi, match="non ha più il suo prodotto"):
        service.imposta_righe(sessione, preventivo.versione_corrente_id, righe[1:])
    righe[1].voce = "SCURO"
    with pytest.raises(service.ErrorePreventivi, match="non è più nella configurazione"):
        service.imposta_righe(sessione, preventivo.versione_corrente_id, righe)


def test_costi_corretti_a_mano_e_agenti(sessione, preventivo, cfg):
    righe = service.voci_configurazione(sessione, cfg.id)
    righe[0] = righe[0].model_copy(update={"costo_materiale": D("500"), "ore_officina": D("6"), "costi_stimati": False})
    v = service.imposta_righe(sessione, preventivo.versione_corrente_id, righe)
    assert (v.righe[0].costo_materiale, v.righe[0].ore_officina, v.righe[0].costi_stimati) == (D("500"), D("6"), False)
    # L'agente salva senza costi: restano quelli già salvati.
    senza = [r.model_copy(update={"costo_materiale": None, "ore_officina": None, "ore_montaggio": None}) for r in righe]
    v = service.imposta_righe(sessione, preventivo.versione_corrente_id, senza, vede_costi=False)
    assert (v.righe[0].costo_materiale, v.righe[0].ore_officina) == (D("500"), D("6"))
    assert v.righe[1].costi_stimati  # le voci avevano la stima e la tengono


def test_pdf_con_le_voci_e_senza_costi(sessione, preventivo, cfg, monkeypatch):
    from app.modules.preventivi import pdf

    righe = service.voci_configurazione(sessione, cfg.id)
    service.imposta_righe(sessione, preventivo.versione_corrente_id, righe)
    usate = []
    monkeypatch.setattr(pdf, "genera", lambda dati: usate.extend(dati.righe) or b"%PDF")
    service.anteprima_pdf(sessione, preventivo.versione_corrente_id)
    assert [r.totale for r in usate] == [r.prezzo_listino * 2 for r in righe]
    assert not any(hasattr(r, "costo_materiale") for r in usate)
