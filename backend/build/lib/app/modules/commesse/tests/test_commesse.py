"""Nascita della commessa, stati e cose da finire (specifica 05, sezioni 4.1–4.3)."""

import uuid
from datetime import UTC, datetime
from decimal import Decimal

import pytest
from sqlalchemy import text

from app.core.service import documenti
from app.modules.anagrafiche import service as anagrafiche
from app.modules.anagrafiche.schemas import Canale, DatiSoggetto, Direzione, NuovoContatto, TipoSoggetto
from app.modules.commesse import events, service
from app.modules.commesse.schemas import (
    CategoriaDocumento,
    FiltriCommesse,
    ModificaCommessa,
    NuovaMancanza,
    StatoCommessa,
    StatoMancanza,
    TipoRicavo,
)


def _eventi(sessione, nome):
    q = text("SELECT cor_eve_dati FROM core.eventi WHERE cor_eve_nome = :n ORDER BY cor_eve_data_ora")
    return list(sessione.scalars(q, {"n": nome}))


def test_crea_da_preventivo(sessione, firmato, cliente):
    doc = documenti.salva(sessione, b"%PDF-1.4 finto", "preventivi", "preventivo-firmato.pdf")
    dati = firmato(cor_doc_id=doc)
    c = service.crea_da_preventivo(sessione, dati)

    assert c.numero == f"{service._oggi().year}/001"
    assert c.stato == StatoCommessa.APERTA
    assert c.titolo == "Lavoro per Cliente Finto Srl"
    assert c.importo_contratto == Decimal("10000.00")
    assert c.metodo_accettazione == "codice_whatsapp"

    scheda = service.dettaglio_commessa(sessione, c.id)
    assert [(r.tipo, r.importo) for r in scheda.ricavi] == [(TipoRicavo.CONTRATTO, Decimal("10000.00"))]
    assert [(d.categoria, d.documento_id) for d in scheda.documenti] == [(CategoriaDocumento.ACCETTAZIONE_CLIENTE, doc)]
    assert _eventi(sessione, events.COMMESSA_CREATA) == [
        {
            "com_com_id": str(c.id),
            "numero": c.numero,
            "pre_pre_id": str(dati.pre_pre_id),
            "pre_ver_id": str(dati.pre_ver_id),
            "ana_sog_id": str(cliente.id),
        }
    ]


def test_crea_da_preventivo_idempotente_e_numerazione(sessione, firmato):
    dati = firmato()
    a = service.crea_da_preventivo(sessione, dati)
    b = service.crea_da_preventivo(sessione, dati)
    assert a.id == b.id
    c = service.crea_da_preventivo(sessione, firmato())
    anno = service._oggi().year
    assert (a.numero, c.numero) == (f"{anno}/001", f"{anno}/002")
    assert len(_eventi(sessione, events.COMMESSA_CREATA)) == 2


def test_variante_aggiunge_ricavo_alla_commessa_esistente(sessione, firmato, commessa):
    variante = firmato(variante_di_pre_pre_id=commessa.preventivo_id, totale_imponibile=Decimal("1500"))
    risultato = service.crea_da_preventivo(sessione, variante)
    service.crea_da_preventivo(sessione, variante)  # di nuovo: nessun doppione

    assert risultato.id == commessa.id
    assert len(service.cerca_commesse(sessione)) == 1
    ricavi = service.dettaglio_commessa(sessione, commessa.id).ricavi
    assert sorted((r.tipo, r.importo) for r in ricavi) == [
        (TipoRicavo.CONTRATTO, Decimal("10000.00")),
        (TipoRicavo.VARIANTE, Decimal("1500.00")),
    ]
    # Variante di una variante: si risale alla stessa commessa.
    seconda = firmato(variante_di_pre_pre_id=variante.pre_pre_id, totale_imponibile=Decimal("200"))
    assert service.crea_da_preventivo(sessione, seconda).id == commessa.id
    assert service.riepilogo_economico(sessione, commessa.id).ricavi_varianti == Decimal("1700.00")


