"""Stampa "Interno": listino e consigliato con composizione e fonte, solo per l'ufficio (specifica 04, §4.4)."""

from decimal import Decimal as D

import pytest
from pydantic import ValidationError
from sqlalchemy import text

from app.core.db import motore
from app.core.schemas import Ruolo
from app.modules.configuratore import service as configuratore
from app.modules.configuratore.schemas import DatiConfigurazione, FonteConsigliata, TipoFonte
from app.modules.preventivi import pdf, pdf_interno, service
from app.modules.preventivi.models import Versione
from app.modules.preventivi.schemas import CanaleInvio, Destinatario, ModificaVersione, RichiestaInvio, TipoRiga
from app.modules.preventivi.tests.conftest import riga
from app.modules.preventivi.tests.test_pdf_layout import _testi


@pytest.fixture(autouse=True)
def pulizia_configurazioni():
    yield
    with motore().begin() as conn:
        conn.execute(text("TRUNCATE preventivi.righe, configuratore.configurazioni CASCADE"))


@pytest.fixture
def articolo(sessione):
    """Finestra a 1 anta del listino Tomellini con le scelte predefinite, 3 pezzi."""
    p = next(p for p in configuratore.elenca_prodotti(sessione) if p.codice_esterno == "SERR 1 ANTA DK TEST")
    p = configuratore.get_prodotto(sessione, p.id)
    scelte = [{"opzione": o.codice, "valori": [v.codice for v in o.valori if v.id == o.predefinito_id]}
              for o in p.opzioni]
    return configuratore.salva_configurazione(sessione, DatiConfigurazione(
        prodotto_id=p.id, quantita=3, larghezza_mm=980, altezza_mm=1260, scelte=scelte))


def _dati(sessione, versione_id, monkeypatch) -> pdf_interno.DatiInterno:
    letti = []
    vera = pdf_interno.genera
    monkeypatch.setattr(pdf_interno, "genera", lambda d: letti.append(d) or vera(d))
    nome, contenuto = service.stampa_interna(sessione, versione_id)
    monkeypatch.setattr(pdf_interno, "genera", vera)
    assert nome.startswith("INTERNO-") and contenuto.startswith(b"%PDF")
    return letti[0]


def _fonte(importo, tipo=TipoFonte.INTERNET, **altro) -> FonteConsigliata:
    return FonteConsigliata(opzione_codice="X", valore_codice="Y", tipo_fonte=tipo,
                            importo_consigliato=None if importo is None else D(importo), **altro)


COMPOSTA = {"costo_materiale": D("70"), "ore_officina": D("0"), "ore_montaggio": D("1"), "manodopera": D("30"),
            "costi_generali": D("10"), "utile": D("22")}


def test_consigliato_sommato_solo_se_completo():
    c = pdf_interno.consigliato_da([_fonte("132", fonte_breve="Internet: prova.it", **COMPOSTA)] * 2)
    assert (c.importo, c.fonte, c.dettaglio) == (D("264"), "internet", "prova.it")
    assert c.composizione["costo_materiale"] == D("140") and c.composizione["ore_montaggio"] == D("2")
    assert sum(v for k, v in c.composizione.items() if not k.startswith("ore_")) == c.importo
    c = pdf_interno.consigliato_da([_fonte("132", **COMPOSTA), _fonte("10", TipoFonte.STIMA_IA)])
    assert c.fonte == pdf_interno.DIVERSE and c.composizione is None and c.importo == D("142")
    assert pdf_interno.consigliato_da([_fonte("10", None)]).fonte is None
    c = pdf_interno.consigliato_da([_fonte("10"), _fonte(None)])
    assert c.fonte == pdf_interno.INCOMPLETO and c.importo is None
    assert pdf_interno.consigliato_da([]).fonte == pdf_interno.NESSUNO


def test_articolo_con_fonte_composizione_e_totali(sessione, preventivo, articolo, monkeypatch):
    v_id = preventivo.versione_corrente_id
    v = service.imposta_righe(sessione, v_id, [*service.voci_configurazione(sessione, articolo.id), riga(100)])
    dati = _dati(sessione, v_id, monkeypatch)
    profilo = next(x for x in dati.voci if x.voce == "TOM_PROFILI_NEW")
    c = profilo.consigliato
    # Materiale al m² vero e 5 ore di officina a serramento, senza ore di cantiere (spec 03, P.16).
    assert (c.importo, c.fonte) == (D("713.88"), "listino_fornitore") and c.dettaglio
    assert (c.composizione["ore_officina"], c.composizione["ore_montaggio"]) == (5, 0)
    assert sum(x for k, x in c.composizione.items() if not k.startswith("ore_")) == c.importo
    assert profilo.totale_consigliato == D("2141.64") and profilo.fonte_prezzo == "Listino Tomellini"
    # Tutti i consigliati del Configuratore finiscono in una riga, una volta sola.
    fonti = configuratore.fonti_consigliate(sessione, articolo.id)
    assert sum(x.consigliato.importo or 0 for x in dati.voci) == sum(f.importo_consigliato or 0 for f in fonti)
    a_mano = dati.voci[-1]
    assert a_mano.fonte_prezzo == "Riga scritta a mano" and a_mano.consigliato.fonte == pdf_interno.NESSUNO
    assert a_mano.totale_consigliato == D("100")
    assert sum(x.totale or 0 for x in dati.voci) == v.totale_imponibile


