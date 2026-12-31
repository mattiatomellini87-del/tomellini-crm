"""Messaggi automatici ai privati, grazie, rifiuto (specifica 04, §4.10)."""

import uuid
from datetime import UTC, date, datetime, timedelta

import pytest

from app.core import service as core
from app.modules.anagrafiche import service as anagrafiche
from app.modules.anagrafiche.schemas import Canale, Direzione, ModificaSoggetto, NuovoContatto
from app.modules.preventivi import ascoltatori, events, sequenza, service
from app.modules.preventivi.models import Preventivo, Versione
from app.modules.preventivi.schemas import (
    CanaleInvio,
    DatiRifiuto,
    DatiTrasformaInCommessa,
    Destinatario,
    MotivoRifiuto,
    RichiestaInvio,
    TipoInvio,
)

EMISSIONE = date(2027, 2, 1)  # lunedì
WHATSAPP = Destinatario(canale=CanaleInvio.WHATSAPP, destinatario="333 000 0000")
EMAIL = Destinatario(canale=CanaleInvio.EMAIL, destinatario="cliente@esempio.test")


@pytest.fixture
def oggi(monkeypatch):
    """Imposta il giorno: oggi(4) = quattro giorni dopo l'emissione, alle 10 in Italia."""
    def imposta(giorni):
        adesso = datetime(2027, 2, 1, 9, tzinfo=UTC) + timedelta(days=giorni)
        monkeypatch.setattr(service, "_adesso", lambda: adesso)
    monkeypatch.setenv(sequenza.VARIABILE_DAL, "2027-01-15")
    imposta(0)
    return imposta


@pytest.fixture
def inviato(sessione, oggi, preventivo, messaggi):
    service.invia(sessione, preventivo.versione_corrente_id, RichiestaInvio(destinatari=[WHATSAPP, EMAIL]))
    messaggi.inviati.clear()
    return preventivo


def _passa(sessione, oggi, giorni):
    oggi(giorni)
    sequenza.invia_messaggi(sessione)


def _modelli(messaggi):
    return [m.modello_meta for m in messaggi.inviati]


def test_giorno_4_e_14_un_canale_solo(sessione, inviato, messaggi, oggi):
    _passa(sessione, oggi, 3)
    assert messaggi.inviati == []
    _passa(sessione, oggi, 4)
    _passa(sessione, oggi, 4)
    _passa(sessione, oggi, 7)
    assert _modelli(messaggi) == ["sollecito_preventivo"]
    m = messaggi.inviati[0]
    assert m.canale == "whatsapp" and m.allegati == [] and m.parametri_modello == ["Anna Prova", inviato.numero]
    assert m.testo.endswith("Lo staff di Tomellini Corporation") and "{" not in m.testo
    _passa(sessione, oggi, 14)
    _passa(sessione, oggi, 15)
    assert _modelli(messaggi) == ["sollecito_preventivo", "feedback_preventivo"]


def test_testi_senza_telefonate_ne_frasi_per_fermare():
    from app.modules.preventivi import vendita

    for testo in vendita.TESTI_SEQUENZA.values():
        assert not any(p in testo.lower() for p in ("chiam", "telefon", "045", "stop", "ricontatt", "€", "altri messaggi"))


def test_fine_settimana_si_aspetta_il_lunedi(sessione, preventivo, messaggi, oggi):
    oggi(2)  # mercoledì: il quarto giorno è domenica
    service.invia(sessione, preventivo.versione_corrente_id, RichiestaInvio(destinatari=[WHATSAPP]))
    messaggi.inviati.clear()
    _passa(sessione, oggi, 6)
    assert messaggi.inviati == []
    _passa(sessione, oggi, 7)
    assert _modelli(messaggi) == ["sollecito_preventivo"]


def test_spenti_senza_data_o_per_preventivi_di_prima(sessione, inviato, messaggi, oggi, monkeypatch):
    for valore in ("", "domani", "2027-02-02"):
        monkeypatch.setenv(sequenza.VARIABILE_DAL, valore)
        _passa(sessione, oggi, 4)
    assert messaggi.inviati == []
    assert sequenza.stato(sessione, inviato.id).motivo == "Messaggi automatici non ancora accesi"


@pytest.mark.parametrize("cambio", [{"tipo": "azienda", "ragione_sociale": "Prova Srl"}, {"partita_iva": "00743110157"}, {"ragione_sociale": "Prova Srl"}])
def test_mai_alle_aziende(sessione, inviato, cliente, messaggi, oggi, cambio):
    anagrafiche.modifica_soggetto(sessione, cliente["id"], ModificaSoggetto(**cambio))
    _passa(sessione, oggi, 4)
    assert messaggi.inviati == []


def test_layout_azienda_non_parte(sessione, inviato, messaggi, oggi):
    sessione.get(Versione, inviato.versione_corrente_id).pre_ver_layout = "azienda"
    _passa(sessione, oggi, 4)
    assert messaggi.inviati == []


def test_si_ferma_se_il_cliente_risponde(sessione, inviato, cliente, messaggi, oggi):
    anagrafiche.registra_contatto(sessione, NuovoContatto(
        canale=Canale.WHATSAPP, direzione=Direzione.ENTRATA, data_ora=datetime(2027, 2, 2, 9, tzinfo=UTC),
        testo="Lo guardo, grazie", id_esterno=uuid.uuid4().hex, soggetto_id=cliente["id"],
    ))
    _passa(sessione, oggi, 4)
    assert messaggi.inviati == []
    assert sequenza.stato(sessione, inviato.id).motivo == "Il cliente ha risposto"


