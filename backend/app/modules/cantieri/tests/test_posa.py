"""Giorno di montaggio dopo "Lavoro pronto" (31/12/2026, spec 06 §4.1-quinquies). Solo dati finti."""

from datetime import UTC, date, datetime, timedelta

import pytest

from app.core import service as core
from app.core.schemas import CanaleMessaggio
from app.modules.anagrafiche import service as anagrafiche
from app.modules.anagrafiche.schemas import Canale, DatiRecapito, DatiSoggetto, Direzione, NuovoContatto, TipoRecapito, TipoSoggetto
from app.modules.cantieri import posa, service
from app.modules.cantieri.schemas import (
    ConfermaPosa,
    DatiPianificazione,
    DatiSquadra,
    GiorniPosa,
    GiornoProposto,
    StatoPosa,
)

from .conftest import crea_cantiere_aperto, elabora_eventi


class MessaggiFinti:
    def __init__(self):
        self.inviati = []

    def invia_messaggio(self, richiesta):
        self.inviati.append(richiesta)
        return f"msg-{len(self.inviati)}"


@pytest.fixture
def messaggi(monkeypatch):
    finto = MessaggiFinti()
    monkeypatch.setitem(core._servizi, "messaggi", finto)
    return finto


def _lavorativi(dal: date, quanti: int) -> list[date]:
    giorni, g = [], dal
    while len(giorni) < quanti:
        g += timedelta(days=1)
        if g.weekday() < 5:
            giorni.append(g)
    return giorni


def _cliente(sessione, **dati):
    s = anagrafiche.crea_soggetto(sessione, DatiSoggetto(**({"tipo": TipoSoggetto.PRIVATO, "nome": "Mario", "cognome": "Finto"} | dati)))
    anagrafiche.aggiungi_recapito(sessione, s.id, DatiRecapito(tipo=TipoRecapito.CELLULARE, valore="+393330000001", whatsapp=True))
    return s


def _cantiere(sessione, ufficio, **cliente):
    s = _cliente(sessione, **cliente)
    return crea_cantiere_aperto(sessione, ufficio, ana_sog_id=s.id), s


def test_bozza_con_due_giorni_liberi_e_nessun_invio(sessione, ufficio, messaggi):
    blu = service.crea_squadra(sessione, DatiSquadra(nome="Blu"), ufficio)
    verde = service.crea_squadra(sessione, DatiSquadra(nome="Verde"), ufficio)
    c, _ = _cantiere(sessione, ufficio)
    primo, secondo, terzo = _lavorativi(date.today(), 3)
    altro = crea_cantiere_aperto(sessione, ufficio, nome="Altro lavoro")
    for squadra in (blu, verde):
        service.pianifica(sessione, DatiPianificazione(can_can_id=altro.id, can_squ_id=squadra.id, dal=primo, al=primo), ufficio)

    p = posa.prepara(sessione, c.id, ufficio)

    assert p.stato == StatoPosa.BOZZA
    assert [g.giorno for g in p.giorni] == [secondo, terzo]
    assert p.giorni[0].squadra == "Blu"
    assert "il suo lavoro è pronto" in p.bozza and "Lo staff di Tomellini Corporation" in p.bozza
    assert "telefon" not in p.bozza.lower()
    assert messaggi.inviati == []


@pytest.mark.parametrize(
    "dati, stato",
    [
        ({"tipo": TipoSoggetto.AZIENDA, "ragione_sociale": "Ditta Finta Srl", "partita_iva": "01234567890"}, StatoPosa.AZIENDA),
        ({"partita_iva": "01234567890"}, StatoPosa.CONTROLLA_TIPO),
    ],
)
def test_solo_privati(sessione, ufficio, messaggi, dati, stato):
    service.crea_squadra(sessione, DatiSquadra(nome="Blu"), ufficio)
    c, _ = _cantiere(sessione, ufficio, **dati)
    p = posa.prepara(sessione, c.id, ufficio)
    assert p.stato == stato and p.giorni == [] and p.bozza is None
    with pytest.raises(service.ErroreCantieri):
        posa.invia_richiesta(sessione, c.id, None, ufficio)
    assert messaggi.inviati == []


def test_invio_risposta_e_conferma(sessione, ufficio, messaggi):
    squadra = service.crea_squadra(sessione, DatiSquadra(nome="Blu"), ufficio)
    c, cliente = _cantiere(sessione, ufficio)
    p = posa.prepara(sessione, c.id, ufficio)

    p = posa.invia_richiesta(sessione, c.id, None, ufficio)
    assert p.stato == StatoPosa.INVIATA and p.chiesta_il
    richiesta = messaggi.inviati[-1]
    assert richiesta.canale == CanaleMessaggio.WHATSAPP and richiesta.destinatario == "+393330000001"
    assert richiesta.modello_meta == posa.MODELLO_RICHIESTA  # il cliente non ha scritto nelle ultime 24 ore
    sessione.commit()

    scelto = p.giorni[1].giorno
    anagrafiche.registra_contatto(
        sessione,
        NuovoContatto(
            canale=Canale.WHATSAPP, direzione=Direzione.ENTRATA, data_ora=datetime.now(UTC), soggetto_id=cliente.id,
            mittente="+393330000001", testo=posa.etichetta_giorno(scelto).capitalize(),
        ),
    )
    sessione.commit()
    elabora_eventi()
    sessione.expire_all()
    p = posa.posa(sessione, c.id)
    assert p.stato == StatoPosa.SCELTO and p.risposta == scelto.isoformat()
    assert "Perfetto Mario" in p.bozza

    p = posa.conferma(sessione, c.id, ConfermaPosa(giorno=scelto, can_squ_id=squadra.id), ufficio)
    assert p.stato == StatoPosa.CONFERMATA and p.can_pia_id
    uscita = service.get_pianificazione(sessione, p.can_pia_id)
    assert uscita.dal == scelto and uscita.can_squ_id == squadra.id
    conferma = messaggi.inviati[-1]
    assert "Via Finta 1" in conferma.testo and conferma.testo.startswith("Perfetto Mario")


