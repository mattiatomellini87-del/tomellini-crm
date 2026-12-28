"""Scheda lavoro per i tecnici: il preventivo firmato senza importi (specifica 04, §4.9)."""

import uuid
from decimal import Decimal as D

import pytest
from sqlalchemy import text

from app.core.db import motore
from app.modules.anagrafiche import service as anagrafiche
from app.modules.anagrafiche.schemas import DatiIndirizzo, TipoIndirizzo
from app.modules.configuratore import service as configuratore
from app.modules.configuratore.schemas import DatiConfigurazione
from app.modules.preventivi import pdf_lavoro, service
from app.modules.preventivi.schemas import (
    CanaleInvio,
    DatiAccettazione,
    Destinatario,
    ElementoLavoro,
    MetodoFirma,
    ModificaPreventivo,
    ModificaVersione,
    RichiestaInvio,
    SchedaLavoro,
    TipoRiga,
    VoceLavoro,
)
from app.modules.preventivi.tests.conftest import riga
from app.modules.preventivi.tests.test_pdf_layout import _testi


@pytest.fixture(autouse=True)
def pulizia_configurazioni():
    yield
    with motore().begin() as conn:
        conn.execute(text("TRUNCATE preventivi.righe, configuratore.configurazioni CASCADE"))


def _firma(sessione, versione_id):
    service.invia(sessione, versione_id, RichiestaInvio(destinatari=[Destinatario(canale=CanaleInvio.A_MANO)]))
    service.registra_accettazione(
        sessione, versione_id, DatiAccettazione(metodo=MetodoFirma.PDF_FIRMATO_CLIENTE), b"%PDF-1.4 prova", "firmato.pdf",
    )


@pytest.fixture
def firmato(sessione, cliente, preventivo):
    """Preventivo firmato con un prodotto, sconti, pagamento, note interne e righe da non mostrare."""
    p = next(p for p in configuratore.elenca_prodotti(sessione) if p.codice_esterno == "SERR 1 ANTA DK TEST")
    p = configuratore.get_prodotto(sessione, p.id)
    scelte = [{"opzione": o.codice, "valori": [v.codice for v in o.valori if v.id == o.predefinito_id]}
              for o in p.opzioni]
    cfg = configuratore.salva_configurazione(sessione, DatiConfigurazione(
        prodotto_id=p.id, quantita=3, larghezza_mm=980, altezza_mm=1260, scelte=scelte))
    prodotto = service.voci_configurazione(sessione, cfg.id)
    prodotto[0] = prodotto[0].model_copy(update={"locale": "Cucina"})
    # Residenza del cliente, diversa dal cantiere: i tecnici non la devono vedere (Mattia, 26/12/2026).
    anagrafiche.aggiungi_indirizzo(sessione, cliente["id"], DatiIndirizzo(
        tipo=TipoIndirizzo.RESIDENZA, via="Via Privata segreta 9", cap="37121", comune="Verona"))
    v_id = preventivo.versione_corrente_id
    service.imposta_righe(sessione, v_id, [
        riga(0, tipo=TipoRiga.SEZIONE, descrizione="Piano terra"),
        *prodotto,
        riga("777.77", descrizione="Riga nascosta", nascondi_pdf=True),
        riga("43.21", tipo=TipoRiga.SCONTO, descrizione="Sconto fiera"),
        riga("654.32", descrizione="Soglia in marmo", quantita=2, unita_misura="pz"),
    ])
    service.modifica_versione(sessione, v_id, ModificaVersione(
        sconto_percentuale=D("5"), pagamento="Pagamento segreto", condizioni="Condizioni segrete",
        testo_introduttivo="Introduzione segreta"))
    service.modifica_preventivo(sessione, preventivo.id, ModificaPreventivo(note_interne="Nota segreta"))
    _firma(sessione, v_id)
    return v_id


def _campi(modello) -> set[str]:
    return set(modello.model_fields)


