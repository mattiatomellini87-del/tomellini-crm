"""Test della ricerca degli indirizzi con un Geoapify finto: nessuna chiamata esterna, indirizzi inventati."""

import importlib
import logging
from decimal import Decimal

import httpx
import pytest

from app.core import service as core
from app.core.schemas import ErroreMappe, PrecisionePosizione
from app.modules.integrazioni.mappe import MappeGeoapify

CHIAVE = "chiave-di-prova"
INDIRIZZO = ("Via Inventata 12/A", "37100", "Paese di Prova", "VR", None)
SICURO = {"confidence": 1, "confidence_city_level": 1, "confidence_street_level": 1, "confidence_building_level": 1}
TROVATO = {
    "lat": 45.12345678,
    "lon": 10.98765432,
    "result_type": "building",
    "street": "Via Inventata",
    "housenumber": "12/A",
    "postcode": "37100",
    "city": "Paese di Prova",
    "rank": SICURO,
}


def mappe(risposta) -> tuple[MappeGeoapify, list[httpx.Request]]:
    richieste: list[httpx.Request] = []

    def rispondi(richiesta: httpx.Request) -> httpx.Response:
        richieste.append(richiesta)
        if isinstance(risposta, Exception):
            raise risposta
        return risposta

    return MappeGeoapify(CHIAVE, httpx.Client(transport=httpx.MockTransport(rispondi))), richieste


def con_risultato(**cambi) -> MappeGeoapify:
    return mappe(httpx.Response(200, json={"results": [{**TROVATO, **cambi}]}))[0]


def test_civico_trovato():
    servizio, richieste = mappe(httpx.Response(200, json={"results": [TROVATO]}))
    p = servizio.trova_posizione(*INDIRIZZO)
    assert (p.lat, p.lng, p.precisione) == (Decimal("45.123457"), Decimal("10.987654"), PrecisionePosizione.CIVICO)
    url = richieste[0].url
    assert url.host == "api-eu.geoapify.com"
    assert dict(url.params) == {
        "text": "Via Inventata 12/A, 37100 Paese di Prova (VR), Italia",
        "format": "json",
        "lang": "it",
        "limit": "1",
        "apiKey": CHIAVE,
        "filter": "countrycode:it",
    }


@pytest.mark.parametrize(
    "cambi",
    [
        {"housenumber": "2"},
        {"housenumber": "12"},
        {"housenumber": None, "result_type": "street"},
        {"street": "Via Diversa"},
        {"rank": {**SICURO, "confidence": 0.5, "confidence_building_level": 0}},  # civico inesistente
        {"rank": {**SICURO, "confidence": 0.35}},  # comune diverso con lo stesso CAP
    ],
)
def test_senza_il_civico_giusto_vale_solo_la_via(cambi):
    assert con_risultato(**cambi).trova_posizione(*INDIRIZZO).precisione == PrecisionePosizione.VIA


@pytest.mark.parametrize(
    ("scritta", "strada", "civico"),
    [
        ("Via Inventata 12/A", "Via Inventata", "12a"),
        ("Via Inventata, n. 12", "Via Inventata", "12"),
        ("Via Inventata 12 - Frazione Finta", "Via Inventata", "12"),
        ("Via 25 Aprile,52", "Via Venticinque Aprile", "52"),
        ("P.zza Bra 1", "Piazza Brà", "1"),
        ("Via G. Inventato 3", "Via Giovanni Inventato", "3"),
        ("Viale F.lli Inventati 3", "Viale Fratelli Inventati", "3"),
        ("Via S. Finto 4", "Via San Finto", "4"),
        ("Piazza Inventata 1/2", "Piazza Inventata", "1/2"),
    ],
)
def test_stesso_indirizzo_scritto_in_un_altro_modo(scritta, strada, civico):
    p = con_risultato(street=strada, housenumber=civico).trova_posizione(scritta, *INDIRIZZO[1:])
    assert p.precisione == PrecisionePosizione.CIVICO


