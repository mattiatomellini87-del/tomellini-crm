"""Prezzo di listino o consigliato, con il montaggio contato una volta sola (specifica 04, §4.2-terdecies)."""

from decimal import Decimal as D

import pytest
from sqlalchemy import text

from app.core.db import motore
from app.core.schemas import Ruolo
from app.modules.configuratore import service as configuratore
from app.modules.preventivi import base_prezzi, pdf, pdf_interno, service
from app.modules.preventivi.base_prezzi import PosizioneBase, VoceBase
from app.modules.preventivi.models import Versione
from app.modules.preventivi.schemas import (
    BasePrezzo,
    CanaleInvio,
    CorrezioneOreCantiere,
    Destinatario,
    ModificaVersione,
    NuoveMisure,
    RichiestaInvio,
    SceltaBasePrezzi,
    TipoRiga,
)
from app.modules.preventivi.tests.conftest import riga
from app.modules.preventivi.tests.test_ore_cantiere import _finestra
from app.modules.preventivi.tests.test_pdf_layout import _testi

LISTINO, CONSIGLIATO = BasePrezzo.LISTINO, BasePrezzo.CONSIGLIATO
PROFILO, VETRO = D("713.88"), D("130.01")  # consigliati della finestra di prova; a listino 825 e 150


@pytest.fixture(autouse=True)
def fonti_sempre_lette(monkeypatch):
    monkeypatch.setattr(service, "DURATA_FONTI", -1)


@pytest.fixture(autouse=True)
def pulizia_configurazioni():
    yield
    with motore().begin() as conn:
        conn.execute(text("TRUNCATE preventivi.righe, configuratore.configurazioni CASCADE"))


def _prepara(sessione, preventivo, *quantita, altre=()):
    cfg = [_finestra(sessione, q).id for q in quantita]
    righe = [r for c in cfg for r in service.voci_configurazione(sessione, c)]
    service.imposta_righe(sessione, preventivo.versione_corrente_id, [*righe, *altre])
    return preventivo.versione_corrente_id, cfg


def _scegli(sessione, v_id, base, cfg=None, **altro):
    return service.scegli_prezzi(sessione, v_id, SceltaBasePrezzi(base=base, configurazione_id=cfg), **altro)


def _voce(v, cfg, voce="TOM_PROFILI_NEW"):
    return next(r for r in v.righe if r.configurazione_id == cfg and r.voce == voce)


def _imponibile(v, cfg):
    return sum(r.imponibile for r in v.righe if r.configurazione_id == cfg)


# ---------- Calcolo ----------


def _pos(ore, *voci):
    return PosizioneBase(voci=[VoceBase(D(q), D(l), None if c is None else D(c), m) for q, l, c, m in voci], ore=D(ore))


def test_quota_solo_alla_parte_a_consigliato():
    intera = _pos(8, (2, 90, 60, False), (2, 10, 6, False))
    assert base_prezzi.montaggi([intera]) == [D("316.80")]
    assert base_prezzi.prezzi(intera, D("316.80")) == [D("204.00"), D("20.40")]  # 132 € di merce + 316,80 € per 2 pezzi
    # Una voce senza consigliato, o con il prezzo a mano, vale il 10% del listino: entra il 90% del montaggio.
    for ultima in ((2, 10, None, False), (2, 10, 6, True)):
        parziale = _pos(8, (2, 90, 60, False), ultima)
        assert base_prezzi.montaggi([parziale]) == [D("285.12")]
        assert base_prezzi.prezzi(parziale, D("285.12"))[0] == D("202.56")
    assert base_prezzi.montaggi([_pos(8, (2, 90, None, False))]) == [0]


def test_altro_lavoro_diviso_per_importo_e_consigliati_a_zero():
    a, b = _pos(0, (1, 100, 75, False)), _pos(0, (1, 100, 25, False))
    assert base_prezzi.montaggi([a, b], D(4)) == [D("118.80"), D("39.60")]
    zero = _pos(1, (2, 0, 0, False))
    assert base_prezzi.prezzi(zero, base_prezzi.montaggi([zero])[0]) == [D("19.80")]


