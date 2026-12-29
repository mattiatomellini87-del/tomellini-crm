"""Modifica in blocco di gruppo, voce e varianti (specifica 04, §4.2-septies). Listino Tomellini reale, dati finti."""

from decimal import Decimal as D

import pytest
from sqlalchemy import text

from app.core.db import motore
from app.core.schemas import Ruolo
from app.modules.configuratore import service as configuratore
from app.modules.configuratore.schemas import FiltriArticoli
from app.modules.preventivi import allegati, service
from app.modules.preventivi.schemas import (
    PosizioneProposta,
    RegimeIva,
    RichiestaBlocco,
    TipoRiga,
    VarianteBlocco,
)

FINESTRA = "TOM-SERR-2-ANTE-DK-TEST"
PORTAFINESTRA_1 = "TOM-SERR-P-FIN-1-ANTA-DK"
PVC = "TOM-SERR-2-ANTE-DK-PVC"
PANNELLO = "TOM-PAN-POLI-10-MM"
PERSIANA = "TOM-PERS-FIN-2-AN-LAM-FI"


@pytest.fixture(autouse=True)
def pulizia_configurazioni():
    yield
    with motore().begin() as conn:
        conn.execute(text(
            "TRUNCATE configuratore.configurazioni_distinte, configuratore.configurazioni_righe, "
            "configuratore.configurazioni CASCADE"
        ))


def _articolo(sessione, codice):
    return next(a for a in configuratore.elenca_articoli(sessione, FiltriArticoli(testo=codice)) if a.codice == codice)


def _opzione(sessione, codice, opzione):
    prodotto = configuratore.get_prodotto(sessione, _articolo(sessione, codice).id)
    return next(o for o in prodotto.opzioni if o.codice == opzione)


@pytest.fixture
def versione(sessione, preventivo):
    """Riga libera, due finestre in alluminio e un pannello."""
    v = preventivo.versione_corrente_id
    righe = service.righe_da_modificare(service.get_versione(sessione, v))
    for codice, locale in ((FINESTRA, "Cucina"), (FINESTRA, "Bagno"), (PANNELLO, "Garage")):
        pos = allegati.prezza_posizione(sessione, PosizioneProposta(
            articolo_id=_articolo(sessione, codice).id, larghezza_mm=1200, altezza_mm=1400, quantita=D(2)))
        prodotto = configuratore.get_prodotto(sessione, pos.articolo_id)
        cfg = configuratore.salva_configurazione(sessione, allegati._dati_configurazione(prodotto, pos)[0])
        nuove = service.voci_configurazione(sessione, cfg.id)
        nuove[0] = nuove[0].model_copy(update={"locale": locale})
        righe += nuove
    return service.imposta_righe(sessione, v, righe)


def _prodotti(versione):
    return [r for r in versione.righe if r.tipo == TipoRiga.PRODOTTO_CONFIGURATO]


def _altro_vetro(sessione, versione):
    usato = next(r for r in versione.righe if r.voce == "TOM_VETRI").descrizione
    prezzate = _opzione(sessione, FINESTRA, "TOM_VETRI").valori
    return next(v for v in prezzate if v.nome != usato and v.maggiorazione and "Triplo" in v.nome)


def test_cambia_il_vetro_a_tutte_e_salta_chi_non_ce_l_ha(sessione, versione):
    vetro = _altro_vetro(sessione, versione)
    ids = [r.configurazione_id for r in _prodotti(versione)]
    richiesta = RichiestaBlocco(configurazioni=ids, varianti=[VarianteBlocco(opzione="TOM_VETRI", nome="Vetri",
                                                                             valori=[vetro.codice])])
    anteprima = service.anteprima_blocco(sessione, versione.id, richiesta).posizioni
    assert [p.cambia for p in anteprima] == [True, True, False]
    assert "Vetri" in anteprima[2].avvisi[0] and anteprima[2].importo_nuovo == anteprima[2].importo
    # L'anteprima non salva nulla.
    prima = service.get_versione(sessione, versione.id)
    assert prima.totale_imponibile == versione.totale_imponibile
    assert [r.descrizione for r in prima.righe] == [r.descrizione for r in versione.righe]

    dopo = service.modifica_in_blocco(sessione, versione.id, richiesta)
    assert [r.descrizione for r in dopo.righe if r.voce == "TOM_VETRI"] == [vetro.nome, vetro.nome]
    assert [r.configurazione_id for r in _prodotti(dopo)] == ids  # bozze: stesse configurazioni
    assert [r.locale for r in _prodotti(dopo)] == ["Cucina", "Bagno", "Garage"]
    assert dopo.totale_imponibile == D(1000) + sum(p.importo_nuovo for p in anteprima)
    assert dopo.totale_imponibile != versione.totale_imponibile


