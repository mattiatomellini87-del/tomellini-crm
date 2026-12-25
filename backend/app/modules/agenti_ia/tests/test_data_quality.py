"""Flusso dell'agente Data Quality (specifica 08, §4.1). Solo dati finti."""

import json

import pytest
from sqlalchemy import text

from app.core import service as core
from app.core.db import nuova_sessione
from app.core.schemas import ErroreModelloIA
from app.modules.agenti_ia import data_quality, events, repository
from app.modules.anagrafiche import service as anagrafiche
from app.modules.anagrafiche.schemas import (
    DatiRecapito,
    DatiSoggetto,
    StatoSoggetto,
    StatoValidazione,
    TipoRecapito,
    TipoSoggetto,
)

PIVA = "01234567897"
PIVA_2 = "09876543217"


def _azienda(sessione, ragione_sociale="Infissi Finti Srl", **altri):
    return anagrafiche.crea_soggetto(sessione, DatiSoggetto(tipo=TipoSoggetto.AZIENDA, ragione_sociale=ragione_sociale, **altri))


def _scheda(sessione, soggetto_id):
    return anagrafiche.get_soggetto(sessione, soggetto_id)


def _eventi(sessione, nome):
    return [r[0] for r in sessione.execute(text("SELECT cor_eve_dati FROM core.eventi WHERE cor_eve_nome = :n"), {"n": nome})]


def _risposta(**altri):
    base = {"esito": "verificato", "certezza_esito": 95, "motivo": "Dati coerenti", "proposte": [], "duplicati": []}
    return {**base, **altri}


def test_azienda_corretta_verificata(sessione, vies, modello):
    vies.archivio[PIVA] = "INFISSI FINTI S.R.L."
    s = _azienda(sessione, partita_iva=PIVA)
    ese = data_quality.esegui(sessione, s.id, "test")
    scheda = _scheda(sessione, s.id)
    assert scheda.stato_validazione == StatoValidazione.VERIFICATO
    assert ese.aia_ese_stato == "completata" and ese.aia_ese_esito == "verificato"
    assert "Partita IVA attiva su VIES" in ese.aia_ese_log
    assert modello.chiamate == []  # nessun caso dubbio: l'IA non si chiama
    assert _eventi(sessione, events.ESECUZIONE_COMPLETATA)[-1]["esito"] == "verificato"
    # Lo stato lo firma l'utente tecnico "Agente IA".
    assert core.audit.storico(sessione, s.id)[-1]["utente_id"] == core.utente_tecnico(sessione, "agente_ia")


def test_partita_iva_errata(sessione, vies, modello):
    s = _azienda(sessione, partita_iva="01234567890")
    data_quality.esegui(sessione, s.id, "test")
    scheda = _scheda(sessione, s.id)
    assert scheda.stato_validazione == StatoValidazione.RICHIEDE_REVISIONE
    assert "cifra di controllo" in scheda.validazione_nota
    assert vies.chiamate == []


def test_privato_senza_codice_fiscale(sessione, vies, modello):
    s = anagrafiche.crea_soggetto(sessione, DatiSoggetto(tipo=TipoSoggetto.PRIVATO, nome="Mario", cognome="Finto"))
    ese = data_quality.esegui(sessione, s.id, "test")
    assert _scheda(sessione, s.id).stato_validazione == StatoValidazione.VERIFICATO
    assert "Codice fiscale mancante" in ese.aia_ese_log and "Problema" not in ese.aia_ese_log


def test_azienda_senza_partita_iva(sessione, vies, modello):
    s = _azienda(sessione)
    ese = data_quality.esegui(sessione, s.id, "test")
    scheda = _scheda(sessione, s.id)
    assert scheda.stato_validazione == StatoValidazione.VERIFICATO
    assert scheda.validazione_nota == "Controlli superati"
    assert "Partita IVA mancante" in ese.aia_ese_log and "Problema" not in ese.aia_ese_log
    assert vies.chiamate == [] and modello.chiamate == []


def test_senza_ragione_sociale_resta_da_rivedere(sessione, vies, modello):
    s = _azienda(sessione, ragione_sociale=None)
    data_quality.esegui(sessione, s.id, "test")
    scheda = _scheda(sessione, s.id)
    assert scheda.stato_validazione == StatoValidazione.RICHIEDE_REVISIONE
    assert scheda.validazione_nota == "Ragione sociale mancante"


def test_vies_non_disponibile(sessione, senza_servizi):
    s = _azienda(sessione, partita_iva=PIVA)
    data_quality.esegui(sessione, s.id, "test")
    scheda = _scheda(sessione, s.id)
    assert scheda.stato_validazione == StatoValidazione.RICHIEDE_REVISIONE
    assert "P.IVA non verificabile ora" in scheda.validazione_nota


def test_partita_iva_non_attiva(sessione, vies, modello):
    s = _azienda(sessione, partita_iva=PIVA)  # VIES finto: non è nell'archivio, quindi non attiva
    data_quality.esegui(sessione, s.id, "test")
    assert "non attiva" in _scheda(sessione, s.id).validazione_nota


