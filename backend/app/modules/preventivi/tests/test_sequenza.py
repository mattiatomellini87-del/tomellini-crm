"""Messaggi preparati dal CRM e inviati da una persona, rifiuto (specifica 04, §4.10)."""

import uuid
from datetime import UTC, date, datetime, timedelta

import pytest

from app.modules.anagrafiche import service as anagrafiche
from app.modules.anagrafiche.schemas import (
    Canale,
    DatiSoggetto,
    Direzione,
    FiltriTimeline,
    ModificaSoggetto,
    NuovoContatto,
    TipoSoggetto,
)
from app.modules.preventivi import sequenza, service, vendita
from app.modules.preventivi.models import Preventivo, Versione
from app.modules.preventivi.schemas import (
    CanaleInvio,
    DatiRifiuto,
    DatiTrasformaInCommessa,
    Destinatario,
    EsitoMessaggio,
    MotivoRifiuto,
    NuovoPreventivo,
    RichiestaInvio,
    TipoInvio,
)
from app.modules.preventivi.tests.conftest import riga

WHATSAPP = Destinatario(canale=CanaleInvio.WHATSAPP, destinatario="333 000 0000")
EMAIL = Destinatario(canale=CanaleInvio.EMAIL, destinatario="cliente@esempio.test")
A_MANO = Destinatario(canale=CanaleInvio.A_MANO)


@pytest.fixture
def oggi(monkeypatch):
    """Imposta il giorno: oggi(4) = quattro giorni dopo l'emissione (lunedì 1/2/2027), alle 10 in Italia."""
    def imposta(giorni):
        adesso = datetime(2027, 2, 1, 9, tzinfo=UTC) + timedelta(days=giorni)
        monkeypatch.setattr(service, "_adesso", lambda: adesso)
    imposta(0)
    return imposta


@pytest.fixture
def inviato(sessione, oggi, preventivo, messaggi):
    service.invia(sessione, preventivo.versione_corrente_id, RichiestaInvio(destinatari=[WHATSAPP, EMAIL]))
    messaggi.inviati.clear()
    return preventivo


def _pronti(sessione, oggi, giorni):
    oggi(giorni)
    return sequenza.da_inviare(sessione)


def _tipi(sessione, oggi, giorni):
    return [m.tipo for m in _pronti(sessione, oggi, giorni)]


def _registra(sessione, m, inviato=True, testo=None):
    sequenza.registra(sessione, m.versione_id, EsitoMessaggio(tipo=m.tipo, inviato=inviato, testo=testo))


def _scrive(sessione, cliente, canale, mittente, quando):
    anagrafiche.registra_contatto(sessione, NuovoContatto(
        canale=canale, direzione=Direzione.ENTRATA, data_ora=quando, testo="Buongiorno",
        id_esterno=uuid.uuid4().hex, soggetto_id=cliente["id"], mittente=mittente,
    ))


def test_prepara_e_non_invia(sessione, inviato, cliente, messaggi, oggi):
    assert _pronti(sessione, oggi, 3) == []
    (m,) = _pronti(sessione, oggi, 4)
    assert (m.tipo, m.canale, m.destinatario) == ("sollecito", "whatsapp", "+393330000000")
    assert m.testo.endswith("Lo staff di Tomellini Corporation") and "{" not in m.testo and inviato.numero in m.testo
    assert sequenza.stato(sessione, inviato.id).pronto == m

    _registra(sessione, m, testo="Testo corretto")
    assert _pronti(sessione, oggi, 5) == [] and messaggi.inviati == []
    invio = service.get_versione(sessione, m.versione_id).invii[-1]
    assert (invio.tipo, invio.stato, invio.messaggio) == ("sollecito", "inviato", "Testo corretto")
    (contatto,) = anagrafiche.timeline(sessione, cliente["id"], FiltriTimeline(direzione=Direzione.USCITA))
    assert contatto.testo == "Testo corretto" and contatto.canale == "whatsapp"
    with pytest.raises(service.ErrorePreventivi, match="non è più da inviare"):
        _registra(sessione, m)
    assert _tipi(sessione, oggi, 14) == ["feedback"]
    assert _tipi(sessione, oggi, 21) == []


def test_giorni_dal_primo_invio_non_dalla_data_scritta(sessione, preventivo, messaggi, oggi):
    service.invia(sessione, preventivo.versione_corrente_id,
                  RichiestaInvio(destinatari=[EMAIL], data_emissione=date(2027, 1, 25)))
    assert _tipi(sessione, oggi, 3) == []
    assert _tipi(sessione, oggi, 4) == ["sollecito"]


def test_salta(sessione, inviato, cliente, oggi):
    (m,) = _pronti(sessione, oggi, 4)
    _registra(sessione, m, inviato=False)
    assert _pronti(sessione, oggi, 5) == []
    assert service.get_versione(sessione, m.versione_id).invii[-1].stato == "saltato"
    assert anagrafiche.timeline(sessione, cliente["id"], FiltriTimeline(direzione=Direzione.USCITA)) == []


def test_testi_senza_telefonate_ne_frasi_per_fermare():
    for testo in vendita.TESTI_SEQUENZA.values():
        assert not any(p in testo.lower() for p in ("chiam", "telefon", "045", "stop", "ricontatt", "€", "altri messaggi"))


@pytest.mark.parametrize(("canale", "mittente"), [("email", "anna@esempio.test"), ("whatsapp", "+393331112222")])
def test_canale_con_cui_ha_scritto_il_cliente(sessione, preventivo, cliente, messaggi, oggi, canale, mittente):
    _scrive(sessione, cliente, Canale(canale), mittente, datetime(2027, 1, 30, 9, tzinfo=UTC))
    altro = WHATSAPP if canale == "email" else EMAIL
    service.invia(sessione, preventivo.versione_corrente_id, RichiestaInvio(destinatari=[altro]))
    (m,) = _pronti(sessione, oggi, 4)
    assert (m.canale, m.destinatario) == (canale, mittente)


