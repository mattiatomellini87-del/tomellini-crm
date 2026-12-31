from datetime import UTC, datetime, timedelta

import pytest

from app.core.schemas import Ruolo
from app.modules.anagrafiche import service
from app.modules.anagrafiche.schemas import Canale, DatiSoggetto, Direzione, NuovoContatto, TipoSoggetto


def test_consenso_e_stop(sessione):
    s = service.crea_soggetto(sessione, DatiSoggetto(tipo=TipoSoggetto.PRIVATO, nome="Privato Finto"))
    info = service.imposta_messaggi(sessione, s.id, consenso=True)
    assert info.messaggi_consenso_il and info.messaggi_stop_il is None
    primo = info.messaggi_consenso_il
    info = service.imposta_messaggi(sessione, s.id, consenso=True, stop=True)
    assert info.messaggi_consenso_il == primo and info.messaggi_stop_il
    info = service.imposta_messaggi(sessione, s.id, stop=False)
    assert info.messaggi_stop_il is None and info.messaggi_consenso_il == primo
    assert service.imposta_messaggi(sessione, s.id, consenso=False).messaggi_consenso_il is None


def test_consenso_solo_per_i_privati(sessione):
    azienda = service.crea_soggetto(sessione, DatiSoggetto(tipo=TipoSoggetto.AZIENDA, ragione_sociale="Ditta Finta"))
    privato_con_piva = service.crea_soggetto(
        sessione, DatiSoggetto(tipo=TipoSoggetto.PRIVATO, nome="Misto", partita_iva="01234567897")
    )
    for s in (azienda, privato_con_piva):
        with pytest.raises(service.ErroreAnagrafiche):
            service.imposta_messaggi(sessione, s.id, consenso=True)
        assert service.imposta_messaggi(sessione, s.id, stop=True).messaggi_stop_il


def test_ha_scritto_dal(sessione):
    s = service.crea_soggetto(sessione, DatiSoggetto(tipo=TipoSoggetto.PRIVATO, nome="Scrive"))
    adesso = datetime.now(UTC)
    service.registra_contatto(
        sessione, NuovoContatto(canale=Canale.WHATSAPP, direzione=Direzione.USCITA, data_ora=adesso, soggetto_id=s.id, testo="ciao")
    )
    service.registra_contatto(sessione, NuovoContatto(canale=Canale.NOTA, data_ora=adesso, soggetto_id=s.id, testo="nota"))
    assert not service.ha_scritto_dal(sessione, s.id, adesso - timedelta(days=1))
    service.registra_contatto(
        sessione,
        NuovoContatto(canale=Canale.WHATSAPP, direzione=Direzione.ENTRATA, data_ora=adesso, soggetto_id=s.id, testo="ok"),
    )
    assert service.ha_scritto_dal(sessione, s.id, adesso - timedelta(days=1))
    assert not service.ha_scritto_dal(sessione, s.id, adesso + timedelta(minutes=1))


def test_api_messaggi(client, token_di):
    ufficio = token_di(client, Ruolo.UFFICIO, "ufficio@esempio.test")
    sid = client.post("/api/anagrafiche/soggetti", json={"tipo": "privato", "nome": "Api"}, headers=ufficio).json()["id"]
    r = client.post(f"/api/anagrafiche/soggetti/{sid}/messaggi", json={"consenso": True}, headers=ufficio)
    assert r.status_code == 200 and r.json()["messaggi_consenso_il"]
    aid = client.post("/api/anagrafiche/soggetti", json={"tipo": "azienda", "ragione_sociale": "Ditta"}, headers=ufficio).json()["id"]
    assert client.post(f"/api/anagrafiche/soggetti/{aid}/messaggi", json={"consenso": True}, headers=ufficio).status_code == 400
