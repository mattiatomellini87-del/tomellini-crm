"""Ore di cantiere modificabili e voce Trasporto tolta dai preventivi (specifica 04, §4.2-decies)."""

from decimal import Decimal as D

import pytest
from pydantic import ValidationError
from sqlalchemy import text

from app.core.db import motore
from app.core.schemas import Ruolo
from app.modules.configuratore import service as configuratore
from app.modules.configuratore.schemas import DatiConfigurazione
from app.modules.preventivi import pdf_interno, service
from app.modules.preventivi.models import Riga, Versione
from app.modules.preventivi.schemas import (
    CanaleInvio,
    CorrezioneOreCantiere,
    Destinatario,
    RichiestaInvio,
    TipoRiga,
)
from app.modules.preventivi.tests.conftest import riga


@pytest.fixture(autouse=True)
def pulizia_configurazioni():
    yield
    with motore().begin() as conn:
        conn.execute(text("TRUNCATE preventivi.righe, configuratore.configurazioni CASCADE"))


def _finestra(sessione, quantita=1):
    p = next(p for p in configuratore.elenca_prodotti(sessione) if p.codice_esterno == "SERR 1 ANTA DK TEST")
    p = configuratore.get_prodotto(sessione, p.id)
    scelte = [{"opzione": o.codice, "valori": [v.codice for v in o.valori if v.id == o.predefinito_id]}
              for o in p.opzioni]
    return configuratore.salva_configurazione(sessione, DatiConfigurazione(
        prodotto_id=p.id, quantita=quantita, larghezza_mm=980, altezza_mm=1260, scelte=scelte))


def _righe(sessione, *quantita):
    return [r for q in quantita for r in service.voci_configurazione(sessione, _finestra(sessione, q).id)]


def _serramenti(ore):
    return next(g for g in ore.gruppi if g.gruppo == "serramenti")


@pytest.mark.parametrize("quantita, ore", [((1,), 4), ((2,), 4), ((1, 1), 4), ((2, 1), 8), ((4,), 8), ((3, 2), 12)])
def test_scaglione_su_tutto_il_preventivo(sessione, preventivo, quantita, ore):
    v_id = preventivo.versione_corrente_id
    service.imposta_righe(sessione, v_id, _righe(sessione, *quantita))
    stima = service.ore_cantiere(sessione, v_id)
    g = _serramenti(stima)
    assert (g.pezzi, g.operatori, g.ore, g.ore_lavoro) == (sum(quantita), 2, ore, 2 * ore)
    assert not g.stimata and not g.corretto
    assert stima.ore_totali == 2 * ore
    assert stima.importo_consigliato == D(2 * ore * 30) * D("1.32")


def test_correzione_resta_e_torna_alla_stima(sessione, preventivo, senza_servizi):
    v_id = preventivo.versione_corrente_id
    prima = service.imposta_righe(sessione, v_id, _righe(sessione, 1))
    service.correggi_ore_cantiere(sessione, v_id, CorrezioneOreCantiere(gruppo="serramenti", operatori=3, ore=D("2.5")))
    dopo = service.correggi_ore_cantiere(
        sessione, v_id, CorrezioneOreCantiere(gruppo="altro_lavoro", operatori=1, ore=D("6")))
    assert dopo.ore_totali == D("13.5") and dopo.importo_consigliato == D("534.60")
    # Il prezzo al cliente non cambia.
    assert service.get_versione(sessione, v_id).totale == prima.totale
    # Altri pezzi: la correzione resta, la stima accanto si aggiorna.
    service.imposta_righe(sessione, v_id, _righe(sessione, 5))
    g = _serramenti(service.ore_cantiere(sessione, v_id))
    assert (g.operatori, g.ore, g.operatori_stima, g.ore_stima, g.corretto) == (3, D("2.5"), 2, 12, True)
    # Inviata: non si cambia più. La nuova versione copia le correzioni.
    service.invia(sessione, v_id, RichiestaInvio(destinatari=[Destinatario(canale=CanaleInvio.A_MANO)]))
    with pytest.raises(service.ErrorePreventivi):
        service.correggi_ore_cantiere(sessione, v_id, CorrezioneOreCantiere(gruppo="serramenti"))
    nuova = service.nuova_versione(sessione, preventivo.id).versione_corrente_id
    assert service.ore_cantiere(sessione, nuova).ore_totali == D("13.5")
    tornata = service.correggi_ore_cantiere(sessione, nuova, CorrezioneOreCantiere(gruppo="serramenti"))
    assert _serramenti(tornata).ore_lavoro == 24 and tornata.ore_totali == 30


def test_correzioni_non_valide(sessione, preventivo):
    v_id = preventivo.versione_corrente_id
    with pytest.raises(service.ErrorePreventivi, match="non è più"):
        service.correggi_ore_cantiere(sessione, v_id, CorrezioneOreCantiere(gruppo="serramenti", operatori=1, ore=D(1)))
    with pytest.raises(service.ErrorePreventivi, match="sia gli operatori"):
        service.correggi_ore_cantiere(sessione, v_id, CorrezioneOreCantiere(gruppo="altro_lavoro", operatori=1))
    with pytest.raises(ValidationError):
        CorrezioneOreCantiere(gruppo="altro_lavoro", operatori=1, ore=D(-1))


