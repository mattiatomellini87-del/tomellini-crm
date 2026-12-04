from datetime import UTC, datetime, timedelta

from app.core import service
from app.core.schemas import (
    CanaleMessaggio,
    Firma,
    Messaggi,
    RichiestaFirma,
    RichiestaMessaggio,
    Ruolo,
)
from app.core.tests.conftest import crea_utente_test


def _domani(ore: int = 9) -> datetime:
    return (datetime.now(UTC) + timedelta(days=1)).replace(hour=ore, minute=0, second=0, microsecond=0)


def test_link_personale_stabile_e_rigenerabile(sessione):
    utente = crea_utente_test(Ruolo.AGENTE, "link@esempio.test")
    primo = service.calendario.link_personale(sessione, utente.id)
    assert service.calendario.link_personale(sessione, utente.id) == primo
    nuovo = service.calendario.rigenera_link(sessione, utente.id)
    assert nuovo != primo
    assert service.calendario.ics_per_token(sessione, primo) is None
    assert service.calendario.ics_per_token(sessione, nuovo).startswith("BEGIN:VCALENDAR")
    # Il codice segreto non finisce nell'audit
    for riga in service.audit.storico(sessione, utente.id):
        assert nuovo not in str(riga["dopo"])


def test_ics_contiene_appuntamenti_dell_utente(sessione):
    utente = crea_utente_test(Ruolo.AGENTE, "ics@esempio.test")
    altro = crea_utente_test(Ruolo.UFFICIO, "altro@esempio.test")
    inizio = _domani()
    mio = service.calendario.crea_evento(
        sessione, titolo="Sopralluogo, cliente; prova", inizio=inizio, fine=inizio + timedelta(hours=1),
        luogo="Via di prova 1", descrizione="riga uno\nriga due " + "x" * 120, utente_id=utente.id,
    )
    invitato = service.calendario.crea_evento(
        sessione, titolo="Riunione", inizio=inizio, fine=inizio + timedelta(hours=1),
        partecipanti=[utente.id], utente_id=altro.id,
    )
    service.calendario.crea_evento(
        sessione, titolo="Non mio", inizio=inizio, fine=inizio + timedelta(hours=1), utente_id=altro.id
    )
    service.calendario.annulla_evento(sessione, invitato)

    testo = service.calendario.ics_per_token(sessione, service.calendario.link_personale(sessione, utente.id))
    assert testo.endswith("END:VCALENDAR\r\n")
    assert f"UID:{mio}@crm.tomellini" in testo
    assert f"UID:{invitato}@crm.tomellini" in testo
    assert "Non mio" not in testo
    assert "SUMMARY:Sopralluogo\\, cliente\\; prova" in testo
    assert "STATUS:CANCELLED" in testo
    assert f"DTSTART:{inizio:%Y%m%dT%H%M%SZ}" in testo
    for riga in testo.split("\r\n"):
        assert len(riga.encode("utf-8")) <= 75


def test_ics_utente_disattivato(sessione):
    utente = crea_utente_test(Ruolo.CANTIERE, "spento@esempio.test")
    token = service.calendario.link_personale(sessione, utente.id)
    service.imposta_attivo(sessione, utente.id, False)
    assert service.calendario.ics_per_token(sessione, token) is None


def test_api_link_e_ics(client, token_di):
    intestazioni = token_di(client, Ruolo.UFFICIO, "apilink@esempio.test")
    r = client.get("/api/core/calendario/link", headers=intestazioni)
    assert r.status_code == 200
    url = r.json()["url"]
    assert url.endswith(".ics")
    r = client.get(url)  # senza login: lo leggono le app di calendario
    assert r.status_code == 200
    assert r.headers["content-type"].startswith("text/calendar")
    nuovo = client.post("/api/core/calendario/link/rigenera", headers=intestazioni).json()["url"]
    assert client.get(url).status_code == 404
    assert client.get(nuovo).status_code == 200
    assert client.get("/api/core/calendario/ics/inventato.ics").status_code == 404


def test_api_backup_solo_amministratore(client, token_di):
    ufficio = token_di(client, Ruolo.UFFICIO, "bk-ufficio@esempio.test")
    admin = token_di(client, Ruolo.AMMINISTRATORE, "backup@esempio.test")
    prima = datetime.now(UTC) - timedelta(minutes=1)
    client.post(
        "/api/core/documenti",
        files={"file": ("nota.txt", b"testo", "text/plain")},
        data={"modulo": "anagrafiche"},
        headers=ufficio,
    )
    parametri = {"dal": prima.isoformat()}
    assert client.get("/api/core/backup/documenti", params=parametri, headers=ufficio).status_code == 403
    r = client.get("/api/core/backup/documenti", params=parametri, headers=admin)
    assert r.status_code == 200
    elenco = r.json()
    assert len(elenco) == 1
    assert elenco[0]["percorso_relativo"].startswith("documenti/anagrafiche/")
    futuro = {"dal": (datetime.now(UTC) + timedelta(days=1)).isoformat()}
    assert client.get("/api/core/backup/documenti", params=futuro, headers=admin).json() == []


class MessaggiFinti:
    def invia(self, canale, destinatario, oggetto, testo, allegati=None):
        return "vecchio"

    def invia_messaggio(self, richiesta: RichiestaMessaggio) -> str:
        return f"msg-{richiesta.canale}"


class FirmaFinta:
    def richiedi_firma(self, documento_id, firmatario, canale):
        return "vecchio"

    def avvia_firma(self, richiesta: RichiestaFirma) -> str:
        return f"firma-{richiesta.cor_doc_id}"

    def annulla(self, firma_id: str) -> None:
        self.annullata = firma_id


def test_interfacce_messaggi_e_firma(sessione):
    import uuid

    import pytest

    with pytest.raises(service.ServizioNonDisponibile):
        service.messaggi()
    messaggi: Messaggi = MessaggiFinti()
    firma: Firma = FirmaFinta()
    service.registra_messaggi(messaggi)
    service.registra_firma(firma)
    richiesta = RichiestaMessaggio(
        canale=CanaleMessaggio.WHATSAPP, destinatario="+390000000000", testo="Ciao",
        modello_meta="preventivo", modulo_origine="preventivi",
    )
    assert service.messaggi().invia_messaggio(richiesta) == "msg-whatsapp"
    documento = uuid.uuid4()
    firma_id = service.firma().avvia_firma(
        RichiestaFirma(
            cor_doc_id=documento, nome_firmatario="Prova Test", cellulare_firmatario="+390000000000",
            modulo_origine="preventivi",
        )
    )
    assert firma_id == f"firma-{documento}"
    service.firma().annulla(firma_id)


def test_richiesta_messaggio_chiave_idempotenza():
    r = RichiestaMessaggio(canale="email", destinatario="a@esempio.test", modulo_origine="preventivi")
    assert r.chiave_idempotenza is None
    r = RichiestaMessaggio(
        canale="email", destinatario="a@esempio.test", modulo_origine="preventivi", chiave_idempotenza="pre-1"
    )
    assert r.chiave_idempotenza == "pre-1"