@pytest.mark.parametrize(
    ("scritta", "strada", "civico"),
    [
        ("Piazza Inventata 1/2", "Piazza Inventata", "1"),
        ("Piazza Inventata 1/2", "Piazza Inventata", "2"),
        ("Piazza Inventata 1/2", "Piazza Inventata", "12"),
        ("Via Inventata 12 bis", "Via Inventata", "12"),
        ("Via Interno Castello 2", "Via Dietro Castello", "2"),
        ("Via 25 Aprile", "Via 25 Aprile", "25"),
    ],
)
def test_indirizzo_simile_ma_diverso(scritta, strada, civico):
    p = con_risultato(street=strada, housenumber=civico).trova_posizione(scritta, *INDIRIZZO[1:])
    assert p.precisione == PrecisionePosizione.VIA


def test_luogo_con_nome_al_civico_giusto():
    p = con_risultato(result_type="amenity").trova_posizione(*INDIRIZZO)
    assert p.precisione == PrecisionePosizione.CIVICO


def test_via_sconosciuta_vale_solo_il_comune():
    dubbio = {**SICURO, "confidence": 0.14, "confidence_street_level": 0.14}
    p = con_risultato(street="Via Diversa", rank=dubbio).trova_posizione(*INDIRIZZO)
    assert p.precisione == PrecisionePosizione.COMUNE


def test_cap_diverso_non_vale_come_indirizzo_trovato():
    assert con_risultato(postcode="20100").trova_posizione(*INDIRIZZO).precisione == PrecisionePosizione.COMUNE


def test_solo_comune():
    p = con_risultato(street=None, housenumber=None, result_type="city").trova_posizione(None, None, "Paese di Prova")
    assert p.precisione == PrecisionePosizione.COMUNE


def test_fuori_italia_senza_filtro_sul_paese():
    servizio, richieste = mappe(httpx.Response(200, json={"results": []}))
    assert servizio.trova_posizione("Rue Inventée 1", None, "Ville", None, "Francia") is None
    assert "filter" not in richieste[0].url.params


def test_senza_comune_non_chiama_il_servizio():
    servizio, richieste = mappe(httpx.Response(200, json={"results": []}))
    assert servizio.trova_posizione("Via Inventata 1", "37100", " ") is None
    assert richieste == []


@pytest.mark.parametrize(("stato", "da_riprovare"), [(401, False), (403, False), (429, True), (503, True)])
def test_errore_del_servizio(stato, da_riprovare):
    with pytest.raises(ErroreMappe) as errore:
        mappe(httpx.Response(stato))[0].trova_posizione(*INDIRIZZO)
    assert errore.value.da_riprovare is da_riprovare


@pytest.mark.parametrize("corpo", [{}, {"results": None}, {"results": [{"lat": None, "lon": 1}]}])
def test_risposta_non_leggibile(corpo):
    with pytest.raises(ErroreMappe):
        mappe(httpx.Response(200, json=corpo))[0].trova_posizione(*INDIRIZZO)


def test_indirizzo_e_chiave_mai_nei_log_o_negli_errori(caplog):
    caplog.set_level(logging.INFO)
    con_risultato().trova_posizione(*INDIRIZZO)
    with pytest.raises(ErroreMappe) as errore:
        mappe(httpx.ConnectError(f"Inventata {CHIAVE}"))[0].trova_posizione(*INDIRIZZO)
    for testo in (caplog.text, str(errore.value)):
        assert "Inventata" not in testo
        assert CHIAVE not in testo


def test_si_attiva_solo_con_la_chiave(monkeypatch):
    from app.modules.integrazioni import events

    core._servizi.pop("mappe", None)
    monkeypatch.delenv("INT_MAPPE_CHIAVE", raising=False)
    importlib.reload(events)
    with pytest.raises(core.ServizioNonDisponibile):
        core.mappe()
    monkeypatch.setenv("INT_MAPPE_CHIAVE", CHIAVE)
    importlib.reload(events)
    assert isinstance(core.mappe(), MappeGeoapify)
