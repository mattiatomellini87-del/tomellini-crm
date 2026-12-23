"""Test del ponte del centralino senza centralino né CRM veri."""

import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "ponte_centralino"))

import ponte  # noqa: E402
from yeastar import numero_da_comporre  # noqa: E402


def test_numero_da_comporre():
    assert numero_da_comporre("+390450000000") == "0450000000"
    assert numero_da_comporre("+393330000099") == "3330000099"
    assert numero_da_comporre("+41790000000") == "0041790000000"


class CrmFinto:
    def __init__(self, rifiuta_trascrizioni: int | None = None):
        self.ricevuti: list[list[dict]] = []
        self.rifiuta = rifiuta_trascrizioni

    def invia_eventi(self, eventi):
        if self.rifiuta and eventi[0]["tipo"] == "trascrizione":
            import urllib.error

            raise urllib.error.HTTPError("x", self.rifiuta, "no", None, None)
        self.ricevuti.append(eventi)


@pytest.fixture
def finto_ponte(tmp_path):
    config = {
        "YEASTAR_URL": "https://127.0.0.1:8088", "YEASTAR_UTENTE": "api", "YEASTAR_PASSWORD": "prova",
        "CRM_URL": "https://crm.example", "CRM_TOKEN": "t", "CARTELLA_DATI": str(tmp_path),
        "REGISTRAZIONE_ATTIVA": "si",
    }
    return ponte.Ponte(config)


def test_solo_entrata_si_trascrive_e_coda_in_ordine(finto_ponte):
    p = finto_ponte
    p.evento_ricevuto({"event": "CallStatus", "callid": "1"})
    p.evento_ricevuto({"event": "NewCdr", "callid": "1", "type": "Inbound", "recording": "1.wav"})
    p.evento_ricevuto({"event": "NewCdr", "callid": "2", "type": "Outbound", "recording": "2.wav"})
    p.evento_ricevuto({"event": "ExtensionStatus"})  # non serve al CRM
    assert p.da_trascrivere.qsize() == 1 and p.da_trascrivere.get() == ("1", "1.wav")

    crm = CrmFinto()
    assert ponte.invia_coda(p.coda, crm) == 3
    assert [e["tipo"] for e in crm.ricevuti[0]] == ["CallStatus", "NewCdr", "NewCdr"]
    assert p.coda.elenco() == []


def test_registrazione_spenta(finto_ponte):
    finto_ponte.registrazione_attiva = False
    finto_ponte.evento_ricevuto({"event": "NewCdr", "callid": "1", "type": "Inbound", "recording": "1.wav"})
    assert finto_ponte.da_trascrivere.empty()


def test_trascrizione_aspetta_il_crm(finto_ponte):
    p = finto_ponte
    p.coda.aggiungi({"tipo": "trascrizione", "callid": "1", "testo": "prova"})
    assert ponte.invia_coda(p.coda, CrmFinto(rifiuta_trascrizioni=409)) == 0
    assert len(p.coda.elenco()) == 1  # resta in coda e si riprova
    assert ponte.invia_coda(p.coda, CrmFinto(rifiuta_trascrizioni=422)) == 0
    assert p.coda.elenco() == []  # rifiutata per sempre: il testo si cancella


def test_configurazione(tmp_path):
    f = tmp_path / "ponte.env"
    f.write_text("# commento\nCRM_URL = https://crm.example\nREGISTRAZIONE_ATTIVA=no\n", encoding="utf-8")
    config = ponte.leggi_configurazione(str(f))
    assert config["CRM_URL"] == "https://crm.example" and not ponte.si(config["REGISTRAZIONE_ATTIVA"])
    assert json.dumps(config)
