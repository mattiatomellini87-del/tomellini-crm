"""Agente Bozza di risposta con un modello IA finto. Solo dati finti, nessuna chiamata esterna."""

import uuid
from datetime import UTC, datetime, timedelta
from decimal import Decimal

import pytest

from app.core import service as core
from app.core.db import nuova_sessione
from app.core.schemas import ErroreModelloIA, Ruolo, UsoIA
from app.modules.agenti_ia import bozza_risposta, repository, service
from app.modules.agenti_ia.schemas import EsitoBozza, RichiestaBozza
from app.modules.anagrafiche import service as anagrafiche
from app.modules.anagrafiche.schemas import DatiReferente, DatiSoggetto, NuovoContatto

NUMERO = "+393330000001"


class ModelloFinto:
    def __init__(self):
        self.risposta = {"esito": "bozza", "testo": "Buongiorno, grazie.", "motivo": "", "telefonare": False}
        self.errore = None
        self.testi: list[str] = []

    def genera_json(self, istruzioni, testo, schema, *, livello=None, uso=None):
        self.testi.append(testo)
        if uso is not None:
            uso.append(UsoIA(modello="modello-finto", costo_stimato=Decimal("0.0091")))
        if self.errore:
            raise self.errore
        return self.risposta


@pytest.fixture
def ia(monkeypatch):
    finto = ModelloFinto()
    monkeypatch.setitem(core._servizi, "modello_ia", finto)
    return finto


@pytest.fixture
def s():
    sessione = nuova_sessione()
    yield sessione
    sessione.close()


def _contatto(s, testo, minuti_fa=10, canale="whatsapp", direzione="entrata", **altro):
    dati = {"mittente": NUMERO, "id_esterno": str(uuid.uuid4()), **altro}
    c = anagrafiche.registra_contatto(
        s,
        NuovoContatto(
            canale=canale, direzione=direzione, testo=testo,
            data_ora=datetime.now(UTC) - timedelta(minutes=minuti_fa), **dati,
        ),
    )
    s.commit()
    return c


def _chiedi(s, **altro):
    r = service.bozza_risposta(s, RichiestaBozza(numero=NUMERO, **altro))
    s.commit()
    return r


# --- controllo del codice ---


@pytest.mark.parametrize(
    ("testo", "atteso"),
    [
        ("Ci vediamo giovedì alle 9.", "Ci vediamo [confermare giovedì alle 9]."),
        ("Va bene il 7 gennaio alle 15:30?", "Va bene il [confermare 7 gennaio alle 15:30]?"),
        ("Costa 1.250,00 € con lo sconto del 10%.", "Costa [confermare 1.250,00 €] con lo sconto del [confermare 10%]."),
        ("Consegna entro 3 settimane", "Consegna [confermare entro 3 settimane]"),
        ("See you tomorrow at 9", "See you [confermare tomorrow at 9]"),
        ("Per il 12/01 [confermare le 9]", "Per il [confermare 12/01] [confermare le 9]"),
        # Misure e quantità del cliente non sono impegni.
        ("Finestra da 120x140, porta larga 1.20 m, 2-3 foto", "Finestra da 120x140, porta larga 1.20 m, 2-3 foto"),
        ("Ci chiami allo 045 8840606", "Ci chiami allo 045 8840606"),
        # Gli orari dell'ufficio passano solo come frase intera.
        (
            "Siamo aperti dal lunedì al venerdì 8:00-12:00 e 13:30-17:30, sabato e domenica chiuso.",
            "Siamo aperti dal lunedì al venerdì 8:00-12:00 e 13:30-17:30, sabato e domenica chiuso.",
        ),
        ("Passiamo lunedì alle 8:00", "Passiamo [confermare lunedì alle 8:00]"),
        ("Venga sabato", "Venga [confermare sabato]"),
    ],
)
def test_prezzi_date_e_orari_vanno_confermati(testo, atteso):
    assert bozza_risposta.metti_da_confermare(testo, "") == atteso


def test_quello_che_abbiamo_gia_detto_noi_resta():
    detto = "Passiamo GIOVEDI alle 9, il preventivo è di 1.250,00 €"
    testo = "Confermo giovedì alle 9 e 1.250,00 €."
    assert bozza_risposta.metti_da_confermare(testo, detto) == testo
    # "alle 9" non autorizza "alle 90" né un altro giorno.
    assert "[confermare venerdì alle 9]" in bozza_risposta.metti_da_confermare("venerdì alle 9", detto)


# --- agente ---


def test_gli_orari_dell_ufficio_non_autorizzano_appuntamenti(s, ia):
    _contatto(s, "Che orari fate? Potete passare lunedì?")
    orari = "Siamo aperti dal lunedì al venerdì 8:00-12:00 e 13:30-17:30."
    ia.risposta["testo"] = f"{orari} Passiamo lunedì."
    assert _chiedi(s).testo == f"{orari} Passiamo [confermare lunedì]."


