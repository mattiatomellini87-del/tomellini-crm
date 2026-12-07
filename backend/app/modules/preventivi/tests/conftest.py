"""Impostazioni dei test del modulo Preventivi. Solo dati finti, mai dati reali di clienti.

Messaggi e firma (implementati da Integrazioni) sono sostituiti da finti: nessuna chiamata esterna.
"""

import uuid
from decimal import Decimal

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text

from app.core import service as core
from app.core.db import motore, nuova_sessione
from app.core.schemas import NuovoUtente, Ruolo
from app.modules.anagrafiche import service as anagrafiche
from app.modules.anagrafiche.schemas import DatiIndirizzo, DatiReferente, DatiSoggetto, TipoIndirizzo, TipoSoggetto
from app.modules.preventivi import service
from app.modules.preventivi.schemas import DatiRiga, NuovoPreventivo, RegimeIva, TipoRiga

# Id fissi dei testi predefiniti (migrazione 0002).
ID_PAGAMENTO = "0b7e6a3c-5d1f-4c2a-9e8b-7a6f50000001"
ID_CONDIZIONI = "0b7e6a3c-5d1f-4c2a-9e8b-7a6f50000002"

TABELLE = (
    "preventivi.firme, preventivi.invii, preventivi.righe, preventivi.versioni, preventivi.preventivi, "
    "anagrafiche.contatti_documenti, anagrafiche.contatti, anagrafiche.recapiti, anagrafiche.indirizzi, "
    "anagrafiche.referenti, anagrafiche.soggetti, "
    "core.calendario, core.documenti, core.audit, core.eventi, core.utenti"
)


@pytest.fixture(autouse=True)
def pulizia():
    yield
    with motore().begin() as conn:
        conn.execute(text(f"TRUNCATE {TABELLE} CASCADE"))
        # I testi predefiniti della migrazione 0002 restano (come il catalogo del Configuratore): si tolgono
        # solo quelli creati dai test e si rimettono i predefiniti com'erano.
        conn.execute(text(
            "DELETE FROM preventivi.testi_modello WHERE pre_tmo_id NOT IN (:pagamento, :condizioni)"
        ), {"pagamento": str(ID_PAGAMENTO), "condizioni": str(ID_CONDIZIONI)})
        conn.execute(text(
            "UPDATE preventivi.testi_modello SET pre_tmo_predefinito = true, pre_tmo_stato = 'attivo'"
        ))


@pytest.fixture
def sessione():
    s = nuova_sessione()
    try:
        yield s
    finally:
        s.rollback()
        s.close()


class MessaggiFinti:
    def __init__(self):
        self.inviati = []

    def invia_messaggio(self, richiesta):
        self.inviati.append(richiesta)
        return f"msg-{len(self.inviati)}"


class FirmaFinta:
    def __init__(self):
        self.richieste = []
        self.annullate = []

    def avvia_firma(self, richiesta):
        self.richieste.append(richiesta)
        return f"firma-{len(self.richieste)}"

    def annulla(self, firma_id):
        self.annullate.append(firma_id)


@pytest.fixture
def messaggi(monkeypatch):
    finto = MessaggiFinti()
    monkeypatch.setitem(core._servizi, "messaggi", finto)
    return finto


@pytest.fixture
def firma(monkeypatch):
    finta = FirmaFinta()
    monkeypatch.setitem(core._servizi, "firma", finta)
    return finta


@pytest.fixture
def senza_servizi(monkeypatch):
    monkeypatch.delitem(core._servizi, "messaggi", raising=False)
    monkeypatch.delitem(core._servizi, "firma", raising=False)


@pytest.fixture
def cliente(sessione):
    """Cliente finto con un referente e l'indirizzo del lavoro."""
    s = anagrafiche.crea_soggetto(
        sessione, DatiSoggetto(tipo=TipoSoggetto.PRIVATO, nome="Mario", cognome="Prova")
    )
    referente = anagrafiche.aggiungi_referente(sessione, s.id, DatiReferente(nome="Anna", cognome="Prova"))
    indirizzo = anagrafiche.aggiungi_indirizzo(
        sessione, s.id, DatiIndirizzo(tipo=TipoIndirizzo.ALTRO, via="Via Finta 1", cap="37100", comune="Verona")
    )
    sessione.flush()
    return {"id": s.id, "referente_id": referente.id, "indirizzo_id": indirizzo.id}


def riga(prezzo, iva=RegimeIva.ORDINARIA_22, quantita=1, **altro) -> DatiRiga:
    return DatiRiga(
        tipo=altro.pop("tipo", TipoRiga.LIBERA),
        descrizione=altro.pop("descrizione", "Finestra di prova"),
        quantita=Decimal(str(quantita)),
        prezzo_unitario=Decimal(str(prezzo)),
        regime_iva=iva,
        **altro,
    )


@pytest.fixture
def preventivo(sessione, cliente):
    """Preventivo in bozza con una riga da 1000 € al 22%."""
    p = service.crea_preventivo(
        sessione,
        NuovoPreventivo(
            soggetto_id=cliente["id"], referente_id=cliente["referente_id"], indirizzo_id=cliente["indirizzo_id"],
            oggetto="Serramenti di prova",
        ),
    )
    service.imposta_righe(sessione, p.versione_corrente_id, [riga(1000)])
    return p


@pytest.fixture
def client():
    from app.main import crea_app

    with TestClient(crea_app()) as c:
        yield c


@pytest.fixture
def token_di():
    def _token(client, ruolo: Ruolo, email: str | None = None) -> dict:
        email = email or f"{ruolo.value}-{uuid.uuid4().hex[:6]}@esempio.test"
        s = nuova_sessione()
        try:
            core.crea_utente(s, NuovoUtente(email=email, password="password-di-prova", ruolo=ruolo))
            s.commit()
        finally:
            s.close()
        r = client.post("/api/core/login", json={"email": email, "password": "password-di-prova"})
        assert r.status_code == 200, r.text
        return {"Authorization": f"Bearer {r.json()['access_token']}"}

    return _token