def test_cambia_gruppo_e_voce_tenendo_misure_sconto_e_iva(sessione, versione):
    righe = service.righe_da_modificare(versione)
    ids = [r.configurazione_id for r in _prodotti(versione)][:2]
    for r in righe:
        if r.configurazione_id == ids[0]:
            r.sconto_percentuale, r.regime_iva, r.quantita = D(10), RegimeIva.RIDOTTA_10, D(3)
    service.imposta_righe(sessione, versione.id, righe)
    pvc = _articolo(sessione, PVC)
    richiesta = RichiestaBlocco(configurazioni=ids[:1], articolo_id=pvc.id)
    anteprima = service.anteprima_blocco(sessione, versione.id, richiesta).posizioni[0]
    assert anteprima.articolo_nuovo == pvc.nome and not anteprima.problemi
    dopo = service.modifica_in_blocco(sessione, versione.id, richiesta)
    capo = _prodotti(dopo)[0]
    snapshot = capo.configurazione_snapshot
    assert snapshot["prodotto_id"] == str(pvc.id) and (snapshot["larghezza_mm"], snapshot["altezza_mm"]) == (1200, 1400)
    assert len(snapshot["ante"]) == 2
    gruppo = [r for r in dopo.righe if r.configurazione_id == ids[0]]
    assert {(r.sconto_percentuale, r.regime_iva, r.quantita) for r in gruppo} == {(D(10), RegimeIva.RIDOTTA_10, D(3))}
    assert any(r.voce == "TOM_PROFILI_PVC_NEW" for r in gruppo)
    assert not any(r.voce == "TOM_PROFILI_NEW" for r in gruppo)
    assert capo.locale == "Cucina"
    assert sum(r.imponibile for r in gruppo) == anteprima.importo_nuovo


def test_numero_di_ante_dalla_nuova_voce(sessione, versione):
    ids = [_prodotti(versione)[0].configurazione_id]
    dopo = service.modifica_in_blocco(sessione, versione.id, RichiestaBlocco(
        configurazioni=ids, articolo_id=_articolo(sessione, PORTAFINESTRA_1).id))
    assert len(_prodotti(dopo)[0].configurazione_snapshot["ante"]) == 1


def test_un_problema_blocca_tutto(sessione, versione):
    ids = [r.configurazione_id for r in _prodotti(versione)][:2]
    richiesta = RichiestaBlocco(configurazioni=ids, articolo_id=_articolo(sessione, PERSIANA).id)
    assert all(p.problemi for p in service.anteprima_blocco(sessione, versione.id, richiesta).posizioni)
    with pytest.raises(service.ErrorePreventivi, match="profilo della persiana"):
        service.modifica_in_blocco(sessione, versione.id, richiesta)
    assert service.get_versione(sessione, versione.id).totale_imponibile == versione.totale_imponibile
    # Scegliendo anche il profilo si può applicare.
    profilo = _opzione(sessione, PERSIANA, "TOM_PROFILO_PERSIAN").valori[0]
    richiesta.varianti = [VarianteBlocco(opzione="TOM_PROFILO_PERSIAN", valori=[profilo.codice])]
    dopo = service.modifica_in_blocco(sessione, versione.id, richiesta)
    assert len([r for r in dopo.righe if r.voce == "TOM_PROFILO_PERSIAN"]) == 2


