"""Prova del percorso completo con il vero codice di Commesse:
anagrafica → preventivo firmato → commessa → cantiere → ore e scontrino → costi in commessa.

Preventivi non ha ancora il codice: la firma arriva con lo stesso evento che pubblicherà (specifica 04).
Il test si salta finché il codice di Commesse non è nel repository. Solo dati finti.
"""

import uuid
from datetime import date
from decimal import Decimal

import pytest

commesse = pytest.importorskip("app.modules.commesse.service")

from app.core import service as core  # noqa: E402
from app.core.db import nuova_sessione  # noqa: E402
from app.core.schemas import Ruolo  # noqa: E402
from app.modules.anagrafiche import service as anagrafiche  # noqa: E402
from app.modules.anagrafiche.schemas import DatiIndirizzo, DatiSoggetto, RuoloSoggetto, TipoIndirizzo, TipoSoggetto  # noqa: E402
from app.modules.cantieri import service  # noqa: E402
from app.modules.cantieri.schemas import (  # noqa: E402
    ConfermaPresenza,
    DatiCantiere,
    ModificaCantiere,
    PresenzaDaApp,
    StatoCantiere,
    StatoScontrino,
)

from .conftest import FOTO_JPEG, lettura_buona, nuovo_utente  # noqa: E402


def _passo(funzione):
    """Ogni passo in una transazione propria, come nel programma vero; poi si consegnano gli eventi."""
    s = nuova_sessione()
    try:
        risultato = funzione(s)
        s.commit()
        while core.eventi.elabora(s):
            s.commit()
        s.commit()
        return risultato
    finally:
        s.close()


def test_percorso_anagrafica_commessa_cantiere_ore_scontrino(modello):
    import app.modules.commesse.events  # noqa: F401  (iscrive Commesse agli eventi, come fa l'app)

    ufficio = nuovo_utente(Ruolo.UFFICIO, "ufficio@esempio.test")
    ragazzo = nuovo_utente(Ruolo.CANTIERE, "ragazzo@esempio.test")

    # 1. Anagrafica del cliente.
    cliente = _passo(lambda s: anagrafiche.crea_soggetto(
        s, DatiSoggetto(tipo=TipoSoggetto.PRIVATO, ruoli=[RuoloSoggetto.CLIENTE], nome="Lucia", cognome="Finta")
    ))
    _passo(lambda s: anagrafiche.aggiungi_indirizzo(
        s, cliente.id, DatiIndirizzo(tipo=TipoIndirizzo.RESIDENZA, via="Via Finta 1", cap="37100", comune="Verona")
    ))

    # 2. Preventivo firmato → nasce la commessa (in Commesse).
    _passo(lambda s: core.eventi.pubblica(s, "preventivi.preventivo_firmato", {
        "pre_pre_id": uuid.uuid4(), "pre_ver_id": uuid.uuid4(), "ana_sog_id": cliente.id,
        "metodo": "firma_otp", "totale_imponibile": "10000.00", "totale": "12200.00", "titolo": "Pergola",
    }))
    (commessa,) = _passo(lambda s: commesse.elenco_commesse_aperte(s))
    assert _passo(lambda s: service.commesse_senza_cantiere(s)) == []

    # 3. Il cantiere si apre da solo con la commessa (28/12/2026): nome e cliente dalla commessa.
    cantiere = _passo(lambda s: service.cantiere_di_commessa(s, commessa.id))
    assert cantiere.ana_sog_id == cliente.id
    assert cantiere.nome == "Pergola"
    assert (cantiere.via, cantiere.comune) == ("Via Finta 1", "Verona")
    assert cantiere.stato == StatoCantiere.PIANIFICATO
    _passo(lambda s: service.apri_cantiere_di_commessa(s, commessa.id))  # ripetuto: nessun doppione
    _passo(lambda s: service.modifica_cantiere(s, cantiere.id, ModificaCantiere(lat=Decimal("45.4"), lng=Decimal("10.9")), ufficio))
    _passo(lambda s: service.cambia_stato_cantiere(s, cantiere.id, StatoCantiere.APERTO, ufficio))
    with pytest.raises(service.ErroreCantieri, match="già un cantiere"):
        _passo(lambda s: service.crea_cantiere_da_commessa(s, commessa.id, DatiCantiere(nome="Doppio"), ufficio))
    with pytest.raises(service.ErroreCantieri, match="non è tra quelle aperte"):
        _passo(lambda s: service.crea_cantiere_da_commessa(s, uuid.uuid4(), DatiCantiere(nome="Inventata"), ufficio))

    # 4. Ore dall'app, confermate dall'ufficio.
    presenza = PresenzaDaApp(id=uuid.uuid4(), can_can_id=cantiere.id, data=date.today(), ore=Decimal("8"))
    _passo(lambda s: service.registra_presenza_da_app(s, presenza, ragazzo))
    _passo(lambda s: service.conferma_presenza(s, presenza.id, ConfermaPresenza(), ufficio))

    # 5. Scontrino da foto, letto in automatico.
    modello.risposta = lettura_buona()
    scontrino = _passo(lambda s: service.carica_scontrino(
        s, uuid.uuid4(), cantiere.id, FOTO_JPEG, "scontrino.jpg", "image/jpeg", ragazzo
    ))
    _passo(lambda s: None)  # un altro giro: l'evento dello scontrino confermato arriva a Commesse
    assert _passo(lambda s: service.get_scontrino(s, scontrino.id)).stato == StatoScontrino.CONFERMATO

    # 6. In commessa: 8 ore di cantiere a 30 €/h e lo scontrino all'imponibile.
    riepilogo = _passo(lambda s: commesse.riepilogo_economico(s, commessa.id))
    costi = {str(k): v for k, v in riepilogo.costi_per_categoria.items()}
    assert costi.get("ore_cantiere") == Decimal("240.00")
    assert costi.get("materiali") == Decimal("100.00")

    # 7. Una correzione delle ore arriva come differenza, senza doppioni.
    from app.modules.cantieri.schemas import CorrezioneOre

    _passo(lambda s: service.correggi_presenza(s, presenza.id, CorrezioneOre(ore=Decimal("6")), ufficio))
    riepilogo = _passo(lambda s: commesse.riepilogo_economico(s, commessa.id))
    assert {str(k): v for k, v in riepilogo.costi_per_categoria.items()}.get("ore_cantiere") == Decimal("180.00")
