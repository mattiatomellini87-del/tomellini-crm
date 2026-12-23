"""Risposte WhatsApp dal CRM: 24 ore, permessi, spazi da completare. Solo numeri di prova, nessun invio vero."""

import uuid
from datetime import UTC, datetime, timedelta

import pytest

from app.core import service as core
from app.core.db import nuova_sessione
from app.core.schemas import Ruolo
from app.modules.anagrafiche import service
from app.modules.anagrafiche.schemas import DatiReferente, DatiSoggetto, NuovoContatto

NUMERO, ALTRO = "+393330000001", "+393330000002"
URL = "/api/anagrafiche/whatsapp"


class MessaggiFinti:
    def __init__(self):
        self.richieste = []

    def invia_messaggio(self, richiesta):
        # Come Integrazioni: legge l'allegato da un'altra sessione.
        s = nuova_sessione()
        try:
            for d in richiesta.allegati:
                assert core.documenti.get(s, d) is not None
        finally:
            s.close()
        self.richieste.append(richiesta)
        return str(uuid.uuid4())


@pytest.fixture
def messaggi(monkeypatch):
    finto = MessaggiFinti()
    monkeypatch.setitem(core._servizi, "messaggi", finto)
    return finto


@pytest.fixture
def s():
    sessione = nuova_sessione()
    yield sessione
    sessione.close()


def _wa(s, ore_fa, direzione="entrata", numero=NUMERO, soggetto_id=None, **altro):
    c = service.registra_contatto(
        s,
        NuovoContatto(
            canale="whatsapp", direzione=direzione, data_ora=datetime.now(UTC) - timedelta(hours=ore_fa),
            mittente=numero, testo="prova", id_esterno=str(uuid.uuid4()), soggetto_id=soggetto_id, **altro,
        ),
    )
    s.commit()
    return c


def _corpo(**altro):
    return {"numero": NUMERO, "testo": "Buongiorno", "chiave": str(uuid.uuid4()), **altro}


def test_finestra_conta_dall_ultimo_messaggio_del_cliente(s):
    sog = service.crea_soggetto(s, DatiSoggetto(tipo="azienda", ragione_sociale="Prova Srl"))
    ref = service.aggiungi_referente(s, sog.id, DatiReferente(nome="Giulia"))
    _wa(s, 30, soggetto_id=sog.id, numero=ALTRO)
    entrata = _wa(s, 5, soggetto_id=sog.id, referente_id=ref.id)
    prima, seconda = service.finestre_whatsapp(s, sog.id)
    assert (prima.numero, prima.aperta, prima.da_rispondere, prima.referente_id) == (NUMERO, True, True, ref.id)
    assert prima.ultimo_contatto_id == entrata.id
    assert prima.scade_il == entrata.data_ora + timedelta(hours=24)
    assert (seconda.numero, seconda.aperta) == (ALTRO, False)

    # La nostra risposta non allunga le 24 ore.
    uscita = _wa(s, 1, "uscita", soggetto_id=sog.id)
    prima = service.finestre_whatsapp(s, sog.id)[0]
    assert (prima.da_rispondere, prima.ultimo_contatto_id, prima.referente_id) == (False, uscita.id, ref.id)
    assert prima.scade_il == entrata.data_ora + timedelta(hours=24)


def test_chi_non_ha_mai_scritto_non_ha_finestra(s):
    _wa(s, 1, "uscita")
    assert service.finestre_whatsapp(s, numero=NUMERO) == []
    with pytest.raises(service.ErroreAnagrafiche):
        service.finestre_whatsapp(s)


def test_da_abbinare_filtra_per_mittente(s):
    _wa(s, 1)
    _wa(s, 2, numero=ALTRO)
    assert [c.mittente for c in service.coda_da_abbinare(s, mittente=ALTRO)] == [ALTRO]
    assert len(service.coda_da_abbinare(s)) == 2


def test_invio_a_numero_non_abbinato_e_a_soggetto(client, token_di, messaggi, s):
    auth = token_di(client, Ruolo.UFFICIO, "ufficio@esempio.test")
    _wa(s, 1)
    r = client.post(f"{URL}/risposte", data=_corpo(testo=" Buongiorno, grazie "), headers=auth)
    assert r.status_code == 202, r.text
    [m] = messaggi.richieste
    assert (m.destinatario, m.testo, m.modulo_origine, m.riferimento_id) == (
        NUMERO, "Buongiorno, grazie", "anagrafiche", None,
    )
    assert m.operatore_id is not None and m.modello_meta is None

    sog = service.crea_soggetto(s, DatiSoggetto(tipo="privato", nome="Prova"))
    _wa(s, 1, numero=ALTRO, soggetto_id=sog.id)
    corpo = _corpo(numero=ALTRO, soggetto_id=str(sog.id), testo="")
    r = client.post(f"{URL}/risposte", data=corpo, files={"file": ("scheda.pdf", b"%PDF-1.4 prova")}, headers=auth)
    assert r.status_code == 202, r.text
    assert messaggi.richieste[1].riferimento_id == sog.id
    assert len(messaggi.richieste[1].allegati) == 1


def test_stessa_chiave_stesso_invio(client, token_di, messaggi, s):
    auth = token_di(client, Ruolo.UFFICIO, "ufficio@esempio.test")
    _wa(s, 1)
    corpo = _corpo()
    for _ in range(2):
        assert client.post(f"{URL}/risposte", data=corpo, headers=auth).status_code == 202
    assert len({m.chiave_idempotenza for m in messaggi.richieste}) == 1


@pytest.mark.parametrize(
    ("ore_fa", "testo", "errore"),
    [
        (25, "Buongiorno", "24 ore"),
        (1, "Passiamo [confermare giovedì alle 9].", "[confermare giovedì alle 9]"),
        (1, "   ", "Scrivi un messaggio"),
        (1, "a" * 4097, "troppo lungo"),
    ],
)
def test_risposte_rifiutate(client, token_di, messaggi, s, ore_fa, testo, errore):
    auth = token_di(client, Ruolo.UFFICIO, "ufficio@esempio.test")
    _wa(s, ore_fa)
    r = client.post(f"{URL}/risposte", data=_corpo(testo=testo), headers=auth)
    assert r.status_code == 400 and errore in r.json()["detail"]
    assert messaggi.richieste == []


def test_numero_di_un_altro_soggetto_o_mai_visto(client, token_di, messaggi, s):
    auth = token_di(client, Ruolo.UFFICIO, "ufficio@esempio.test")
    sog = service.crea_soggetto(s, DatiSoggetto(tipo="privato", nome="Prova"))
    _wa(s, 1)
    r = client.post(f"{URL}/risposte", data=_corpo(soggetto_id=str(sog.id)), headers=auth)
    assert r.status_code == 400 and "mai scritto" in r.json()["detail"]


def test_cantiere_escluso_e_whatsapp_non_configurato(client, token_di, monkeypatch, s):
    cantiere = token_di(client, Ruolo.CANTIERE, "cantiere@esempio.test")
    _wa(s, 1)
    assert client.get(f"{URL}/finestre", params={"numero": NUMERO}, headers=cantiere).status_code == 403
    assert client.post(f"{URL}/risposte", data=_corpo(), headers=cantiere).status_code == 403
    monkeypatch.delitem(core._servizi, "messaggi", raising=False)
    agente = token_di(client, Ruolo.AGENTE, "agente@esempio.test")
    assert client.get(f"{URL}/finestre", params={"numero": NUMERO}, headers=agente).json()[0]["aperta"] is True
    assert client.post(f"{URL}/risposte", data=_corpo(), headers=agente).status_code == 503
