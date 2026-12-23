"""Preventivi, versioni, invio, firma, accettazione e scadenze."""

import uuid
from datetime import timedelta
from decimal import Decimal as D

import pytest
from app.core import events as core_events
from app.core import service as core
from app.modules.anagrafiche import service as anagrafiche
from app.modules.anagrafiche.schemas import Canale, Direzione, NuovoContatto
from app.modules.preventivi import ascoltatori, calcoli, events, service
from app.modules.preventivi.models import Firma, Versione
from app.modules.preventivi.schemas import (
    CanaleInvio,
    DatiAccettazione,
    DatiTestoModello,
    Destinatario,
    MetodoFirma,
    ModificaVersione,
    NuovoPreventivo,
    RegimeIva,
    RichiestaInvio,
    StatoFirma,
    StatoPreventivo,
    StatoVersione,
    TipoRiga,
    TipoTesto,
)
from app.modules.preventivi.tests.conftest import riga

INVIO_WHATSAPP = RichiestaInvio(
    destinatari=[Destinatario(canale=CanaleInvio.WHATSAPP, destinatario="333 000 0000")],
)
INVIO_EMAIL = RichiestaInvio(destinatari=[Destinatario(canale=CanaleInvio.EMAIL, destinatario="cliente@esempio.test")])


def firma_gia_aperta(sessione, versione):
    """Richiesta con codice WhatsApp aperta prima del 23/12/2026: oggi l'invio non ne apre più."""
    sessione.add(Firma(
        pre_fir_id=uuid.uuid4(), pre_fir_pre_ver_id=versione.id, pre_fir_metodo=MetodoFirma.CODICE_WHATSAPP.value,
        pre_fir_stato=StatoFirma.RICHIESTA.value, pre_fir_id_esterno="firma-1",
    ))
    sessione.flush()
    return versione


@pytest.fixture(autouse=True)
def pubblicati(monkeypatch):
    """Registra gli eventi pubblicati dal modulo (passando sempre da core.eventi.pubblica)."""
    elenco = []
    originale = core.eventi.pubblica

    def pubblica(sessione, nome, dati):
        elenco.append((nome, dati))
        return originale(sessione, nome, dati)

    monkeypatch.setattr(core.eventi, "pubblica", pubblica)
    return elenco


def _eventi(pubblicati, nome):
    return [dati for n, dati in pubblicati if n == nome]


# ---------- Numerazione e versioni ----------


def test_numerazione_annuale(sessione, pubblicati, cliente):
    a = service.crea_preventivo(sessione, NuovoPreventivo(soggetto_id=cliente["id"]))
    b = service.crea_preventivo(sessione, NuovoPreventivo(soggetto_id=cliente["id"]))
    assert a.progressivo + 1 == b.progressivo
    assert a.numero == f"{a.anno}/{a.progressivo:04d}"
    assert a.stato == StatoPreventivo.BOZZA and a.revisione == 1
    assert _eventi(pubblicati, events.PREVENTIVO_CREATO)


def test_cliente_e_referente_controllati(sessione, cliente):
    with pytest.raises(service.ErrorePreventivi):
        service.crea_preventivo(sessione, NuovoPreventivo(soggetto_id=uuid.uuid4()))
    with pytest.raises(service.ErrorePreventivi):
        service.crea_preventivo(sessione, NuovoPreventivo(soggetto_id=cliente["id"], referente_id=uuid.uuid4()))


def test_testi_modello_copiati_nella_versione(sessione, cliente):
    service.crea_testo_modello(
        sessione, DatiTestoModello(nome="Base", tipo=TipoTesto.CONDIZIONI, testo="Condizioni di prova", predefinito=True)
    )
    p = service.crea_preventivo(sessione, NuovoPreventivo(soggetto_id=cliente["id"]))
    assert p.versione_corrente.condizioni == "Condizioni di prova"


