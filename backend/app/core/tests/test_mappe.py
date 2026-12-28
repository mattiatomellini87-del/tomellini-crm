from decimal import Decimal

import pytest

from app.core import service
from app.core.schemas import ErroreMappe, PosizioneTrovata, PrecisionePosizione
from app.core.service import ServizioNonDisponibile


class MappeFinte:
    def trova_posizione(self, via, cap, comune, provincia=None, nazione=None):
        if not via or not comune:
            return None
        if comune == "Irraggiungibile":
            raise ErroreMappe("servizio non disponibile")
        return PosizioneTrovata(lat=Decimal("45.438400"), lng=Decimal("10.991600"), precisione=PrecisionePosizione.CIVICO)


def test_mappe_registrate_e_non():
    service._servizi.pop("mappe", None)
    with pytest.raises(ServizioNonDisponibile):
        service.mappe()

    service.registra_mappe(MappeFinte())
    trovata = service.mappe().trova_posizione("Via Roma 1", "37121", "Verona", "VR", "IT")
    assert trovata.precisione == PrecisionePosizione.CIVICO
    assert trovata.lat == Decimal("45.438400")
    assert service.mappe().trova_posizione(None, None, "Verona") is None
    with pytest.raises(ErroreMappe) as errore:
        service.mappe().trova_posizione("Via Roma 1", None, "Irraggiungibile")
    assert errore.value.da_riprovare


def test_posizione_con_sei_decimali():
    with pytest.raises(ValueError):
        PosizioneTrovata(lat=Decimal("45.1234567"), lng=Decimal("10"), precisione="civico")
    assert ErroreMappe("chiave errata", da_riprovare=False).da_riprovare is False
