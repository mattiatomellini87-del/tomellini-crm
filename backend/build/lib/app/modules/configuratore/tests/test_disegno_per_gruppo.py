"""Disegno della finestra solo per i gruppi dei serramenti (specifica 03, Allegato S, S.1)."""

from app.modules.configuratore import service
from app.modules.configuratore.schemas import Anta
from app.modules.configuratore.tests.test_aperture_disegno import _tom


def _prodotto(sessione, codice_esterno):
    return next(x for x in service.elenca_prodotti(sessione) if x.codice_esterno == codice_esterno)


def test_con_disegno_solo_serramenti(sessione, dati):
    assert service.ha_disegno_finestra("TOM_SERRAMENTI_PVC")
    assert service.ha_disegno_finestra("SERRAMENTI_ALLUMINIO")  # prodotti CRM (C77K, D77)
    assert not service.ha_disegno_finestra("TOM_PERSIANE_NEW")  # la persiana ha il suo disegno (Allegato AB)
    assert not service.ha_disegno_finestra(None)
    assert _prodotto(sessione, "SERR PVC P FIN 1 ANT").con_disegno
    assert not _prodotto(sessione, "AUTOM 1 ANTA SCORR").con_disegno
    assert service.get_prodotto(sessione, dati().prodotto_id).con_disegno


def test_accessorio_senza_disegno_ne_ante(sessione):
    # Le ante inviate per un articolo fuori dai serramenti si ignorano: niente controlli, niente disegno.
    d = _tom(sessione, "AUTOM 1 ANTA SCORR", 900, 2200, [Anta(apertura="scorrevole", traversi_mm=[5000])])
    esito = service.anteprima(sessione, d)
    assert esito.disegno_interno == "" and esito.disegno_esterno == ""
    assert not any("traverso" in p.messaggio or "verso" in p.messaggio for p in esito.validazione.problemi)
    c = service.salva_configurazione(sessione, d)
    assert c.ante == []
    assert service.disegno_configurazione(sessione, c.id, "interno") == ""


def test_serramento_tiene_il_disegno(sessione):
    d = _tom(sessione, "SERR PVC P FIN 1 ANT", 900, 2200, [Anta(apertura="battente", lato="sinistra")])
    c = service.salva_configurazione(sessione, d)
    assert len(c.ante) == 1
    assert service.disegno_configurazione(sessione, c.id, "interno").startswith("<svg")
