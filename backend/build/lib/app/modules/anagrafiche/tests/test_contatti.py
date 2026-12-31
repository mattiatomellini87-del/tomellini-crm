from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy import text

from app.core.schemas import StatoConversione
from app.core.service import calendario, documenti
from app.modules.anagrafiche import events, service
from app.modules.anagrafiche.schemas import (
    ESITO_APPUNTAMENTO_FISSATO,
    Abbinamento,
    Canale,
    DatiAppuntamento,
    DatiRecapito,
    DatiReferente,
    DatiSoggetto,
    Direzione,
    FiltriTimeline,
    NuovoContatto,
    TipoRecapito,
    TipoSoggetto,
)

ORA = datetime(2026, 12, 3, 10, 0, tzinfo=UTC)


def _soggetto_con_cellulare(sessione):
    s = service.crea_soggetto(sessione, DatiSoggetto(tipo=TipoSoggetto.AZIENDA, ragione_sociale="Cliente Finto Spa"))
    ref = service.aggiungi_referente(sessione, s.id, DatiReferente(nome="Anna", cognome="Prova"))
    service.aggiungi_recapito(
        sessione, s.id, DatiRecapito(tipo=TipoRecapito.CELLULARE, valore="3331112222", referente_id=ref.id, whatsapp=True)
    )
    return s, ref


def test_riconoscimento_dal_mittente(sessione):
    s, ref = _soggetto_con_cellulare(sessione)
    c = service.registra_contatto(
        sessione,
        NuovoContatto(
            canale=Canale.TELEFONO, direzione=Direzione.ENTRATA, data_ora=ORA,
            mittente="+39 333 111 2222", durata_sec=95, id_esterno="cdr-1",
        ),
    )
    assert c.soggetto_id == s.id and c.referente_id == ref.id
    assert c.mittente == "+393331112222"
    n = sessione.execute(
        text("SELECT count(*) FROM core.eventi WHERE cor_eve_nome = :n"), {"n": events.CONTATTO_REGISTRATO}
    ).scalar()
    assert n == 1


def test_idempotente_su_canale_e_id_esterno(sessione):
    s, _ = _soggetto_con_cellulare(sessione)
    dati = NuovoContatto(canale=Canale.WHATSAPP, direzione=Direzione.ENTRATA, data_ora=ORA, soggetto_id=s.id, id_esterno="wamid.1", testo="Ciao")
    a = service.registra_contatto(sessione, dati)
    b = service.registra_contatto(sessione, dati)
    assert a.id == b.id
    # Lo stesso id esterno su un altro canale è un contatto diverso.
    c = service.registra_contatto(sessione, dati.model_copy(update={"canale": Canale.EMAIL}))
    assert c.id != a.id


def test_chiamata_persa(sessione):
    s, _ = _soggetto_con_cellulare(sessione)
    c = service.registra_contatto(
        sessione,
        NuovoContatto(canale=Canale.TELEFONO, direzione=Direzione.ENTRATA, data_ora=ORA, mittente="3331112222", esito="persa"),
    )
    assert c.esito == "persa" and c.soggetto_id == s.id


def test_coda_da_abbinare_e_abbinamento(sessione):
    sconosciuto = "+39 340 5550001"
    primo = service.registra_contatto(
        sessione, NuovoContatto(canale=Canale.WHATSAPP, direzione=Direzione.ENTRATA, data_ora=ORA, mittente=sconosciuto, testo="Buongiorno")
    )
    secondo = service.registra_contatto(
        sessione,
        NuovoContatto(canale=Canale.WHATSAPP, direzione=Direzione.ENTRATA, data_ora=ORA + timedelta(minutes=5), mittente=sconosciuto),
    )
    assert primo.soggetto_id is None
    assert [c.id for c in service.coda_da_abbinare(sessione)] == [secondo.id, primo.id]

    s = service.crea_soggetto(sessione, DatiSoggetto(tipo=TipoSoggetto.PRIVATO, nome="Nuovo", cognome="Cliente"))
    service.abbina_contatto(sessione, primo.id, Abbinamento(soggetto_id=s.id, salva_recapito=True))

    assert service.coda_da_abbinare(sessione) == []
    assert {c.id for c in service.timeline(sessione, s.id)} == {primo.id, secondo.id}
    recapito = service.get_soggetto(sessione, s.id).recapiti[0]
    assert recapito.valore == "+393405550001" and recapito.whatsapp
    # Il prossimo messaggio dallo stesso numero viene riconosciuto subito.
    terzo = service.registra_contatto(
        sessione, NuovoContatto(canale=Canale.WHATSAPP, data_ora=ORA + timedelta(hours=1), mittente=sconosciuto)
    )
    assert terzo.soggetto_id == s.id


