"""Agente Contatti automatici con un modello IA finto. Solo dati finti, nessuna chiamata esterna."""

import uuid
from datetime import UTC, datetime, timedelta

import pytest

from app.core import service as core
from app.core.schemas import ErroreModelloIA, LivelloIA, Ruolo
from app.modules.agenti_ia import contatti_automatici, repository
from app.modules.anagrafiche import service as anagrafiche
from app.modules.anagrafiche.schemas import DatiRecapito, DatiReferente, DatiSoggetto, NuovoContatto

NUMERO = "+393330000001"
VUOTA = {"nome": "", "cognome": "", "certezza_nome": 0, "ditta": "", "certezza_ditta": 0, "email": "", "certezza_email": 0}


class ModelloFinto:
    def __init__(self):
        self.risposta = dict(VUOTA)
        self.errore = None
        self.testi: list[str] = []

    def genera_json(self, istruzioni, testo, schema, *, livello=None, uso=None):
        assert livello == LivelloIA.LEGGERO
        self.testi.append(testo)
        if self.errore:
            raise self.errore
        return self.risposta


@pytest.fixture
def ia(monkeypatch):
    finto = ModelloFinto()
    monkeypatch.setitem(core._servizi, "modello_ia", finto)
    return finto


def _messaggio(sessione, testo, minuti_fa=0, profilo=None, direzione="entrata", mittente=NUMERO, canale="whatsapp"):
    return anagrafiche.registra_contatto(
        sessione,
        NuovoContatto(
            canale=canale, direzione=direzione, testo=testo, mittente=mittente, nome_mittente=profilo,
            data_ora=datetime.now(UTC) - timedelta(minutes=minuti_fa), id_esterno=str(uuid.uuid4()),
        ),
    )


def _schede(sessione):
    return [anagrafiche.get_soggetto(sessione, s.id) for s in anagrafiche.cerca_soggetti(sessione)]


def _rossi(sessione, **dati):
    s = anagrafiche.crea_soggetto(sessione, DatiSoggetto(tipo="privato", **dati))
    anagrafiche.aggiungi_recapito(sessione, s.id, DatiRecapito(tipo="cellulare", valore=NUMERO))
    return s


def test_dal_messaggio_alla_scheda(sessione, ia, monkeypatch):
    """Giro completo con gli eventi; più messaggi di seguito si leggono una volta sola."""
    monkeypatch.setattr("app.modules.agenti_ia.data_quality.esegui", lambda *a: None)
    ia.risposta |= {"nome": "Mario", "cognome": "Finto", "certezza_nome": 95, "email": "mario@esempio.test", "certezza_email": 95}
    _messaggio(sessione, "Buongiorno, sono Mario Finto", 2, profilo="🌸")
    c = _messaggio(sessione, "scrivetemi a Mario@esempio.test.", 1, profilo="🌸")
    core.eventi.elabora(sessione)
    [s] = _schede(sessione)
    assert (s.denominazione, {r.valore for r in s.recapiti}) == ("Mario Finto", {NUMERO, "mario@esempio.test"})
    assert anagrafiche.coda_da_abbinare(sessione) == []
    assert len(ia.testi) == 1
    [ese] = repository.esecuzioni_di(sessione, "anagrafiche", s.id)
    assert (ese.aia_ese_esito, ese.aia_ese_creato_da) == ("creato", core.utente_tecnico(sessione, "agente_ia"))
    assert "Buongiorno" not in str((ese.aia_ese_ingresso, ese.aia_ese_uscita))
    assert {m.aia_mod_stato for m in repository.modifiche_di(sessione, ese.aia_ese_id)} == {"applicata"}
    # Rifare lo stesso evento non crea un'altra scheda.
    contatti_automatici.esegui(sessione, c.id)
    assert len(_schede(sessione)) == 1 and len(ia.testi) == 1


def test_nome_dal_profilo(sessione, ia):
    ia.risposta |= {"nome": "Mario", "cognome": "Finto", "certezza_nome": 90}
    contatti_automatici.esegui(sessione, _messaggio(sessione, "Buongiorno", profilo="Mario Finto").id)
    assert [s.denominazione for s in _schede(sessione)] == ["Mario Finto"]


@pytest.mark.parametrize(
    "risposta",
    [
        {"nome": "Mario", "cognome": "Finto", "certezza_nome": 80},  # non sopra l'80%
        {"nome": "Mario", "cognome": "Inventato", "certezza_nome": 99},  # non è scritto da nessuna parte
        {"nome": "Mario", "cognome": "", "certezza_nome": 99},
        {"nome": "Carlo", "cognome": "Nostro", "certezza_nome": 99},  # lo abbiamo scritto noi
        {"ditta": "Ditta Inventata", "certezza_ditta": 99},
    ],
)
def test_nome_non_sicuro_resta_da_abbinare(sessione, ia, risposta):
    ia.risposta |= risposta
    _messaggio(sessione, "Sono Carlo Nostro dell'ufficio", 5, direzione="uscita")
    ese = contatti_automatici.esegui(sessione, _messaggio(sessione, "Sono Mario Finto").id)
    assert ese.aia_ese_esito == "niente"
    assert _schede(sessione) == [] and len(anagrafiche.coda_da_abbinare(sessione)) == 2


@pytest.mark.parametrize("email", ["finto@legalmail.it", "ditta@pec.esempio.test", "commerciale@tomellini.com", "altra@esempio.test"])
def test_email_da_scartare(sessione, ia, email):
    ia.risposta |= {"nome": "Mario", "cognome": "Finto", "certezza_nome": 95, "email": email, "certezza_email": 99}
    testo = "Sono Mario Finto, finto@legalmail.it ditta@pec.esempio.test commerciale@tomellini.com"
    contatti_automatici.esegui(sessione, _messaggio(sessione, testo).id)
    [s] = _schede(sessione)
    assert [r.tipo for r in s.recapiti] == ["cellulare"]


