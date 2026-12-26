"""Documenti e scheda lavoro per i tecnici (specifica 05, 4.5)."""

import uuid
from types import SimpleNamespace

import pytest

from app.modules.commesse import service
from app.modules.commesse.schemas import CategoriaDocumento as C
from app.modules.commesse.service import ErroreCommesse


def _carica(sessione, commessa, categoria):
    return service.carica_documento(sessione, commessa.id, b"x", f"{categoria.value}.pdf", categoria)


def test_documenti_per_tecnici(sessione, commessa):
    disegno = _carica(sessione, commessa, C.PROGETTO)
    verbale = _carica(sessione, commessa, C.VERBALE)
    fattura = _carica(sessione, commessa, C.FATTURA)
    assert [d.id for d in service.documenti_per_tecnici(sessione, commessa.id)] == [disegno.id]

    assert service.imposta_visibile_tecnici(sessione, verbale.id, True).visibile_tecnici
    assert {d.id for d in service.documenti_per_tecnici(sessione, commessa.id)} == {disegno.id, verbale.id}

    with pytest.raises(ErroreCommesse):
        service.imposta_visibile_tecnici(sessione, fattura.id, True)
    assert not service.imposta_visibile_tecnici(sessione, verbale.id, False).visibile_tecnici


def test_scheda_lavoro_con_varianti(sessione, firmato, commessa, monkeypatch):
    variante = firmato(variante_di_pre_pre_id=commessa.preventivo_id)
    service.crea_da_preventivo(sessione, variante)
    ver_variante = uuid.uuid4()
    monkeypatch.setattr(
        service.preventivi, "get_versione_firmata", lambda s, p: SimpleNamespace(id=ver_variante) if p == variante.pre_pre_id else None
    )
    monkeypatch.setattr(service.preventivi, "scheda_lavoro", lambda s, v: {"versione_id": v}, raising=False)
    monkeypatch.setattr(service.preventivi, "scheda_lavoro_pdf", lambda s, *v, indirizzo_cantiere=None: repr((v, indirizzo_cantiere)).encode(), raising=False)

    principale = service.get_commessa(sessione, commessa.id).versione_id
    assert service.schede_lavoro(sessione, commessa.id) == [{"versione_id": principale}, {"versione_id": ver_variante}]
    assert service.scheda_lavoro(sessione, commessa.id) == {"versione_id": principale}
    assert service.scheda_lavoro_pdf(sessione, commessa.id, indirizzo_cantiere="Via Prova 1") == repr(
        ((principale, ver_variante), "Via Prova 1")
    ).encode()


def test_foto_del_preventivo_collegate(sessione, firmato, monkeypatch):
    foto = service.documenti.salva(sessione, b"img", "commesse", "foto.jpg", None, None)
    preventivo = firmato()
    variante = firmato(variante_di_pre_pre_id=preventivo.pre_pre_id)
    monkeypatch.setattr(service.preventivi, "foto_preventivo", lambda s, p: [foto], raising=False)

    commessa = service.crea_da_preventivo(sessione, preventivo)
    service.crea_da_preventivo(sessione, variante)
    collegate = service.documenti_commessa(sessione, commessa.id, C.FOTO)
    assert [d.documento_id for d in collegate] == [foto]
