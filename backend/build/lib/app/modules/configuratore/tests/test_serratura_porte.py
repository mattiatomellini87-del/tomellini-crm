"""Serratura di sicurezza a 3 punti già scelta nelle porte dei serramenti (specifica 03, Allegato V)."""

from decimal import Decimal

from app.modules.configuratore import service
from app.modules.configuratore.schemas import Anta
from app.modules.configuratore.tests.test_aperture_disegno import _tom

PORTA = "SERR ALL INGRESSO"


def _accessori(sessione, codice_esterno):
    p = next(x for x in service.elenca_prodotti(sessione) if x.codice_esterno == codice_esterno)
    return next(o for o in service.get_prodotto(sessione, p.id).opzioni if o.codice == "TOM_ACCES_FERR")


def test_tutte_le_porte_propongono_la_serratura(sessione):
    assert len(service.PORTE_SERRAMENTI) == 11
    for codice in service.PORTE_SERRAMENTI:
        acc = _accessori(sessione, codice)
        assert acc.valori_proposti == ["SERR_SIC_ALL_D77"]
        assert any(v.codice == "SERR_SIC_ALL_D77" for v in acc.valori)


def test_finestre_senza_serratura(sessione):
    assert _accessori(sessione, "SERR 1 ANTA DK PVC").valori_proposti == []


def test_serratura_prezzo_e_si_puo_togliere(sessione):
    ante = [Anta(apertura="battente", lato="sinistra")]
    con = _tom(sessione, PORTA, 1000, 2200, ante, {"TOM_ACCES_FERR": ["SERR_SIC_ALL_D77"]})
    esito = service.anteprima(sessione, con)
    assert "3 punti" in esito.descrizione
    senza = _tom(sessione, PORTA, 1000, 2200, ante, {"TOM_ACCES_FERR": []})
    assert service.anteprima(sessione, senza).prezzo.prezzo_totale == esito.prezzo.prezzo_totale - Decimal("150")