def test_senza_recapiti_si_prepara_lo_stesso(sessione, oggi, messaggi):
    s = anagrafiche.crea_soggetto(sessione, DatiSoggetto(tipo=TipoSoggetto.PRIVATO, nome="Senza", cognome="Recapiti"))
    p = service.crea_preventivo(sessione, NuovoPreventivo(soggetto_id=s.id))
    service.imposta_righe(sessione, p.versione_corrente_id, [riga(100)])
    service.invia(sessione, p.versione_corrente_id, RichiestaInvio(destinatari=[A_MANO]))
    (m,) = _pronti(sessione, oggi, 4)
    assert m.canale is None and m.destinatario is None
    _registra(sessione, m)
    assert _pronti(sessione, oggi, 4) == []


@pytest.mark.parametrize("cambio", [{"tipo": "azienda", "ragione_sociale": "Prova Srl"}, {"partita_iva": "00743110157"}, {"ragione_sociale": "Prova Srl"}])
def test_mai_alle_aziende(sessione, inviato, cliente, oggi, cambio):
    anagrafiche.modifica_soggetto(sessione, cliente["id"], ModificaSoggetto(**cambio))
    assert _pronti(sessione, oggi, 4) == []
    assert _tipi(sessione, oggi, 28) == ["promemoria_scadenza"]  # la scadenza si ricorda a tutti


def test_layout_azienda_solo_promemoria(sessione, inviato, oggi):
    sessione.get(Versione, inviato.versione_corrente_id).pre_ver_layout = "azienda"
    assert _pronti(sessione, oggi, 4) == []


def test_si_ferma_se_il_cliente_risponde(sessione, inviato, cliente, oggi):
    _scrive(sessione, cliente, Canale.WHATSAPP, "+393330000000", datetime(2027, 2, 2, 9, tzinfo=UTC))
    assert _pronti(sessione, oggi, 4) == []
    assert sequenza.stato(sessione, inviato.id).motivo == "Il cliente ha risposto"


def test_si_ferma_se_non_vuole_messaggi(sessione, inviato, cliente, oggi):
    anagrafiche.imposta_messaggi(sessione, cliente["id"], stop=True)
    assert _pronti(sessione, oggi, 4) == []
    service.trasforma_in_commessa(sessione, inviato.versione_corrente_id, DatiTrasformaInCommessa())
    assert _pronti(sessione, oggi, 4) == []


def test_ferma_riprendi_e_nuova_versione(sessione, inviato, messaggi, oggi):
    service.ferma_messaggi(sessione, inviato.id, True)
    assert _pronti(sessione, oggi, 4) == []
    assert sequenza.stato(sessione, inviato.id).motivo == "Fermati dall'ufficio"
    service.ferma_messaggi(sessione, inviato.id, False)
    oggi(2)
    prossimo = sequenza.stato(sessione, inviato.id)
    assert prossimo.prossimo == TipoInvio.SOLLECITO and prossimo.prossimo_il == date(2027, 2, 5)
    service.ferma_messaggi(sessione, inviato.id, True)
    nuova = service.nuova_versione(sessione, inviato.id)
    service.invia(sessione, nuova.versione_corrente_id, RichiestaInvio(destinatari=[WHATSAPP]))
    assert sessione.get(Preventivo, inviato.id).pre_pre_messaggi_fermati_il is None


def test_conferma_solo_grazie(sessione, inviato, messaggi, oggi):
    oggi(4)
    service.trasforma_in_commessa(sessione, inviato.versione_corrente_id, DatiTrasformaInCommessa())
    (m,) = _pronti(sessione, oggi, 5)
    assert m.tipo == "grazie" and sequenza.stato(sessione, inviato.id).pronto == m
    assert _pronti(sessione, oggi, 12) == [] and not sequenza.stato(sessione, inviato.id).visibile
    oggi(5)
    _registra(sessione, m)
    for giorno in (5, 14, 28):
        assert _pronti(sessione, oggi, giorno) == []
    assert messaggi.inviati == []


def test_promemoria_anticipato_prima_del_fine_settimana(sessione, inviato, oggi):
    assert _pronti(sessione, oggi, 24) == []
    (m,) = _pronti(sessione, oggi, 25)  # scade il 3 marzo: tre giorni prima è domenica 28, si anticipa a venerdì 26
    assert m.tipo == "promemoria_scadenza"
    _registra(sessione, m)
    assert _pronti(sessione, oggi, 28) == []


def test_rifiutato(sessione, inviato, oggi):
    p = service.segna_rifiutato(sessione, inviato.id, DatiRifiuto(motivo=MotivoRifiuto.PREZZO, nota=" Troppo caro "))
    assert p.stato == "rifiutato" and p.rifiuto_motivo == "prezzo" and p.rifiuto_nota == "Troppo caro"
    assert p.versione_corrente.stato == "rifiutata"
    assert _pronti(sessione, oggi, 4) == []
    with pytest.raises(service.ErrorePreventivi):
        service.segna_rifiutato(sessione, inviato.id, DatiRifiuto(motivo=MotivoRifiuto.ALTRO))
    assert service.nuova_versione(sessione, inviato.id).stato == "bozza"


def test_bozza_non_si_rifiuta(sessione, preventivo):
    with pytest.raises(service.ErrorePreventivi):
        service.segna_rifiutato(sessione, preventivo.id, DatiRifiuto(motivo=MotivoRifiuto.ALTRO))