def test_timeline_ordine_e_filtri(sessione, utente):
    s, _ = _soggetto_con_cellulare(sessione)
    vecchio = service.registra_contatto(
        sessione, NuovoContatto(canale=Canale.EMAIL, direzione=Direzione.USCITA, data_ora=ORA - timedelta(days=2), soggetto_id=s.id)
    )
    # Inserito dopo, ma avvenuto prima: conta il momento reale.
    piu_vecchio = service.registra_contatto(
        sessione, NuovoContatto(canale=Canale.TELEFONO, direzione=Direzione.ENTRATA, data_ora=ORA - timedelta(days=5), soggetto_id=s.id)
    )
    nota = service.aggiungi_nota(sessione, s.id, "Richiamare lunedì", utente.id, data_ora=ORA)

    assert [c.id for c in service.timeline(sessione, s.id)] == [nota.id, vecchio.id, piu_vecchio.id]
    assert [c.id for c in service.timeline(sessione, s.id, FiltriTimeline(piu_recenti_prima=False))] == [
        piu_vecchio.id, vecchio.id, nota.id,
    ]
    assert [c.id for c in service.timeline(sessione, s.id, FiltriTimeline(canale=Canale.EMAIL))] == [vecchio.id]
    assert [c.id for c in service.timeline(sessione, s.id, FiltriTimeline(direzione=Direzione.ENTRATA))] == [piu_vecchio.id]
    assert [c.id for c in service.timeline(sessione, s.id, FiltriTimeline(operatore_id=utente.id))] == [nota.id]
    assert [c.id for c in service.timeline(sessione, s.id, FiltriTimeline(dal=ORA - timedelta(days=3)))] == [nota.id, vecchio.id]


def test_nota_senza_soggetto_rifiutata(sessione):
    with pytest.raises(service.ErroreAnagrafiche):
        service.registra_contatto(sessione, NuovoContatto(canale=Canale.NOTA, data_ora=ORA, testo="x"))


def test_data_senza_fuso_orario_rifiutata(sessione):
    with pytest.raises(service.ErroreAnagrafiche):
        service.registra_contatto(sessione, NuovoContatto(canale=Canale.EMAIL, data_ora=datetime(2026, 12, 3, 10, 0)))


def test_appuntamento_fissato(sessione, utente):
    s, _ = _soggetto_con_cellulare(sessione)
    c = service.registra_contatto(
        sessione, NuovoContatto(canale=Canale.TELEFONO, direzione=Direzione.ENTRATA, data_ora=ORA, soggetto_id=s.id)
    )
    inizio = ORA + timedelta(days=7)
    c = service.fissa_appuntamento(
        sessione, c.id, DatiAppuntamento(titolo="Sopralluogo", inizio=inizio, fine=inizio + timedelta(hours=1), luogo="Verona"),
        utente.id,
    )
    assert c.esito == ESITO_APPUNTAMENTO_FISSATO and c.appuntamento_id
    evento = calendario.get_evento(sessione, c.appuntamento_id)
    assert evento.modulo == "anagrafiche" and evento.riferimento_id == s.id
    assert utente.id in evento.partecipanti
    with pytest.raises(service.ErroreAnagrafiche):
        service.fissa_appuntamento(
            sessione, c.id, DatiAppuntamento(titolo="Doppio", inizio=inizio, fine=inizio + timedelta(hours=1))
        )


def test_appuntamento_da_contatto_non_abbinato_rifiutato(sessione):
    c = service.registra_contatto(sessione, NuovoContatto(canale=Canale.TELEFONO, data_ora=ORA, mittente="3409990000"))
    with pytest.raises(service.ErroreAnagrafiche):
        service.fissa_appuntamento(sessione, c.id, DatiAppuntamento(titolo="x", inizio=ORA, fine=ORA))


def test_allegati_e_documenti_del_soggetto(sessione, utente):
    s, _ = _soggetto_con_cellulare(sessione)
    # Allegato già salvato (come fa Integrazioni) e passato a registra_contatto.
    doc_id = documenti.salva(sessione, b"%PDF-1.4 finto", "anagrafiche", "offerta.pdf", None, utente.id)
    email = service.registra_contatto(
        sessione,
        NuovoContatto(canale=Canale.EMAIL, direzione=Direzione.ENTRATA, data_ora=ORA, soggetto_id=s.id, allegati=[doc_id]),
    )
    assert [a.documento_id for a in email.allegati] == [doc_id]

    # Allegato DWG: va in conversione, l'originale resta scaricabile.
    email = service.allega_documento(sessione, email.id, b"AC1032 finto", "pianta.dwg", utente.id)
    dwg = next(a for a in email.allegati if a.estensione == "dwg")
    assert dwg.stato_conversione == StatoConversione.IN_CORSO.value and dwg.pdf_id is None

    scheda = service.salva_documento_soggetto(sessione, s.id, b"visura finta", "visura.txt", utente.id)
    assert {d.id for d in service.documenti_soggetto(sessione, s.id)} == {doc_id, dwg.documento_id, scheda.id}


def test_allegato_inesistente_rifiutato(sessione):
    import uuid

    s, _ = _soggetto_con_cellulare(sessione)
    with pytest.raises(service.ErroreAnagrafiche):
        service.registra_contatto(
            sessione, NuovoContatto(canale=Canale.EMAIL, data_ora=ORA, soggetto_id=s.id, allegati=[uuid.uuid4()])
        )
