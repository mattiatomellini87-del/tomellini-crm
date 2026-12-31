"""Cantieri, squadre e presenze (specifica 06, sezioni 3 e 4)."""

import uuid
from datetime import date, timedelta
from decimal import Decimal

import pytest

from app.core.schemas import Ruolo
from app.modules.cantieri import events, service
from app.modules.cantieri.schemas import (
    ConfermaPresenza,
    CorrezioneOre,
    DatiPianificazione,
    DatiSquadra,
    NuovoCantiere,
    NuovoMembro,
    PresenzaDaApp,
    PresenzaDaUfficio,
    StatoCantiere,
    StatoPresenza,
)

from .conftest import crea_cantiere_aperto, crea_commessa, elabora_eventi, nuovo_utente


def test_codice_e_una_commessa_un_cantiere(sessione, ufficio):
    commessa = crea_commessa(sessione)
    a = service.crea_cantiere(sessione, NuovoCantiere(com_com_id=commessa, nome="Primo"), ufficio)
    b = service.crea_cantiere(sessione, NuovoCantiere(com_com_id=crea_commessa(sessione), nome="Secondo"), ufficio)
    anno = date.today().year
    assert a.codice == f"C-{anno}-0001" and b.codice == f"C-{anno}-0002"
    assert a.stato == StatoCantiere.PIANIFICATO and a.raggio_m == 300
    with pytest.raises(service.ErroreCantieri, match="già un cantiere"):
        service.crea_cantiere(sessione, NuovoCantiere(com_com_id=commessa, nome="Doppio"), ufficio)
    assert service.cantiere_di_commessa(sessione, commessa).id == a.id


def test_aprire_serve_la_posizione(sessione, ufficio):
    c = service.crea_cantiere(sessione, NuovoCantiere(com_com_id=crea_commessa(sessione), nome="Senza posizione"), ufficio)
    with pytest.raises(service.ErroreCantieri, match="posizione"):
        service.cambia_stato_cantiere(sessione, c.id, StatoCantiere.APERTO, ufficio)
    with pytest.raises(service.ErroreCantieri, match="non può diventare"):
        service.cambia_stato_cantiere(sessione, c.id, StatoCantiere.ARCHIVIATO, ufficio)


def test_app_vede_tutti_i_cantieri_aperti_pianificati_in_cima(sessione, ufficio, ragazzo):
    a = crea_cantiere_aperto(sessione, ufficio, nome="A cantiere")
    b = crea_cantiere_aperto(sessione, ufficio, nome="B cantiere")
    service.crea_cantiere(sessione, NuovoCantiere(com_com_id=crea_commessa(sessione), nome="Solo pianificato"), ufficio)
    squadra = service.crea_squadra(sessione, DatiSquadra(nome="Squadra 1"), ufficio)
    service.aggiungi_membro(sessione, squadra.id, NuovoMembro(cor_ute_id=ragazzo), ufficio)
    oggi = date.today()
    service.pianifica(sessione, DatiPianificazione(can_can_id=b.id, can_squ_id=squadra.id, dal=oggi, al=oggi), ufficio)

    elenco = service.cantieri_per_app(sessione, ragazzo)
    assert [c.nome for c in elenco] == ["B cantiere", "A cantiere"]
    assert elenco[0].pianificato_oggi and not elenco[1].pianificato_oggi
    # Solo i dati per il riconoscimento per vicinanza.
    assert set(elenco[0].model_dump()) == {"id", "codice", "nome", "indirizzo", "lat", "lng", "raggio_m", "pianificato_oggi"}
    assert a.id in {c.id for c in elenco}


def test_presenza_da_app_reinvio_senza_doppioni(sessione, ufficio, ragazzo):
    c = crea_cantiere_aperto(sessione, ufficio)
    dati = PresenzaDaApp(id=uuid.uuid4(), can_can_id=c.id, data=date.today(), distanza_m=40)
    p = service.registra_presenza_da_app(sessione, dati, ragazzo)
    assert p.stato == StatoPresenza.DA_CONFERMARE and p.ore is None and p.distanza_m == 40

    # Più tardi, con le ore; e lo stesso invio ripetuto dopo un periodo senza rete.
    con_ore = dati.model_copy(update={"ore": Decimal("7.5")})
    service.registra_presenza_da_app(sessione, con_ore, ragazzo)
    p = service.registra_presenza_da_app(sessione, con_ore, ragazzo)
    assert p.ore == Decimal("7.5")
    assert len(service.elenco_presenze(sessione)) == 1

    # Un altro invio per lo stesso giorno e cantiere (id diverso) aggiorna la stessa presenza.
    altro = PresenzaDaApp(id=uuid.uuid4(), can_can_id=c.id, data=date.today(), ore=Decimal("8"))
    assert service.registra_presenza_da_app(sessione, altro, ragazzo).id == p.id


