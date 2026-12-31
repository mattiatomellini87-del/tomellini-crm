"""Prima risposta ai privati con IA, WhatsApp e Preventivi finti. Solo dati finti, nessuna chiamata esterna."""

import uuid
from datetime import UTC, datetime, timedelta
from types import SimpleNamespace

import pytest

from app.core import service as core
from app.core.schemas import ErroreModelloIA, LivelloIA, Ruolo
from app.modules.agenti_ia import events, prima_risposta, repository, service
from app.modules.agenti_ia import testi_prima_risposta as testi
from app.modules.agenti_ia.schemas import Lavoro, LetturaRichiestaIA, PassoPercorso, RispostaInviata
from app.modules.anagrafiche import service as anagrafiche
from app.modules.anagrafiche.schemas import (
    DatiRecapito,
    DatiSoggetto,
    ModificaSoggetto,
    NuovoContatto,
)

NUMERO = "+393330000001"
VUOTA = {
    "richiesta": "preventivo", "cliente": "non_detto", "lavoro": "non_detto", "misure": False,
    "domanda": False, "persona": False, "basta_messaggi": False, "riassunto": "",
}
P = PassoPercorso


def _lettura(**dati) -> LetturaRichiestaIA:
    return LetturaRichiestaIA(**(VUOTA | dati))


# --- decisione ---


@pytest.mark.parametrize(
    ("passo", "dati", "atteso", "bozza"),
    [
        (P.ATTESA, {"richiesta": "non_chiara"}, P.SALUTO, False),
        (P.ATTESA, {"lavoro": "scuri"}, P.DOMANDE, False),
        (P.ATTESA, {"lavoro": "scuri", "cliente": "casa", "misure": True}, P.CONCLUSO, True),
        (P.ATTESA, {"lavoro": "scuri", "misure": True}, P.DOMANDE, False),  # manca casa o azienda
        (P.SALUTO, {"lavoro": "finestre_porte", "cliente": "casa"}, P.DOMANDE, False),
        (P.SALUTO, {"cliente": "casa"}, P.UFFICIO, False),
        (P.DOMANDE, {"lavoro": "ringhiere", "cliente": "casa"}, P.MISURE, False),
        (P.DOMANDE, {"lavoro": "ringhiere", "cliente": "casa", "misure": True}, P.CONCLUSO, True),
        (P.DOMANDE, {"lavoro": "ringhiere", "misure": True}, P.UFFICIO, False),
        (P.DOMANDE, {"lavoro": "altro", "cliente": "casa"}, P.CONCLUSO, False),
        (P.MISURE, {"lavoro": "inferriate", "cliente": "casa"}, P.CONCLUSO, True),
        (P.DOMANDE, {"lavoro": "scuri", "cliente": "casa", "domanda": True}, P.UFFICIO, False),
        # Per un'azienda, o se vuole altro, non parte mai niente.
        *[
            (passo, {"lavoro": "scuri", "misure": True} | stop, P.UFFICIO, False)
            for passo in (P.ATTESA, P.SALUTO, P.DOMANDE, P.MISURE)
            for stop in ({"cliente": "azienda"}, {"persona": True}, {"richiesta": "altro"}, {"basta_messaggi": True})
        ],
    ],
)
def test_decisione(passo, dati, atteso, bozza):
    d = prima_risposta.decidi(passo, _lettura(**dati), "Giulia")
    assert (d.passo, d.bozza) == (atteso, bozza)
    assert (d.testo is None) == (atteso == P.UFFICIO)
    assert atteso != P.UFFICIO or d.motivo


def test_domanda_con_informazioni_complete_prepara_la_bozza_ma_non_risponde():
    d = prima_risposta.decidi(P.DOMANDE, _lettura(lavoro="scuri", cliente="casa", misure=True, domanda=True), None)
    assert (d.passo, d.testo, d.bozza) == (P.CONCLUSO, None, True)


