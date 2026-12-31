from datetime import UTC, datetime, timedelta

from app.core.schemas import Ruolo
from app.modules.anagrafiche import service
from app.modules.anagrafiche.schemas import (
    ESITO_PERSA,
    Canale,
    DatiIndirizzo,
    DatiRecapito,
    DatiSoggetto,
    Direzione,
    FiltriConversazioni,
    NuovoContatto,
    RuoloSoggetto,
    StatoSoggetto,
    TipoIndirizzo,
    TipoRecapito,
    TipoSoggetto,
)

ORA = datetime(2026, 12, 3, 10, 0, tzinfo=UTC)


def _soggetto(sessione, nome, *ruoli):
    return service.crea_soggetto(
        sessione, DatiSoggetto(tipo=TipoSoggetto.AZIENDA, ragione_sociale=nome, ruoli=list(ruoli))
    )


def _contatto(sessione, s, minuti, canale=Canale.WHATSAPP, direzione=Direzione.ENTRATA, **altro):
    return service.registra_contatto(
        sessione,
        NuovoContatto(
            canale=canale,
            direzione=direzione,
            data_ora=ORA + timedelta(minutes=minuti),
            soggetto_id=s.id if s else None,
            **altro,
        ),
    )


def _nomi(sessione, **filtri):
    return [c.soggetto.denominazione for c in service.conversazioni(sessione, FiltriConversazioni(**filtri))]


def test_ordine_e_ultimo_contatto(sessione):
    a, b, c = (_soggetto(sessione, n) for n in ("Alfa Finta", "Beta Finta", "Senza Contatti"))
    _contatto(sessione, a, 0, testo="primo")
    _contatto(sessione, b, 5, testo="secondo")
    _contatto(sessione, a, 10, Canale.EMAIL, Direzione.USCITA, oggetto="Offerta", testo="riga 1\n\nriga 2 " + "x" * 500)
    service.aggiungi_recapito(sessione, a.id, DatiRecapito(tipo=TipoRecapito.CELLULARE, valore="3331112222"))
    service.aggiungi_recapito(sessione, a.id, DatiRecapito(tipo=TipoRecapito.TELEFONO, valore="0451112222", principale=True))
    service.aggiungi_indirizzo(sessione, a.id, DatiIndirizzo(tipo=TipoIndirizzo.SEDE_LEGALE, comune="Verona"))

    assert _nomi(sessione) == ["Alfa Finta", "Beta Finta"]
    prima = service.conversazioni(sessione)[0]
    assert prima.ultimo.oggetto == "Offerta" and prima.ultimo.testo.startswith("riga 1 riga 2 x")
    assert len(prima.ultimo.testo) == 160
    assert (prima.telefono, prima.email, prima.comune) == ("+390451112222", None, "Verona")

    # Per canale si vede l'ultimo contatto di quel canale; con `tutti` anche chi non ha contatti, per nome.
    assert _nomi(sessione, canale=Canale.WHATSAPP) == ["Beta Finta", "Alfa Finta"]
    assert _nomi(sessione, tutti=True) == ["Alfa Finta", "Beta Finta", "Senza Contatti"]
    assert service.conversazioni(sessione, FiltriConversazioni(tutti=True, testo="senza"))[0].ultimo is None
    assert _nomi(sessione, testo="333 1112222") == ["Alfa Finta"]
    assert _nomi(sessione, limite=1, salta=1) == ["Beta Finta"]


def test_da_rispondere(sessione):
    casi = {n: _soggetto(sessione, n) for n in ("messaggio", "persa", "risposta", "scritto noi", "solo nota")}
    _contatto(sessione, casi["messaggio"], 0)
    _contatto(sessione, casi["messaggio"], 1, Canale.NOTA, None, testo="una nota non chiude")
    _contatto(sessione, casi["persa"], 2, Canale.TELEFONO, esito=ESITO_PERSA)
    _contatto(sessione, casi["risposta"], 3, Canale.TELEFONO, esito="risposta")
    _contatto(sessione, casi["scritto noi"], 4)
    _contatto(sessione, casi["scritto noi"], 5, direzione=Direzione.USCITA)
    _contatto(sessione, casi["solo nota"], 6, Canale.NOTA, None)

    assert _nomi(sessione, da_rispondere=True) == ["persa", "messaggio"]
    assert service.conteggi_viste(sessione).da_rispondere == 2

    # Se richiamiamo, si spegne.
    _contatto(sessione, casi["persa"], 7, Canale.TELEFONO, Direzione.USCITA, esito="risposta")
    assert _nomi(sessione, da_rispondere=True) == ["messaggio"]


def test_archiviati(sessione):
    s = _soggetto(sessione, "Archiviata Finta")
    _contatto(sessione, s, 0)
    service.archivia_soggetto(sessione, s.id)
    assert _nomi(sessione) == [] and service.conteggi_viste(sessione).conversazioni == 0
    assert _nomi(sessione, stato=StatoSoggetto.ARCHIVIATO, tutti=True) == ["Archiviata Finta"]

    # Un archiviato che riscrive torna visibile: il messaggio non deve perdersi.
    service.registra_contatto(
        sessione,
        NuovoContatto(
            canale=Canale.WHATSAPP, direzione=Direzione.ENTRATA, data_ora=datetime.now(UTC) + timedelta(minutes=1), soggetto_id=s.id
        ),
    )
    assert _nomi(sessione, da_rispondere=True) == ["Archiviata Finta"]
    assert service.conteggi_viste(sessione).da_rispondere == 1


def test_conteggi(sessione):
    a = _soggetto(sessione, "Alfa Finta", RuoloSoggetto.CLIENTE, RuoloSoggetto.PROGETTISTA)
    _soggetto(sessione, "Beta Finta", RuoloSoggetto.CLIENTE)
    _contatto(sessione, a, 0)
    _contatto(sessione, a, 1)
    _contatto(sessione, a, 2, Canale.EMAIL, Direzione.USCITA)
    for minuti in (3, 4):
        _contatto(sessione, None, minuti, mittente="+393339998888")
    _contatto(sessione, None, 5, Canale.EMAIL, mittente="ignoto@esempio.test")

    v = service.conteggi_viste(sessione)
    assert (v.conversazioni, v.contatti, v.archiviati, v.da_abbinare) == (1, 2, 0, 2)
    assert v.canali == {Canale.WHATSAPP: 1, Canale.EMAIL: 1, Canale.TELEFONO: 0, Canale.NOTA: 0}
    assert v.ruoli[RuoloSoggetto.CLIENTE] == 2 and v.ruoli[RuoloSoggetto.PROGETTISTA] == 1


def test_permessi_api(client, token_di):
    agente = token_di(client, Ruolo.AGENTE, "agente@esempio.test")
    cantiere = token_di(client, Ruolo.CANTIERE, "cantiere@esempio.test")
    for percorso in ("/api/anagrafiche/conversazioni?da_rispondere=true&canale=whatsapp", "/api/anagrafiche/viste"):
        assert client.get(percorso).status_code == 401
        assert client.get(percorso, headers=cantiere).status_code == 403
        assert client.get(percorso, headers=agente).status_code == 200