def test_stampa_interna_conta_il_montaggio_una_volta(sessione, preventivo, monkeypatch):
    v_id = preventivo.versione_corrente_id
    service.imposta_righe(sessione, v_id, _righe(sessione, 2, 1))
    letti = []
    vera = pdf_interno.genera
    monkeypatch.setattr(pdf_interno, "genera", lambda d: letti.append(d) or vera(d))
    service.stampa_interna(sessione, v_id)
    assert (letti[0].ore_montaggio, letti[0].importo_montaggio) == (16, D("633.60"))
    assert all(not (v.consigliato.composizione or {}).get("ore_montaggio") for v in letti[0].voci)


def _con_trasporto(sessione, v_id):
    """Bozza di prima del 29/12/2026: voce Trasporto a 10 € in mezzo alle righe."""
    righe = _righe(sessione, 3)
    righe[1] = righe[1].model_copy(update={"prezzo_unitario": righe[1].prezzo_listino + 5, "sconto_percentuale": D("5")})
    libera = riga(40, descrizione="Trasporto speciale")
    service.imposta_righe(sessione, v_id, [*righe, libera, riga(9, descrizione="Compresa", compresa_in=len(righe) + 1)])
    salvate = service.repository.righe_di(sessione, v_id)
    for r in salvate[2:]:
        r.pre_rig_ordine += 1
    sessione.add(Riga(
        pre_rig_pre_ver_id=v_id, pre_rig_ordine=3, pre_rig_tipo=TipoRiga.VOCE_PRODOTTO.value, pre_rig_voce="TOM_TRASPORTO",
        pre_rig_cfg_cnf_id=salvate[0].pre_rig_cfg_cnf_id, pre_rig_descrizione="Trasporto", pre_rig_unita_misura="pz",
        pre_rig_quantita=3, pre_rig_prezzo_listino=10, pre_rig_prezzo_unitario=10, pre_rig_regime_iva="ordinaria_22",
    ))
    sessione.flush()
    service._ricalcola(sessione, sessione.get(Versione, v_id))
    return service.get_versione(sessione, v_id)


def test_trasporto_tolto_dalle_bozze(sessione, preventivo):
    v_id = preventivo.versione_corrente_id
    prima = _con_trasporto(sessione, v_id)
    dopo = service.togli_trasporto(sessione, v_id)
    assert prima.totale_imponibile - dopo.totale_imponibile == 30
    resto = [r for r in prima.righe if r.voce != "TOM_TRASPORTO"]
    assert [(r.voce, r.descrizione, r.prezzo_unitario, r.sconto_percentuale, r.imponibile) for r in dopo.righe] == [
        (r.voce, r.descrizione, r.prezzo_unitario, r.sconto_percentuale, r.imponibile) for r in resto]
    # La riga scritta a mano resta e "compreso in" punta ancora a lei.
    assert dopo.righe[-2].descrizione == "Trasporto speciale" and dopo.righe[-1].compresa_in_id == dopo.righe[-2].id
    # Una seconda apertura non cambia nulla.
    assert [r.id for r in service.togli_trasporto(sessione, v_id).righe] == [r.id for r in dopo.righe]


def test_trasporto_resta_nelle_inviate(sessione, preventivo, senza_servizi):
    v_id = preventivo.versione_corrente_id
    inviata = _con_trasporto(sessione, v_id)
    service.invia(sessione, v_id, RichiestaInvio(destinatari=[Destinatario(canale=CanaleInvio.A_MANO)]))
    with pytest.raises(service.ErrorePreventivi):
        service.togli_trasporto(sessione, v_id)
    assert service.get_versione(sessione, v_id).totale == inviata.totale
    nuova = service.nuova_versione(sessione, preventivo.id).versione_corrente_id
    assert not any(r.voce == "TOM_TRASPORTO" for r in service.togli_trasporto(sessione, nuova).righe)
    assert any(r.voce == "TOM_TRASPORTO" for r in service.get_versione(sessione, v_id).righe)


def test_trasporto_non_entra_nelle_righe(sessione, preventivo):
    righe = _righe(sessione, 1)
    assert not any(r.voce == "TOM_TRASPORTO" for r in righe)
    v = service.imposta_righe(
        sessione, preventivo.versione_corrente_id,
        [*righe, righe[-1].model_copy(update={"voce": "TOM_TRASPORTO", "tipo": TipoRiga.VOCE_PRODOTTO})])
    assert len(v.righe) == len(righe)


def test_ore_solo_amministratore_e_ufficio(client, token_di, sessione, preventivo):
    sessione.commit()
    base = f"/api/preventivi/versioni/{preventivo.versione_corrente_id}"
    corpo = {"gruppo": "altro_lavoro", "operatori": 2, "ore": 3}
    ufficio = token_di(client, Ruolo.UFFICIO)
    assert client.get(f"{base}/ore-cantiere", headers=ufficio).status_code == 200
    assert client.put(f"{base}/ore-cantiere", json=corpo, headers=ufficio).json()["ore_totali"] == "6"
    agente = token_di(client, Ruolo.AGENTE)
    assert client.get(f"{base}/ore-cantiere", headers=agente).status_code == 403
    assert client.put(f"{base}/ore-cantiere", json=corpo, headers=agente).status_code == 403
    assert client.post(f"{base}/togli-trasporto", headers=agente).status_code == 200
    assert client.post(f"{base}/togli-trasporto", headers=token_di(client, Ruolo.CANTIERE)).status_code == 403
