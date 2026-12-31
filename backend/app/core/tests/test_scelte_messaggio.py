import pytest
from pydantic import ValidationError

from app.core.schemas import CanaleMessaggio, RichiestaMessaggio, SceltaMessaggio


def _richiesta(**campi):
    return RichiestaMessaggio(canale=CanaleMessaggio.WHATSAPP, destinatario="+390450000000", modulo_origine="prova", **campi)


def test_scelte_facoltative_e_valide():
    assert _richiesta().scelte == [] and _richiesta().scelte_pulsante is None
    r = _richiesta(scelte=[SceltaMessaggio(titolo="Sì, chiamatemi"), {"titolo": "Più avanti", "descrizione": "Fra un mese", "id": "dopo"}])
    assert r.scelte[0].id is None and r.scelte[1].id == "dopo"


@pytest.mark.parametrize(
    "campi",
    [
        {"scelte": [{"titolo": "x" * 25}]},
        {"scelte": [{"titolo": ""}]},
        {"scelte": [{"titolo": "ok", "descrizione": "x" * 73}]},
        {"scelte": [{"titolo": f"s{i}"} for i in range(11)]},
        {"scelte_pulsante": "x" * 21},
    ],
)
def test_limiti_delle_scelte(campi):
    with pytest.raises(ValidationError):
        _richiesta(**campi)