def test_nessun_campo_di_importo():
    assert _campi(VoceLavoro) == {"descrizione", "quantita", "unita_misura"}
    assert _campi(ElementoLavoro) == {
        "tipo", "numero", "locale", "codice", "descrizione", "quantita", "unita_misura", "larghezza_mm", "altezza_mm",
        "disegno", "voci",
    }
    assert _campi(SchedaLavoro) == {
        "versione_id", "preventivo_id", "numero", "revisione", "oggetto", "firmata_il", "cliente", "referente",
        "telefono", "elementi",
    }


def test_solo_versioni_firmate(sessione, preventivo):
    v_id = preventivo.versione_corrente_id
    for versione in (v_id, uuid.uuid4()):
        assert service.scheda_lavoro(sessione, versione) is None
        assert service.scheda_lavoro_pdf(sessione, versione) is None
    service.invia(sessione, v_id, RichiestaInvio(destinatari=[Destinatario(canale=CanaleInvio.A_MANO)]))
    assert service.scheda_lavoro(sessione, v_id) is None


def test_dati_del_lavoro(sessione, firmato):
    s = service.scheda_lavoro(sessione, firmato)
    assert s.cliente and s.referente == "Anna Prova"
    assert s.oggetto == "Serramenti di prova" and s.firmata_il is not None
    sezione, finestra, soglia = s.elementi
    assert (sezione.tipo, sezione.numero, sezione.descrizione) == ("sezione", None, "Piano terra")
    assert (finestra.numero, finestra.locale, finestra.quantita) == (1, "Cucina", 3)
    assert (finestra.larghezza_mm, finestra.altezza_mm) == (980, 1260)
    assert finestra.disegno.startswith("data:image/svg+xml;base64,")
    assert finestra.voci and {x.unita_misura for x in (finestra, *finestra.voci)} == {"pz"}  # l'articolo è al mq
    # Lo sconto è la posizione 2 nel PDF del cliente: qui manca, ma i numeri restano gli stessi.
    assert (soglia.numero, soglia.descrizione, soglia.quantita, soglia.unita_misura) == (3, "Soglia in marmo", 2, "pz")


def test_niente_importi_ne_testi_riservati(sessione, firmato, monkeypatch):
    v = service.get_versione(sessione, firmato)
    assert "segreta" in v.cliente_snapshot["indirizzo"]  # c'è nel preventivo, non deve uscire nella scheda
    importi = {x for r in v.righe for x in (r.prezzo_unitario, r.prezzo_listino, r.imponibile) if x}
    importi |= {v.totale, v.totale_imponibile, v.totale_iva}
    parti = []
    vera = pdf_lavoro.SimpleDocTemplate.build
    monkeypatch.setattr(pdf_lavoro.SimpleDocTemplate, "build",
                        lambda d, p, **k: parti.append(_testi(p)) or vera(d, p, **k))
    assert service.scheda_lavoro_pdf(sessione, firmato).startswith(b"%PDF")
    service.scheda_lavoro_pdf(sessione, firmato, indirizzo_cantiere="Via del Cantiere 5, Verona")
    assert "Cantiere:" not in parti[0] and "Via del Cantiere 5" in parti[1]
    scheda = service.scheda_lavoro(sessione, firmato)
    senza_disegni = scheda.model_copy(update={
        "elementi": [e.model_copy(update={"disegno": None}) for e in scheda.elementi]})
    for uscita in (senza_disegni.model_dump_json(), parti[0]):
        assert "Soglia in marmo" in uscita and "Cucina" in uscita
        for vietato in ("€", "segret", "Via Finta", "Sconto", "Riga nascosta", "IVA"):
            assert vietato not in uscita, vietato
        for importo in importi:
            for scritto in (f"{importo:.2f}", f"{importo:.2f}".replace(".", ","), f"{importo:,.2f}"):
                assert scritto not in uscita, scritto