def test_invio_blocca_la_versione(sessione, pubblicati, preventivo, messaggi, firma):
    v = service.invia(sessione, preventivo.versione_corrente_id, INVIO_WHATSAPP)
    assert v.stato == StatoVersione.INVIATA and v.bloccata_il and v.documento_id
    assert v.cliente_snapshot["denominazione"]
    assert v.valida_fino == v.data_emissione + timedelta(days=30)  # 30 giorni dalla data del preventivo (18/12/2026)
    # Messaggio: riferimento = il singolo invio, allegato il PDF della versione.
    assert messaggi.inviati[0].destinatario == "+393330000000"
    assert messaggi.inviati[0].riferimento_id == v.invii[0].id
    assert messaggi.inviati[0].allegati == [v.documento_id]
    assert firma.richieste == [] and v.firme == []  # niente firma con codice WhatsApp (23/12/2026)
    assert service.get_preventivo(sessione, preventivo.id).stato == StatoPreventivo.INVIATO
    with pytest.raises(service.ErrorePreventivi, match="nuova versione"):
        service.imposta_righe(sessione, v.id, [riga(5)])
    assert _eventi(pubblicati, events.PREVENTIVO_INVIATO)


def test_invio_senza_servizi_non_blocca(sessione, preventivo, senza_servizi):
    with pytest.raises(core.ServizioNonDisponibile):
        service.invia(sessione, preventivo.versione_corrente_id, INVIO_EMAIL)
    assert service.get_versione(sessione, preventivo.versione_corrente_id).bloccata_il is None


def test_invio_a_mano_senza_servizi(sessione, preventivo, senza_servizi):
    v = service.invia(
        sessione, preventivo.versione_corrente_id, RichiestaInvio(destinatari=[Destinatario(canale=CanaleInvio.A_MANO)])
    )
    assert v.stato == StatoVersione.INVIATA and v.invii[0].stato == "consegnato"


def test_nuova_versione_copia_righe_e_annulla_firma(sessione, preventivo, messaggi, firma):
    firma_gia_aperta(sessione, service.invia(sessione, preventivo.versione_corrente_id, INVIO_WHATSAPP))
    p = service.nuova_versione(sessione, preventivo.id)
    assert p.revisione == 2 and p.stato == StatoPreventivo.BOZZA
    assert p.versione_corrente.righe[0].prezzo_unitario == D("1000.00")
    vecchia = service.get_versione(sessione, preventivo.versione_corrente_id)
    assert vecchia.stato == StatoVersione.SUPERATA
    assert vecchia.firme[0].stato == StatoFirma.ANNULLATA
    assert firma.annullate == ["firma-1"]


# ---------- Sconti ----------


def test_sconto_oltre_20_solo_amministratore(sessione, preventivo):
    v_id = preventivo.versione_corrente_id
    with pytest.raises(service.ScontoOltreLimite):
        service.modifica_versione(sessione, v_id, ModificaVersione(sconto_percentuale=D("25")))
    v = service.modifica_versione(sessione, v_id, ModificaVersione(sconto_percentuale=D("25")), deroga_sconto=True)
    assert v.totale_imponibile == D("750.00")
    storico = core.audit.storico(sessione, v_id)
    assert any(a["azione"] == "deroga_sconto" for a in storico)


def test_totali_e_iva_mista(sessione, preventivo):
    v = service.imposta_righe(sessione, preventivo.versione_corrente_id, [
        riga(6000, RegimeIva.MISTA_10_22, bene_significativo=True, valore_bene_significativo=D("6000")),
        riga(2000, RegimeIva.MISTA_10_22, descrizione="Posa"),
    ])
    assert v.totale == D("9280.00")
    assert {x.aliquota: x.imponibile for x in v.riepilogo_iva} == {D("22"): D("4000.00"), D("10"): D("4000.00")}


# ---------- Firma, rifiuto e accettazione ----------


