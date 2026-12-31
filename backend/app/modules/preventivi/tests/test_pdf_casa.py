"""Layout "Privato - da convincere", detrazione e schede tecniche nel PDF (specifica 04, §4.4 e §4.12, 31/12/2026)."""

import re
from datetime import date
from decimal import Decimal as D
from io import BytesIO

import pytest
from pypdf import PdfReader
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfgen import canvas

from app.core import service as core
from app.core.schemas import Ruolo
from app.modules.configuratore import service as configuratore
from app.modules.configuratore.schemas import Anta, DatiConfigurazione, SchedaDaStampare, SchedeTecniche, VoceListino
from app.modules.preventivi import pdf_casa, pdf_schede, service, vendita
from app.modules.preventivi.schemas import CanaleInvio, Destinatario, Layout, ModificaVersione, RegimeIva, RichiestaInvio
from app.modules.preventivi.tests.conftest import riga

DUE_ANTE = [Anta(apertura="anta_ribalta", lato="sinistra"), Anta(apertura="battente", lato="destra")]
FINESTRA = {"TOM_PROFILI_NEW": ["C77K_TEST"], "TOM_VETRI": ["VETRO_33_NOR_CC_TEST"], "TOM_MANIGLIE_NEW": ["MAN_NOV_QUADRA"]}
SMALTIMENTO = {"TOM_SMALTIMENTO": ["SMALTIMENTO"]}
A_MANO = RichiestaInvio(destinatari=[Destinatario(canale=CanaleInvio.A_MANO)])


@pytest.fixture(autouse=True)
def nessuna_scheda(monkeypatch):
    monkeypatch.setattr(configuratore, "schede_tecniche", lambda s, ids: SchedeTecniche(schede=[], mancanti=[]))


def _articolo(sessione, codice, larghezza, altezza, scelte=None, ante=(), locale=None):
    p = next(p for p in configuratore.elenca_prodotti(sessione) if (p.codice_esterno or p.codice) == codice)
    p = configuratore.get_prodotto(sessione, p.id)
    tutte = {o.codice: [v.codice for v in o.valori if v.id == o.predefinito_id] for o in p.opzioni} | (scelte or {})
    c = configuratore.salva_configurazione(sessione, DatiConfigurazione(
        prodotto_id=p.id, quantita=1, larghezza_mm=larghezza, altezza_mm=altezza, ante=list(ante),
        scelte=[{"opzione": o, "valori": v} for o, v in tutte.items() if v]))
    righe = [r.model_copy(update={"regime_iva": RegimeIva.RIDOTTA_10}) for r in service.voci_configurazione(sessione, c.id)]
    righe[0].locale = locale
    return righe


def _finestra(sessione, locale="Cucina", **altre):
    return _articolo(sessione, "SERR 2 ANTE DK TEST", 1200, 1400, FINESTRA | altre, DUE_ANTE, locale)


def _casa(sessione, preventivo, righe, **scelte):
    v_id = preventivo.versione_corrente_id
    service.imposta_righe(sessione, v_id, righe)
    service.modifica_versione(sessione, v_id, ModificaVersione(layout="casa", **scelte))
    return v_id


def _testo(sessione, v_id) -> str:
    return re.sub(r"\s+", " ", " ".join(p.extract_text() for p in _pagine(sessione, v_id)))


def _pagine(sessione, v_id):
    return PdfReader(BytesIO(service.anteprima_pdf(sessione, v_id))).pages


def _controlla_regole(testo: str) -> None:
    basso = testo.lower()
    for vietato in ("convincere", "chiamiamo", "contattiamo", "la nostra squadra", "rina", "costo reale", "consigliato",
                    "{", "intelligenza artificiale"):
        assert vietato not in basso, vietato
    assert "lo staff Tomellini" in testo