def test_orario_proposto_dal_cliente_non_si_conferma_da_solo(s, ia):
    _contatto(s, "Va bene giovedì alle 9 per le misure?")
    ia.risposta["testo"] = "Buongiorno, confermiamo giovedì alle 9."
    r = _chiedi(s)
    assert (r.esito, r.testo) == (EsitoBozza.BOZZA, "Buongiorno, confermiamo [confermare giovedì alle 9].")
    # Se lo scrive l'operatore nelle indicazioni, resta com'è.
    r = _chiedi(s, rifai=True, istruzioni="ok giovedì alle 9", bozza_attuale=r.testo)
    assert r.testo == "Buongiorno, confermiamo giovedì alle 9."
    assert "<indicazioni_operatore>\nok giovedì alle 9" in ia.testi[1] and "<bozza_da_cambiare>" in ia.testi[1]


def test_la_bozza_si_riusa_finche_il_cliente_non_riscrive(s, ia):
    c = _contatto(s, "Buongiorno", 10)
    prima = _chiedi(s)
    assert (prima.riusata, _chiedi(s).riusata, len(ia.testi)) == (False, True, 1)
    ese = repository.esecuzione(s, prima.esecuzione_id)
    assert ese.aia_ese_riferimento_id == c.id
    assert (ese.aia_ese_modello, ese.aia_ese_uscita["costo_usd"]) == ("modello-finto", "0.0091")
    assert "Buongiorno" not in str(ese.aia_ese_ingresso)  # la conversazione non si copia nel log
    _contatto(s, "Ci siete?", 5)
    assert _chiedi(s).riusata is False
    assert len(ia.testi) == 2


def test_niente_bozza_se_abbiamo_risposto_o_dopo_24_ore(s, ia):
    _contatto(s, "Buongiorno", 60 * 25)
    assert _chiedi(s).esito == EsitoBozza.NON_SERVE
    _contatto(s, "Ci siete?", 20)
    _contatto(s, "Eccoci", 10, direzione="uscita")
    assert _chiedi(s).esito == EsitoBozza.NON_SERVE
    assert ia.testi == []


def test_cosa_legge_l_ia(s, ia):
    sog = anagrafiche.crea_soggetto(
        s, DatiSoggetto(tipo="azienda", ragione_sociale="Prova Srl", partita_iva="01234567897", note="paga tardi")
    )
    ref = anagrafiche.aggiungi_referente(s, sog.id, DatiReferente(nome="Giulia", cognome="Prova"))
    anagrafiche.aggiungi_nota(s, sog.id, "nota interna segreta")
    _contatto(s, "Vuole due persiane", 50, canale="telefono", soggetto_id=sog.id)
    c = _contatto(s, "Ecco la foto", 5, soggetto_id=sog.id, referente_id=ref.id)
    anagrafiche.allega_documento(s, c.id, b"finta", "facciata.jpg")
    s.commit()
    _chiedi(s, soggetto_id=sog.id)
    [testo] = ia.testi
    for atteso in ("Prova Srl", "Rispondi a: Giulia Prova", "Vuole due persiane", "allegati: 1 foto", "Ecco la foto"):
        assert atteso in testo
    for vietato in ("segreta", "01234567897", "paga tardi", "facciata"):
        assert vietato not in testo
    assert testo.index("Vuole due persiane") < testo.index("Ecco la foto")


def test_non_sicura_e_da_telefonare(s, ia):
    _contatto(s, "???")
    ia.risposta = {"esito": "non_sicura", "testo": "boh", "motivo": "Messaggio poco chiaro", "telefonare": True}
    r = _chiedi(s)
    assert (r.esito, r.testo, r.motivo, r.telefonare) == (EsitoBozza.NON_SICURA, "", "Messaggio poco chiaro", True)


@pytest.mark.parametrize("caso", ["errore", "vuota", "spenta"])
def test_modello_non_disponibile_non_blocca_e_si_riprova(s, ia, monkeypatch, caso):
    _contatto(s, "Buongiorno")
    with monkeypatch.context() as m:
        if caso == "errore":
            ia.errore = ErroreModelloIA("prova")
        elif caso == "vuota":
            ia.risposta["testo"] = "  "
        else:
            m.delitem(core._servizi, "modello_ia")
        r = _chiedi(s)
        assert r.esito == EsitoBozza.NON_DISPONIBILE and r.motivo
    ia.errore = None
    ia.risposta["testo"] = "Buongiorno, grazie."
    assert _chiedi(s).esito == EsitoBozza.BOZZA


def test_permessi(client, token_di, s, ia):
    c = _contatto(s, "Buongiorno")
    ufficio = token_di(client, Ruolo.UFFICIO, "ufficio@esempio.test")
    cantiere = token_di(client, Ruolo.CANTIERE, "cantiere@esempio.test")
    url = "/api/agenti-ia/bozze-risposta"
    assert client.post(url, json={"numero": NUMERO}, headers=cantiere).status_code == 403
    assert client.post(url, json={"numero": NUMERO}, headers=ufficio).json()["testo"] == "Buongiorno, grazie."
    log = f"/api/agenti-ia/esecuzioni/anagrafiche/{c.id}"
    assert len(client.get(log, headers=ufficio).json()) == 1
    assert client.get(log, headers=cantiere).json() == []