def test_testi_approvati():
    tutti = [testi.saluto("Giulia"), testi.misure(None), testi.grazie("Giulia")]
    tutti += [testi.domande(x, "Giulia", con_saluto=True, chiedi_cliente=True) for x in Lavoro]
    for t in tutti:
        assert not any(x in t.lower() for x in ("€", "telefon", "chiam", "detrazion", "[", "{", "None"))
        assert len(t) < 1024
    assert testi.saluto(None).startswith("Buongiorno, siamo lo staff di Tomellini Corporation.")
    assert "Verona, dal lunedì al venerdì, 8:00-12:00 e 13:30-17:30." in testi.grazie("Giulia")
    assert testi.domande(Lavoro.ALTRO, None, con_saluto=False, chiedi_cliente=False).startswith("Ci racconta")


# --- percorso completo ---


class Finti:
    def __init__(self):
        self.risposta = dict(VUOTA)
        self.errore = None
        self.testi: list[str] = []
        self.bozze = []
        self.errore_bozza = None

    def genera_json(self, istruzioni, testo, schema, *, livello=None, uso=None):
        assert livello == LivelloIA.LEGGERO
        self.testi.append(testo)
        if self.errore:
            raise self.errore
        return self.risposta

    def invia_messaggio(self, richiesta):
        raise AssertionError("Non deve partire niente da solo")

    def bozza_da_richiesta(self, sessione, soggetto_id, testo, documenti_id):
        self.bozze.append((soggetto_id, testo, documenti_id))
        if self.errore_bozza:
            raise self.errore_bozza
        return SimpleNamespace(id=uuid.uuid4())


@pytest.fixture
def finti(monkeypatch, sessione):
    f = Finti()
    monkeypatch.setitem(core._servizi, "modello_ia", f)
    monkeypatch.setitem(core._servizi, "messaggi", f)
    monkeypatch.setattr("app.modules.preventivi.service.bozza_da_richiesta", f.bozza_da_richiesta, raising=False)
    monkeypatch.setattr("app.modules.agenti_ia.data_quality.esegui", lambda *a: None)
    monkeypatch.setattr("app.modules.agenti_ia.contatti_automatici.esegui", lambda *a: None)
    service.imposta_prima_risposta(sessione, True)
    return f


def _messaggio(s, testo, minuti_fa=0, direzione="entrata", allegati=(), canale="whatsapp"):
    c = anagrafiche.registra_contatto(s, NuovoContatto(
        canale=canale, direzione=direzione, testo=testo, mittente=NUMERO if canale == "whatsapp" else None,
        data_ora=datetime.now(UTC) - timedelta(minutes=minuti_fa), id_esterno=str(uuid.uuid4()), allegati=list(allegati),
    ))
    core.eventi.elabora(s)
    return c


def _scheda(s, tipo="privato", **dati):
    x = anagrafiche.crea_soggetto(s, DatiSoggetto(tipo=tipo, **({"nome": "Giulia", "cognome": "Prova"} | dati)))
    anagrafiche.aggiungi_recapito(s, x.id, DatiRecapito(tipo="cellulare", valore=NUMERO))
    core.eventi.elabora(s)
    return x


def _invia(s, testo=None):
    """L'operatore apre WhatsApp, invia e preme Inviato."""
    p = service.percorso_di(s, NUMERO)
    p = service.risposta_inviata(s, p.id, RispostaInviata(passo=p.risposta.passo, testo=testo or p.risposta.testo))
    core.eventi.elabora(s)
    return p


def _uscite(s):
    return [c for c in anagrafiche.coda_da_abbinare(s, 100, mittente=NUMERO) if c.direzione == "uscita"]


def _passa_un_minuto(s):
    """Il cliente ha smesso di scrivere: scatta il controllo."""
    p = repository.percorso_per_numero(s, NUMERO)
    if p is not None and p.aia_per_prossimo_controllo_il is not None:
        p.aia_per_prossimo_controllo_il = datetime.now(UTC) - timedelta(seconds=1)
        s.flush()
    prima_risposta.controlla_in_ritardo(s)
    while core.eventi.elabora(s):
        pass
    return service.percorso_di(s, NUMERO)


