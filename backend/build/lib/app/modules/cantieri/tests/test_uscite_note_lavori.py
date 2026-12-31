"""Uscite con Calendario, ore a mezz'ora, ore mancanti, lavori non in elenco, note da fare, ricerca (26/12/2026)."""

import uuid
from datetime import date, time, timedelta
from decimal import Decimal

import pytest
from pydantic import ValidationError

from app.core import service as core
from app.core.schemas import Ruolo
from app.modules.cantieri import service
from app.modules.cantieri.schemas import (
    CollegaLavoro,
    CorrezioneOre,
    DatiPianificazione,
    DatiSquadra,
    LavoroManualeDaApp,
    ModificaPianificazione,
    ModificaSquadra,
    MotivoNonLavorato,
    NonLavorato,
    NuovoMembro,
    PresenzaDaApp,
    StatoLavoroManuale,
    TipoNota,
)

from .conftest import CON_COMMESSE, crea_cantiere_aperto, nuovo_utente


def _lunedi_scorso() -> date:
    oggi = date.today()
    return oggi - timedelta(days=oggi.weekday() + 7)


def test_ore_solo_a_mezzora():
    with pytest.raises(ValidationError, match="mezz'ora"):
        CorrezioneOre(ore=Decimal("7.25"))
    assert CorrezioneOre(ore=Decimal("7.5")).ore == Decimal("7.5")
    with pytest.raises(ValidationError):
        LavoroManualeDaApp(id=uuid.uuid4(), data=date.today(), ore=Decimal("1.2"))


def test_uscita_crea_sposta_e_toglie_appuntamento(sessione, ufficio, ragazzo):
    c = crea_cantiere_aperto(sessione, ufficio)
    squadra = service.crea_squadra(sessione, DatiSquadra(nome="Squadra A"), ufficio)
    service.aggiungi_membro(sessione, squadra.id, NuovoMembro(cor_ute_id=ragazzo, dal=date.today() - timedelta(days=30)), ufficio)
    altro = nuovo_utente(Ruolo.CANTIERE, "altro@esempio.test")
    oggi = date.today()
    u = service.pianifica(
        sessione,
        DatiPianificazione(can_can_id=c.id, can_squ_id=squadra.id, tecnici=[altro], dal=oggi, al=oggi + timedelta(days=2),
                           nota_evidenza="Portare scala lunga"),
        ufficio,
    )
    assert set(u.persone) == {ragazzo, altro} and u.cor_cal_id
    app = core.calendario.get_evento(sessione, u.cor_cal_id)
    assert app.modulo == "cantieri" and "Portare scala lunga" in app.titolo and "google.com/maps" in app.descrizione
    assert set(app.partecipanti) == {ragazzo, altro}
    assert [e.id for e in core.calendario.eventi_di(sessione, "cantieri", u.id)] == [u.cor_cal_id]

    u2 = service.modifica_pianificazione(sessione, u.id, ModificaPianificazione(ora_inizio=time(7, 30), tecnici=[]), ufficio)
    app = core.calendario.get_evento(sessione, u2.cor_cal_id)
    assert u2.persone == [ragazzo] and app.partecipanti == [ragazzo]

    with pytest.raises(service.ErroreCantieri, match="ora di fine"):
        service.modifica_pianificazione(sessione, u.id, ModificaPianificazione(al=oggi, ora_fine=time(7, 0)), ufficio)

    service.annulla_pianificazione(sessione, u.id, ufficio)
    assert core.calendario.get_evento(sessione, u.cor_cal_id).stato == "annullato"
    assert service.elenco_pianificazioni(sessione, c.id) == []


def test_squadra_rinominata_e_sciolta(sessione, ufficio):
    s = service.crea_squadra(sessione, DatiSquadra(nome="Vecchio nome"), ufficio)
    assert service.modifica_squadra(sessione, s.id, ModificaSquadra(nome="Squadra B"), ufficio).nome == "Squadra B"
    service.modifica_squadra(sessione, s.id, ModificaSquadra(sciolta=True), ufficio)
    assert service.elenco_squadre(sessione) == []


def test_ore_mancanti_e_non_lavorato(sessione, ufficio, ragazzo):
    c = crea_cantiere_aperto(sessione, ufficio)
    lun = _lunedi_scorso()
    service.pianifica(sessione, DatiPianificazione(can_can_id=c.id, tecnici=[ragazzo], dal=lun, al=lun + timedelta(days=6)), ufficio)
    mancanti = service.giorni_mancanti(sessione, ragazzo)
    assert sorted(g.data for g in mancanti) == [lun + timedelta(days=i) for i in range(5)]  # sab e dom no
    service.registra_presenza_da_app(
        sessione, PresenzaDaApp(id=uuid.uuid4(), can_can_id=c.id, data=lun, ore=Decimal("8")), ragazzo
    )
    service.dichiara_non_lavorato(
        sessione, NonLavorato(id=uuid.uuid4(), can_can_id=c.id, data=lun + timedelta(days=1), motivo=MotivoNonLavorato.FERIE), ragazzo
    )
    service.registra_lavoro_manuale(
        sessione, LavoroManualeDaApp(id=uuid.uuid4(), data=lun + timedelta(days=2), ore=Decimal("2.5"), cliente="Sig. Prova"), ragazzo
    )
    assert sorted(g.data for g in service.giorni_mancanti(sessione, ragazzo)) == [lun + timedelta(days=3), lun + timedelta(days=4)]
    assert len(service.giorni_mancanti(sessione)) == 2