def test_risposta_libera_da_leggere_e_altro_giorno(sessione, ufficio, messaggi):
    service.crea_squadra(sessione, DatiSquadra(nome="Blu"), ufficio)
    c, cliente = _cantiere(sessione, ufficio)
    posa.prepara(sessione, c.id, ufficio)
    posa.invia_richiesta(sessione, c.id, None, ufficio)
    sessione.commit()
    anagrafiche.registra_contatto(
        sessione,
        NuovoContatto(canale=Canale.WHATSAPP, direzione=Direzione.ENTRATA, data_ora=datetime.now(UTC),
                      soggetto_id=cliente.id, mittente="+393330000001", testo="Meglio la settimana dopo"),
    )
    sessione.commit()
    elabora_eventi()
    sessione.expire_all()
    assert posa.posa(sessione, c.id).stato == StatoPosa.DA_LEGGERE

    posa.registra_risposta(sessione, c.id, "altro", ufficio)
    nuovi = _lavorativi(date.today() + timedelta(days=7), 2)
    p = posa.cambia_giorni(sessione, c.id, GiorniPosa(giorni=[GiornoProposto(giorno=g) for g in nuovi]), ufficio)
    assert p.stato == StatoPosa.ALTRO_GIORNO and [g.giorno for g in p.giorni] == nuovi
    p = posa.invia_richiesta(sessione, c.id, "Testo scritto dall'ufficio", ufficio)
    assert p.stato == StatoPosa.INVIATA and p.risposta is None
    assert messaggi.inviati[-1].testo == "Testo scritto dall'ufficio"


def test_promemoria_dopo_due_giorni_lavorativi_e_poi_in_attesa(sessione, ufficio, messaggi, monkeypatch):
    service.crea_squadra(sessione, DatiSquadra(nome="Blu"), ufficio)
    c, _ = _cantiere(sessione, ufficio)
    posa.prepara(sessione, c.id, ufficio)
    posa.invia_richiesta(sessione, c.id, None, ufficio)
    with pytest.raises(service.ErroreCantieri):
        posa.invia_promemoria(sessione, c.id, None, ufficio)

    dopo = _lavorativi(date.today(), 2)[-1]
    monkeypatch.setattr(posa, "_oggi", lambda: dopo)
    assert posa.posa(sessione, c.id).stato == StatoPosa.PROMEMORIA
    assert c.id in {p.cantiere_id for p in posa.da_gestire(sessione)}
    p = posa.invia_promemoria(sessione, c.id, None, ufficio)
    assert p.promemoria_il and messaggi.inviati[-1].modello_meta == posa.MODELLO_PROMEMORIA
    monkeypatch.setattr(posa, "_oggi", lambda: date.today())
    assert posa.posa(sessione, c.id).stato == StatoPosa.INVIATA
    monkeypatch.setattr(posa, "_oggi", lambda: dopo)
    assert posa.posa(sessione, c.id).stato == StatoPosa.IN_ATTESA


def test_evento_commessa_pronta_prepara_una_volta(sessione, ufficio, messaggi):
    service.crea_squadra(sessione, DatiSquadra(nome="Blu"), ufficio)
    c, cliente = _cantiere(sessione, ufficio)
    core.eventi.pubblica(sessione, "commesse.commessa_pronta", {"com_com_id": str(c.com_com_id), "ana_sog_id": str(cliente.id)})
    sessione.commit()
    elabora_eventi()
    sessione.expire_all()
    p = posa.posa(sessione, c.id)
    assert p.stato == StatoPosa.BOZZA and p.pronta_il
    assert messaggi.inviati == []


def test_lavoro_pronto_da_commesse(sessione, ufficio, messaggi):
    from app.modules.commesse import service as commesse

    service.crea_squadra(sessione, DatiSquadra(nome="Blu"), ufficio)
    c, _ = _cantiere(sessione, ufficio)
    commesse.segna_pronta(sessione, c.com_com_id, ufficio)
    sessione.commit()
    elabora_eventi()
    sessione.expire_all()
    p = posa.posa(sessione, c.id)
    assert p.stato == StatoPosa.BOZZA and len(p.giorni) == 2
    assert messaggi.inviati == []