def test_dal_saluto_alla_bozza(sessione, finti):
    s = _scheda(sessione)
    _messaggio(sessione, "Buongiorno", 9)
    _messaggio(sessione, "vorrei un preventivo", 8)
    assert finti.testi == []  # si aspetta che finisca di scrivere
    p = _passa_un_minuto(sessione)
    assert (p.passo, p.risposta.passo, p.risposta.testo, p.risposta.canale) == ("attesa", "saluto", testi.saluto("Giulia"), "whatsapp")
    assert [x.id for x in service.risposte_da_inviare(sessione)] == [p.id] and len(finti.testi) == 1
    p = _invia(sessione, p.risposta.testo + " Buona giornata")
    assert (p.passo, p.risposta) == ("saluto", None) and service.risposte_da_inviare(sessione) == []

    finti.risposta |= {"lavoro": "finestre_porte", "cliente": "casa", "misure": True, "riassunto": "Finestre per casa"}
    foto = core.documenti.salva(sessione, b"foto", "integrazioni", "foto.jpg", mime="image/jpeg")
    _messaggio(sessione, "finestre per casa mia", 6, allegati=[foto])
    assert _passa_un_minuto(sessione).risposta.passo == P.DOMANDE  # nessuna cifra: le misure non ci sono davvero
    assert _invia(sessione).passo == P.DOMANDE
    _messaggio(sessione, "due da 120x140", 5)
    p = _passa_un_minuto(sessione)
    assert (p.passo, p.bozza_stato, p.lavoro, p.riassunto) == ("concluso", "creata", "finestre_porte", "Finestre per casa")
    assert p.preventivo_id and p.risposta.testo == testi.grazie("Giulia")
    assert finti.bozze == [(s.id, "Buongiorno\nvorrei un preventivo\nfinestre per casa mia\ndue da 120x140", [foto])]
    p = _invia(sessione)
    assert (p.passo, p.risposta) == ("concluso", None)

    nostre = [c for c in anagrafiche.timeline(sessione, s.id) if c.direzione == "uscita"]
    assert len(nostre) == 3 and nostre[-1].testo.endswith("Buona giornata")
    _messaggio(sessione, "anzi tre", 1)
    assert _passa_un_minuto(sessione).risposta is None and len(finti.bozze) == 1
    for ese in repository.esecuzioni_di(sessione, "anagrafiche", s.id):
        assert "120x140" not in str((ese.aia_ese_ingresso, ese.aia_ese_uscita, ese.aia_ese_log))


def test_se_il_cliente_riscrive_la_risposta_si_rifa(sessione, finti):
    _messaggio(sessione, "Buongiorno", 5)
    _passa_un_minuto(sessione)
    finti.risposta |= {"lavoro": "scuri", "cliente": "casa"}
    _messaggio(sessione, "vorrei degli scuri", 4)
    assert service.percorso_di(sessione, NUMERO).risposta is None
    r = _passa_un_minuto(sessione).risposta
    assert r.passo == P.DOMANDE and r.testo.startswith("Buongiorno, siamo lo staff")


def test_il_cliente_scrive_mentre_si_invia(sessione, finti):
    _messaggio(sessione, "Buongiorno", 5)
    p = _passa_un_minuto(sessione)
    finti.risposta |= {"lavoro": "scuri", "cliente": "casa"}
    _messaggio(sessione, "vorrei degli scuri", 4)
    _passa_un_minuto(sessione)
    dati = RispostaInviata(passo=P.SALUTO, testo=p.risposta.testo)
    assert service.risposta_inviata(sessione, p.id, dati).passo == P.SALUTO
    core.eventi.elabora(sessione)
    r = _passa_un_minuto(sessione).risposta
    assert r.passo == P.DOMANDE and "siamo lo staff" not in r.testo


def test_doppio_clic_su_inviato(sessione, finti):
    _messaggio(sessione, "Buongiorno", 5)
    p = _passa_un_minuto(sessione)
    dati = RispostaInviata(passo=P.SALUTO, testo=p.risposta.testo)
    for _ in range(2):
        assert service.risposta_inviata(sessione, p.id, dati).passo == P.SALUTO
    assert len(_uscite(sessione)) == 1


def test_messaggio_partito_dal_telefono_vale_come_inviato(sessione, finti):
    _messaggio(sessione, "Buongiorno", 5)
    p = _passa_un_minuto(sessione)
    _messaggio(sessione, p.risposta.testo.replace("Buongiorno", "Buonasera"), 4, "uscita")
    dopo = service.percorso_di(sessione, NUMERO)
    assert (dopo.passo, dopo.risposta) == ("saluto", None)
    service.risposta_inviata(sessione, p.id, RispostaInviata(passo=P.SALUTO, testo=p.risposta.testo))
    assert len(_uscite(sessione)) == 1