def test_ragione_sociale_vuota_compilata_da_vies(sessione, vies, modello):
    vies.archivio[PIVA] = "Serramenti Finti Srl"
    s = _azienda(sessione, ragione_sociale=None, partita_iva=PIVA, note="nota dell'operatore")
    core.eventi.elabora(sessione)  # soggetto_creato → l'agente parte
    [ese] = repository.esecuzioni_di(sessione, "anagrafiche", s.id)
    scheda = _scheda(sessione, s.id)
    assert scheda.ragione_sociale == "Serramenti Finti Srl"
    assert scheda.note == "nota dell'operatore"
    [m] = repository.modifiche_di(sessione, ese.aia_ese_id)
    assert (m.aia_mod_campo, m.aia_mod_fonte, m.aia_mod_stato) == ("ana_sog_ragione_sociale", "vies", "applicata")
    # La modifica fatta dall'agente non lo fa ripartire.
    core.eventi.elabora(sessione)
    assert len(repository.esecuzioni_di(sessione, "anagrafiche", s.id)) == 1


def _salvata(dati: DatiSoggetto):
    """Crea la scheda in una transazione a sé, così ha un'ora di creazione diversa dalle altre."""
    s = nuova_sessione()
    try:
        info = anagrafiche.crea_soggetto(s, dati)
        s.commit()
        return info
    finally:
        s.close()


def test_duplicato_certo(sessione, vies, modello):
    vies.archivio[PIVA] = "Infissi Finti Srl"
    originale = _salvata(DatiSoggetto(tipo=TipoSoggetto.AZIENDA, ragione_sociale="Infissi Finti Srl", partita_iva=PIVA))
    doppione = _salvata(DatiSoggetto(tipo=TipoSoggetto.AZIENDA, ragione_sociale="Altro Nome Finto Spa", partita_iva=PIVA))
    data_quality.esegui(sessione, doppione.id, "test")
    scheda = _scheda(sessione, doppione.id)
    assert scheda.stato_validazione == StatoValidazione.DUPLICATO_RILEVATO
    assert scheda.duplicato_di_id == originale.id
    assert vies.chiamate == [] and modello.chiamate == []  # si ferma subito
    # La scheda più vecchia non diventa doppione della più recente.
    data_quality.esegui(sessione, originale.id, "test")
    assert _scheda(sessione, originale.id).stato_validazione == StatoValidazione.VERIFICATO


def test_ragione_sociale_diversa_proposta_ia(sessione, vies, modello):
    vies.archivio[PIVA] = "SERRAMENTI FINTI DI ROSSI SRL"
    s = _azienda(sessione, "Serramenti Finti", partita_iva=PIVA)
    modello.risposta = _risposta(
        esito="richiede_revisione", motivo="Ragione sociale incompleta",
        proposte=[
            {"campo": "ragione_sociale", "valore": "Serramenti Finti di Rossi Srl", "certezza": 92, "spiegazione": "Nome su VIES"},
            {"campo": "nome", "valore": "Mario", "certezza": 60, "spiegazione": "incerto"},
            {"campo": "partita_iva", "valore": "99999999999", "certezza": 99, "spiegazione": "mai"},
        ],
    )
    ese = data_quality.esegui(sessione, s.id, "test")
    scheda = _scheda(sessione, s.id)
    assert scheda.ragione_sociale == "Serramenti Finti"  # l'IA non scrive
    assert scheda.stato_validazione == StatoValidazione.RICHIEDE_REVISIONE
    [m] = repository.modifiche_di(sessione, ese.aia_ese_id)  # solo la proposta sopra l'80% su un campo ammesso
    assert (m.aia_mod_campo, m.aia_mod_stato, m.aia_mod_certezza) == ("ana_sog_ragione_sociale", "da_confermare", 92)
    assert "partita_iva non si può proporre" in ese.aia_ese_log
    assert ese.aia_ese_modello == "core.modello_ia"
    inviato = json.loads(modello.chiamate[0]["testo"])
    assert inviato["vies"]["nome"] == "SERRAMENTI FINTI DI ROSSI SRL"


def test_risposta_ia_non_valida(sessione, vies, modello):
    vies.archivio[PIVA] = "Tutt'altra Ditta Srl"
    modello.errore = ErroreModelloIA("fuori schema")
    s = _azienda(sessione, "Serramenti Finti", partita_iva=PIVA)
    data_quality.esegui(sessione, s.id, "test")
    scheda = _scheda(sessione, s.id)
    assert scheda.stato_validazione == StatoValidazione.RICHIEDE_REVISIONE
    assert "Risposta del modello IA non valida" in scheda.validazione_nota


def test_doppione_dubbio_escluso_dall_ia(sessione, vies, modello):
    vies.archivio[PIVA] = "Serramenti Finti Srl"
    altro = _azienda(sessione, "Serramenti Finti S.r.l.", partita_iva=PIVA_2)
    s = _azienda(sessione, "Serramenti Finti Srl", partita_iva=PIVA)
    modello.risposta = _risposta(duplicati=[{"soggetto_id": str(altro.id), "certezza": 10, "motivo": "P.IVA diverse"}])
    ese = data_quality.esegui(sessione, s.id, "test")
    [d] = repository.duplicati_aperti_di(sessione, s.id) or [None]
    assert d is None  # escluso dall'agente
    assert _scheda(sessione, s.id).stato_validazione == StatoValidazione.VERIFICATO
    assert "non è un doppione" in ese.aia_ese_log


