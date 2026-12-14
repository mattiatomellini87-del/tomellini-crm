"""Salvataggio, versioni, blocco delle configurazioni in uso, validazione e esito dell'agente tecnico."""

import uuid
from decimal import Decimal

import pytest
from sqlalchemy import text

from app.modules.configuratore import service
from app.modules.configuratore.schemas import (
    EsitoTecnico,
    FiltriConfigurazioni,
    OrigineDistinta,
    RigaDistintaInfo,
    StatoConfigurazione,
)


def test_salva_crea_codice_e_righe(sessione, dati):
    c = service.salva_configurazione(sessione, dati(scelte={"APERTURA": ["ANTA_RIBALTA"]}))
    assert c.codice.startswith("CFG-") and c.versione == 1
    assert c.stato == StatoConfigurazione.BOZZA
    assert c.prezzo_unitario_listino == Decimal("1108.80")
    assert any(o.opzione == "Apertura" and o.valore == "Anta-ribalta" for o in c.opzioni)
    seconda = service.salva_configurazione(sessione, dati())
    assert int(seconda.codice[-6:]) == int(c.codice[-6:]) + 1
    eventi = sessione.execute(
        text("SELECT count(*) FROM core.eventi WHERE cor_eve_nome = 'configuratore.configurazione_salvata'")
    ).scalar()
    assert eventi == 2


def test_regola_bloccante_impedisce_il_salvataggio(sessione, dati):
    with pytest.raises(service.ErroreConfiguratore):
        service.salva_configurazione(sessione, dati(scelte={"TIPOLOGIA": ["FISSO"]}))


def test_modifica_bozza(sessione, dati):
    c = service.salva_configurazione(sessione, dati())
    m = service.salva_configurazione(sessione, dati(larghezza=1000), c.id)
    assert m.id == c.id and m.larghezza_mm == 1000
    assert len(m.opzioni) == len(c.opzioni)


def test_in_uso_non_si_modifica_si_fa_nuova_versione(sessione, dati):
    c = service.salva_configurazione(sessione, dati())
    usata = service.segna_in_uso(sessione, c.id)
    assert usata.stato == StatoConfigurazione.IN_USO and usata.in_uso_dal is not None
    assert service.segna_in_uso(sessione, c.id).stato == StatoConfigurazione.IN_USO  # ripetere non fa nulla
    with pytest.raises(service.ConfigurazioneBloccata):
        service.salva_configurazione(sessione, dati(larghezza=1000), c.id)

    nuova = service.nuova_versione(sessione, c.id)
    assert nuova.codice == c.codice and nuova.versione == 2 and nuova.precedente_id == c.id
    assert nuova.stato == StatoConfigurazione.BOZZA
    assert nuova.prezzo_unitario_listino == c.prezzo_unitario_listino
    # La vecchia resta in uso finché Preventivi non usa la nuova.
    assert service.get_configurazione(sessione, c.id).stato == StatoConfigurazione.IN_USO
    service.segna_in_uso(sessione, nuova.id)
    assert service.get_configurazione(sessione, c.id).stato == StatoConfigurazione.SOSTITUITA


def test_fuori_standard_serve_validazione(sessione, dati):
    c = service.salva_configurazione(sessione, dati(altezza=2600))
    assert c.esito_tecnico == EsitoTecnico.FUORI_STANDARD
    with pytest.raises(service.ErroreConfiguratore):
        service.segna_in_uso(sessione, c.id)
    utente = uuid.uuid4()
    v = service.valida_fuori_standard(sessione, c.id, "Verificato con AluK", utente)
    assert v.esito_tecnico == EsitoTecnico.VALIDATA_UFFICIO and v.validata_da == utente
    assert service.segna_in_uso(sessione, c.id).stato == StatoConfigurazione.IN_USO


def test_esito_agente_rifiuta_materiali_inventati(sessione, dati):
    c = service.salva_configurazione(sessione, dati())
    inventato = RigaDistintaInfo(
        materiale_id=uuid.uuid4(), codice="C77K-INVENTATO", descrizione="Profilo", quantita=Decimal(5),
        totale=Decimal(50), origine=OrigineDistinta.DISTINTA,
    )
    with pytest.raises(service.ErroreConfiguratore):
        service.registra_esito_tecnico(sessione, c.id, EsitoTecnico.OK, distinta=[inventato])

    stimata = RigaDistintaInfo(descrizione="Profili e accessori (stima)", quantita=Decimal(1),
                               totale=Decimal("320.50"), origine=OrigineDistinta.STIMA_IA)
    r = service.registra_esito_tecnico(
        sessione, c.id, EsitoTecnico.OK, distinta=[stimata], ore_officina=Decimal("3.5"),
        prezzo_consigliato=Decimal(990),
    )
    assert r.esito_tecnico == EsitoTecnico.OK and r.prezzo_consigliato == Decimal("990.00")
    # Il prezzo che passa al preventivo resta quello di listino.
    assert r.prezzo_unitario_listino == Decimal("1048.32")
    d = service.distinta_configurazione(sessione, c.id)
    assert d.costo_materia_prima == Decimal("320.50") and len(d.righe) == 1


def test_cerca(sessione, dati):
    c = service.salva_configurazione(sessione, dati())
    trovate = service.cerca_configurazioni(sessione, FiltriConfigurazioni(testo=c.codice))
    assert [x.id for x in trovate] == [c.id]