def test_salta(sessione, finti):
    _messaggio(sessione, "Buongiorno", 5)
    p = service.salta_risposta(sessione, _passa_un_minuto(sessione).id)
    assert (p.passo, p.motivo, p.risposta) == ("ufficio", "Risposta saltata", None)
    with pytest.raises(service.ErroreAgentiIA):
        service.salta_risposta(sessione, p.id)


def test_stop_nasconde_la_risposta_pronta(sessione, finti):
    s = _scheda(sessione)
    _messaggio(sessione, "Buongiorno", 5)
    assert _passa_un_minuto(sessione).risposta
    anagrafiche.imposta_messaggi(sessione, s.id, stop=True)
    assert service.risposte_da_inviare(sessione) == []


def test_spenta_di_base_non_fa_niente(sessione, finti):
    service.imposta_prima_risposta(sessione, False)
    _messaggio(sessione, "Buongiorno")
    assert _passa_un_minuto(sessione) is None
    assert finti.testi == []


@pytest.mark.parametrize("caso", ["cliente", "azienda", "partita_iva", "stop", "vecchio", "telefonata", "risposto"])
def test_non_parte_per_chi_non_e_un_privato_nuovo(sessione, finti, caso):
    s = _scheda(
        sessione, **{
            "cliente": {"ruoli": ["cliente"]},
            "azienda": {"tipo": "azienda", "ragione_sociale": "Prova Srl"},
            "partita_iva": {"partita_iva": "01234567897"},
        }.get(caso, {})
    )
    if caso == "stop":
        anagrafiche.imposta_messaggi(sessione, s.id, stop=True)
    if caso == "telefonata":
        anagrafiche.registra_contatto(sessione, NuovoContatto(
            canale="telefono", direzione="uscita", data_ora=datetime.now(UTC) - timedelta(hours=1), soggetto_id=s.id,
        ))
    if caso == "vecchio":
        _messaggio(sessione, "Salve", 60 * 25)
    if caso == "risposto":
        _messaggio(sessione, "Eccoci", 30, "uscita")
    _messaggio(sessione, "Vorrei un preventivo")
    assert _passa_un_minuto(sessione) is None
    assert service.risposte_da_inviare(sessione) == []


def test_se_risponde_una_persona_si_ferma(sessione, finti):
    _messaggio(sessione, "Buongiorno", 5)
    _messaggio(sessione, "Buongiorno, dica pure", 4, "uscita")
    p = _passa_un_minuto(sessione)
    assert (p.passo, p.motivo) == ("ufficio", "Ha risposto una persona")
    _messaggio(sessione, "vorrei delle finestre", 3)
    _passa_un_minuto(sessione)
    assert finti.testi == []


def test_diventa_azienda_a_meta(sessione, finti):
    s = _scheda(sessione)
    _messaggio(sessione, "Buongiorno", 5)
    _passa_un_minuto(sessione)
    anagrafiche.modifica_soggetto(sessione, s.id, ModificaSoggetto(partita_iva="01234567897"))
    _messaggio(sessione, "finestre", 3)
    p = _passa_un_minuto(sessione)
    assert p.motivo.startswith("Controlla il tipo di cliente") and p.risposta is None


def test_basta_messaggi_si_registra_in_anagrafica(sessione, finti):
    s = _scheda(sessione)
    finti.risposta["basta_messaggi"] = True
    _messaggio(sessione, "Non scrivetemi più")
    assert _passa_un_minuto(sessione).passo == P.UFFICIO
    assert anagrafiche.get_soggetto(sessione, s.id).messaggi_stop_il is not None
    assert service.risposte_da_inviare(sessione) == []


