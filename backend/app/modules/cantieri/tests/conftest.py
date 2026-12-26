"""Impostazioni dei test del modulo Cantieri. Solo dati finti, mai dati reali di clienti o dipendenti.

Il modello IA è sostituito da un finto: nessuna chiamata esterna.
"""

import importlib.util
import uuid
from datetime import date, timedelta
from decimal import Decimal

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text

from app.core import service as core
from app.core.db import motore, nuova_sessione
from app.core.schemas import ErroreModelloIA, NuovoUtente, Ruolo
from app.modules.cantieri import events  # noqa: F401  (iscrive la lettura degli scontrini)
from app.modules.cantieri import service
from app.modules.cantieri.schemas import NuovoCantiere, StatoCantiere

TABELLE = (
    "cantieri.foto_da_collegare, cantieri.lavori_manuali, cantieri.scontrini, cantieri.diario_documenti, cantieri.diario, cantieri.presenze, "
    "cantieri.pianificazioni, cantieri.squadre_membri, cantieri.squadre, cantieri.cantieri, "
    "anagrafiche.contatti_documenti, anagrafiche.contatti, anagrafiche.recapiti, anagrafiche.indirizzi, "
    "anagrafiche.referenti, anagrafiche.soggetti, "
    "core.calendario, core.documenti, core.audit, core.eventi, core.utenti"
)

# Una foto JPEG minima (solo l'intestazione): il modello finto non la guarda.
FOTO_JPEG = b"\xff\xd8\xff\xe0" + b"\x00" * 64 + b"\xff\xd9"


# Tabelle di Commesse da svuotare quando il suo codice c'è (le impostazioni generali restano).
TABELLE_COMMESSE = "commesse.documenti, commesse.ricavi, commesse.costi, commesse.mancanze, commesse.commesse"
CON_COMMESSE = importlib.util.find_spec("app.modules.commesse.service") is not None


@pytest.fixture(autouse=True)
def pulizia():
    yield
    with motore().begin() as conn:
        conn.execute(text(f"TRUNCATE {TABELLE + (', ' + TABELLE_COMMESSE if CON_COMMESSE else '')} CASCADE"))


def crea_commessa(sessione) -> uuid.UUID:
    """Una commessa aperta. Con il codice di Commesse è vera (da un preventivo firmato finto),
    altrimenti è solo un id: Cantieri conosce la commessa solo per id."""
    if not CON_COMMESSE:
        return uuid.uuid4()
    from app.modules.anagrafiche import service as anagrafiche
    from app.modules.anagrafiche.schemas import DatiSoggetto, TipoSoggetto
    from app.modules.commesse import service as commesse
    from app.modules.commesse.schemas import PreventivoFirmato

    cliente = anagrafiche.crea_soggetto(sessione, DatiSoggetto(tipo=TipoSoggetto.PRIVATO, nome="Cliente", cognome="Finto"))
    return commesse.crea_da_preventivo(
        sessione,
        PreventivoFirmato(pre_pre_id=uuid.uuid4(), ana_sog_id=cliente.id, totale_imponibile=Decimal("1000"), titolo="Prova"),
    ).id


class ModelloFinto:
    """Restituisce la lettura preparata dal test, o solleva l'errore indicato."""

    def __init__(self):
        self.risposta: dict | None = None
        self.errore: Exception | None = None
        self.chiamate: list[dict] = []

    def genera_json(self, istruzioni: str, testo: str, schema: dict) -> dict:
        raise ErroreModelloIA("non usato da Cantieri")

    def genera_json_da_immagine(self, istruzioni: str, immagine: bytes, tipo_mime: str, schema: dict) -> dict:
        self.chiamate.append({"istruzioni": istruzioni, "byte": len(immagine), "tipo_mime": tipo_mime, "schema": schema})
        if self.errore:
            raise self.errore
        if self.risposta is None:
            raise ErroreModelloIA("nessuna risposta preparata")
        return self.risposta