# ---------- Tutto il preventivo e singole posizioni ----------


def test_tutto_a_consigliato_e_ritorno(sessione, preventivo):
    v_id, (a, b) = _prepara(sessione, preventivo, 2, 1, altre=[riga(100)])
    prima = service.get_versione(sessione, v_id)
    assert all(r.base_prezzo == LISTINO and r.prezzo_consigliato is None for r in prima.righe if r.configurazione_id)
    dopo = _scegli(sessione, v_id, CONSIGLIATO)
    # 3 serramenti: 2 operatori × 8 ore, 16 ore × 30 € × 1,32 = 633,60 € una volta sola.
    atteso = 3 * (PROFILO + VETRO) + D("633.60") + 100
    assert abs(dopo.totale_imponibile - atteso) <= D("0.05")
    assert _voce(dopo, a).prezzo_unitario == _voce(dopo, b).prezzo_unitario > PROFILO
    assert _voce(dopo, a).prezzo_listino == 825
    prezzi = service.prezzi_versione(sessione, v_id)
    assert prezzi.base == CONSIGLIATO and prezzi.imponibile_listino == prima.totale_imponibile
    assert prezzi.imponibile_consigliato == dopo.totale_imponibile and prezzi.imponibile_aggiornato is None
    assert sum(p.montaggio for p in prezzi.posizioni) == D("633.60")
    tornato = _scegli(sessione, v_id, LISTINO)
    assert tornato.totale == prima.totale
    assert [r.prezzo_unitario for r in tornato.righe] == [r.prezzo_unitario for r in prima.righe]


def test_posizioni_miste(sessione, preventivo):
    v_id, (a, b) = _prepara(sessione, preventivo, 2, 1)
    prima = service.get_versione(sessione, v_id)
    v = _scegli(sessione, v_id, CONSIGLIATO, b)
    # Lo scaglione resta quello di 3 serramenti (16 ore): alla posizione b va un terzo.
    assert _imponibile(v, a) == _imponibile(prima, a)
    assert abs(_imponibile(v, b) - (PROFILO + VETRO + D("211.20"))) <= D("0.01")
    prezzi = service.prezzi_versione(sessione, v_id)
    assert prezzi.base is None
    assert {p.configurazione_id: (p.base, p.montaggio) for p in prezzi.posizioni} == {
        a: (LISTINO, 0), b: (CONSIGLIATO, D("211.20"))}
    # Una posizione aggiunta dopo segue il tasto in alto, che qui non è stato toccato.
    c = _finestra(sessione).id
    v = service.imposta_righe(
        sessione, v_id, [*service.righe_da_modificare(v), *service.voci_configurazione(sessione, c)])
    assert _voce(v, c).base_prezzo == LISTINO and _voce(v, b).base_prezzo == CONSIGLIATO
    # 4 serramenti, sempre 16 ore: la quota di b scende a un quarto.
    assert abs(_imponibile(v, b) - (PROFILO + VETRO + D("158.40"))) <= D("0.01")


def test_posizioni_nuove_seguono_il_tasto_in_alto(sessione, preventivo):
    v_id, _ = _prepara(sessione, preventivo, 1)
    v = _scegli(sessione, v_id, CONSIGLIATO)
    c = _finestra(sessione).id
    v = service.imposta_righe(
        sessione, v_id, [*service.righe_da_modificare(v), *service.voci_configurazione(sessione, c)])
    assert _voce(v, c).base_prezzo == CONSIGLIATO and _voce(v, c).prezzo_unitario > PROFILO


