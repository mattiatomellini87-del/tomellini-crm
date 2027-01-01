"""Inserimento di chi scrive e controllo di chi c'è già (specifica 01, sezione 5.8). Solo dati finti."""

import uuid
from datetime import UTC, datetime

import pytest

from app.modules.anagrafiche import ascoltatori, service
from app.modules.anagrafiche.schemas import (
    DatiMittente,
    DatiRecapito,
    DatiReferente,
    DatiSoggetto,
    NuovoContatto,
)

NUMERO = "+393330000001"


def _messaggio(sessione, testo="Buongiorno", mittente=NUMERO):
    return service.registra_contatto(
        sessione,
        NuovoContatto(
            canale="whatsapp", direzione="entrata", data_ora=datetime.now(UTC), mittente=mittente,
            nome_mittente="Profilo Finto", testo=testo, id_esterno=str(uuid.uuid4()),
        ),
    )


def test_crea_la_scheda_e_collega_tutti_i_messaggi(sessione):
    a, b, altro = _messaggio(sessione), _messaggio(sessione), _messaggio(sessione, mittente="+393330000002")
    assert a.nome_mittente == "Profilo Finto"
    esito = service.inserisci_mittente(
        sessione, b.id, DatiMittente(nome="Mario", cognome="Finto", email="Mario@Esempio.test")
    )
    assert esito.creato
    s = service.get_soggetto(sessione, esito.soggetto_id)
    assert (s.tipo, s.ruoli, s.denominazione) == ("privato", ["potenziale"], "Mario Finto")
    assert {(r.tipo, r.valore, r.whatsapp) for r in s.recapiti} == {
        ("email", "mario@esempio.test", False), ("cellulare", NUMERO, True),
    }
    assert {service.get_contatto(sessione, i.id).soggetto_id for i in (a, b)} == {s.id}
    assert service.get_contatto(sessione, altro.id).soggetto_id is None
    # Una seconda volta non crea niente.
    di_nuovo = service.inserisci_mittente(sessione, b.id, DatiMittente(nome="Mario", cognome="Finto"))
    assert (di_nuovo.creato, di_nuovo.soggetto_id) == (False, s.id)


def test_con_la_ditta_la_persona_e_un_referente(sessione):
    c = _messaggio(sessione)
    esito = service.inserisci_mittente(sessione, c.id, DatiMittente(nome="Anna", cognome="Finta", ditta="Edile Finta Srl"))
    s = service.get_soggetto(sessione, esito.soggetto_id)
    [ref] = s.referenti
    assert (s.tipo, s.ragione_sociale, ref.cognome) == ("azienda", "Edile Finta Srl", "Finta")
    assert [r.referente_id for r in s.recapiti] == [ref.id]
    assert service.get_contatto(sessione, c.id).referente_id == ref.id


@pytest.mark.parametrize(
    "dati",
    [
        DatiMittente(nome="Rossi", cognome="Luca"),  # nome e cognome invertiti
        DatiMittente(nome="Altro", cognome="Diverso", email="luca@esempio.test"),
        DatiMittente(nome="Altro", cognome="Diverso", email="luca@pec.test"),
        DatiMittente(nome="Paola", cognome="Referente"),
    ],
)
def test_chi_c_e_gia_si_suggerisce_e_non_si_duplica(sessione, dati):
    s = service.crea_soggetto(sessione, DatiSoggetto(tipo="privato", nome="Luca", cognome="Rossi", pec="luca@pec.test"))
    service.aggiungi_recapito(sessione, s.id, DatiRecapito(tipo="email", valore="luca@esempio.test"))
    service.aggiungi_referente(sessione, s.id, DatiReferente(nome="Paola", cognome="Referente"))
    c = _messaggio(sessione)
    esito = service.inserisci_mittente(sessione, c.id, dati)
    assert (esito.soggetto_id, esito.creato, esito.simili[0].soggetto.id) == (None, False, s.id)
    assert len(service.cerca_soggetti(sessione)) == 1
    [in_coda] = service.coda_da_abbinare(sessione)
    assert (in_coda.suggerito_id, in_coda.suggerito_nome) == (s.id, "Luca Rossi")


def test_numero_aggiunto_nel_frattempo_si_collega(sessione):
    c = _messaggio(sessione)
    s = service.crea_soggetto(sessione, DatiSoggetto(tipo="privato", nome="Luca", cognome="Rossi"))
    service.aggiungi_recapito(sessione, s.id, DatiRecapito(tipo="cellulare", valore=NUMERO))
    esito = service.inserisci_mittente(sessione, c.id, DatiMittente(nome="Nome", cognome="Qualsiasi"))
    assert (esito.soggetto_id, esito.creato) == (s.id, False)
    assert len(service.get_soggetto(sessione, s.id).recapiti) == 1


def test_senza_cognome_non_si_crea(sessione):
    with pytest.raises(service.ErroreAnagrafiche):
        service.inserisci_mittente(sessione, _messaggio(sessione).id, DatiMittente(nome="Mario"))


@pytest.mark.parametrize(
    ("prima", "dopo"),
    [([], ["cliente"]), (["potenziale"], ["cliente"]), (["fornitore", "potenziale"], ["cliente", "fornitore"])],
)
def test_con_la_commessa_diventa_cliente(sessione, prima, dopo):
    s = service.crea_soggetto(sessione, DatiSoggetto(tipo="privato", nome="Luca", cognome="Rossi", ruoli=prima))
    for _ in range(2):
        ascoltatori.commessa_creata(sessione, {"ana_sog_id": str(s.id)})
        assert service.get_soggetto(sessione, s.id).ruoli == dopo


def test_ruolo_gia_scelto_non_si_tocca(sessione):
    s = service.crea_soggetto(sessione, DatiSoggetto(tipo="privato", nome="Luca", cognome="Rossi"))
    assert service.assegna_ruolo_se_manca(sessione, s.id, "fornitore")
    assert not service.assegna_ruolo_se_manca(sessione, s.id, "altro")
    assert service.get_soggetto(sessione, s.id).ruoli == ["fornitore"]