def test_variante_senza_commessa_originale(sessione, firmato):
    with pytest.raises(service.NonTrovato):
        service.crea_da_preventivo(sessione, firmato(variante_di_pre_pre_id=uuid.uuid4()))


def test_cose_da_finire_e_chiusura(sessione, commessa, cliente):
    telefonata = anagrafiche.registra_contatto(
        sessione,
        NuovoContatto(
            canale=Canale.TELEFONO,
            direzione=Direzione.ENTRATA,
            data_ora=datetime.now(UTC),
            soggetto_id=cliente.id,
            testo="Manca la maniglia della porta",
        ),
    )
    m = service.aggiungi_mancanza(
        sessione, commessa.id, NuovaMancanza(descrizione="Montare la maniglia", contatto_id=telefonata.id)
    )
    assert m.contatto_id == telefonata.id
    assert service.get_commessa(sessione, commessa.id).stato == StatoCommessa.DA_FINIRE

    with pytest.raises(service.ErroreCommesse, match="cose da finire"):
        service.chiudi_commessa(sessione, commessa.id)
    assert not service.dettaglio_commessa(sessione, commessa.id).proponi_chiusura

    fatta = service.segna_mancanza_fatta(sessione, m.id)
    assert fatta.stato == StatoMancanza.FATTA and fatta.fatta_il == service._oggi()
    assert service.dettaglio_commessa(sessione, commessa.id).proponi_chiusura

    chiusa = service.chiudi_commessa(sessione, commessa.id)
    assert chiusa.stato == StatoCommessa.CHIUSA and chiusa.data_chiusura == service._oggi()
    assert [e["dopo"] for e in _eventi(sessione, events.COMMESSA_STATO_CAMBIATO)] == ["da_finire", "chiusa"]
    assert _eventi(sessione, events.COMMESSA_CHIUSA)[0]["com_com_id"] == str(commessa.id)
    with pytest.raises(service.ErroreCommesse):
        service.aggiungi_mancanza(sessione, commessa.id, NuovaMancanza(descrizione="Altro"))


def test_mancanza_con_contatto_di_un_altro_cliente(sessione, commessa):
    altro = anagrafiche.crea_soggetto(sessione, DatiSoggetto(tipo=TipoSoggetto.PRIVATO, nome="Mario", cognome="Finto"))
    nota = anagrafiche.aggiungi_nota(sessione, altro.id, "Nota di un altro cliente")
    with pytest.raises(service.ErroreCommesse, match="non è del cliente"):
        service.aggiungi_mancanza(sessione, commessa.id, NuovaMancanza(descrizione="X", contatto_id=nota.id))


def test_archiviazione_e_modifica(sessione, commessa):
    m = service.modifica_commessa(sessione, commessa.id, ModificaCommessa(titolo="Serramenti villa", note="Piano terra"))
    assert (m.titolo, m.note) == ("Serramenti villa", "Piano terra")
    a = service.archivia_commessa(sessione, commessa.id)
    assert a.stato == StatoCommessa.ARCHIVIATA
    with pytest.raises(service.ErroreCommesse, match="archiviata"):
        service.modifica_commessa(sessione, commessa.id, ModificaCommessa(note="no"))
    assert service.elenco_commesse_aperte(sessione) == []
    assert [c.id for c in service.cerca_commesse(sessione, FiltriCommesse(stato=StatoCommessa.ARCHIVIATA))] == [
        commessa.id
    ]


def test_elenco_commesse_aperte(sessione, firmato):
    a = service.crea_da_preventivo(sessione, firmato())
    b = service.crea_da_preventivo(sessione, firmato())
    service.aggiungi_mancanza(sessione, b.id, NuovaMancanza(descrizione="Silicone"))
    c = service.crea_da_preventivo(sessione, firmato())
    service.chiudi_commessa(sessione, c.id)
    assert {x.id for x in service.elenco_commesse_aperte(sessione)} == {a.id, b.id}