def test_finestre(sessione, preventivo):
    v_id = _casa(sessione, preventivo, _finestra(sessione) + _finestra(sessione, "Soggiorno"))
    testo = _testo(sessione, v_id)
    _controlla_regole(testo)
    for atteso in ("finestre della cucina e del soggiorno", "Finestra in alluminio a 2 ante, anta-ribalta · 120 × 140 cm",
                   "Vetro: Doppio vetro stratificato 3+3 / 3+3", "Maniglia: Novae quadra", "STANZA PER STANZA",
                   "Cosa succede, passo per passo", "Ricambi disponibili per 10 anni", "250 € più IVA", "UNI 11673-3"):
        assert atteso in testo, atteso
    assert "Detrazione fiscale possibile" not in testo
    assert len(_pagine(sessione, v_id)) == 4


def test_presentazione_in_una_pagina_anche_con_molti_testi(sessione, preventivo):
    locali = ("Cucina", "Soggiorno", "Camera matrimoniale", "Cameretta", "Bagno")
    righe = [r for x in locali for r in _finestra(sessione, x, TOM_ZANZARIERE_NEW=["ZANZ_VERT"])]
    pagine = _pagine(sessione, _casa(sessione, preventivo, righe))
    assert "SOA OS6" in pagine[0].extract_text() and "Cosa facciamo e quanto costa" in pagine[1].extract_text()


def test_elenchi_mai_da_soli_in_una_pagina(sessione, preventivo):
    locali = ("Cucina", "Soggiorno", "Camera", "Cameretta", "Bagno")
    for quante in range(3, 6):
        righe = [r for x in locali[:quante] for r in _finestra(sessione, x, **SMALTIMENTO)]
        pagine = [p.extract_text() for p in _pagine(sessione, _casa(sessione, preventivo, righe, detrazione_percentuale=50))]
        assert len(pagine) == 4
        assert any("Già compreso" in p and ("quanto costa" in p or "passo per passo" in p) for p in pagine)


def test_smaltimento_e_smontaggio_solo_se_nel_preventivo(sessione, preventivo):
    v_id = _casa(sessione, preventivo, _finestra(sessione))
    compreso, escluso = _testo(sessione, v_id).split("Non compreso")
    assert "Smaltimento" not in compreso
    assert "Smontaggio dei vecchi serramenti" in escluso and "Smaltimento dei vecchi serramenti" in escluso

    service.imposta_righe(sessione, v_id, _finestra(sessione, **SMALTIMENTO))
    compreso, escluso = _testo(sessione, v_id).split("Non compreso")
    assert "Smaltimento dei vecchi serramenti" in compreso and "Smaltimento" not in escluso
    assert "Smontaggio" in escluso and "già smontato" in escluso


def test_smaltimento_solo_in_una_stanza(sessione, preventivo):
    v_id = _casa(sessione, preventivo, _finestra(sessione, **SMALTIMENTO) + _finestra(sessione, "Bagno"))
    assert "Smaltimento dei vecchi serramenti: cucina" in _testo(sessione, v_id)


@pytest.mark.parametrize("codice, misure, scelte, attesi", [
    ("PAR FERR VERN", (4000, 1000), {}, ("la ringhiera del terrazzo", "PUNTO PER PUNTO")),
    ("INFERR DIS SEMPLICE", (900, 1300), {}, ("inferriata fissa del terrazzo",)),
    ("PERS 2 ANTE TEST", (1200, 1400), {"TOM_PROFILO_PERSIAN": ["T34_TEST"]}, ("lo scuro del terrazzo", "Scuro in alluminio a 2 ante")),
])
def test_altri_articoli_senza_testi_sui_serramenti(sessione, preventivo, codice, misure, scelte, attesi):
    testo = _testo(sessione, _casa(sessione, preventivo, _articolo(sessione, codice, *misure, scelte, locale="Terrazzo")))
    _controlla_regole(testo)
    for atteso in attesi:
        assert atteso in testo, atteso
    presentazione = testo.split("Cosa facciamo")[0]
    assert "vetro" not in presentazione.lower().replace("vetri", "") and "taglio termico" not in presentazione
    assert "Coprifili" not in testo


def test_riga_libera_non_riconosciuta(sessione, preventivo):
    v_id = _casa(sessione, preventivo, [riga(1000)])
    _controlla_regole(_testo(sessione, v_id))
    assert "Nessun articolo riconosciuto: il PDF usa solo testi generali" in service.controllo_pdf(sessione, v_id).avvisi


