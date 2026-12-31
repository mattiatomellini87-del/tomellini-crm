"""Prodotti divisi in voci, prezzi scorporati, stime di costo materiale e ore (specifica 04, §4.2-quater). Catalogo C77K reale."""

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
    assert righe[0].tipo == TipoRiga.PRODOTTO_CONFIGURATO and righe[0].voce == "ARTICOLO"
    voci = {r.voce: r for r in righe[1:]}
    # Dal 19/12/2026 una voce per ogni variante scelta, anche a 0 € (Mattia).
    assert set(voci) == {"APERTURA", "CERNIERE", "FINITURA", "VETRO", "MANIGLIA", "POSA", "TAPPARELLA", "ZANZARIERA"}
    assert voci["CERNIERE"].prezzo_listino == 0 and voci["MANIGLIA"].descrizione == "Maniglia: Standard"
    assert all(r.tipo == TipoRiga.VOCE_PRODOTTO and r.configurazione_id == cfg.id for r in voci.values())
    assert voci["TAPPARELLA"].descrizione == "Tapparella: Seraplastic PVC"
    # Tipologia e porta-finestra (prezzo negativo) restano nel serramento; la somma è il listino.
    # Listino LIS-2027-06 del Configuratore: +20% sui prezzi (spec 03, Allegato M) e vetro base 3+3 / 3+3
    # con +57 €/m² su 3,68 m² (Allegato N, 14/12/2026).
    assert righe[0].prezzo_listino == (D("1913.60") - D("110.40")) * D("1.2") + D("57") * D("3.68")
    assert sum(r.prezzo_listino for r in righe) == cfg.prezzo_unitario_listino
    assert all(r.quantita == 2 for r in righe)


def test_stime_di_ore_e_costo(sessione, cfg):
    voci = {r.voce: r for r in service.voci_configurazione(sessione, cfg.id)}
    # 2 ante: 5,0 officina + portafinestra 0,5 + 2 m² oltre i 2,5 (3,68 m²) 1,0 + anta-ribalta 0,5.
    # Cantiere sul serramento (12/12/2026): 4,0 + portafinestra 1,0.
    assert (voci["ARTICOLO"].ore_officina, voci["ARTICOLO"].ore_montaggio) == (D("7.00"), D("5.00"))
    # Sulla posa solo la rimozione del vecchio serramento.
    assert (voci["POSA"].ore_officina, voci["POSA"].ore_montaggio) == (D("0.00"), D("1.50"))
    assert voci["TAPPARELLA"].ore_montaggio == D("1.00") and voci["ZANZARIERA"].ore_montaggio == D("0.50")
    s = voci["ARTICOLO"]
    assert s.costi_stimati and s.costo_materiale == stime.euro(s.prezzo_listino / D("1.32") - 12 * 30)
    assert voci["POSA"].costo_materiale == stime.euro(voci["POSA"].prezzo_listino / D("1.32") - D("1.5") * 30)


def test_ore_cantiere_con_posa_e_solo_fornitura(sessione):
    c77k = next(p.id for p in configuratore.elenca_prodotti(sessione) if p.codice == "ALU-C77K")

    def voci_con(posa):
        scelte = SCELTE | {"POSA": [posa]}
        c = configuratore.salva_configurazione(sessione, DatiConfigurazione(
            prodotto_id=c77k, larghezza_mm=1200, altezza_mm=1400, quantita=1,
            scelte=[Scelta(opzione=k, valori=v) for k, v in scelte.items()],
        ))
        return {r.voce: r for r in service.voci_configurazione(sessione, c.id)}

    assert voci_con("POSA")["ARTICOLO"].ore_montaggio == D("5.00")  # montaggio sul serramento, anche senza voce Posa
    fornitura = voci_con("SOLO_FORNITURA")
    assert fornitura["ARTICOLO"].ore_montaggio == 0 and fornitura["TAPPARELLA"].ore_montaggio == 0


def test_righe_salvate_con_listino_della_voce(sessione, preventivo, cfg):
    righe = service.voci_configurazione(sessione, cfg.id)
    for r in righe:
        r.regime_iva = RegimeIva.RIDOTTA_10
    righe[1].prezzo_listino = D("1")  # il listino si ricalcola sempre dal Configuratore
    v = service.imposta_righe(sessione, preventivo.versione_corrente_id, righe)
    assert [r.prezzo_listino for r in v.righe] == [r.prezzo_listino for r in service.voci_configurazione(sessione, cfg.id)]
    assert v.totale_imponibile == cfg.prezzo_totale_listino
    tapparella = next(r for r in v.righe if r.voce == "TAPPARELLA")
    assert tapparella.costo_materiale is not None and tapparella.configurazione_snapshot is None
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


