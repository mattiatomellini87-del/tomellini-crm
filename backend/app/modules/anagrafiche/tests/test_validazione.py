import pytest
from sqlalchemy import text

from app.core.service import audit
from app.modules.anagrafiche import events, service
from app.modules.anagrafiche.schemas import (
    DatiRecapito,
    DatiSoggetto,
    FiltriSoggetti,
    ModificaSoggetto,
    StatoValidazione,
    TipoRecapito,
    TipoSoggetto,
)


def _eventi(sessione, nome):
    return [
        r[0]
        for r in sessione.execute(
            text("SELECT cor_eve_dati FROM core.eventi WHERE cor_eve_nome = :n ORDER BY cor_eve_data_ora"), {"n": nome}
        )
    ]


def _azienda(sessione, ragione_sociale="Infissi Finti Srl", **altri):
    return service.crea_soggetto(sessione, DatiSoggetto(tipo=TipoSoggetto.AZIENDA, ragione_sociale=ragione_sociale, **altri))


def test_stato_iniziale_da_verificare(sessione):
    s = _azienda(sessione)
    assert s.stato_validazione == StatoValidazione.DA_VERIFICARE
    assert s.validato_il is None and s.duplicato_di_id is None


def test_imposta_stato_e_evento_verificato(sessione, utente):
    s = _azienda(sessione)
    v = service.imposta_stato_validazione(sessione, s.id, StatoValidazione.VERIFICATO, "P.IVA controllata", utente.id)
    assert v.stato_validazione == StatoValidazione.VERIFICATO
    assert v.validazione_nota == "P.IVA controllata" and v.validato_il is not None
    # Rimetterlo a verificato non ripete l'evento.
    service.imposta_stato_validazione(sessione, s.id, StatoValidazione.VERIFICATO, None, utente.id)
    assert len(_eventi(sessione, events.SOGGETTO_VERIFICATO)) == 1
    assert audit.storico(sessione, s.id)[-1]["utente_id"] == utente.id
    assert [x.id for x in service.cerca_soggetti(sessione, FiltriSoggetti(stato_validazione=StatoValidazione.VERIFICATO))] == [s.id]


def test_duplicato_rilevato(sessione):
    originale = _azienda(sessione)
    doppione = _azienda(sessione, "Infissi Finti S.r.l.")
    with pytest.raises(service.ErroreAnagrafiche):
        service.imposta_stato_validazione(sessione, doppione.id, StatoValidazione.DUPLICATO_RILEVATO)
    with pytest.raises(service.ErroreAnagrafiche):
        service.imposta_stato_validazione(sessione, doppione.id, StatoValidazione.DUPLICATO_RILEVATO, duplicato_di_id=doppione.id)
    d = service.imposta_stato_validazione(sessione, doppione.id, StatoValidazione.DUPLICATO_RILEVATO, duplicato_di_id=originale.id)
    assert d.duplicato_di_id == originale.id
    # Con un altro stato il collegamento si svuota.
    r = service.imposta_stato_validazione(sessione, doppione.id, StatoValidazione.RICHIEDE_REVISIONE, "Da sentire")
    assert r.duplicato_di_id is None


def test_cambio_dati_identificativi_torna_da_verificare(sessione):
    s = _azienda(sessione, partita_iva="01234567890")
    service.imposta_stato_validazione(sessione, s.id, StatoValidazione.VERIFICATO)

    m = service.modifica_soggetto(sessione, s.id, ModificaSoggetto(note="nota qualsiasi"))
    assert m.stato_validazione == StatoValidazione.VERIFICATO

    m = service.modifica_soggetto(sessione, s.id, ModificaSoggetto(partita_iva="09876543210"))
    assert m.stato_validazione == StatoValidazione.DA_VERIFICARE
    ultimi = _eventi(sessione, events.SOGGETTO_MODIFICATO)[-1]
    assert ultimi["campi"] == ["partita_iva", "stato_validazione"]


def test_compila_solo_campi_vuoti(sessione, utente):
    s = _azienda(sessione, partita_iva="01234567890")
    compilati = service.compila_campi_vuoti(
        sessione, s.id, {"partita_iva": "99999999999", "codice_sdi": "abc1234", "pec": "Finti@PEC.esempio.test"}, utente.id
    )
    assert compilati == ["codice_sdi", "pec"]
    scheda = service.get_soggetto(sessione, s.id)
    assert scheda.partita_iva == "01234567890"  # già piena: non cambia
    assert scheda.codice_sdi == "ABC1234" and scheda.pec == "finti@pec.esempio.test"
    assert service.compila_campi_vuoti(sessione, s.id, {"codice_sdi": "ZZZ"}, utente.id) == []
    with pytest.raises(service.ErroreAnagrafiche):
        service.compila_campi_vuoti(sessione, s.id, {"note": "scritta dall'IA"}, utente.id)
    assert audit.storico(sessione, s.id)[-1]["utente_id"] == utente.id