def test_doppione_dubbio_resta_da_valutare(sessione, vies, modello):
    vies.archivio[PIVA] = "Serramenti Finti Srl"
    altro = _azienda(sessione, "Serramenti Finti S.r.l.", partita_iva=PIVA_2)
    s = _azienda(sessione, "Serramenti Finti Srl", partita_iva=PIVA)
    modello.risposta = _risposta(duplicati=[{"soggetto_id": str(altro.id), "certezza": 50, "motivo": "nome uguale"}])
    data_quality.esegui(sessione, s.id, "test")
    [d] = repository.duplicati_aperti_di(sessione, s.id)
    assert d.aia_dup_simile_riferimento_id == altro.id and d.aia_dup_punteggio == 50
    assert _scheda(sessione, s.id).stato_validazione == StatoValidazione.RICHIEDE_REVISIONE


@pytest.mark.parametrize(
    ("tipo", "valore", "motivo"),
    [(TipoRecapito.CELLULARE, "+393331234567", "stesso telefono"), (TipoRecapito.EMAIL, "finto@gmail.com", "stessa email")],
)
def test_stesso_recapito_lo_valuta_sempre_l_operatore(sessione, vies, modello, tipo, valore, motivo):
    altro = _azienda(sessione, "Vetri Inventati Srl")
    s = _azienda(sessione, "Porte Finte Spa")
    for soggetto in (altro, s):
        anagrafiche.aggiungi_recapito(sessione, soggetto.id, DatiRecapito(tipo=tipo, valore=valore))
    modello.risposta = _risposta(duplicati=[{"soggetto_id": str(altro.id), "certezza": 5, "motivo": "nomi diversi"}])
    data_quality.esegui(sessione, s.id, "test")
    [d] = repository.duplicati_aperti_di(sessione, s.id)
    assert motivo in d.aia_dup_motivo and d.aia_dup_certo is False
    assert _scheda(sessione, s.id).stato_validazione == StatoValidazione.RICHIEDE_REVISIONE


def test_telefono_aggiunto_fa_ripartire_il_controllo(sessione, vies, modello):
    altro = _azienda(sessione, "Vetri Inventati Srl")
    anagrafiche.aggiungi_recapito(sessione, altro.id, DatiRecapito(tipo=TipoRecapito.TELEFONO, valore="045 1234567"))
    s = _azienda(sessione, "Porte Finte Spa")
    while core.eventi.elabora(sessione):
        pass
    assert _scheda(sessione, s.id).stato_validazione == StatoValidazione.VERIFICATO
    anagrafiche.aggiungi_recapito(sessione, s.id, DatiRecapito(tipo=TipoRecapito.TELEFONO, valore="045 1234567"))
    while core.eventi.elabora(sessione):
        pass
    assert _scheda(sessione, s.id).stato_validazione == StatoValidazione.RICHIEDE_REVISIONE
    [d] = repository.duplicati_aperti_di(sessione, s.id)
    assert d.aia_dup_simile_riferimento_id == altro.id and d.aia_dup_certo is False


def test_soggetto_archiviato_ignorato(sessione, vies, modello):
    s = _azienda(sessione, partita_iva=PIVA)
    anagrafiche.archivia_soggetto(sessione, s.id)
    assert _scheda(sessione, s.id).stato == StatoSoggetto.ARCHIVIATO
    assert data_quality.esegui(sessione, s.id, "test") is None


def test_ascolto_eventi(sessione, vies, modello):
    from app.modules.anagrafiche.schemas import ModificaSoggetto

    vies.archivio[PIVA] = "Infissi Finti Srl"
    vies.archivio[PIVA_2] = "Infissi Finti Srl"
    s = _azienda(sessione, partita_iva=PIVA)
    core.eventi.elabora(sessione)  # soggetto_creato → l'agente parte
    assert len(repository.esecuzioni_di(sessione, "anagrafiche", s.id)) == 1
    core.eventi.elabora(sessione)  # i suoi eventi (stato di validazione) non lo fanno ripartire
    assert len(repository.esecuzioni_di(sessione, "anagrafiche", s.id)) == 1

    anagrafiche.modifica_soggetto(sessione, s.id, ModificaSoggetto(note="solo una nota"))
    core.eventi.elabora(sessione)
    assert len(repository.esecuzioni_di(sessione, "anagrafiche", s.id)) == 1

    anagrafiche.modifica_soggetto(sessione, s.id, ModificaSoggetto(partita_iva=PIVA_2))
    core.eventi.elabora(sessione)
    assert len(repository.esecuzioni_di(sessione, "anagrafiche", s.id)) == 2
    assert _scheda(sessione, s.id).stato_validazione == StatoValidazione.VERIFICATO