def test_si_ferma_se_non_vuole_messaggi(sessione, inviato, cliente, messaggi, oggi):
    anagrafiche.imposta_messaggi(sessione, cliente["id"], stop=True)
    _passa(sessione, oggi, 4)
    service.trasforma_in_commessa(sessione, inviato.versione_corrente_id, DatiTrasformaInCommessa())
    sequenza.ringrazia(sessione, {"versione_id": str(inviato.versione_corrente_id)})
    assert messaggi.inviati == []


def test_ferma_riprendi_e_nuova_versione(sessione, inviato, messaggi, oggi):
    service.ferma_messaggi(sessione, inviato.id, True)
    _passa(sessione, oggi, 4)
    assert messaggi.inviati == [] and sequenza.stato(sessione, inviato.id).motivo == "Fermati dall'ufficio"
    service.ferma_messaggi(sessione, inviato.id, False)
    prossimo = sequenza.stato(sessione, inviato.id)
    assert prossimo.prossimo == TipoInvio.SOLLECITO and prossimo.prossimo_il == date(2027, 2, 5)
    service.ferma_messaggi(sessione, inviato.id, True)
    nuova = service.nuova_versione(sessione, inviato.id)
    service.invia(sessione, nuova.versione_corrente_id, RichiestaInvio(destinatari=[WHATSAPP]))
    assert sessione.get(Preventivo, inviato.id).pre_pre_messaggi_fermati_il is None


def test_conferma_solo_grazie(sessione, inviato, messaggi, oggi):
    oggi(2)
    service.trasforma_in_commessa(sessione, inviato.versione_corrente_id, DatiTrasformaInCommessa())
    dati = {"versione_id": str(inviato.versione_corrente_id)}
    sequenza.ringrazia(sessione, dati)
    sequenza.ringrazia(sessione, dati)
    for giorno in (4, 14, 28):
        _passa(sessione, oggi, giorno)
    assert _modelli(messaggi) == ["grazie_conferma"]


def test_promemoria_un_canale_e_anticipato_prima_del_fine_settimana(sessione, inviato, messaggi, oggi, monkeypatch):
    monkeypatch.delenv(sequenza.VARIABILE_DAL)  # il promemoria non dipende dall'accensione dei messaggi nuovi
    _passa(sessione, oggi, 24)
    assert messaggi.inviati == []
    _passa(sessione, oggi, 25)  # scade il 3 marzo: tre giorni prima è domenica 28, si anticipa a venerdì 26
    _passa(sessione, oggi, 28)
    assert _modelli(messaggi) == ["promemoria_scadenza"]


def test_canale_non_disponibile_non_blocca_gli_altri(sessione, inviato, messaggi, oggi, monkeypatch):
    def non_attivo(_):
        raise core.ServizioNonDisponibile("Canale non attivo")
    monkeypatch.setattr(messaggi, "invia_messaggio", non_attivo)
    _passa(sessione, oggi, 4)
    assert all(i.tipo == TipoInvio.PREVENTIVO for i in service.get_versione(sessione, inviato.versione_corrente_id).invii)


def test_rifiutato(sessione, inviato, messaggi, oggi):
    p = service.segna_rifiutato(sessione, inviato.id, DatiRifiuto(motivo=MotivoRifiuto.PREZZO, nota=" Troppo caro "))
    assert p.stato == "rifiutato" and p.rifiuto_motivo == "prezzo" and p.rifiuto_nota == "Troppo caro"
    assert p.versione_corrente.stato == "rifiutata"
    _passa(sessione, oggi, 4)
    assert messaggi.inviati == []
    with pytest.raises(service.ErrorePreventivi):
        service.segna_rifiutato(sessione, inviato.id, DatiRifiuto(motivo=MotivoRifiuto.ALTRO))
    assert service.nuova_versione(sessione, inviato.id).stato == "bozza"


def test_bozza_non_si_rifiuta(sessione, preventivo):
    with pytest.raises(service.ErrorePreventivi):
        service.segna_rifiutato(sessione, preventivo.id, DatiRifiuto(motivo=MotivoRifiuto.ALTRO))


def test_lavoro_e_ascoltatore_registrati():
    assert core._lavori["preventivi.messaggi"] == ("10:00", ascoltatori.invia_messaggi)
    assert ascoltatori.preventivo_firmato in core._ascoltatori[events.PREVENTIVO_FIRMATO]


def test_errore_nel_ringraziamento_non_blocca_gli_altri_ascoltatori(sessione, monkeypatch):
    from app.core import service as core
    from app.modules.preventivi import ascoltatori, events

    sentiti = []
    monkeypatch.setitem(core._ascoltatori, events.PREVENTIVO_FIRMATO, [
        ascoltatori.preventivo_firmato, lambda s, dati: sentiti.append(dati),
    ])
    core.eventi.pubblica(sessione, events.PREVENTIVO_FIRMATO, {"titolo": "senza versione"})
    core.eventi.elabora(sessione)
    assert len(sentiti) == 1
