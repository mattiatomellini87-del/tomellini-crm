"""Numero scritto a mano e archivio separato da "Elimina" (specifica 04, decisioni del 10/12/2026)."""

import pytest
from app.modules.preventivi import service
from app.modules.preventivi.models import Preventivo
from app.modules.preventivi.schemas import (
    FiltriPreventivi,
    ModificaPreventivo,
    ModificaVersione,
    NuovoPreventivo,
    StatoPreventivo,
)


def test_numero_manuale_alla_creazione_e_unico(sessione, cliente):
    p = service.crea_preventivo(sessione, NuovoPreventivo(soggetto_id=cliente["id"], numero="  TC-123 "))
    assert p.numero == "TC-123"
    with pytest.raises(service.ErrorePreventivi, match="già usato"):
        service.crea_preventivo(sessione, NuovoPreventivo(soggetto_id=cliente["id"], numero="tc-123"))
    automatico = service.crea_preventivo(sessione, NuovoPreventivo(soggetto_id=cliente["id"]))
    assert "/" in automatico.numero  # vuoto: anno/progressivo


def test_numero_si_cambia_solo_in_bozza(sessione, cliente, preventivo):
    altro = service.crea_preventivo(sessione, NuovoPreventivo(soggetto_id=cliente["id"], numero="A-1"))
    with pytest.raises(service.ErrorePreventivi, match="già usato"):
        service.modifica_preventivo(sessione, preventivo.id, ModificaPreventivo(numero="A-1"))
    p = service.modifica_preventivo(sessione, preventivo.id, ModificaPreventivo(numero="B-7"))
    assert p.numero == "B-7"
    assert service.modifica_preventivo(sessione, altro.id, ModificaPreventivo(numero="")).numero == "A-1"  # vuoto: resta
    sessione.get(Preventivo, preventivo.id).pre_pre_stato = StatoPreventivo.INVIATO.value
    with pytest.raises(service.ErrorePreventivi, match="solo finché"):
        service.modifica_preventivo(sessione, preventivo.id, ModificaPreventivo(numero="B-8"))


def test_archivio_separato_da_elimina(sessione, preventivo):
    sessione.get(Preventivo, preventivo.id).pre_pre_stato = StatoPreventivo.FIRMATO.value
    p = service.metti_in_archivio(sessione, preventivo.id)
    assert p.archiviato_il is not None and p.stato == StatoPreventivo.FIRMATO  # tiene il suo stato
    assert service.cerca_preventivi(sessione) == []
    assert [x.id for x in service.cerca_preventivi(sessione, FiltriPreventivi(archiviati=True))] == [preventivo.id]
    assert [x.id for x in service.elenca_preventivi_soggetto(sessione, preventivo.soggetto_id)] == [preventivo.id]
    with pytest.raises(service.ErrorePreventivi, match="già in archivio"):
        service.metti_in_archivio(sessione, preventivo.id)
    p = service.ripristina_da_archivio(sessione, preventivo.id)
    assert p.archiviato_il is None and [x.id for x in service.cerca_preventivi(sessione)] == [preventivo.id]


def test_in_archivio_non_si_modifica(sessione, preventivo):
    service.metti_in_archivio(sessione, preventivo.id)
    with pytest.raises(service.ErrorePreventivi, match="ripristinalo"):
        service.modifica_versione(sessione, preventivo.versione_corrente_id, ModificaVersione(condizioni="x"))
    service.ripristina_da_archivio(sessione, preventivo.id)
    service.modifica_versione(sessione, preventivo.versione_corrente_id, ModificaVersione(condizioni="x"))


def test_eliminato_non_va_in_archivio(sessione, preventivo):
    service.archivia_preventivo(sessione, preventivo.id)
    with pytest.raises(service.ErrorePreventivi, match="eliminato"):
        service.metti_in_archivio(sessione, preventivo.id)