def test_due_cantieri_nello_stesso_giorno_e_massimo_24_ore(sessione, ufficio, ragazzo):
    a = crea_cantiere_aperto(sessione, ufficio, nome="Mattina")
    b = crea_cantiere_aperto(sessione, ufficio, nome="Pomeriggio")
    oggi = date.today()
    service.registra_presenza_da_app(sessione, PresenzaDaApp(id=uuid.uuid4(), can_can_id=a.id, data=oggi, ore=Decimal("4")), ragazzo)
    service.registra_presenza_da_app(sessione, PresenzaDaApp(id=uuid.uuid4(), can_can_id=b.id, data=oggi, ore=Decimal("4")), ragazzo)
    assert len(service.elenco_presenze(sessione)) == 2
    c = crea_cantiere_aperto(sessione, ufficio, nome="Troppo")
    with pytest.raises(service.ErroreCantieri, match="24"):
        service.registra_presenza_da_app(
            sessione, PresenzaDaApp(id=uuid.uuid4(), can_can_id=c.id, data=oggi, ore=Decimal("17")), ragazzo
        )


def test_caposquadra_registra_per_chi_non_ha_il_telefono(sessione, ufficio, ragazzo):
    capo = nuovo_utente(Ruolo.CANTIERE, "capo@esempio.test")
    estraneo = nuovo_utente(Ruolo.CANTIERE, "altro@esempio.test")
    squadra = service.crea_squadra(sessione, DatiSquadra(nome="Squadra capo", caposquadra_id=capo), ufficio)
    service.aggiungi_membro(sessione, squadra.id, NuovoMembro(cor_ute_id=ragazzo), ufficio)
    c = crea_cantiere_aperto(sessione, ufficio)
    p = service.registra_presenza_da_app(
        sessione,
        PresenzaDaApp(id=uuid.uuid4(), can_can_id=c.id, data=date.today(), ore=Decimal("8"), per_cor_ute_id=ragazzo),
        capo,
    )
    assert p.cor_ute_id == ragazzo and p.registrata_da_cor_ute_id == capo
    with pytest.raises(service.PermessoNegato):
        service.registra_presenza_da_app(
            sessione,
            PresenzaDaApp(id=uuid.uuid4(), can_can_id=c.id, data=date.today(), ore=Decimal("8"), per_cor_ute_id=ragazzo),
            estraneo,
        )


def test_conferma_e_correzione_mandano_le_ore_a_commesse(sessione, ufficio, ragazzo, eventi_ricevuti):
    commessa = crea_commessa(sessione)
    c = crea_cantiere_aperto(sessione, ufficio, com_com_id=commessa)
    p = service.registra_presenza_da_app(
        sessione, PresenzaDaApp(id=uuid.uuid4(), can_can_id=c.id, data=date.today(), ore=Decimal("8")), ragazzo
    )
    service.conferma_presenza(sessione, p.id, ConfermaPresenza(ore=Decimal("7.5")), ufficio)
    service.conferma_presenza(sessione, p.id, None, ufficio)  # due volte: nessun nuovo evento
    corretta = service.correggi_presenza(sessione, p.id, CorrezioneOre(ore=Decimal("6")), ufficio)
    assert corretta.stato == StatoPresenza.CORRETTA
    sessione.commit()
    elabora_eventi()

    ore = eventi_ricevuti[events.ORE_REGISTRATE]
    assert [o["ore"] for o in ore] == ["7.50", "-1.50"]
    assert {o["com_com_id"] for o in ore} == {str(commessa)}
    assert len({o["id_evento"] for o in ore}) == 2  # id univoci: Commesse non crea doppioni
    assert ore[0]["cor_ute_id"] == str(ragazzo) and ore[0]["data"] == str(date.today())

    totale = service.ore_confermate(sessione, commessa)
    assert totale.ore == Decimal("6") and totale.per_persona == {ragazzo: Decimal("6")}


def test_confermata_non_si_cambia_dall_app(sessione, ufficio, ragazzo):
    c = crea_cantiere_aperto(sessione, ufficio)
    dati = PresenzaDaApp(id=uuid.uuid4(), can_can_id=c.id, data=date.today(), ore=Decimal("8"))
    service.registra_presenza_da_app(sessione, dati, ragazzo)
    service.conferma_presenza(sessione, dati.id, None, ufficio)
    assert service.registra_presenza_da_app(sessione, dati, ragazzo).ore == Decimal("8")  # reinvio uguale: ok
    with pytest.raises(service.ErroreCantieri, match="già stata confermata"):
        service.registra_presenza_da_app(sessione, dati.model_copy(update={"ore": Decimal("9")}), ragazzo)


def test_presenza_da_ufficio_parte_subito(sessione, ufficio, ragazzo, eventi_ricevuti):
    c = crea_cantiere_aperto(sessione, ufficio)
    ieri = date.today() - timedelta(days=1)
    p = service.registra_presenza_da_ufficio(
        sessione, PresenzaDaUfficio(can_can_id=c.id, cor_ute_id=ragazzo, data=ieri, ore=Decimal("8")), ufficio
    )
    assert p.stato == StatoPresenza.CONFERMATA and p.modo.value == "inserito_ufficio"
    sessione.commit()
    elabora_eventi()
    assert eventi_ricevuti[events.ORE_REGISTRATE][0]["ore"] == "8.00"