def test_lavoro_non_in_elenco_collegato_e_a_se(sessione, ufficio, ragazzo, eventi_ricevuti):
    c = crea_cantiere_aperto(sessione, ufficio)
    ieri = date.today() - timedelta(days=1)
    dati = LavoroManualeDaApp(id=uuid.uuid4(), data=ieri, ore=Decimal("3.5"), cliente="Sig. Prova", luogo="Via Finta 9",
                              descrizione="Regolazione finestre")
    lavoro = service.registra_lavoro_manuale(sessione, dati, ragazzo)
    assert service.registra_lavoro_manuale(sessione, dati, ragazzo).id == lavoro.id  # reinvio: nessun doppione
    collegato = service.collega_lavoro(sessione, lavoro.id, CollegaLavoro(can_can_id=c.id), ufficio)
    assert collegato.stato == StatoLavoroManuale.COLLEGATO and collegato.can_prs_id
    with pytest.raises(service.ErroreCantieri, match="già collegato"):
        service.lavoro_a_se(sessione, lavoro.id, ufficio)

    secondo = service.registra_lavoro_manuale(
        sessione, LavoroManualeDaApp(id=uuid.uuid4(), data=ieri, ore=Decimal("1"), cliente="Altro"), ragazzo
    )
    assert service.lavoro_a_se(sessione, secondo.id, ufficio).stato == StatoLavoroManuale.A_SE


def test_note_restano_da_fare_finche_fatta(sessione, ufficio, ragazzo):
    c = crea_cantiere_aperto(sessione, ufficio)
    p = service.registra_presenza_da_app(
        sessione,
        PresenzaDaApp(id=uuid.uuid4(), can_can_id=c.id, data=date.today(), ore=Decimal("8"), note="Manca una guarnizione"),
        ragazzo,
    )
    note = service.note_da_fare(sessione)
    assert [n.id for n in note] == [p.id] and note[0].cantiere_codice == service.get_cantiere(sessione, c.id).commessa_numero
    from datetime import datetime, timezone

    inizio = datetime.now(timezone.utc) + timedelta(days=1)
    n = service.appuntamento_da_nota(
        sessione, TipoNota.PRESENZA, p.id, service.AppuntamentoDaNota(inizio=inizio, fine=inizio + timedelta(hours=1)), ufficio
    )
    assert n.cor_cal_id and service.note_da_fare(sessione)  # l'appuntamento non chiude la nota
    if CON_COMMESSE:
        n = service.cosa_manca_da_nota(sessione, TipoNota.PRESENZA, p.id, service.CosaMancaDaNota(), ufficio)
        assert n.com_man_id
    service.segna_nota_fatta(sessione, TipoNota.PRESENZA, p.id, ufficio)
    assert service.note_da_fare(sessione) == []


def test_ricerca_generale_e_nel_cantiere(sessione, ufficio, ragazzo):
    c = crea_cantiere_aperto(sessione, ufficio, nome="Sostituzione serramenti")
    service.registra_presenza_da_app(
        sessione, PresenzaDaApp(id=uuid.uuid4(), can_can_id=c.id, data=date.today(), ore=Decimal("8"), note="Vetro rotto"), ragazzo
    )
    service.registra_lavoro_manuale(
        sessione, LavoroManualeDaApp(id=uuid.uuid4(), data=date.today(), ore=Decimal("1"), cliente="Condominio Vetro"), ragazzo
    )
    tipi = {r.tipo for r in service.cerca(sessione, "vetro")}
    assert tipi == {"presenza", "lavoro"}
    assert [r.tipo for r in service.cerca(sessione, "serramenti")] == ["cantiere"]
    assert [r.tipo for r in service.cerca(sessione, "vetro", c.id)] == ["presenza"]


def test_documenti_senza_commesse_rispondono_servizio_mancante(sessione, ufficio, monkeypatch):
    c = crea_cantiere_aperto(sessione, ufficio)
    monkeypatch.setattr(service, "_commesse", lambda: None)
    with pytest.raises(service.ServizioMancante):
        service.documenti_cantiere(sessione, c.id, per_tecnici=True)
    with pytest.raises(service.ServizioMancante):
        service.scheda_lavoro(sessione, c.id)


def test_api_telefono_e_permessi(client, token_di):
    from app.core.db import nuova_sessione

    uff, uff_id = token_di(client, Ruolo.UFFICIO, "uff@esempio.test")
    tec, tec_id = token_di(client, Ruolo.CANTIERE, "tec@esempio.test")
    s = nuova_sessione()
    try:
        c = crea_cantiere_aperto(s, uff_id)
        s.commit()
    finally:
        s.close()
    oggi = date.today().isoformat()
    r = client.post("/api/cantieri/pianificazioni", headers=uff,
                    json={"can_can_id": str(c.id), "tecnici": [str(tec_id)], "dal": oggi, "al": oggi, "nota_evidenza": "Ritirare vecchi infissi"})
    assert r.status_code == 201, r.text
    r = client.get("/api/cantieri/app/oggi", headers=tec)
    assert r.status_code == 200 and r.json()[0]["nota_evidenza"] == "Ritirare vecchi infissi"
    r = client.post("/api/cantieri/app/lavori-manuali", headers=tec,
                    json={"id": str(uuid.uuid4()), "data": oggi, "ore": "2.5", "cliente": "Sig. Prova"})
    assert r.status_code == 200, r.text
    r = client.post("/api/cantieri/app/lavori-manuali", headers=tec,
                    json={"id": str(uuid.uuid4()), "data": oggi, "ore": "2.2"})
    assert r.status_code == 422
    assert client.get("/api/cantieri/note-da-fare", headers=tec).status_code == 403
    assert client.get("/api/cantieri/cerca?testo=prova", headers=uff).status_code == 200
