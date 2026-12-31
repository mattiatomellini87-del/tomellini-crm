import uuid
from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy import select

from app.core import events, service
from app.core.models import Evento
from app.core.schemas import AppuntamentoEsterno, ModificaAppuntamento, Ruolo
from app.core.tests.conftest import crea_utente_test

INIZIO = datetime(2027, 1, 15, 9, 0, tzinfo=UTC)


def _crea(sessione, **altro):
    return service.calendario.crea_evento(
        sessione,
        titolo="Sopralluogo",
        inizio=INIZIO,
        fine=INIZIO + timedelta(hours=1),
        luogo="Via di prova 1",
        **altro,
    )


def test_crea_evento_e_pubblica(sessione):
    riferimento = uuid.uuid4()
    app_id = _crea(sessione, modulo="anagrafiche", riferimento_id=riferimento)
    info = service.calendario.get_evento(sessione, app_id)
    assert info.stato == "confermato"
    assert info.origine == "crm"
    assert [a.id for a in service.calendario.eventi_di(sessione, "anagrafiche", riferimento)] == [app_id]
    nomi = sessione.scalars(select(Evento.cor_eve_nome)).all()
    assert events.APPUNTAMENTO_CREATO in nomi


def test_orari_non_validi(sessione):
    with pytest.raises(service.ErroreCore):
        service.calendario.crea_evento(sessione, titolo="x", inizio=INIZIO, fine=INIZIO - timedelta(hours=1))
    with pytest.raises(service.ErroreCore):
        service.calendario.crea_evento(sessione, titolo="x", inizio=datetime(2027, 1, 1), fine=datetime(2027, 1, 1))


def test_modifica_e_annulla(sessione):
    app_id = _crea(sessione)
    info = service.calendario.modifica_evento(sessione, app_id, ModificaAppuntamento(luogo="Altro luogo"))
    assert info.luogo == "Altro luogo"
    service.calendario.annulla_evento(sessione, app_id)
    assert service.calendario.get_evento(sessione, app_id).stato == "annullato"
    azioni = [r["azione"] for r in service.audit.storico(sessione, app_id)]
    assert azioni == ["crea", "modifica", "archivia"]


class OutlookFinto:
    def __init__(self):
        self.ricevuti = []

    def sincronizza(self, appuntamento):
        self.ricevuti.append(appuntamento.id)
        return f"outlook-{appuntamento.id}"


def test_sincronizzazione_verso_outlook(sessione):
    outlook = OutlookFinto()
    service.registra_calendario_esterno(outlook)
    app_id = _crea(sessione)
    service.eventi.elabora(sessione)
    assert outlook.ricevuti == [app_id]
    assert service.calendario.get_evento(sessione, app_id).id_esterno == f"outlook-{app_id}"


def test_registra_da_outlook_idempotente(sessione):
    dati = AppuntamentoEsterno(
        id_esterno="outlook-123", titolo="Riunione", inizio=INIZIO, fine=INIZIO + timedelta(hours=1)
    )
    primo = service.calendario.registra_da_esterno(sessione, dati)
    dati.titolo = "Riunione spostata"
    secondo = service.calendario.registra_da_esterno(sessione, dati)
    assert primo == secondo
    info = service.calendario.get_evento(sessione, primo)
    assert info.titolo == "Riunione spostata"
    assert info.origine == "outlook"


def test_eventi_consegnati_in_ordine(sessione):
    ricevuti = []
    service.eventi.ascolta("prova.uno", lambda s, d: ricevuti.append(d["n"]))
    for n in range(3):
        service.eventi.pubblica(sessione, "prova.uno", {"n": n})
    assert service.eventi.elabora(sessione) == 3
    assert ricevuti == [0, 1, 2]
    assert service.eventi.elabora(sessione) == 0


def test_evento_con_errore_viene_riprovato(sessione):
    tentativi = []

    def fallisce(_s, _d):
        tentativi.append(1)
        raise RuntimeError("servizio giù")

    service.eventi.ascolta("prova.errore", fallisce)
    ev_id = service.eventi.pubblica(sessione, "prova.errore", {})
    service.eventi.elabora(sessione)
    service.eventi.elabora(sessione)
    evento = sessione.get(Evento, ev_id)
    assert evento.cor_eve_stato == "errore"
    assert evento.cor_eve_tentativi == 2
    assert "servizio giù" in evento.cor_eve_errore
    assert len(tentativi) == 2


def test_api_calendario(client, token_di):
    intestazioni = token_di(client, Ruolo.AGENTE, "cal@esempio.test")
    collega = crea_utente_test(Ruolo.UFFICIO, "collega@esempio.test")
    r = client.post(
        "/api/core/calendario",
        json={
            "titolo": "Appuntamento",
            "inizio": INIZIO.isoformat(),
            "fine": (INIZIO + timedelta(hours=1)).isoformat(),
            "partecipanti": [str(collega.id)],
        },
        headers=intestazioni,
    )
    assert r.status_code == 201, r.text
    r = client.get(
        "/api/core/calendario",
        params={"dal": INIZIO.isoformat(), "al": (INIZIO + timedelta(days=1)).isoformat()},
        headers=intestazioni,
    )
    assert r.status_code == 200
    assert len(r.json()) == 1