def test_evento_email_modificata(sessione):
    s = _azienda(sessione)
    r = service.aggiungi_recapito(sessione, s.id, DatiRecapito(tipo=TipoRecapito.EMAIL, valore="a@finti.test"))
    service.aggiungi_recapito(sessione, s.id, DatiRecapito(tipo=TipoRecapito.CELLULARE, valore="3330000000"))
    service.modifica_recapito(sessione, r.id, DatiRecapito(tipo=TipoRecapito.EMAIL, valore="b@finti.test"))
    service.modifica_recapito(sessione, r.id, DatiRecapito(tipo=TipoRecapito.EMAIL, valore="b@finti.test", principale=True))
    dati = _eventi(sessione, events.EMAIL_MODIFICATA)
    assert [(d["prima"], d["dopo"]) for d in dati] == [(None, "a@finti.test"), ("a@finti.test", "b@finti.test")]


def test_possibili_duplicati(sessione):
    s = _azienda(sessione, "Serramenti Rossi Srl", partita_iva="01234567890")
    service.aggiungi_recapito(sessione, s.id, DatiRecapito(tipo=TipoRecapito.EMAIL, valore="info@rossi-finti.test"))
    service.aggiungi_recapito(sessione, s.id, DatiRecapito(tipo=TipoRecapito.EMAIL, valore="rossi@gmail.com"))

    stessa_piva = _azienda(sessione, "Altro Nome Spa", partita_iva="01234567890")
    nome_simile = _azienda(sessione, "Serramenti Rossi S.r.l.")
    stesso_dominio = _azienda(sessione, "Ufficio Tecnico")
    service.aggiungi_recapito(sessione, stesso_dominio.id, DatiRecapito(tipo=TipoRecapito.EMAIL, valore="tecnico@rossi-finti.test"))
    solo_gmail = _azienda(sessione, "Gmail Qualsiasi")
    service.aggiungi_recapito(sessione, solo_gmail.id, DatiRecapito(tipo=TipoRecapito.EMAIL, valore="altro@gmail.com"))
    _azienda(sessione, "Vetreria Bianchi")

    trovati = service.cerca_possibili_duplicati(sessione, s.id)
    per_id = {d.soggetto.id: d for d in trovati}
    assert set(per_id) == {stessa_piva.id, nome_simile.id, stesso_dominio.id}
    assert trovati[0].soggetto.id == stessa_piva.id and trovati[0].punteggio == 1.0
    assert "stesso nome" in per_id[nome_simile.id].motivi
    assert per_id[stesso_dominio.id].motivi == ["stesso dominio email (rossi-finti.test)"]


def test_possibili_duplicati_da_telefono_ed_email(sessione):
    """Stesso numero o stessa email (anche Gmail): doppione possibile, mai sicuro."""
    s = _azienda(sessione, "Prima Ditta Finta")
    service.aggiungi_recapito(sessione, s.id, DatiRecapito(tipo=TipoRecapito.CELLULARE, valore="333 1234567"))
    service.aggiungi_recapito(sessione, s.id, DatiRecapito(tipo=TipoRecapito.EMAIL, valore="prima.finta@gmail.com"))

    stesso_cellulare = _azienda(sessione, "Seconda Azienda")
    service.aggiungi_recapito(sessione, stesso_cellulare.id, DatiRecapito(tipo=TipoRecapito.TELEFONO, valore="+39 333 1234567"))
    stessa_email = _azienda(sessione, "Terza Azienda")
    service.aggiungi_recapito(sessione, stessa_email.id, DatiRecapito(tipo=TipoRecapito.EMAIL, valore="Prima.Finta@gmail.com"))
    altro_numero = _azienda(sessione, "Quarta Azienda")
    service.aggiungi_recapito(sessione, altro_numero.id, DatiRecapito(tipo=TipoRecapito.CELLULARE, valore="333 7654321"))

    per_id = {d.soggetto.id: d for d in service.cerca_possibili_duplicati(sessione, s.id)}
    assert set(per_id) == {stesso_cellulare.id, stessa_email.id}
    assert per_id[stesso_cellulare.id].motivi == ["stesso telefono (+393331234567)"]
    assert per_id[stessa_email.id].motivi == ["stessa email (prima.finta@gmail.com)"]
    assert all(d.punteggio < 1.0 for d in per_id.values())


def test_evento_telefono_modificato(sessione):
    s = _azienda(sessione)
    r = service.aggiungi_recapito(sessione, s.id, DatiRecapito(tipo=TipoRecapito.CELLULARE, valore="333 1234567"))
    service.modifica_recapito(sessione, r.id, DatiRecapito(tipo=TipoRecapito.CELLULARE, valore="333 7654321"))
    service.modifica_recapito(sessione, r.id, DatiRecapito(tipo=TipoRecapito.CELLULARE, valore="333 7654321", principale=True))
    eventi = _eventi(sessione, events.TELEFONO_MODIFICATO)
    assert {(e["prima"], e["dopo"]) for e in eventi} == {(None, "+393331234567"), ("+393331234567", "+393337654321")}
    assert len(eventi) == 2  # il cambio di "principale" da solo non conta
    assert not _eventi(sessione, events.EMAIL_MODIFICATA)