def test_togli_una_variante_e_avvisa_dei_prezzi_a_mano(sessione, versione):
    righe = service.righe_da_modificare(versione)
    capo = _prodotti(versione)[0]
    for r in righe:
        if r.configurazione_id == capo.configurazione_id and r.voce == "TOM_VETRI":
            r.prezzo_unitario = r.prezzo_listino + 5
    service.imposta_righe(sessione, versione.id, righe)
    richiesta = RichiestaBlocco(configurazioni=[capo.configurazione_id], varianti=[
        VarianteBlocco(opzione="TOM_SMALTIMENTO", valori=["SMALTIMENTO"])])
    pos = service.anteprima_blocco(sessione, versione.id, richiesta).posizioni[0]
    assert any("a mano" in a for a in pos.avvisi)
    dopo = service.modifica_in_blocco(sessione, versione.id, richiesta)
    gruppo = [r for r in dopo.righe if r.configurazione_id == capo.configurazione_id]
    assert any(r.voce == "TOM_SMALTIMENTO" for r in gruppo)
    assert all(r.prezzo_unitario == r.prezzo_listino for r in gruppo)


def test_compreso_in_resta_sulla_riga_giusta(sessione, versione):
    righe = service.righe_da_modificare(versione)
    pannello = next(i for i, r in enumerate(righe) if r.locale == "Garage")
    seconda = next(i for i, r in enumerate(righe) if r.locale == "Bagno")
    righe[pannello].compresa_in = seconda + 1
    service.imposta_righe(sessione, versione.id, righe)
    prima_finestra = _prodotti(versione)[0].configurazione_id
    # La prima finestra passa a 1 anta: ha una riga in meno e tutte le altre si spostano.
    dopo = service.modifica_in_blocco(sessione, versione.id, RichiestaBlocco(
        configurazioni=[prima_finestra], articolo_id=_articolo(sessione, PORTAFINESTRA_1).id))
    assert len(dopo.righe) != len(versione.righe)
    bagno = next(r for r in dopo.righe if r.locale == "Bagno")
    assert next(r for r in dopo.righe if r.locale == "Garage").compresa_in_id == bagno.id


def test_configurazione_gia_usata_diventa_nuova_versione(sessione, versione):
    capo = _prodotti(versione)[0]
    configuratore.segna_in_uso(sessione, capo.configurazione_id)
    dopo = service.modifica_in_blocco(sessione, versione.id, RichiestaBlocco(
        configurazioni=[capo.configurazione_id], articolo_id=_articolo(sessione, PVC).id))
    nuova = configuratore.get_configurazione(sessione, _prodotti(dopo)[0].configurazione_id)
    assert nuova.id != capo.configurazione_id and nuova.precedente_id == capo.configurazione_id
    vecchia = configuratore.get_configurazione(sessione, capo.configurazione_id)
    assert str(vecchia.prodotto_id) == capo.configurazione_snapshot["prodotto_id"]


def test_richieste_non_valide_e_permessi(sessione, versione, client, token_di):
    ids = [_prodotti(versione)[0].configurazione_id]
    with pytest.raises(service.ErrorePreventivi, match="Scegli la voce"):
        service.anteprima_blocco(sessione, versione.id, RichiestaBlocco(configurazioni=ids))
    sessione.commit()
    url = f"/api/preventivi/versioni/{versione.id}/blocco"
    corpo = {"configurazioni": [str(ids[0])], "varianti": [{"opzione": "TOM_SMALTIMENTO", "valori": ["SMALTIMENTO"]}]}
    assert client.post(url, json=corpo, headers=token_di(client, Ruolo.AGENTE)).status_code == 403
    ufficio = token_di(client, Ruolo.UFFICIO)
    assert client.post(f"{url}/anteprima", json=corpo, headers=ufficio).json()["posizioni"][0]["cambia"] is True
    assert client.post(url, json=corpo, headers=ufficio).status_code == 200