def test_cambiare_le_ore_aggiorna_solo_il_consigliato(sessione, preventivo):
    v_id, (a, b) = _prepara(sessione, preventivo, 1, 1)
    v = _scegli(sessione, v_id, CONSIGLIATO, b)
    prima_a, id_righe = _imponibile(v, a), [r.id for r in v.righe]
    service.correggi_ore_cantiere(sessione, v_id, CorrezioneOreCantiere(gruppo="serramenti", operatori=2, ore=D(10)))
    v = service.get_versione(sessione, v_id)
    assert _imponibile(v, a) == prima_a and [r.id for r in v.righe] == id_righe
    assert abs(_imponibile(v, b) - (PROFILO + VETRO + D("396"))) <= D("0.01")
    service.correggi_ore_cantiere(sessione, v_id, CorrezioneOreCantiere(gruppo="altro_lavoro", operatori=1, ore=D(1)))
    v = service.get_versione(sessione, v_id)
    assert abs(_imponibile(v, b) - (PROFILO + VETRO + D("435.60"))) <= D("0.01")


# ---------- Prezzi a mano, sconti, voci senza consigliato ----------


def test_prezzo_a_mano_non_cambia(sessione, preventivo):
    v_id, (a,) = _prepara(sessione, preventivo, 1)
    righe = service.righe_da_modificare(service.get_versione(sessione, v_id))
    i = next(i for i, r in enumerate(righe) if r.voce == "TOM_VETRI")
    righe[i] = righe[i].model_copy(update={"prezzo_unitario": D("140")})
    service.imposta_righe(sessione, v_id, righe)
    v = _scegli(sessione, v_id, CONSIGLIATO)
    assert _voce(v, a, "TOM_VETRI").prezzo_unitario == 140
    assert service.prezzi_versione(sessione, v_id).posizioni[0].a_mano == 1
    # Montaggio in proporzione al listino delle voci passate: 825 su 975.
    assert abs(_voce(v, a).prezzo_unitario - (PROFILO + D("316.80") * 825 / 975)) <= D("0.01")
    # Un prezzo scritto a mano sul consigliato resta anche dopo altri salvataggi e tornando al listino.
    righe = service.righe_da_modificare(v)
    i = next(i for i, r in enumerate(righe) if r.voce == "TOM_PROFILI_NEW")
    righe[i] = righe[i].model_copy(update={"prezzo_unitario": D("900")})
    v = service.imposta_righe(sessione, v_id, righe)
    v = service.imposta_righe(sessione, v_id, service.righe_da_modificare(v))
    assert _voce(v, a).prezzo_unitario == 900
    v = _scegli(sessione, v_id, LISTINO)
    assert _voce(v, a).prezzo_unitario == 900 and _voce(v, a, "TOM_VETRI").prezzo_unitario == 140


def test_sconto_misurato_sul_prezzo_scelto(sessione, preventivo):
    v_id, (a,) = _prepara(sessione, preventivo, 1)
    # Senza ore di cantiere il consigliato è il 13% sotto il listino: con il 15% di sconto supera il 20% del listino.
    service.correggi_ore_cantiere(sessione, v_id, CorrezioneOreCantiere(gruppo="serramenti", operatori=0, ore=D(0)))
    _scegli(sessione, v_id, CONSIGLIATO)
    service.modifica_versione(sessione, v_id, ModificaVersione(sconto_percentuale=D("15")))
    assert not service.prezzi_versione(sessione, v_id).sconto_sotto_i_costi
    service.modifica_versione(sessione, v_id, ModificaVersione(sconto_percentuale=D("17")))
    assert service.prezzi_versione(sessione, v_id).sconto_sotto_i_costi
    with pytest.raises(service.ScontoOltreLimite):
        service.modifica_versione(sessione, v_id, ModificaVersione(sconto_percentuale=D("21")))


