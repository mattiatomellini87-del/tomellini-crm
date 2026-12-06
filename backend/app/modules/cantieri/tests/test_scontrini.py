"""Scontrini da foto con lettura automatica (specifica 06, punto 4.4). Modello IA finto."""

import uuid
from datetime import date, timedelta
from decimal import Decimal

import pytest

from app.core.schemas import ErroreModelloIA
from app.modules.anagrafiche import service as anagrafiche
from app.modules.anagrafiche.schemas import DatiSoggetto, RuoloSoggetto, TipoSoggetto
from app.modules.cantieri import events, service
from app.modules.cantieri.schemas import CorrezioneScontrino, EsitoLettura, StatoScontrino

from .conftest import FOTO_JPEG, crea_cantiere_aperto, crea_commessa, elabora_eventi, lettura_buona


def _carica(sessione, cantiere_id, utente_id, scontrino_id=None, nome="scontrino.jpg", mime="image/jpeg"):
    s = service.carica_scontrino(
        sessione, scontrino_id or uuid.uuid4(), cantiere_id, FOTO_JPEG, nome, mime, utente_id
    )
    sessione.commit()
    return s


def _letto(sessione, scontrino_id):
    elabora_eventi()
    sessione.expire_all()
    return service.get_scontrino(sessione, scontrino_id)


def test_lettura_sicura_si_conferma_da_sola(sessione, ufficio, ragazzo, modello, eventi_ricevuti):
    commessa = crea_commessa(sessione)
    c = crea_cantiere_aperto(sessione, ufficio, com_com_id=commessa)
    fornitore = anagrafiche.crea_soggetto(
        sessione,
        DatiSoggetto(tipo=TipoSoggetto.AZIENDA, ruoli=[RuoloSoggetto.FORNITORE], ragione_sociale="Ferramenta Di Prova Srl",
                     partita_iva="01234567890"),
    )
    modello.risposta = lettura_buona()
    s = _carica(sessione, c.id, ragazzo)
    assert s.stato == StatoScontrino.DA_LEGGERE and s.com_com_id == commessa  # la commessa si ricava dal cantiere

    s = _letto(sessione, s.id)
    assert s.stato == StatoScontrino.CONFERMATO and s.esito_lettura == EsitoLettura.SICURA
    assert s.confermato_da_cor_ute_id is None  # confermato in automatico
    assert s.fornitore_partita_iva == "01234567890" and s.fornitore_ana_sog_id == fornitore.id
    assert modello.chiamate[0]["tipo_mime"] == "image/jpeg"
    elabora_eventi()
    (evento,) = eventi_ricevuti[events.SCONTRINO_REGISTRATO]
    assert evento["imponibile"] == "100.00"  # in commessa va l'imponibile, senza IVA
    assert evento["com_com_id"] == str(commessa) and evento["categoria"] == "materiali"
    assert evento["cor_doc_id"] == str(s.cor_doc_id)


@pytest.mark.parametrize(
    "cambi, motivo",
    [
        ({"totale": "130.00"}, "non corrisponde al totale"),
        ({"iva": None}, "IVA mancante"),
        ({"affidabilita": "media"}, "poco affidabile"),
        ({"data": str(date.today() + timedelta(days=3))}, "futuro"),
        ({"data": str(date.today() - timedelta(days=90))}, "60 giorni"),
    ],
)
def test_lettura_dubbia_va_all_ufficio(sessione, ufficio, ragazzo, modello, eventi_ricevuti, cambi, motivo):
    c = crea_cantiere_aperto(sessione, ufficio)
    modello.risposta = lettura_buona(**cambi)
    s = _letto(sessione, _carica(sessione, c.id, ragazzo).id)
    assert s.stato == StatoScontrino.DA_CONTROLLARE and s.esito_lettura == EsitoLettura.DA_CONTROLLARE
    assert any(motivo in m for m in s.motivi_controllo), s.motivi_controllo
    elabora_eventi()
    assert events.SCONTRINO_REGISTRATO not in eventi_ricevuti


