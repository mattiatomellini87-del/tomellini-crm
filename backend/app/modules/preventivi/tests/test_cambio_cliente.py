"""Cambio del cliente di un preventivo, solo in bozza (decisione 18/12/2026)."""

import pytest
from app.modules.anagrafiche import service as anagrafiche
from app.modules.anagrafiche.schemas import DatiReferente, DatiSoggetto, TipoSoggetto
from app.modules.preventivi import service
from app.modules.preventivi.schemas import (
    CanaleInvio,
    Destinatario,
    ModificaPreventivo,
    RichiestaInvio,
)
from app.modules.preventivi.service import ErrorePreventivi


@pytest.fixture
def altro_cliente(sessione):
    s = anagrafiche.crea_soggetto(sessione, DatiSoggetto(tipo=TipoSoggetto.PRIVATO, nome="Luca", cognome="Altro"))
    referente = anagrafiche.aggiungi_referente(sessione, s.id, DatiReferente(nome="Sara", cognome="Altro"))
    sessione.flush()
    return {"id": s.id, "referente_id": referente.id}


def test_cambio_cliente_in_bozza(sessione, preventivo, altro_cliente):
    p = service.modifica_preventivo(sessione, preventivo.id, ModificaPreventivo(soggetto_id=altro_cliente["id"]))
    assert p.soggetto_id == altro_cliente["id"]
    # Referente e indirizzo del cliente vecchio si svuotano; righe e oggetto restano.
    assert p.referente_id is None and p.indirizzo_id is None
    assert p.oggetto == "Serramenti di prova"
    assert len(service.get_versione(sessione, p.versione_corrente_id).righe) == 1


def test_cambio_cliente_con_referente_nuovo(sessione, preventivo, altro_cliente):
    p = service.modifica_preventivo(
        sessione, preventivo.id,
        ModificaPreventivo(soggetto_id=altro_cliente["id"], referente_id=altro_cliente["referente_id"]),
    )
    assert p.referente_id == altro_cliente["referente_id"]


def test_referente_del_cliente_vecchio_rifiutato(sessione, preventivo, cliente, altro_cliente):
    with pytest.raises(ErrorePreventivi, match="referente non appartiene"):
        service.modifica_preventivo(
            sessione, preventivo.id,
            ModificaPreventivo(soggetto_id=altro_cliente["id"], referente_id=cliente["referente_id"]),
        )


def test_cliente_non_si_cambia_dopo_l_invio(sessione, preventivo, altro_cliente):
    service.invia(sessione, preventivo.versione_corrente_id, RichiestaInvio(destinatari=[Destinatario(canale=CanaleInvio.A_MANO)]))
    with pytest.raises(ErrorePreventivi, match="solo finché il preventivo è in bozza"):
        service.modifica_preventivo(sessione, preventivo.id, ModificaPreventivo(soggetto_id=altro_cliente["id"]))
