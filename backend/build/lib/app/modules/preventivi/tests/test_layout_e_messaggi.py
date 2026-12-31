"""Layout privato e azienda del PDF, messaggi di invio e promemoria (specifica 04, §4.4 e §4.5, 23/12/2026)."""

from datetime import timedelta

import pytest

from app.modules.anagrafiche import service as anagrafiche
from app.modules.anagrafiche.schemas import DatiSoggetto, TipoSoggetto
from app.modules.preventivi import calcoli, pdf, sequenza, service, vendita
from app.modules.preventivi.models import Versione
from app.modules.preventivi.schemas import (
    CanaleInvio,
    DatiTestoModello,
    Destinatario,
    Layout,
    ModificaVersione,
    NuovoPreventivo,
    RichiestaInvio,
    TipoTesto,
)
from app.modules.preventivi.tests.conftest import riga
from app.modules.preventivi.tests.test_pdf_layout import _testi

EMAIL = Destinatario(canale=CanaleInvio.EMAIL, destinatario="cliente@esempio.test")
WHATSAPP = Destinatario(canale=CanaleInvio.WHATSAPP, destinatario="333 000 0000")


@pytest.fixture
def preventivo_azienda(sessione):
    s = anagrafiche.crea_soggetto(sessione, DatiSoggetto(tipo=TipoSoggetto.AZIENDA, ragione_sociale="Impresa Prova Srl"))
    p = service.crea_preventivo(sessione, NuovoPreventivo(soggetto_id=s.id))
    service.imposta_righe(sessione, p.versione_corrente_id, [riga(1000)])
    return p


def _pagine(sessione, versione_id, monkeypatch) -> str:
    """Testo di tutto il PDF, prima dell'impaginazione."""
    parti = []
    vera = pdf.SimpleDocTemplate.build
    monkeypatch.setattr(pdf.SimpleDocTemplate, "build", lambda d, p, **k: parti.append(_testi(p)) or vera(d, p, **k))
    assert service.anteprima_pdf(sessione, versione_id).startswith(b"%PDF")
    return parti[-1]


def test_layout_dal_tipo_di_cliente(sessione, preventivo, preventivo_azienda):
    assert preventivo.versione_corrente.layout == Layout.PRIVATO
    assert preventivo_azienda.versione_corrente.layout == Layout.AZIENDA


def test_layout_scelto_salvato_e_copiato(sessione, preventivo, senza_servizi):
    v_id = preventivo.versione_corrente_id
    assert service.modifica_versione(sessione, v_id, ModificaVersione(layout="azienda")).layout == Layout.AZIENDA
    service.invia(sessione, v_id, RichiestaInvio(destinatari=[Destinatario(canale=CanaleInvio.A_MANO)]))
    assert service.nuova_versione(sessione, preventivo.id).versione_corrente.layout == Layout.AZIENDA


def test_invio_salva_il_layout_proposto(sessione, preventivo, senza_servizi):
    v_id = preventivo.versione_corrente_id
    assert sessione.get(Versione, v_id).pre_ver_layout is None
    service.invia(sessione, v_id, RichiestaInvio(destinatari=[Destinatario(canale=CanaleInvio.A_MANO)]))
    assert sessione.get(Versione, v_id).pre_ver_layout == "privato"


def test_pdf_privato_e_azienda(sessione, preventivo, monkeypatch):
    v_id = preventivo.versione_corrente_id
    privato = _pagine(sessione, v_id, monkeypatch)
    assert "La sua casa merita" in privato and "Cosa succede dopo la sua conferma" in privato
    assert "Gentile Anna Prova" in privato and "{" not in privato
    service.modifica_versione(sessione, v_id, ModificaVersione(layout="azienda"))
    azienda = _pagine(sessione, v_id, monkeypatch)
    assert "Vi sottoponiamo la nostra offerta" in azienda and "Distinti saluti" in azienda
    for testo in ("La sua casa", "Cosa succede", *(t for t, _ in vendita.VANTAGGI), "Gentile"):
        assert testo not in azienda
    for testo in (privato, azienda):
        assert "Perché per lei" not in testo and "codice" not in testo.lower().replace("codice della privacy", "")


def test_pdf_senza_foto(sessione, preventivo, monkeypatch, tmp_path):
    monkeypatch.setattr(pdf, "FOTO", tmp_path)
    assert service.anteprima_pdf(sessione, preventivo.versione_corrente_id).startswith(b"%PDF")


def test_introduzione_scritta_dall_ufficio(sessione, preventivo, monkeypatch):
    v_id = preventivo.versione_corrente_id
    service.modifica_versione(sessione, v_id, ModificaVersione(testo_introduttivo="Offerta {numero} per {cliente} {altro}"))
    testo = _pagine(sessione, v_id, monkeypatch)
    assert f"Offerta {preventivo.numero} per " in testo and "{altro}" in testo  # le graffe sconosciute restano


def test_messaggi_per_layout_e_canale(sessione, preventivo, preventivo_azienda, messaggi):
    service.invia(sessione, preventivo.versione_corrente_id, RichiestaInvio(destinatari=[EMAIL, WHATSAPP]))
    email, whatsapp = messaggi.inviati
    assert email.oggetto == f"Preventivo {preventivo.numero}: la soluzione per la sua casa"
    assert email.testo.startswith("Gentile Anna Prova,") and "{" not in email.testo + whatsapp.testo
    assert whatsapp.testo.startswith("Buongiorno") and len(whatsapp.testo) < len(email.testo)
    # Il modello approvato da Meta e i suoi tre parametri non cambiano.
    assert whatsapp.modello_meta == "invio_preventivo"
    assert whatsapp.parametri_modello[:2] == [preventivo.numero, "1"] and len(whatsapp.parametri_modello) == 3

    service.invia(sessione, preventivo_azienda.versione_corrente_id, RichiestaInvio(destinatari=[EMAIL]))
    assert messaggi.inviati[2].oggetto.startswith("Offerta ")
    assert messaggi.inviati[2].testo.startswith("Spett.le Impresa Prova Srl,")


def test_messaggio_scritto_o_modello_vincono(sessione, preventivo, preventivo_azienda, messaggi):
    service.crea_testo_modello(sessione, DatiTestoModello(
        nome="Invio", tipo=TipoTesto.MESSAGGIO_INVIO, testo="Ecco il {numero}, scade il {scadenza}", predefinito=True,
    ))
    service.invia(sessione, preventivo.versione_corrente_id, RichiestaInvio(destinatari=[EMAIL]))
    assert messaggi.inviati[0].testo.startswith(f"Ecco il {preventivo.numero}, scade il ")
    service.invia(sessione, preventivo_azienda.versione_corrente_id, RichiestaInvio(destinatari=[EMAIL], messaggio="A mano"))
    assert messaggi.inviati[1].testo == "A mano"


def test_promemoria_del_layout(sessione, preventivo_azienda, messaggi, monkeypatch):
    monkeypatch.setattr(calcoli, "lavorativo", lambda _giorno: True)
    v = service.invia(sessione, preventivo_azienda.versione_corrente_id, RichiestaInvio(destinatari=[EMAIL]))
    sessione.get(Versione, v.id).pre_ver_valida_fino = service._oggi() + timedelta(days=3)
    sessione.flush()
    (pronto,) = sequenza.da_inviare(sessione)
    assert pronto.canale == "email" and pronto.destinatario == "cliente@esempio.test"
    assert pronto.oggetto == f"Scadenza offerta {preventivo_azienda.numero}" and "scade il" in pronto.testo
    assert len(messaggi.inviati) == 1  # solo il preventivo