def test_chi_c_e_gia_si_suggerisce_una_volta(sessione, ia):
    s = anagrafiche.crea_soggetto(sessione, DatiSoggetto(tipo="privato", nome="Mario", cognome="Finto"))
    ia.risposta |= {"nome": "Mario", "cognome": "Finto", "certezza_nome": 95}
    ese = contatti_automatici.esegui(sessione, _messaggio(sessione, "Sono Mario Finto", 2).id)
    assert ese.aia_ese_esito == "suggerito"
    assert anagrafiche.coda_da_abbinare(sessione)[0].suggerito_id == s.id
    assert contatti_automatici.esegui(sessione, _messaggio(sessione, "Ci siete?").id) is None
    assert len(ia.testi) == 1


def test_email_mancante_aggiunta_alla_scheda(sessione, ia):
    s = _rossi(sessione, nome="Luca", cognome="Rossi")
    assert contatti_automatici.esegui(sessione, _messaggio(sessione, "Buongiorno", 3).id) is None
    ia.risposta |= {"nome": "Altro", "cognome": "Nome", "certezza_nome": 99, "email": "luca@esempio.test", "certezza_email": 95}
    c = _messaggio(sessione, "Altro Nome luca@esempio.test", 2)
    _messaggio(sessione, "Grazie", 1)  # non è più l'ultimo, ma l'email si legge lo stesso
    assert contatti_automatici.esegui(sessione, c.id).aia_ese_esito == "completato"
    s = anagrafiche.get_soggetto(sessione, s.id)
    assert (s.denominazione, [r.valore for r in s.recapiti if r.tipo == "email"]) == ("Luca Rossi", ["luca@esempio.test"])
    assert contatti_automatici.esegui(sessione, _messaggio(sessione, "nuova@esempio.test").id) is None
    assert len(ia.testi) == 1


def test_email_di_un_altra_scheda_non_si_aggiunge(sessione, ia):
    altra = anagrafiche.crea_soggetto(sessione, DatiSoggetto(tipo="privato", nome="Anna", cognome="Verdi"))
    anagrafiche.aggiungi_recapito(sessione, altra.id, DatiRecapito(tipo="email", valore="anna@esempio.test"))
    s = _rossi(sessione, nome="Luca", cognome="Rossi")
    ia.risposta |= {"email": "anna@esempio.test", "certezza_email": 95}
    ese = contatti_automatici.esegui(sessione, _messaggio(sessione, "anna@esempio.test").id)
    assert ese.aia_ese_esito == "niente" and "Anna Verdi" in ese.aia_ese_log
    assert len(anagrafiche.get_soggetto(sessione, s.id).recapiti) == 1


def test_scheda_senza_nome_completata(sessione, ia):
    s = _rossi(sessione)
    ia.risposta |= {"nome": "Luca", "cognome": "Rossi", "certezza_nome": 95}
    contatti_automatici.esegui(sessione, _messaggio(sessione, "Sono Luca Rossi").id)
    assert anagrafiche.get_soggetto(sessione, s.id).denominazione == "Luca Rossi"


def test_email_del_referente(sessione, ia):
    s = anagrafiche.crea_soggetto(sessione, DatiSoggetto(tipo="azienda", ragione_sociale="Edile Finta Srl"))
    ref = anagrafiche.aggiungi_referente(sessione, s.id, DatiReferente(nome="Anna", cognome="Finta"))
    anagrafiche.aggiungi_recapito(sessione, s.id, DatiRecapito(tipo="email", valore="info@esempio.test"))
    anagrafiche.aggiungi_recapito(sessione, s.id, DatiRecapito(tipo="cellulare", valore=NUMERO, referente_id=ref.id))
    ia.risposta |= {"email": "anna@esempio.test", "certezza_email": 95}
    contatti_automatici.esegui(sessione, _messaggio(sessione, "la mia è anna@esempio.test").id)
    recapiti = anagrafiche.get_soggetto(sessione, s.id).recapiti
    assert [r.referente_id for r in recapiti if r.valore == "anna@esempio.test"] == [ref.id]


def test_modello_spento_o_messaggi_che_non_riguardano(sessione, ia):
    ia.errore = ErroreModelloIA("spento")
    ese = contatti_automatici.esegui(sessione, _messaggio(sessione, "Sono Mario Finto").id)
    assert ese.aia_ese_stato == "errore" and len(anagrafiche.coda_da_abbinare(sessione)) == 1
    n = len(ia.testi)
    for altro in ({"direzione": "uscita"}, {"canale": "email", "mittente": "a@esempio.test"}, {"canale": "telefono"}):
        assert contatti_automatici.esegui(sessione, _messaggio(sessione, "Sono Mario Finto", **altro).id) is None
    assert len(ia.testi) == n


def test_il_ruolo_cantiere_non_vede_il_log(client, token_di, sessione, ia):
    ia.risposta |= {"nome": "Mario", "cognome": "Finto", "certezza_nome": 95}
    ese = contatti_automatici.esegui(sessione, _messaggio(sessione, "Sono Mario Finto").id)
    url = f"/api/agenti-ia/esecuzioni/anagrafiche/{ese.aia_ese_riferimento_id}"
    sessione.commit()
    agenti = lambda ruolo: [e["agente"] for e in client.get(url, headers=token_di(client, ruolo, f"{ruolo}@esempio.test")).json()]  # noqa: E731
    assert "contatti_automatici" in agenti(Ruolo.UFFICIO)
    assert "contatti_automatici" not in agenti(Ruolo.CANTIERE)