def test_firma_completata_e_ripetuta(sessione, pubblicati, preventivo, messaggi, firma):
    v = firma_gia_aperta(sessione, service.invia(sessione, preventivo.versione_corrente_id, INVIO_WHATSAPP))
    documento = uuid.uuid4()
    dati = {"firma_id": "firma-1", "cor_doc_id_firmato": str(documento), "modulo_origine": "preventivi",
            "riferimento_id": str(v.id)}
    service.firma_completata(sessione, dati)
    service.firma_completata(sessione, dati)  # l'evento può arrivare due volte
    firmati = _eventi(pubblicati, events.PREVENTIVO_FIRMATO)
    assert len(firmati) == 1 and firmati[0]["metodo"] == MetodoFirma.CODICE_WHATSAPP
    f = service.get_versione_firmata(sessione, preventivo.id)
    assert f.documento_accettazione_id == documento and f.stato == StatoVersione.FIRMATA
    with pytest.raises(service.ErrorePreventivi):
        service.nuova_versione(sessione, preventivo.id)


def test_firma_rifiutata(sessione, pubblicati, preventivo, messaggi, firma):
    v = firma_gia_aperta(sessione, service.invia(sessione, preventivo.versione_corrente_id, INVIO_WHATSAPP))
    service.firma_rifiutata(sessione, {"firma_id": "firma-1", "motivo": "Prezzo", "modulo_origine": "preventivi",
                                       "riferimento_id": str(v.id)})
    assert service.get_preventivo(sessione, preventivo.id).stato == StatoPreventivo.RIFIUTATO
    assert _eventi(pubblicati, events.PREVENTIVO_RIFIUTATO)[0]["motivo"] == "Prezzo"


def test_accettazione_con_email_del_cliente(sessione, preventivo, cliente, messaggi, firma):
    v = firma_gia_aperta(sessione, service.invia(sessione, preventivo.versione_corrente_id, INVIO_WHATSAPP))
    email = anagrafiche.registra_contatto(sessione, NuovoContatto(
        canale=Canale.EMAIL, direzione=Direzione.ENTRATA, data_ora=v.bloccata_il, soggetto_id=cliente["id"],
        oggetto="Accetto", testo="Accetto il preventivo",
    ))
    v = service.registra_accettazione(
        sessione, v.id, DatiAccettazione(metodo=MetodoFirma.EMAIL_CLIENTE, contatto_id=email.id)
    )
    assert v.stato == StatoVersione.FIRMATA
    # La richiesta di firma con codice ancora aperta viene chiusa.
    assert {f.stato for f in v.firme} == {StatoFirma.FIRMATA, StatoFirma.ANNULLATA}
    assert service.get_versione_firmata(sessione, preventivo.id).metodo_accettazione == MetodoFirma.EMAIL_CLIENTE


def test_accettazione_pdf_firmato_serve_il_file(sessione, preventivo, messaggi):
    v = service.invia(sessione, preventivo.versione_corrente_id, INVIO_EMAIL)
    with pytest.raises(service.ErrorePreventivi):
        service.registra_accettazione(sessione, v.id, DatiAccettazione(metodo=MetodoFirma.PDF_FIRMATO_CLIENTE))
    v = service.registra_accettazione(
        sessione, v.id, DatiAccettazione(metodo=MetodoFirma.PDF_FIRMATO_CLIENTE), b"%PDF-1.4 finto", "firmato.pdf"
    )
    firmata = next(f for f in v.firme if f.stato == StatoFirma.FIRMATA)
    assert firmata.documento_id and firmata.documento_id != v.documento_id  # l'originale resta


def test_accettazione_versione_superata_chiede_conferma(sessione, preventivo, messaggi):
    vecchia = service.invia(sessione, preventivo.versione_corrente_id, INVIO_EMAIL)
    service.nuova_versione(sessione, preventivo.id)
    dati = DatiAccettazione(metodo=MetodoFirma.PDF_FIRMATO_CLIENTE)
    with pytest.raises(service.ConfermaNecessaria):
        service.registra_accettazione(sessione, vecchia.id, dati, b"%PDF finto", "firmato.pdf")
    dati.conferma_fuori_validita = True
    service.registra_accettazione(sessione, vecchia.id, dati, b"%PDF finto", "firmato.pdf")
    p = service.get_preventivo(sessione, preventivo.id)
    assert p.stato == StatoPreventivo.FIRMATO and p.versione_corrente_id == vecchia.id