def test_posizione_senza_consigliato_resta_a_listino(sessione, preventivo, monkeypatch):
    v_id, (a, b) = _prepara(sessione, preventivo, 1, 1)
    vera = configuratore.fonti_consigliate
    monkeypatch.setattr(configuratore, "fonti_consigliate", lambda s, c: [] if c == a else vera(s, c))
    with pytest.raises(service.ErrorePreventivi, match="Nessuna voce"):
        _scegli(sessione, v_id, CONSIGLIATO, a)
    v = _scegli(sessione, v_id, CONSIGLIATO)
    assert _voce(v, a).base_prezzo == LISTINO and _voce(v, a).prezzo_unitario == 825
    assert [p.ha_consigliato for p in service.prezzi_versione(sessione, v_id).posizioni] == [False, True]
    # Consigliato di oggi non più calcolabile: il prezzo già scelto resta.
    prezzo = _voce(v, b).prezzo_unitario
    monkeypatch.setattr(configuratore, "fonti_consigliate", lambda s, c: [])
    v = service.imposta_righe(sessione, v_id, service.righe_da_modificare(v))
    assert _voce(v, b).prezzo_unitario == prezzo and _voce(v, b).base_prezzo == CONSIGLIATO


def test_consigliati_nuovi_entrano_solo_modificando(sessione, preventivo, monkeypatch):
    v_id, (a,) = _prepara(sessione, preventivo, 1)
    v = _scegli(sessione, v_id, CONSIGLIATO)
    vera = configuratore.fonti_consigliate
    monkeypatch.setattr(configuratore, "fonti_consigliate", lambda s, c: [
        f.model_copy(update={"importo_consigliato": f.importo_consigliato and f.importo_consigliato + 10})
        for f in vera(s, c)])
    assert service.get_versione(sessione, v_id).totale == v.totale
    assert service.prezzi_versione(sessione, v_id).imponibile_aggiornato == v.totale_imponibile + 20
    v2 = service.imposta_righe(sessione, v_id, service.righe_da_modificare(v))
    assert v2.totale_imponibile == v.totale_imponibile + 20


# ---------- Bozze aggiornate dal Configuratore, versioni, stampe ----------


def test_resta_a_consigliato_se_cambia_nel_configuratore(sessione, preventivo):
    v_id, (a,) = _prepara(sessione, preventivo, 1)
    v = _scegli(sessione, v_id, CONSIGLIATO)
    dati = service._dati_da_configurazione(configuratore.get_configurazione(sessione, a))
    configuratore.salva_configurazione(sessione, dati.model_copy(update={"larghezza_mm": 1400}), a)
    # Salvare le altre righe prima dell'aggiornamento non cambia i prezzi di questa posizione.
    ferma = service.imposta_righe(sessione, v_id, service.righe_da_modificare(v))
    assert ferma.totale == v.totale and ferma.da_allineare
    esito = service.allinea_configurazioni(sessione, v_id)
    assert esito.aggiornate == [1] and not esito.avvisi
    nuova = _voce(esito.versione, a)
    assert nuova.base_prezzo == CONSIGLIATO and nuova.prezzo_unitario > _voce(v, a).prezzo_unitario
    assert nuova.prezzo_unitario == nuova.prezzo_consigliato != nuova.prezzo_listino


def test_versione_inviata_non_cambia_e_la_nuova_copia(sessione, preventivo, senza_servizi):
    v_id, (a,) = _prepara(sessione, preventivo, 1)
    v = _scegli(sessione, v_id, CONSIGLIATO)
    service.invia(sessione, v_id, RichiestaInvio(destinatari=[Destinatario(canale=CanaleInvio.A_MANO)]))
    with pytest.raises(service.ErrorePreventivi):
        _scegli(sessione, v_id, LISTINO)
    prezzi = service.prezzi_versione(sessione, v_id)
    assert (prezzi.base, prezzi.imponibile_consigliato) == (CONSIGLIATO, None)
    nuova = service.nuova_versione(sessione, preventivo.id).versione_corrente
    assert nuova.totale == v.totale and _voce(nuova, a).base_prezzo == CONSIGLIATO
    assert sessione.get(Versione, nuova.id).pre_ver_base_prezzi == "consigliato"