@pytest.fixture
def modello(monkeypatch):
    finto = ModelloFinto()
    monkeypatch.setitem(core._servizi, "modello_ia", finto)
    return finto


@pytest.fixture
def senza_modello(monkeypatch):
    monkeypatch.delitem(core._servizi, "modello_ia", raising=False)


def lettura_buona(**cambi) -> dict:
    """Una lettura "sicura": tutti gli importi tornano, data di ieri, affidabilità alta."""
    dati = {
        "data": str(date.today() - timedelta(days=1)),
        "fornitore": "Ferramenta Di Prova Srl",
        "fornitore_partita_iva": "IT01234567890",
        "numero": "0042-0001",
        "totale": "122.00",
        "imponibile": "100.00",
        "iva": "22.00",
        "pagamento": "carta",
        "descrizione": "Viti e tasselli",
        "categoria": "materiali",
        "affidabilita": "alta",
    }
    dati.update(cambi)
    return dati


@pytest.fixture
def eventi_ricevuti(monkeypatch):
    """Ascolta gli eventi pubblici di Cantieri come farebbe Commesse. Restituisce {nome: [dati, ...]}."""
    ricevuti: dict[str, list[dict]] = {}
    for nome in (events.ORE_REGISTRATE, events.SCONTRINO_REGISTRATO, events.PROBLEMA_SEGNALATO,
                 events.CANTIERE_APERTO, events.FINE_LAVORI_SEGNALATA, events.FOTO_SALVATA):
        lista = list(core._ascoltatori.get(nome, []))

        def ascolta(_sessione, dati, nome=nome):
            ricevuti.setdefault(nome, []).append(dati)

        lista.append(ascolta)
        monkeypatch.setitem(core._ascoltatori, nome, lista)
    return ricevuti


def elabora_eventi() -> int:
    """Un giro dell'elaborazione in sottofondo del Core (come fa l'app ogni 2 secondi)."""
    return core.elabora_in_sottofondo()


@pytest.fixture
def sessione():
    s = nuova_sessione()
    try:
        yield s
    finally:
        s.rollback()
        s.close()


def nuovo_utente(ruolo: Ruolo, email: str) -> uuid.UUID:
    s = nuova_sessione()
    try:
        u = core.crea_utente(s, NuovoUtente(email=email, password="password-di-prova", ruolo=ruolo))
        s.commit()
        return u.id
    finally:
        s.close()


@pytest.fixture
def ufficio() -> uuid.UUID:
    return nuovo_utente(Ruolo.UFFICIO, "ufficio@esempio.test")


@pytest.fixture
def ragazzo() -> uuid.UUID:
    return nuovo_utente(Ruolo.CANTIERE, "ragazzo@esempio.test")


def crea_cantiere_aperto(sessione, utente_id, com_com_id=None, nome="Cantiere di prova", **altro):
    c = service.crea_cantiere(
        sessione,
        NuovoCantiere(
            com_com_id=com_com_id or crea_commessa(sessione),
            nome=nome,
            via="Via Finta 1",
            cap="37100",
            comune="Verona",
            provincia="VR",
            lat=Decimal("45.438400"),
            lng=Decimal("10.991600"),
            **altro,
        ),
        utente_id,
    )
    return service.cambia_stato_cantiere(sessione, c.id, StatoCantiere.APERTO, utente_id)


@pytest.fixture
def client():
    from app.main import crea_app

    with TestClient(crea_app()) as c:
        yield c


@pytest.fixture
def token_di():
    def _token(client, ruolo: Ruolo, email: str) -> tuple[dict, uuid.UUID]:
        utente_id = nuovo_utente(ruolo, email)
        r = client.post("/api/core/login", json={"email": email, "password": "password-di-prova"})
        assert r.status_code == 200, r.text
        return {"Authorization": f"Bearer {r.json()['access_token']}"}, utente_id

    return _token