def test_variante_da_preventivo_firmato(sessione, preventivo, messaggi):
    v = service.invia(sessione, preventivo.versione_corrente_id, INVIO_EMAIL)
    with pytest.raises(service.ErrorePreventivi):
        service.nuova_variante(sessione, preventivo.id)
    service.registra_accettazione(
        sessione, v.id, DatiAccettazione(metodo=MetodoFirma.PDF_FIRMATO_CLIENTE), b"%PDF finto", "firmato.pdf"
    )
    variante = service.nuova_variante(sessione, preventivo.id)
    assert variante.variante_di_id == preventivo.id
    assert service.get_preventivo(sessione, preventivo.id).varianti == [variante.id]


def test_messaggio_aggiornato(sessione, preventivo, messaggi):
    v = service.invia(sessione, preventivo.versione_corrente_id, INVIO_EMAIL)
    service.messaggio_aggiornato(sessione, {"modulo_origine": "preventivi", "riferimento_id": str(v.invii[0].id),
                                            "stato": "errore", "errore": "Casella piena"})
    invio = service.get_versione(sessione, v.id).invii[0]
    assert invio.stato == "errore" and invio.errore == "Casella piena"


def test_ascoltatori_e_lavoro_registrati():
    assert ascoltatori.firma_completata in core._ascoltatori[core_events.FIRMA_COMPLETATA]
    assert ascoltatori.firma_rifiutata in core._ascoltatori[core_events.FIRMA_RIFIUTATA]
    assert ascoltatori.messaggio_aggiornato in core._ascoltatori[core_events.MESSAGGIO_AGGIORNATO]
    assert core._lavori["preventivi.scadenze"] == ("02:00", ascoltatori.controlla_scadenze)


# ---------- Scadenze e promemoria ----------


def _valida_fino(sessione, versione_id, giorni):
    v = sessione.get(Versione, versione_id)
    v.pre_ver_valida_fino = service._oggi() + timedelta(days=giorni)
    sessione.flush()


def test_promemoria_3_giorni_prima(sessione, preventivo, messaggi):
    v = service.invia(sessione, preventivo.versione_corrente_id, INVIO_EMAIL)
    _valida_fino(sessione, v.id, 3)
    service.controlla_scadenze(sessione)
    service.controlla_scadenze(sessione)  # ripetibile senza doppioni
    promemoria = [m for m in messaggi.inviati if m.chiave_idempotenza.startswith("promemoria:")]
    assert len(promemoria) == 1 and promemoria[0].destinatario == "cliente@esempio.test"
    assert service.get_versione(sessione, v.id).promemoria_inviato_il


def test_scadenza(sessione, pubblicati, preventivo, messaggi, firma):
    v = firma_gia_aperta(sessione, service.invia(sessione, preventivo.versione_corrente_id, INVIO_WHATSAPP))
    _valida_fino(sessione, v.id, -1)
    service.controlla_scadenze(sessione)
    v = service.get_versione(sessione, v.id)
    assert v.stato == StatoVersione.SCADUTA and v.firme[0].stato == StatoFirma.SCADUTA
    assert service.get_preventivo(sessione, preventivo.id).stato == StatoPreventivo.SCADUTO
    assert _eventi(pubblicati, events.PREVENTIVO_SCADUTO)


def test_preventivo_eliminato_sparisce_dagli_elenchi(sessione, preventivo):
    from app.modules.preventivi.schemas import FiltriPreventivi, StatoPreventivo

    assert [p.id for p in service.cerca_preventivi(sessione)] == [preventivo.id]
    service.archivia_preventivo(sessione, preventivo.id)
    assert service.cerca_preventivi(sessione) == []
    assert service.elenca_preventivi_soggetto(sessione, preventivo.soggetto_id) == []
    eliminati = service.cerca_preventivi(sessione, FiltriPreventivi(stato=StatoPreventivo.ARCHIVIATO))
    assert [p.id for p in eliminati] == [preventivo.id]  # resta nel database
    assert service.get_preventivo(sessione, preventivo.id).stato == StatoPreventivo.ARCHIVIATO