def test_riga_prodotto_di_prima_divisa_in_voci(sessione, preventivo, cfg):
    """Riga prodotto salvata prima delle voci separate: "Dividi in voci" la sostituisce con serramento e voci."""
    from app.modules.preventivi.schemas import DatiRiga

    vecchia = DatiRiga(tipo=TipoRiga.PRODOTTO_CONFIGURATO, configurazione_id=cfg.id, regime_iva=RegimeIva.ORDINARIA_22)
    v = service.imposta_righe(sessione, preventivo.versione_corrente_id, [vecchia])
    assert v.righe[0].voce is None and v.righe[0].prezzo_listino == cfg.prezzo_unitario_listino
    assert v.righe[0].costi_stimati  # stima sull'intero prodotto
    divisa = service.imposta_righe(sessione, preventivo.versione_corrente_id, service.voci_configurazione(sessione, cfg.id))
    assert len(divisa.righe) == 9 and divisa.totale_imponibile == v.totale_imponibile


def test_stima_non_corretta_si_aggiorna_al_salvataggio(sessione, preventivo, cfg):
    righe = service.voci_configurazione(sessione, cfg.id)
    righe[0] = righe[0].model_copy(update={"ore_montaggio": D("0"), "costi_stimati": True})  # stima vecchia
    v = service.imposta_righe(sessione, preventivo.versione_corrente_id, righe)
    assert v.righe[0].ore_montaggio == D("5.00")


def test_righe_di_prima_col_serramento_restano_valide(sessione, preventivo, cfg):
    """Righe salvate prima del 19/12/2026 (SERRAMENTO + voci con prezzo): listino e totale restano quelli di allora."""
    from app.modules.preventivi.schemas import DatiRiga

    base, opzioni = stime.ripartisci(cfg)
    comuni = {"configurazione_id": cfg.id, "regime_iva": RegimeIva.ORDINARIA_22}
    righe = [DatiRiga(tipo=TipoRiga.PRODOTTO_CONFIGURATO, voce="SERRAMENTO", **comuni)] + [
        DatiRiga(tipo=TipoRiga.VOCE_PRODOTTO, voce=o.opzione_codice, **comuni) for o in opzioni
    ]
    v = service.imposta_righe(sessione, preventivo.versione_corrente_id, righe)
    assert v.righe[0].prezzo_listino == base and v.totale_imponibile == cfg.prezzo_totale_listino


def test_articolo_tom_con_tutte_le_varianti_e_le_ante(sessione):
    """Articolo del listino Tomellini: profilo, vetro, tinta e maniglia come voci, una riga per anta (19/12/2026)."""
    from app.modules.configuratore.schemas import Anta

    articolo = next(p for p in configuratore.elenca_prodotti(sessione) if p.codice == "TOM-SERR-1-ANTA-DK-PVC")
    opzioni = {o.codice: o for o in configuratore.get_prodotto(sessione, articolo.id).opzioni}
    scelte = {
        codice: [opzioni[codice].valori[0].codice]
        for codice in ("TOM_PROFILI_PVC_NEW", "TOM_VETRI", "TOM_TINTA_NEW", "TOM_MANIGLIE_NEW")
    }
    c = configuratore.salva_configurazione(sessione, DatiConfigurazione(
        prodotto_id=articolo.id, larghezza_mm=650, altezza_mm=850,
        scelte=[Scelta(opzione=k, valori=v) for k, v in scelte.items()],
        ante=[Anta(apertura="battente", lato="sinistra")],
    ))
    righe = service.voci_configurazione(sessione, c.id)
    assert righe[0].voce == "ARTICOLO"
    assert righe[1].voce == "ANTA_1" and righe[1].descrizione == "Anta 1: Battente, cerniere a sinistra"
    # Ordine del Configuratore: profili, vetri, colore, poi gli altri gruppi.
    assert [r.voce for r in righe[2:]] == ["TOM_PROFILI_PVC_NEW", "TOM_VETRI", "TOM_TINTA_NEW", "TOM_MANIGLIE_NEW"]
    assert sum(r.prezzo_listino for r in righe) == c.prezzo_unitario_listino


def test_articolo_del_listino_senza_ore_ne_costo(sessione, preventivo):
    """Articoli del listino .LST: niente ore né costo automatici, restano quelli scritti a mano (22/12/2026)."""
    articolo = next(p for p in configuratore.elenca_prodotti(sessione) if p.codice == "TOM-PAN-POLI-10-MM")
    c = configuratore.salva_configurazione(sessione, DatiConfigurazione(
        prodotto_id=articolo.id, larghezza_mm=1000, altezza_mm=2000))
    righe = service.voci_configurazione(sessione, c.id)
    costi = lambda r: (r.costo_materiale, r.ore_officina, r.ore_montaggio, r.costi_stimati)  # noqa: E731
    assert all(costi(r) == (None, None, None, False) for r in righe)
    # Bozza fatta prima, con la stima automatica: al salvataggio la stima sparisce, il prezzo resta.
    vecchia = [r.model_copy(update={"ore_officina": D("3.5"), "ore_montaggio": D("3"), "costo_materiale": D("0"),
                                    "costi_stimati": True}) for r in righe]
    v = service.imposta_righe(sessione, preventivo.versione_corrente_id, vecchia)
    assert all(costi(r) == (None, None, None, False) for r in v.righe)
    assert v.totale_imponibile == c.prezzo_totale_listino
    a_mano = [righe[0].model_copy(update={"ore_officina": D("2"), "costi_stimati": False}), *righe[1:]]
    v = service.imposta_righe(sessione, preventivo.versione_corrente_id, a_mano)
    assert v.righe[0].ore_officina == D("2")