def test_detrazione(sessione, preventivo):
    ringhiera = _articolo(sessione, "PAR FERR VERN", 4000, 1000, locale="Terrazzo")
    v_id = _casa(sessione, preventivo, _finestra(sessione) + ringhiera, detrazione_percentuale=50)
    v = service.get_versione(sessione, v_id)
    finestra = sum(r.imponibile for r in v.righe[:-len(ringhiera)])
    assert service.controllo_pdf(sessione, v_id).detraibili == [v.righe[0].id]
    testo = _testo(sessione, v_id)
    assert "Detrazione fiscale possibile" in testo and "50% su finestra" in testo
    importo = re.search(r"fino a ([\d.,]+) €", testo)[1]
    assert D(importo.replace(".", "").replace(",", ".")) == (finestra * D("1.1") / 2).quantize(D("0.01"))

    righe = _finestra(sessione) + _articolo(sessione, "PAR FERR VERN", 4000, 1000, locale="Terrazzo")
    righe[0].detraibile = False
    service.imposta_righe(sessione, v_id, righe)
    assert service.controllo_pdf(sessione, v_id).detraibili == []
    assert "Detrazione fiscale possibile" not in _testo(sessione, v_id)


def test_detrazione_tetto_e_scadenza(sessione, preventivo):
    righe = [riga(200000, RegimeIva.RIDOTTA_10, detraibile=True)]
    v_id = _casa(sessione, preventivo, righe, detrazione_percentuale=36)
    testo = _testo(sessione, v_id)
    assert "fino a 34.560,00 €" in testo  # 36% di 96.000
    service.modifica_versione(sessione, v_id, ModificaVersione(valida_fino=date(2028, 1, 1)))
    assert "Detrazione fiscale possibile" not in _testo(sessione, v_id)


def test_scelte_copiate_nella_nuova_versione(sessione, preventivo, senza_servizi):
    righe = _finestra(sessione)
    righe[0].detraibile = False
    v_id = _casa(sessione, preventivo, righe, detrazione_percentuale=50)
    service.invia(sessione, v_id, A_MANO)
    nuova = service.nuova_versione(sessione, preventivo.id).versione_corrente
    assert (nuova.layout, nuova.detrazione_percentuale, nuova.righe[0].detraibile) == (Layout.CASA, 50, False)
    assert service.modifica_versione(sessione, nuova.id, ModificaVersione(detrazione_percentuale=None)).detrazione_percentuale is None


def test_rateazione_solo_se_accesa(sessione, preventivo, monkeypatch):
    v_id = _casa(sessione, preventivo, [riga(40000, RegimeIva.RIDOTTA_10)])
    testo = _testo(sessione, v_id)
    assert "tasso zero in 12 mesi" in testo and "2.500,00 €" in testo and "14.000,00 €" in testo
    assert "0% · 0%" in testo and "contratto Compass" in testo
    service.modifica_versione(sessione, v_id, ModificaVersione(layout="privato"))
    assert "compass" not in _testo(sessione, v_id).lower()
    service.modifica_versione(sessione, v_id, ModificaVersione(layout="casa"))
    monkeypatch.setattr(vendita, "COMPASS_ATTIVO", False)
    assert "compass" not in _testo(sessione, v_id).lower()


@pytest.mark.parametrize("totale", [D("8384.04"), D("1000"), D("30000.01")])
def test_rate_uguali_al_totale(totale):
    piano = pdf_casa.rateazione(totale)
    assert piano["rata"] * 11 + piano["ultima"] == piano["finanziato"] <= 30000
    assert piano["finanziato"] + piano["diretto"] == totale


def test_messaggi_dello_staff(sessione, preventivo, messaggi):
    v_id = _casa(sessione, preventivo, _finestra(sessione))
    service.invia(sessione, v_id, RichiestaInvio(
        destinatari=[Destinatario(canale=CanaleInvio.EMAIL, destinatario="cliente@esempio.test")]))
    inviato = str(messaggi.inviati)
    assert vendita.FIRMA_STAFF in messaggi.inviati[0].testo and "convincere" not in inviato.lower() and "{" not in messaggi.inviati[0].testo


# --- Schede tecniche ---


