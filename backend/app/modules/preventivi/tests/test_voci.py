"""Prodotti divisi in voci con prezzi scorporati (specifica 04, §4.2-quater). Catalogo C77K reale."""

from decimal import Decimal as D

import pytest
from sqlalchemy import text

from app.core.db import motore
from app.modules.configuratore import service as configuratore
from app.modules.configuratore.schemas import DatiConfigurazione, Scelta
from app.modules.preventivi import service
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


def test_righe_salvate_con_listino_della_voce(sessione, preventivo, cfg):
    righe = service.voci_configurazione(sessione, cfg.id)
    for r in righe:
        r.regime_iva = RegimeIva.RIDOTTA_10
    righe[1].prezzo_listino = D("1")  # il listino si ricalcola sempre dal Configuratore
    v = service.imposta_righe(sessione, preventivo.versione_corrente_id, righe)
    assert [r.prezzo_listino for r in v.righe] == [r.prezzo_listino for r in service.voci_configurazione(sessione, cfg.id)]
    assert v.totale_imponibile == cfg.prezzo_totale_listino
    tapparella = next(r for r in v.righe if r.voce == "TAPPARELLA")
    assert tapparella.configurazione_snapshot is None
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


def test_pdf_con_le_voci(sessione, preventivo, cfg, monkeypatch):
    from app.modules.preventivi import pdf

    righe = service.voci_configurazione(sessione, cfg.id)
    service.imposta_righe(sessione, preventivo.versione_corrente_id, righe)
    usate = []
    monkeypatch.setattr(pdf, "genera", lambda dati: usate.extend(dati.righe) or b"%PDF")
    service.anteprima_pdf(sessione, preventivo.versione_corrente_id)
    assert [r.totale for r in usate] == [r.prezzo_listino * 2 for r in righe]