def test_voce_tolta_non_finisce_nell_articolo(sessione, preventivo, articolo, monkeypatch):
    v_id = preventivo.versione_corrente_id
    righe = [r for r in service.voci_configurazione(sessione, articolo.id) if r.voce != "TOM_PROFILI_NEW"]
    service.imposta_righe(sessione, v_id, righe)
    dati = _dati(sessione, v_id, monkeypatch)
    assert dati.voci[0].voce == "ARTICOLO" and dati.voci[0].consigliato.importo is None


def test_testi_del_foglio(sessione, preventivo, articolo, monkeypatch):
    v_id = preventivo.versione_corrente_id
    righe = service.voci_configurazione(sessione, articolo.id)
    i = next(i for i, r in enumerate(righe) if r.voce == "TOM_PROFILI_NEW")
    righe[i] = righe[i].model_copy(update={"nascondi_pdf": True, "prezzo_unitario": righe[i].prezzo_unitario - 1})
    sconto = riga(50, tipo=TipoRiga.SCONTO, descrizione="Sconto fiera")
    service.imposta_righe(sessione, v_id, [*righe, sconto])
    service.modifica_versione(sessione, v_id, ModificaVersione(sconto_percentuale=D("5")))
    parti = []
    vera = pdf_interno.SimpleDocTemplate.build
    monkeypatch.setattr(pdf_interno.SimpleDocTemplate, "build",
                        lambda d, p, **k: parti.append(_testi(p)) or vera(d, p, **k))
    service.stampa_interna(sessione, v_id)
    foglio = parti[-1]
    for atteso in ("Consigliato", "Listino fornitore", "Non stampata al cliente", "Modificato a mano",
                   "Totale posizione · Listino", "Totale posizione · Consigliato", "Sconti in euro",
                   "Sconto sul preventivo 5%", "Manod. 30 €/h", "Generali 10%", "Utile 20%"):
        assert atteso in foglio, atteso
    # Il PDF del cliente non mostra nulla di interno.
    monkeypatch.setattr(pdf.SimpleDocTemplate, "build", lambda d, p, **k: parti.append(_testi(p)) or vera(d, p, **k))
    service.anteprima_pdf(sessione, v_id)
    for vietato in ("Consigliato", "Listino", "Stima IA", "Internet", "Utile", "Generali 10%", "INTERNO"):
        assert vietato not in parti[-1], vietato


def test_non_cambia_la_versione_e_non_si_invia(sessione, preventivo, senza_servizi):
    v_id = preventivo.versione_corrente_id
    with pytest.raises(ValidationError):
        ModificaVersione(layout="interno")
    service.stampa_interna(sessione, v_id)
    v = sessione.get(Versione, v_id)
    assert v.pre_ver_layout is None and v.pre_ver_cor_doc_id is None and v.pre_ver_bloccata_il is None
    service.invia(sessione, v_id, RichiestaInvio(destinatari=[Destinatario(canale=CanaleInvio.A_MANO)]))
    documento = v.pre_ver_cor_doc_id
    service.stampa_interna(sessione, v_id)  # anche dopo l'invio, senza toccare il PDF del cliente
    assert v.pre_ver_cor_doc_id == documento and v.pre_ver_layout == "privato"


def test_solo_amministratore_e_ufficio(client, token_di, sessione, preventivo):
    sessione.commit()
    percorso = f"/api/preventivi/versioni/{preventivo.versione_corrente_id}/stampa-interna"
    r = client.get(percorso, headers=token_di(client, Ruolo.UFFICIO))
    assert r.status_code == 200 and r.content.startswith(b"%PDF")
    assert 'filename="INTERNO-' in r.headers["content-disposition"]
    assert client.get(percorso, headers=token_di(client, Ruolo.AMMINISTRATORE)).status_code == 200
    for ruolo in (Ruolo.AGENTE, Ruolo.CANTIERE):
        assert client.get(percorso, headers=token_di(client, ruolo)).status_code == 403