def test_pdf_di_piu_versioni(sessione, preventivo, firmato, monkeypatch):
    variante = service.nuova_variante(sessione, preventivo.id)
    service.imposta_righe(sessione, variante.versione_corrente_id, [riga(10, descrizione="Lavoro in più")])
    schede = []
    vera = pdf_lavoro.genera
    monkeypatch.setattr(pdf_lavoro, "genera", lambda s, *a: schede.append(s) or vera(s, *a))
    service.scheda_lavoro_pdf(sessione, firmato, variante.versione_corrente_id)
    _firma(sessione, variante.versione_corrente_id)
    service.scheda_lavoro_pdf(sessione, firmato, variante.versione_corrente_id)
    assert [len(s) for s in schede] == [1, 2]


def test_articolo_a_mq_nelle_stampe_e_nelle_righe(sessione, firmato, monkeypatch):
    """Articolo a mq: Pz = pezzi, Qtà = mq fatturati (minimo compreso), prezzo al mq. Totali fermi (Mattia, 28/12/2026)."""
    salvate = service.repository.righe_di(sessione, firmato)
    stampate = {}
    monkeypatch.setattr(service.pdf, "genera", lambda dati: stampate.update(cliente=dati.righe) or b"")
    monkeypatch.setattr(service.pdf_interno, "genera", lambda dati: stampate.update(interna=dati.voci) or b"")
    service.anteprima_pdf(sessione, firmato)
    service.stampa_interna(sessione, firmato)
    schermo = service.get_versione(sessione, firmato).righe
    assert [r.totale for r in stampate["cliente"]] == [r.pre_rig_totale for r in salvate]
    profili = 0
    for salvata, cliente, interna, riga_info in zip(
            salvate, stampate["cliente"], stampate["interna"], schermo, strict=True):
        if not salvata.pre_rig_cfg_cnf_id:
            assert cliente.quantita == salvata.pre_rig_quantita and cliente.pezzi is None
            assert riga_info.fatturata_per_pezzo is None
            continue
        assert riga_info.quantita == interna.quantita == 3  # la quantità salvata sono i pezzi
        assert riga_info.prezzo_unitario == interna.prezzo_unitario == salvata.pre_rig_prezzo_unitario
        assert riga_info.unita_misura == cliente.unita_misura
        if salvata.pre_rig_voce == "TOM_PROFILI_NEW":
            profili += 1
            assert (cliente.pezzi, cliente.quantita, cliente.unita_misura) == (3, D("4.5"), "mq")  # minimo 1,5 mq
            assert cliente.quantita * cliente.prezzo_unitario == cliente.totale
        elif (salvata.pre_rig_voce or "").startswith("TOM_TRASPORTO"):
            assert (cliente.pezzi, cliente.quantita, cliente.unita_misura) == (None, 3, "pz")
    assert profili == 1


def test_articolo_a_pezzi_e_quantita_scritte_a_mano(sessione, preventivo):
    a_pezzi = next(p for p in configuratore.elenca_prodotti(sessione) if p.codice_esterno and p.unita_misura == "pz"
                   and not configuratore.get_prodotto(sessione, p.id).opzioni)
    a_mq = next(p for p in configuratore.elenca_prodotti(sessione) if p.codice_esterno == "SERR 1 ANTA DK TEST")
    a_mq = configuratore.get_prodotto(sessione, a_mq.id)
    scelte = [{"opzione": o.codice, "valori": [v.codice for v in o.valori if v.id == o.predefinito_id]}
              for o in a_mq.opzioni]
    pezzi, mq = (configuratore.salva_configurazione(sessione, DatiConfigurazione(
        prodotto_id=p.id, quantita=2, larghezza_mm=980, altezza_mm=1260, scelte=s))
        for p, s in ((a_pezzi, []), (a_mq, scelte)))
    a_mano = [r.model_copy(update={"quantita": D("3.70")}) for r in service.voci_configurazione(sessione, mq.id)]
    righe = service.imposta_righe(sessione, preventivo.versione_corrente_id, [
        *service.voci_configurazione(sessione, pezzi.id), *a_mano]).righe
    assert {(r.unita_misura, r.fatturata_per_pezzo) for r in righe if r.configurazione_id == pezzi.id} == {("pz", None)}
    assert {(r.unita_misura, r.quantita, r.fatturata_per_pezzo) for r in righe if r.configurazione_id == mq.id} == {
        ("mq", D("3.70"), None)}