def test_numero_senza_scheda_la_bozza_aspetta_l_abbinamento(sessione, finti):
    finti.risposta |= {"lavoro": "scuri", "cliente": "casa", "misure": True}
    c = _messaggio(sessione, "Scuri per casa mia, 4 da 100x120")
    p = _passa_un_minuto(sessione)
    assert (p.passo, p.bozza_stato, finti.bozze) == ("concluso", "attesa_scheda", [])
    assert p.risposta.testo.startswith("Grazie, abbiamo ricevuto")
    s = anagrafiche.crea_soggetto(sessione, DatiSoggetto(tipo="privato", nome="Giulia"))
    from app.modules.anagrafiche.schemas import Abbinamento

    anagrafiche.abbina_contatto(sessione, c.id, Abbinamento(soggetto_id=s.id, salva_recapito=True))
    p = _passa_un_minuto(sessione)
    assert (p.bozza_stato, p.soggetto_id, len(finti.bozze)) == ("creata", s.id, 1)


def test_ia_non_disponibile_riprova_e_poi_passa_all_ufficio(sessione, finti):
    finti.errore = ErroreModelloIA("spento")
    _messaggio(sessione, "Buongiorno")
    assert _passa_un_minuto(sessione).passo == P.ATTESA
    assert _passa_un_minuto(sessione).passo == P.ATTESA
    assert _passa_un_minuto(sessione).passo == P.UFFICIO
    assert len(finti.testi) == 3


def test_bozza_non_riuscita_si_riprova(sessione, finti):
    from app.modules.preventivi.service import ErrorePreventivi

    _scheda(sessione)
    finti.risposta |= {"lavoro": "scuri", "cliente": "casa", "misure": True}
    finti.errore_bozza = ErrorePreventivi("Articolo non trovato")
    _messaggio(sessione, "Scuri 100x120 per casa")
    p = _passa_un_minuto(sessione)
    assert (p.bozza_stato, p.bozza_errore) == ("errore", "Articolo non trovato")
    finti.errore_bozza = None
    service.chiedi_bozza(sessione, p.id)
    core.eventi.elabora(sessione)
    assert service.percorso_di(sessione, NUMERO).bozza_stato == "creata"
    with pytest.raises(service.ErroreAgentiIA, match="c'è già"):
        service.chiedi_bozza(sessione, p.id)
    core.eventi.pubblica(sessione, events.BOZZA_PREVENTIVO_RICHIESTA, {"percorso_id": p.id})
    core.eventi.elabora(sessione)
    assert len(finti.bozze) == 2


def test_api_permessi_e_interruttore(client, token_di, finti, sessione):
    sessione.commit()
    ufficio, cantiere = token_di(client, Ruolo.UFFICIO, "u@esempio.test"), token_di(client, Ruolo.CANTIERE, "c@esempio.test")
    admin = token_di(client, Ruolo.AMMINISTRATORE, "a@esempio.test")
    base = "/api/agenti-ia"
    assert client.get(f"{base}/impostazioni", headers=ufficio).json() == {"prima_risposta_attiva": True}
    assert client.put(f"{base}/impostazioni", json={"prima_risposta_attiva": False}, headers=ufficio).status_code == 403
    assert client.put(f"{base}/impostazioni", json={"prima_risposta_attiva": False}, headers=admin).status_code == 200
    assert client.get(f"{base}/percorsi", headers=cantiere).status_code == 403
    assert client.get(f"{base}/percorsi", headers=ufficio).json() == []
    assert client.get(f"{base}/risposte-pronte", headers=cantiere).status_code == 403
    assert client.get(f"{base}/risposte-pronte", headers=ufficio).json() == []
    assert client.post(f"{base}/percorsi/{uuid.uuid4()}/salta", headers=ufficio).status_code == 404
    corpo = {"passo": "saluto", "testo": "Ciao"}
    assert client.post(f"{base}/percorsi/{uuid.uuid4()}/inviata", json=corpo, headers=ufficio).status_code == 404
    assert client.post(f"{base}/percorsi/{uuid.uuid4()}/ferma", headers=ufficio).status_code == 404


def test_ferma_a_mano(sessione, finti):
    _messaggio(sessione, "Buongiorno")
    p = service.ferma_percorso(sessione, service.percorso_di(sessione, NUMERO).id)
    assert p.passo == P.UFFICIO
    _passa_un_minuto(sessione)
    assert service.risposte_da_inviare(sessione) == []
    with pytest.raises(service.ErroreAgentiIA):
        service.ferma_percorso(sessione, p.id)
