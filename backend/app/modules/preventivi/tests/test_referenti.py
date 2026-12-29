"""Referenti del cliente nel preventivo (specifica 04, §4.2-duodecies)."""

import uuid

import pytest

from app.modules.anagrafiche import service as anagrafiche
from app.modules.anagrafiche.schemas import DatiRecapito, DatiReferente, TipoRecapito
from app.modules.preventivi import pdf, repository, service
from app.modules.preventivi.schemas import (
    CanaleInvio,
    DatiReferentePreventivo,
    Destinatario,
    ModificaPreventivo,
    ReferenteLavoro,
    RichiestaInvio,
)
from app.modules.preventivi.service import ErrorePreventivi

LUCA = DatiReferentePreventivo(
    nome="Luca", cognome="Finto", ruolo="Capocantiere", telefono="333 0000002", email="Luca@Esempio.test"
)


def _snapshot(sessione, preventivo_id):
    return service._snapshot_cliente(sessione, repository.preventivo(sessione, preventivo_id))


def _scegli(sessione, preventivo, *ids):
    return service.modifica_preventivo(sessione, preventivo.id, ModificaPreventivo(referenti_id=list(ids)))


def _invia(sessione, preventivo):
    service.invia(
        sessione, preventivo.versione_corrente_id, RichiestaInvio(destinatari=[Destinatario(canale=CanaleInvio.A_MANO)])
    )


def test_nuovo_referente_nella_scheda_del_cliente(sessione, preventivo, cliente):
    r = service.salva_referente(sessione, preventivo.id, LUCA)
    assert (r.telefono, r.email) == ("+393330000002", "luca@esempio.test")
    scheda = anagrafiche.get_soggetto(sessione, cliente["id"])
    assert r.id in {x.id for x in scheda.referenti}
    assert {x.tipo for x in scheda.recapiti if x.referente_id == r.id} == {TipoRecapito.CELLULARE, TipoRecapito.EMAIL}
    # Aggiungerlo non lo sceglie.
    assert service.get_preventivo(sessione, preventivo.id).referenti_id == [cliente["referente_id"]]


def test_piu_referenti_in_ordine(sessione, preventivo, cliente):
    luca = service.salva_referente(sessione, preventivo.id, LUCA)
    p = _scegli(sessione, preventivo, luca.id, cliente["referente_id"], luca.id)
    assert p.referenti_id == [luca.id, cliente["referente_id"]] and p.referente_id == luca.id
    p = _scegli(sessione, preventivo)
    assert p.referenti_id == [] and p.referente_id is None


def test_altre_modifiche_non_toccano_i_referenti(sessione, preventivo, cliente):
    luca = service.salva_referente(sessione, preventivo.id, LUCA)
    _scegli(sessione, preventivo, cliente["referente_id"], luca.id)
    p = service.modifica_preventivo(sessione, preventivo.id, ModificaPreventivo(oggetto="Altro oggetto"))
    assert p.referenti_id == [cliente["referente_id"], luca.id]


def test_preventivo_di_prima_tiene_il_suo_referente(sessione, preventivo, cliente):
    repository.preventivo(sessione, preventivo.id).pre_pre_referenti = None
    sessione.flush()
    assert service.get_preventivo(sessione, preventivo.id).referenti_id == [cliente["referente_id"]]
    assert [r["nome"] for r in _snapshot(sessione, preventivo.id)["referenti"]] == ["Anna Prova"]


def test_correzione_tiene_note_e_altri_dati(sessione, preventivo, cliente):
    r = anagrafiche.aggiungi_referente(sessione, cliente["id"], DatiReferente(nome="Sara", note="chiamare di mattina"))
    anagrafiche.aggiungi_recapito(
        sessione, cliente["id"],
        DatiRecapito(tipo=TipoRecapito.CELLULARE, valore="3330000003", referente_id=r.id, whatsapp=True, principale=True),
    )
    nuovo = service.salva_referente(
        sessione, preventivo.id, DatiReferentePreventivo(nome="Sara", cognome="Campione", telefono="3330000004"), r.id
    )
    assert nuovo.id == r.id and nuovo.telefono == "+393330000004"
    scheda = anagrafiche.get_soggetto(sessione, cliente["id"])
    assert next(x for x in scheda.referenti if x.id == r.id).note == "chiamare di mattina"
    [recapito] = [x for x in scheda.recapiti if x.referente_id == r.id]
    assert recapito.whatsapp and recapito.principale
    with pytest.raises(ErrorePreventivi, match="non svuotare"):
        service.salva_referente(sessione, preventivo.id, DatiReferentePreventivo(nome="Sara"), r.id)


