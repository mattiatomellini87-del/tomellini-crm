"""Lavoro pronto (specifica 05, 4.2)."""

import uuid

import pytest
from sqlalchemy import text

from app.core.db import motore
from app.modules.commesse import events, service
from app.modules.commesse.schemas import StatoCommessa
from app.modules.commesse.service import ErroreCommesse


def _eventi_pronta() -> list[dict]:
    with motore().connect() as conn:
        return [r[0] for r in conn.execute(
            text("SELECT cor_eve_dati FROM core.eventi WHERE cor_eve_nome = :n"), {"n": events.COMMESSA_PRONTA}
        )]


def test_segna_pronta(sessione, commessa):
    utente = uuid.uuid4()
    info = service.segna_pronta(sessione, commessa.id, utente)
    assert info.pronta_il and info.pronta_da == utente and info.stato == StatoCommessa.APERTA
    assert service.segna_pronta(sessione, commessa.id).pronta_il == info.pronta_il
    sessione.commit()
    dati = _eventi_pronta()
    assert len(dati) == 1 and dati[0]["com_com_id"] == str(commessa.id) and dati[0]["ana_sog_id"] == str(commessa.cliente_id)


def test_pronta_solo_se_aperta(sessione, commessa):
    service.chiudi_commessa(sessione, commessa.id)
    with pytest.raises(ErroreCommesse):
        service.segna_pronta(sessione, commessa.id)