def test_stampe(sessione, preventivo, monkeypatch):
    v_id, (a, _b) = _prepara(sessione, preventivo, 2, 1)
    prima = service.get_versione(sessione, v_id)
    v = _scegli(sessione, v_id, CONSIGLIATO)
    parti, letti = [], []
    vera_build, vera_genera = pdf.SimpleDocTemplate.build, pdf_interno.genera
    monkeypatch.setattr(pdf.SimpleDocTemplate, "build", lambda d, p, **k: parti.append(_testi(p)) or vera_build(d, p, **k))
    service.anteprima_pdf(sessione, v_id)
    cliente = parti[-1]
    assert pdf._euro(_voce(v, a).imponibile) in cliente
    for vietato in ("onsigliato", "ontaggio in cantiere", "istino", "ore di lavoro"):
        assert vietato not in cliente, vietato
    monkeypatch.setattr(pdf_interno, "genera", lambda d: letti.append(d) or vera_genera(d))
    service.stampa_interna(sessione, v_id)
    dati = letti[0]
    # Il confronto resta: listino vero e consigliato con il montaggio contato una volta.
    assert sum(x.totale or 0 for x in dati.voci) == prima.totale_imponibile
    assert abs(sum(x.totale_consigliato for x in dati.voci) + dati.importo_montaggio - v.totale_imponibile) <= D("0.05")
    assert dati.prezzi_scelti == "a consigliato"
    assert "nel preventivo c'è il consigliato" in next(x for x in dati.voci if x.voce == "TOM_PROFILI_NEW").fonte_prezzo


def test_consigliati_tenuti_per_poco(sessione, preventivo, monkeypatch):
    v_id, (a,) = _prepara(sessione, preventivo, 1)
    monkeypatch.setattr(service, "DURATA_FONTI", 120)
    letture, vera = [], configuratore.fonti_consigliate
    monkeypatch.setattr(configuratore, "fonti_consigliate", lambda s, c: letture.append(c) or vera(s, c))
    _scegli(sessione, v_id, CONSIGLIATO)
    service.prezzi_versione(sessione, v_id)
    assert letture == [a]
    # Configurazione cambiata: si rilegge subito.
    service.modifica_misure(sessione, a, NuoveMisure(larghezza_mm=1400, altezza_mm=1260))
    service.allinea_configurazioni(sessione, v_id)
    assert letture == [a, a]


# ---------- Permessi ----------


def test_permessi_e_salvataggio_di_un_agente(client, token_di, sessione, preventivo):
    v_id, (a,) = _prepara(sessione, preventivo, 1)
    sessione.commit()
    base = f"/api/preventivi/versioni/{v_id}"
    ufficio, agente = token_di(client, Ruolo.UFFICIO), token_di(client, Ruolo.AGENTE)
    assert client.put(f"{base}/prezzi", json={"base": "consigliato"}, headers=agente).status_code == 403
    assert client.get(f"{base}/prezzi", headers=agente).status_code == 403
    scelta = client.put(f"{base}/prezzi", json={"base": "consigliato"}, headers=ufficio)
    assert scelta.status_code == 200, scelta.text
    assert client.get(f"{base}/prezzi", headers=ufficio).json()["base"] == "consigliato"
    vista = client.get(base, headers=agente).json()
    assert all(r["base_prezzo"] is None and r["prezzo_consigliato"] is None for r in vista["righe"])
    # L'Agente salva le righe senza vedere la scelta: la scelta e i prezzi restano.
    righe = [{k: x for k, x in r.items() if k in ("tipo", "codice", "descrizione", "unita_misura", "quantita",
             "prezzo_unitario", "regime_iva", "configurazione_id", "voce")} for r in vista["righe"]]
    salvata = client.put(f"{base}/righe", json=righe, headers=agente)
    assert salvata.status_code == 200 and salvata.json()["totale"] == scelta.json()["totale"]
    dopo = client.get(base, headers=ufficio).json()
    assert {r["base_prezzo"] for r in dopo["righe"] if r["tipo"] != TipoRiga.LIBERA} == {"consigliato"}
