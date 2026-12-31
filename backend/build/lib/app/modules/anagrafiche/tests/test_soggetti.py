import pytest
from sqlalchemy import text

from app.core.service import audit
from app.modules.anagrafiche import events, service
from app.modules.anagrafiche.schemas import (
    DatiIndirizzo,
    DatiRecapito,
    DatiReferente,
    DatiSoggetto,
    FiltriSoggetti,
    ModificaSoggetto,
    RuoloSoggetto,
    StatoSoggetto,
    TipoIndirizzo,
    TipoRecapito,
    TipoSoggetto,
)


def _eventi(sessione, nome):
    return sessione.execute(text("SELECT count(*) FROM core.eventi WHERE cor_eve_nome = :n"), {"n": nome}).scalar()


@pytest.mark.parametrize(
    ("ingresso", "atteso"),
    [
        ("045 123 4567", "+390451234567"),
        ("333-1234567", "+393331234567"),
        ("0039 333 1234567", "+393331234567"),
        ("+41 79 123 45 67", "+41791234567"),
        ("(045) 12.34.567", "+390451234567"),
        ("", None),
    ],
)
def test_normalizza_telefono(ingresso, atteso):
    assert service.normalizza_telefono(ingresso) == atteso


@pytest.mark.parametrize("ingresso", ["abc", "12", "+0123456"])
def test_telefono_non_valido(ingresso):
    with pytest.raises(service.ErroreAnagrafiche):
        service.normalizza_telefono(ingresso)


def _azienda(sessione, utente_id=None):
    return service.crea_soggetto(
        sessione,
        DatiSoggetto(
            tipo=TipoSoggetto.AZIENDA,
            ruoli=[RuoloSoggetto.CLIENTE],
            ragione_sociale="Serramenti Prova Srl",
            partita_iva=" it 01234567890 ",
            pec="Prova@PEC.esempio.test",
        ),
        utente_id,
    )


def test_azienda_con_referente_recapiti_e_sede(sessione, utente):
    s = _azienda(sessione, utente.id)
    assert s.denominazione == "Serramenti Prova Srl"
    assert s.partita_iva == "IT01234567890"
    assert s.pec == "prova@pec.esempio.test"
    assert s.stato == StatoSoggetto.ATTIVO

    ref = service.aggiungi_referente(sessione, s.id, DatiReferente(nome="Mario", cognome="Finto", ruolo="tecnico"))
    service.aggiungi_recapito(
        sessione, s.id, DatiRecapito(tipo=TipoRecapito.CELLULARE, valore="333 1234567", referente_id=ref.id)
    )
    service.aggiungi_recapito(sessione, s.id, DatiRecapito(tipo=TipoRecapito.EMAIL, valore="Info@Esempio.test"))
    service.aggiungi_indirizzo(
        sessione, s.id, DatiIndirizzo(tipo=TipoIndirizzo.SEDE_LEGALE, via="Via Finta 1", comune="Verona", provincia="vr")
    )

    scheda = service.get_soggetto(sessione, s.id)
    assert [r.nome for r in scheda.referenti] == ["Mario"]
    assert {r.valore for r in scheda.recapiti} == {"+393331234567", "info@esempio.test"}
    assert scheda.indirizzi[0].provincia == "VR"

    # Riconoscimento di chi chiama o scrive
    assert service.trova_soggetto_da_telefono(sessione, "0039 333 123 4567").id == s.id
    assert service.trova_soggetto_da_email(sessione, "INFO@esempio.test").id == s.id
    assert service.trova_soggetto_da_email(sessione, "prova@pec.esempio.test").id == s.id
    assert service.trova_soggetto_da_telefono(sessione, "045 999 9999") is None

    assert _eventi(sessione, events.SOGGETTO_CREATO) == 1
    storico = audit.storico(sessione, s.id)
    assert storico[0]["azione"] == "crea" and storico[0]["utente_id"] == utente.id


def test_privato_senza_dati_obbligatori(sessione):
    s = service.crea_soggetto(sessione, DatiSoggetto(tipo=TipoSoggetto.PRIVATO))
    assert s.denominazione == "(senza nome)"


def test_modifica_e_archiviazione(sessione):
    s = _azienda(sessione)
    m = service.modifica_soggetto(sessione, s.id, ModificaSoggetto(note="Cliente storico"))
    assert m.note == "Cliente storico"
    assert m.ragione_sociale == "Serramenti Prova Srl"  # i campi non indicati non cambiano

    service.archivia_soggetto(sessione, s.id)
    assert service.cerca_soggetti(sessione, FiltriSoggetti(testo="serramenti")) == []
    archiviati = service.cerca_soggetti(sessione, FiltriSoggetti(testo="serramenti", stato=StatoSoggetto.ARCHIVIATO))
    assert [x.id for x in archiviati] == [s.id]
    assert service.get_soggetto(sessione, s.id) is not None  # non si cancella
    assert [a["azione"] for a in audit.storico(sessione, s.id)][-1] == "archivia"


def test_ricerca(sessione):
    s = _azienda(sessione)
    p = service.crea_soggetto(sessione, DatiSoggetto(tipo=TipoSoggetto.PRIVATO, nome="Lucia", cognome="Esempio"))
    service.aggiungi_recapito(sessione, p.id, DatiRecapito(tipo=TipoRecapito.CELLULARE, valore="+39 347 0000001"))

    def ids(**filtri):
        return {x.id for x in service.cerca_soggetti(sessione, FiltriSoggetti(**filtri))}

    assert ids(testo="lucia esempio") == {p.id}
    assert ids(testo="01234567890") == {s.id}
    assert ids(testo="347 0000001") == {p.id}
    assert ids(tipo=TipoSoggetto.AZIENDA) == {s.id}
    assert ids(ruolo=RuoloSoggetto.CLIENTE) == {s.id}


def test_un_solo_recapito_principale_per_tipo(sessione):
    s = _azienda(sessione)
    a = service.aggiungi_recapito(sessione, s.id, DatiRecapito(tipo=TipoRecapito.EMAIL, valore="a@esempio.test", principale=True))
    b = service.aggiungi_recapito(sessione, s.id, DatiRecapito(tipo=TipoRecapito.EMAIL, valore="b@esempio.test", principale=True))
    principali = {r.id for r in service.get_soggetto(sessione, s.id).recapiti if r.principale}
    assert principali == {b.id} and a.id not in principali


def test_referente_di_altro_soggetto_rifiutato(sessione):
    s1 = _azienda(sessione)
    s2 = service.crea_soggetto(sessione, DatiSoggetto(tipo=TipoSoggetto.PRIVATO, nome="Altro"))
    ref = service.aggiungi_referente(sessione, s1.id, DatiReferente(nome="Mario"))
    with pytest.raises(service.ErroreAnagrafiche):
        service.aggiungi_recapito(
            sessione, s2.id, DatiRecapito(tipo=TipoRecapito.EMAIL, valore="x@esempio.test", referente_id=ref.id)
        )
