"""Agente Contatti automatici con un modello IA finto. Solo dati finti, nessuna chiamata esterna."""

import uuid
from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy import text

from app.core import service as core
from app.core.schemas import ErroreModelloIA, LivelloIA, Ruolo
from app.modules.agenti_ia import contatti_automatici, repository, service
from app.modules.agenti_ia.schemas import ConfermaScheda
from app.modules.anagrafiche import service as anagrafiche
from app.modules.anagrafiche.schemas import (
    ESITO_AUTOMATICA,
    DatiRecapito,
    DatiReferente,
    DatiSoggetto,
    NuovoContatto,
)

NUMERO = "+393330000001"
VUOTA = {"nome": "", "cognome": "", "certezza_nome": 0, "ditta": "", "certezza_ditta": 0, "email": "", "certezza_email": 0,
         "telefono": "", "certezza_telefono": 0, "ruolo": "", "certezza_ruolo": 0, "automatico": False}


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


def _messaggio(sessione, testo, minuti_fa=0, profilo=None, direzione="entrata", mittente=NUMERO, canale="whatsapp", **altro):
    return anagrafiche.registra_contatto(
        sessione,
        NuovoContatto(
            canale=canale, direzione=direzione, testo=testo, mittente=mittente, nome_mittente=profilo,
            data_ora=datetime.now(UTC) - timedelta(minutes=minuti_fa), id_esterno=str(uuid.uuid4()), **altro,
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
    assert ese.aia_ese_esito in ("niente", "proposto")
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
    for altro in ({"direzione": "uscita"}, {"canale": "email", "mittente": "a@esempio.test", "esito": ESITO_AUTOMATICA},
                  {"canale": "email", "mittente": "finto@legalmail.it"}, {"canale": "telefono"}):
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


# ---------- Email e ruolo (decisione 30) ----------

MITTENTE = "anna@vetrifinti.test"
TESTO_EMAIL = """Buongiorno, in allegato la nostra offerta per i vetri.

Anna Finta
Vetri Finti Srl
Cell. 333 000 0002

Il giorno mer 30 dic 2026 alle ore 10:00 Tomellini <commerciale@tomellini.com> ha scritto:
> Carlo Nostro, tel. 045 8840606, cell. 333 999 9999
"""
OFFERTA = {"nome": "Anna", "cognome": "Finta", "certezza_nome": 95, "ditta": "Vetri Finti Srl", "certezza_ditta": 95,
           "telefono": "333 000 0002", "certezza_telefono": 95, "ruolo": "fornitore", "certezza_ruolo": 95}


def _email(sessione, testo=TESTO_EMAIL, mittente=MITTENTE, **altro):
    return _messaggio(sessione, testo, mittente=mittente, canale="email", oggetto="Offerta vetri", **altro)


def test_dall_email_alla_scheda_con_ruolo(sessione, ia):
    ia.risposta |= OFFERTA
    ese = contatti_automatici.esegui(sessione, _email(sessione).id)
    [s] = _schede(sessione)
    assert (s.denominazione, s.tipo, s.ruoli) == ("Vetri Finti Srl", "azienda", ["fornitore"])
    assert {(r.tipo, r.valore) for r in s.recapiti} == {("email", MITTENTE), ("cellulare", "+393330000002")}
    assert [(r.nome, r.cognome) for r in s.referenti] == [("Anna", "Finta")]
    assert "Offerta vetri" in ia.testi[0] and "Carlo Nostro" not in ia.testi[0]
    assert ese.aia_ese_uscita["ruolo"] == "fornitore"


@pytest.mark.parametrize("telefono", ["333 999 9999", "045 8840606", "333 000 0003", "vari"])
def test_telefono_non_suo_scartato(sessione, ia, telefono):
    ia.risposta |= OFFERTA | {"telefono": telefono}
    contatti_automatici.esegui(sessione, _email(sessione).id)
    [s] = _schede(sessione)
    assert [r.tipo for r in s.recapiti] == ["email"]


def test_ruolo_non_sicuro(sessione, ia):
    ia.risposta |= OFFERTA | {"certezza_ruolo": 80}
    contatti_automatici.esegui(sessione, _email(sessione).id)
    assert _schede(sessione)[0].ruoli == []
    ia.risposta |= {"nome": "Mario", "cognome": "Altro", "ditta": ""}
    c = _messaggio(sessione, "Sono Mario Altro")
    contatti_automatici.esegui(sessione, c.id)
    assert anagrafiche.get_soggetto(sessione, anagrafiche.get_contatto(sessione, c.id).soggetto_id).ruoli == ["potenziale"]


def test_pubblicita_senza_scheda(sessione, ia):
    ia.risposta |= OFFERTA | {"automatico": True}
    assert contatti_automatici.esegui(sessione, _email(sessione).id).aia_ese_esito == "niente"
    assert _schede(sessione) == []


def test_stesso_telefono_si_suggerisce(sessione, ia):
    s = anagrafiche.crea_soggetto(sessione, DatiSoggetto(tipo="azienda", ragione_sociale="Altro Nome"))
    anagrafiche.aggiungi_recapito(sessione, s.id, DatiRecapito(tipo="cellulare", valore="+393330000002"))
    ia.risposta |= OFFERTA
    assert contatti_automatici.esegui(sessione, _email(sessione).id).aia_ese_esito == "suggerito"
    assert anagrafiche.coda_da_abbinare(sessione)[0].suggerito_id == s.id


def test_giro_notturno_una_volta_sola(sessione, ia, monkeypatch):
    monkeypatch.setattr("app.modules.agenti_ia.data_quality.esegui", lambda *a: None)
    monkeypatch.setattr("app.modules.agenti_ia.prima_risposta.contatto_registrato", lambda *a: None)
    senza = _rossi(sessione, nome="Luca", cognome="Rossi")
    _messaggio(sessione, "Vorrei un preventivo", 3)
    scelto = anagrafiche.crea_soggetto(sessione, DatiSoggetto(tipo="privato", nome="Ada", cognome="Blu", ruoli=["altro"]))
    anagrafiche.aggiungi_recapito(sessione, scelto.id, DatiRecapito(tipo="email", valore="ada@esempio.test"))
    _email(sessione, "Vorrei un preventivo", "ada@esempio.test")
    core.eventi.elabora(sessione)
    assert ia.testi == []
    _email(sessione, minuti_fa=2)
    _email(sessione, minuti_fa=1)
    sessione.execute(text("DELETE FROM core.eventi"))  # come se fossero arrivate prima di questa funzione
    ia.risposta |= OFFERTA | {"ruolo": "potenziale"}
    assert contatti_automatici.cataloga_esistenti(sessione) == 2
    core.eventi.elabora(sessione)
    assert len(ia.testi) == 2
    assert anagrafiche.get_soggetto(sessione, senza.id).ruoli == ["potenziale"]
    assert anagrafiche.get_soggetto(sessione, scelto.id).ruoli == ["altro"]
    assert anagrafiche.coda_da_abbinare(sessione) == [] and len(_schede(sessione)) == 3
    assert contatti_automatici.cataloga_esistenti(sessione) == 0


def test_chi_ha_una_commessa_e_cliente(sessione, ia, monkeypatch):
    s = _rossi(sessione, nome="Luca", cognome="Rossi")
    _messaggio(sessione, "Buongiorno")
    monkeypatch.setattr("app.modules.commesse.service.cerca_commesse", lambda *a: [object()])
    assert contatti_automatici.cataloga(sessione, s.id) is None
    assert anagrafiche.get_soggetto(sessione, s.id).ruoli == ["cliente"] and ia.testi == []


ROSSI = {"nome": "Marco", "cognome": "Rossi", "certezza_nome": 95}
ROSSI_EMAIL = "marco.rossi@ferramentafinta.test"


@pytest.mark.parametrize("email_azienda", [None, "info@ferramentafinta.test"])
def test_referente_dall_email_di_un_azienda_gia_presente(sessione, ia, email_azienda):
    nome = "Altro Nome Srl" if email_azienda else "Ferramenta Finta S.r.l."
    s = anagrafiche.crea_soggetto(sessione, DatiSoggetto(tipo="azienda", ragione_sociale=nome, ruoli=["fornitore"]))
    if email_azienda:
        anagrafiche.aggiungi_recapito(sessione, s.id, DatiRecapito(tipo="email", valore=email_azienda))
    ia.risposta |= ROSSI | {"telefono": "333 000 0002", "certezza_telefono": 95, "ruolo": "altro", "certezza_ruolo": 99}
    ese = contatti_automatici.esegui(sessione, _email(sessione, "In allegato il listino. 333 000 0002", ROSSI_EMAIL).id)
    assert ese.aia_ese_esito == "abbinato" and "Marco Rossi" in ese.aia_ese_log
    [s] = _schede(sessione)
    [r] = s.referenti
    assert (r.nome, r.cognome, s.ruoli) == ("Marco", "Rossi", ["fornitore"])
    assert {x.valore for x in s.recapiti if x.referente_id == r.id} == {ROSSI_EMAIL, "+393330000002"}


def test_referente_gia_presente_e_casella_generica(sessione, ia):
    s = anagrafiche.crea_soggetto(sessione, DatiSoggetto(tipo="azienda", ragione_sociale="Ferramenta Finta"))
    ref = anagrafiche.aggiungi_referente(sessione, s.id, DatiReferente(nome="Marco", cognome="Rossi"))
    ia.risposta |= ROSSI
    contatti_automatici.esegui(sessione, _email(sessione, "Salve", ROSSI_EMAIL).id)
    contatti_automatici.esegui(sessione, _email(sessione, "Salve", "ordini@ferramentafinta.test").id)
    [s] = _schede(sessione)
    assert [r.id for r in s.referenti] == [ref.id]
    assert {r.valore: r.referente_id for r in s.recapiti} == {ROSSI_EMAIL: ref.id, "ordini@ferramentafinta.test": None}


def test_due_aziende_o_dominio_generico_non_si_collega(sessione, ia):
    for n in ("Uno", "Due"):
        s = anagrafiche.crea_soggetto(sessione, DatiSoggetto(tipo="azienda", ragione_sociale=n))
        anagrafiche.aggiungi_recapito(sessione, s.id, DatiRecapito(tipo="email", valore=f"{n.lower()}@ferramentafinta.test"))
    ia.risposta |= ROSSI
    assert contatti_automatici.esegui(sessione, _email(sessione, "Salve", ROSSI_EMAIL).id).aia_ese_esito == "suggerito"
    anagrafiche.crea_soggetto(sessione, DatiSoggetto(tipo="azienda", ragione_sociale="Gmail"))
    ese = contatti_automatici.esegui(sessione, _email(sessione, "Salve", "marco.rossi@gmail.com").id)
    assert ese.aia_ese_esito == "creato"


# ---------- Schede proposte (decisione 31) ----------


def test_scheda_proposta_e_confermata(client, token_di, sessione, ia):
    ia.risposta |= {"nome": "Mario", "cognome": "Inventato", "certezza_nome": 60}
    c = _messaggio(sessione, "Sono Mario", 2)
    assert contatti_automatici.esegui(sessione, c.id).aia_ese_esito == "proposto"
    sessione.commit()
    utente = token_di(client, Ruolo.UFFICIO, "ufficio@esempio.test")
    leggi = lambda h: client.get("/api/agenti-ia/schede-proposte", params={"mittente": NUMERO}, headers=h)  # noqa: E731
    p = leggi(utente).json()
    assert (p["dati"]["nome"], p["dati"]["cognome"], p["dati"]["ruolo"]) == ("Mario", None, "potenziale")
    assert p["da_controllare"] == ["nome", "cognome"]
    assert leggi(token_di(client, Ruolo.CANTIERE, "cantiere@esempio.test")).status_code == 403
    url = f"/api/agenti-ia/schede-proposte/{p['esecuzione_id']}"
    assert client.post(f"{url}/conferma", json={}, headers=utente).status_code == 400
    r = client.post(f"{url}/conferma", json=p["dati"] | {"cognome": "Finto"}, headers=utente).json()
    sessione.expire_all()
    s = anagrafiche.get_soggetto(sessione, uuid.UUID(r["soggetto_id"]))
    assert (s.denominazione, s.ruoli, [x.valore for x in s.recapiti]) == ("Mario Finto", ["potenziale"], [NUMERO])
    assert leggi(utente).json() is None
    assert client.post(f"{url}/rifiuta", headers=utente).status_code == 400


def test_scheda_rifiutata_torna_se_riscrive(sessione, ia):
    ia.risposta |= {"nome": "Mario", "cognome": "Finto", "certezza_nome": 60}
    contatti_automatici.esegui(sessione, _messaggio(sessione, "Sono Mario Finto", 2).id)
    service.rifiuta_scheda(sessione, service.scheda_proposta(sessione, NUMERO).esecuzione_id)
    assert service.scheda_proposta(sessione, NUMERO) is None
    contatti_automatici.esegui(sessione, _messaggio(sessione, "Ci siete?", 1).id)
    assert service.scheda_proposta(sessione, NUMERO) is not None


def test_scheda_simile_e_persona_nuova(sessione, ia):
    anagrafiche.crea_soggetto(sessione, DatiSoggetto(tipo="privato", nome="Mario", cognome="Finto"))
    ia.risposta |= {"nome": "Mario", "cognome": "Finto", "certezza_nome": 60}
    contatti_automatici.esegui(sessione, _messaggio(sessione, "Sono Mario Finto").id)
    p = service.scheda_proposta(sessione, NUMERO)
    esito = service.conferma_scheda(sessione, p.esecuzione_id, ConfermaScheda(**p.dati.model_dump()))
    assert (esito.soggetto_id, esito.simile) == (None, "Mario Finto")
    assert anagrafiche.coda_da_abbinare(sessione)[0].suggerito_id
    dati = ConfermaScheda(**p.dati.model_dump(), persona_nuova=True)
    assert service.conferma_scheda(sessione, p.esecuzione_id, dati).soggetto_id
    assert len(_schede(sessione)) == 2 and anagrafiche.coda_da_abbinare(sessione) == []


@pytest.mark.parametrize("dati", [{"certezza_nome": 49}, {"certezza_nome": 99, "automatico": True}, {"nome": "Ugo", "cognome": "No", "certezza_nome": 60}])
def test_niente_da_proporre(sessione, ia, dati):
    ia.risposta |= {"nome": "Mario", "cognome": "Finto"} | dati
    assert contatti_automatici.esegui(sessione, _messaggio(sessione, "Sono Mario Finto").id).aia_ese_esito == "niente"
    assert service.scheda_proposta(sessione, NUMERO) is None