def _scheda(sessione, titolo, pagine=1, contenuto=None):
    if contenuto is None:
        b = BytesIO()
        c = canvas.Canvas(b)
        for _ in range(pagine):
            c.drawString(100, 700, titolo)
            c.showPage()
        c.save()
        contenuto = b.getvalue()
    documento = core.documenti.salva(sessione, BytesIO(contenuto), "configuratore", f"{titolo}.pdf")
    return SchedaDaStampare(documento_id=documento, titolo=titolo, tipo="profilo", voci=[titolo])


@pytest.fixture
def schede(sessione, monkeypatch):
    chiamate = []
    esito = SchedeTecniche(
        schede=[_scheda(sessione, "Scheda finta profilo", 2), _scheda(sessione, "Scheda rotta", contenuto=b"%PDF-1.4 rotto")],
        mancanti=[VoceListino(gruppo="TOM_VETRI", gruppo_nome="Vetri", codice="V", nome="Vetro finto")])
    monkeypatch.setattr(configuratore, "schede_tecniche", lambda s, ids: chiamate.append(ids) or esito)
    return chiamate


def _link(sessione, v_id) -> list[str]:
    return [a.get_object()["/A"]["/URI"] for p in _pagine(sessione, v_id) for a in p.get("/Annots") or []
            if "/schede/" in a.get_object().get("/A", {}).get("/URI", "")]


@pytest.mark.parametrize("layout, attese", [("casa", 2), ("privato", 2), ("azienda", 0)])
def test_schede_con_anteprima_e_link_solo_ai_privati(sessione, preventivo, schede, layout, attese):
    v_id = _casa(sessione, preventivo, _finestra(sessione) + _finestra(sessione, "Bagno"))
    service.modifica_versione(sessione, v_id, ModificaVersione(layout=layout))
    ultima = _pagine(sessione, v_id)[-1].extract_text()
    assert ultima.count("Clicca qui per vedere") == attese
    assert ("Scheda finta profilo" in ultima) == bool(attese)
    if attese:
        assert len(schede) == 1 and len(schede[0]) == 2  # una chiamata con tutte le configurazioni
        assert len(set(_link(sessione, v_id))) == attese
        assert "Scheda rotta" in ultima  # senza anteprima, con il link


def test_link_apre_solo_quella_scheda_senza_accesso(sessione, preventivo, schede, client):
    v_id = _casa(sessione, preventivo, _finestra(sessione))
    altro = core.documenti.salva(sessione, BytesIO(b"%PDF-1.4 riservato"), "preventivi", "riservato.pdf")
    sessione.commit()
    percorso = "/api/preventivi" + _link(sessione, v_id)[0].split("/api/preventivi")[1]
    r = client.get(percorso)
    assert r.status_code == 200 and r.content.startswith(b"%PDF") and r.headers["content-type"] == "application/pdf"
    codice = percorso.rpartition("/")[2]
    contraffatto = service.codice_scheda(altro)[:22] + codice[22:]
    for errato in (codice[:-1], codice[:22], contraffatto, str(altro), "è" * 44, "x"):
        assert client.get(f"/api/preventivi/schede/{errato}").status_code == 404


def test_pagina_delle_schede_come_primo_pdf_dopo_l_avvio(monkeypatch):
    monkeypatch.setattr(pdfmetrics, "_fonts", {})  # caratteri non ancora caricati
    assert pdf_schede.pagina([pdf_schede.SchedaPdf("Profilo", "https://esempio.test/x")])


def test_controllo_pdf_dalla_api(sessione, preventivo, schede, client, token_di):
    v_id = _casa(sessione, preventivo, _finestra(sessione, TOM_MANIGLIE_NEW=[]))
    sessione.commit()
    r = client.get(f"/api/preventivi/versioni/{v_id}/controllo-pdf", headers=token_di(client, Ruolo.UFFICIO))
    assert r.status_code == 200
    avvisi = r.json()["avvisi"]
    assert "Cucina: maniglia non scelta, nel PDF non compare" in avvisi
    assert "Schede tecniche mancanti: Vetro finto" in avvisi
    assert len(r.json()["detraibili"]) == 1
