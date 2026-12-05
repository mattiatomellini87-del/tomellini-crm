"""Prova del percorso completo: anagrafica → preventivo firmato → commessa → ore in cantiere → chiusura.

Il cliente si crea con il vero codice di Anagrafiche. Preventivi e Cantieri non hanno ancora il codice:
la firma e le ore arrivano con gli stessi eventi che quei moduli pubblicheranno (specifiche 04 e 06),
consegnati dal vero motore degli eventi del Core. Solo dati finti.
"""

import uuid
from datetime import UTC, datetime
from decimal import Decimal

from app.core import service as core
from app.core.db import nuova_sessione
from app.modules.anagrafiche import service as anagrafiche
from app.modules.anagrafiche.schemas import (
    Canale,
    DatiRecapito,
    DatiSoggetto,
    Direzione,
    NuovoContatto,
    TipoRecapito,
    TipoSoggetto,
)
from app.modules.commesse import ascoltatori, service
from app.modules.commesse.schemas import CategoriaCosto, NuovaMancanza, StatoCommessa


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


def test_percorso_anagrafica_commessa_ore_cantiere():
    # 1. Anagrafica: nuovo cliente con cellulare.
    cliente = _passo(
        lambda s: anagrafiche.crea_soggetto(s, DatiSoggetto(tipo=TipoSoggetto.PRIVATO, nome="Lucia", cognome="Finta"))
    )
    _passo(
        lambda s: anagrafiche.aggiungi_recapito(
            s, cliente.id, DatiRecapito(tipo=TipoRecapito.CELLULARE, valore="333 000 0001", whatsapp=True)
        )
    )

    # 2. Preventivo firmato (evento di Preventivi): nasce la commessa.
    preventivo_id, versione_id = uuid.uuid4(), uuid.uuid4()
    firma = {
        "pre_pre_id": preventivo_id,
        "pre_ver_id": versione_id,
        "ana_sog_id": cliente.id,
        "age_age_id": None,
        "variante_di_pre_pre_id": None,
        "metodo": "codice_whatsapp",
        "totale_imponibile": "8000.00",
        "totale": "8800.00",
        "cor_doc_id": None,
    }
    _passo(lambda s: core.eventi.pubblica(s, ascoltatori.PREVENTIVO_FIRMATO, firma))
    _passo(lambda s: core.eventi.pubblica(s, ascoltatori.PREVENTIVO_FIRMATO, firma))  # evento ripetuto
    commesse = _passo(lambda s: service.cerca_commesse(s))
    assert len(commesse) == 1
    commessa = commesse[0]
    assert (commessa.cliente_id, commessa.preventivo_id, commessa.stato) == (cliente.id, preventivo_id, StatoCommessa.APERTA)
    assert commessa.titolo == "Lavoro per Lucia Finta"
    assert commessa.id in {c.id for c in _passo(service.elenco_commesse_aperte)}

    # 3. Ore in cantiere confermate (eventi di Cantieri), con un evento ripetuto e una correzione.
    def ore(id_evento, giorno, quante):
        return {
            "id_evento": id_evento,
            "com_com_id": commessa.id,
            "can_can_id": uuid.uuid4(),
            "can_prs_id": uuid.uuid4(),
            "data": f"2026-12-{giorno:02d}",
            "ore": quante,
            "cor_ute_id": uuid.uuid4(),
        }

    for dati in (ore("e1", 7, "8"), ore("e1", 7, "8"), ore("e2", 8, "7.5"), ore("e3", 8, "-1.5")):
        _passo(lambda s, d=dati: core.eventi.pubblica(s, ascoltatori.ORE_REGISTRATE, d))

    r = _passo(lambda s: service.riepilogo_economico(s, commessa.id))
    assert r.ore_per_categoria[CategoriaCosto.ORE_CANTIERE] == Decimal("14.0")  # 8 + 7,5 - 1,5
    assert r.costi_per_categoria[CategoriaCosto.ORE_CANTIERE] == Decimal("490.00")  # 14 h × 35 €
    assert (r.ricavi_totali, r.margine) == (Decimal("8000.00"), Decimal("7510.00"))

    # 4. Il cliente chiama: manca una cosa. La commessa passa a "da finire", poi si chiude.
    telefonata = _passo(
        lambda s: anagrafiche.registra_contatto(
            s,
            NuovoContatto(
                canale=Canale.TELEFONO,
                direzione=Direzione.ENTRATA,
                data_ora=datetime.now(UTC),
                mittente="+393330000001",
                testo="Manca il coprifilo in camera",
            ),
        )
    )
    assert telefonata.soggetto_id == cliente.id  # riconosciuto dal numero
    m = _passo(
        lambda s: service.aggiungi_mancanza(s, commessa.id, NuovaMancanza(descrizione="Coprifilo camera", contatto_id=telefonata.id))
    )
    assert _passo(lambda s: service.get_commessa(s, commessa.id)).stato == StatoCommessa.DA_FINIRE
    _passo(lambda s: service.segna_mancanza_fatta(s, m.id))
    chiusa = _passo(lambda s: service.chiudi_commessa(s, commessa.id))
    assert chiusa.stato == StatoCommessa.CHIUSA

    # Nessun evento rimasto in errore lungo il percorso.
    s = nuova_sessione()
    try:
        from sqlalchemy import text

        errori = list(s.execute(text("SELECT cor_eve_nome, cor_eve_errore FROM core.eventi WHERE cor_eve_stato <> 'elaborato'")))
    finally:
        s.close()
    assert errori == []