def test_doppione_va_all_ufficio(sessione, ufficio, ragazzo, modello):
    c = crea_cantiere_aperto(sessione, ufficio)
    modello.risposta = lettura_buona()
    primo = _letto(sessione, _carica(sessione, c.id, ragazzo).id)
    secondo = _letto(sessione, _carica(sessione, c.id, ragazzo).id)
    assert primo.stato == StatoScontrino.CONFERMATO
    assert secondo.stato == StatoScontrino.DA_CONTROLLARE
    assert any("doppione" in m for m in secondo.motivi_controllo)


def test_senza_modello_o_errore_si_compila_a_mano(sessione, ufficio, ragazzo, senza_modello, eventi_ricevuti):
    c = crea_cantiere_aperto(sessione, ufficio)
    s = _letto(sessione, _carica(sessione, c.id, ragazzo).id)
    assert s.stato == StatoScontrino.DA_CONTROLLARE and s.esito_lettura == EsitoLettura.NON_DISPONIBILE

    with pytest.raises(service.ErroreCantieri, match="compila"):
        service.conferma_scontrino(sessione, s.id, ufficio)
    service.correggi_scontrino(
        sessione, s.id,
        CorrezioneScontrino(data=date.today(), imponibile=Decimal("40"), iva=Decimal("8.8"), totale=Decimal("48.8"),
                            categoria="trasporti", descrizione="Gasolio"),
        ufficio,
    )
    s = service.conferma_scontrino(sessione, s.id, ufficio)
    assert s.stato == StatoScontrino.CONFERMATO and s.confermato_da_cor_ute_id == ufficio
    sessione.commit()
    elabora_eventi()
    (evento,) = eventi_ricevuti[events.SCONTRINO_REGISTRATO]
    assert evento["imponibile"] == "40.00" and evento["categoria"] == "trasporti"


def test_errore_del_modello(sessione, ufficio, ragazzo, modello):
    c = crea_cantiere_aperto(sessione, ufficio)
    modello.errore = ErroreModelloIA("risposta fuori schema")
    s = _letto(sessione, _carica(sessione, c.id, ragazzo).id)
    assert s.stato == StatoScontrino.DA_CONTROLLARE and s.esito_lettura == EsitoLettura.NON_RIUSCITA
    # Il servizio torna: l'ufficio rimette in coda la lettura.
    modello.errore = None
    modello.risposta = lettura_buona()
    service.rileggi_scontrino(sessione, s.id, ufficio)
    sessione.commit()
    assert _letto(sessione, s.id).stato == StatoScontrino.CONFERMATO


def test_correzione_e_scarto_di_uno_confermato(sessione, ufficio, ragazzo, modello, eventi_ricevuti):
    c = crea_cantiere_aperto(sessione, ufficio)
    modello.risposta = lettura_buona()
    s = _letto(sessione, _carica(sessione, c.id, ragazzo).id)
    service.correggi_scontrino(sessione, s.id, CorrezioneScontrino(imponibile=Decimal("90")), ufficio)
    service.correggi_scontrino(sessione, s.id, CorrezioneScontrino(categoria="noleggi"), ufficio)
    service.scarta_scontrino(sessione, s.id, "doppio", ufficio)
    sessione.commit()
    elabora_eventi()
    importi = [(e["imponibile"], e["categoria"]) for e in eventi_ricevuti[events.SCONTRINO_REGISTRATO]]
    assert importi == [
        ("100.00", "materiali"),   # conferma automatica
        ("-10.00", "materiali"),   # differenza di imponibile
        ("-90.00", "materiali"),   # cambia la categoria: storno...
        ("90.00", "noleggi"),      # ...e nuovo costo
        ("-90.00", "noleggi"),     # scartato: storno
    ]
    assert service.get_scontrino(sessione, s.id).stato == StatoScontrino.SCARTATO


def test_reinvio_e_formato(sessione, ufficio, ragazzo, modello):
    c = crea_cantiere_aperto(sessione, ufficio)
    scontrino_id = uuid.uuid4()
    a = _carica(sessione, c.id, ragazzo, scontrino_id)
    b = _carica(sessione, c.id, ragazzo, scontrino_id)  # stesso invio dopo un periodo senza rete
    assert a.cor_doc_id == b.cor_doc_id
    with pytest.raises(service.ErroreCantieri, match="JPEG"):
        service.carica_scontrino(sessione, uuid.uuid4(), c.id, FOTO_JPEG, "foto.heic", "image/heic", ragazzo)