@pytest.mark.parametrize("dati, errore", [
    ({"ruolo": "Geometra"}, "nome o il cognome"),
    ({"nome": "Luca", "telefono": "abc"}, "telefono non valido"),
    ({"nome": "Luca", "email": "senza-chiocciola"}, "email non valido"),
])
def test_dati_sbagliati(sessione, preventivo, dati, errore):
    with pytest.raises(ErrorePreventivi, match=errore):
        service.salva_referente(sessione, preventivo.id, DatiReferentePreventivo(**dati))


def test_referente_di_un_altro_cliente(sessione, preventivo):
    with pytest.raises(ErrorePreventivi, match="non appartiene"):
        _scegli(sessione, preventivo, uuid.uuid4())
    with pytest.raises(ErrorePreventivi, match="non appartiene"):
        service.salva_referente(sessione, preventivo.id, LUCA, uuid.uuid4())


def test_solo_in_bozza_e_copia_nella_versione(sessione, preventivo, cliente):
    luca = service.salva_referente(sessione, preventivo.id, LUCA)
    _scegli(sessione, preventivo, luca.id)
    _invia(sessione, preventivo)
    with pytest.raises(ErrorePreventivi, match="in bozza"):
        _scegli(sessione, preventivo, cliente["referente_id"])
    with pytest.raises(ErrorePreventivi, match="in bozza"):
        service.salva_referente(sessione, preventivo.id, LUCA)
    anagrafiche.modifica_referente(sessione, luca.id, DatiReferente(nome="Cambiato"))
    copia = service.get_versione(sessione, preventivo.versione_corrente_id).cliente_snapshot
    assert copia["referenti"] == [
        {"nome": "Luca Finto", "ruolo": "Capocantiere", "telefono": "+393330000002", "email": "luca@esempio.test"}
    ]
    # La nuova versione riapre la scelta.
    service.nuova_versione(sessione, preventivo.id)
    assert _scegli(sessione, preventivo, luca.id, cliente["referente_id"]).referenti_id[1] == cliente["referente_id"]


def test_recapiti_del_cliente_separati_da_quelli_dei_referenti(sessione, preventivo, cliente):
    luca = service.salva_referente(sessione, preventivo.id, LUCA)
    _scegli(sessione, preventivo, luca.id)
    assert _snapshot(sessione, preventivo.id)["telefono"] is None
    anagrafiche.aggiungi_recapito(sessione, cliente["id"], DatiRecapito(tipo=TipoRecapito.TELEFONO, valore="0450000000"))
    assert _snapshot(sessione, preventivo.id)["telefono"] == "+390450000000"


def test_righe_delle_stampe(sessione, preventivo):
    luca = service.salva_referente(sessione, preventivo.id, LUCA)
    _scegli(sessione, preventivo, luca.id)
    referenti = _snapshot(sessione, preventivo.id)["referenti"]
    assert pdf.righe_referenti(referenti) == [
        "<b>Referente</b>", "Luca Finto, Capocantiere", "+393330000002 · luca@esempio.test"
    ]
    assert pdf.righe_referenti([]) == []
    assert service.anteprima_pdf(sessione, preventivo.versione_corrente_id).startswith(b"%PDF")
    assert service.stampa_interna(sessione, preventivo.versione_corrente_id)[1].startswith(b"%PDF")


def test_i_tecnici_non_vedono_l_email():
    assert set(ReferenteLavoro.model_fields) == {"nome", "ruolo", "telefono"}
