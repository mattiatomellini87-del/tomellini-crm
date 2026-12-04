import hashlib
import uuid
from pathlib import Path

import pytest

from app.core import events, service
from app.core.config import impostazioni
from app.core.models import Evento
from app.core.schemas import ErroreConversione, Ruolo
from sqlalchemy import select


def test_salva_scrive_file_e_metadati(sessione, cartella_dati):
    contenuto = b"contenuto di prova"
    riferimento = uuid.uuid4()
    doc_id = service.documenti.salva(sessione, contenuto, "anagrafiche", "preventivo.pdf", riferimento)
    info = service.documenti.get(sessione, doc_id)

    assert info.sha256 == hashlib.sha256(contenuto).hexdigest()
    assert info.dimensione == len(contenuto)
    assert info.mime == "application/pdf"
    assert info.stato_conversione == "nessuna"
    _, percorso = service.documenti.scarica(sessione, doc_id)
    assert percorso.read_bytes() == contenuto
    assert percorso.is_relative_to(cartella_dati / "documenti" / "anagrafiche")
    assert percorso.name == f"{doc_id}.pdf"
    assert [d.id for d in service.documenti.di(sessione, "anagrafiche", riferimento)] == [doc_id]
    assert service.audit.storico(sessione, doc_id)[0]["azione"] == "crea"
    nomi = sessione.scalars(select(Evento.cor_eve_nome)).all()
    assert events.DOCUMENTO_SALVATO in nomi


def test_file_troppo_grande(sessione, monkeypatch):
    monkeypatch.setenv("CRM_MAX_FILE_MB", "1")
    impostazioni.cache_clear()
    try:
        with pytest.raises(service.FileTroppoGrande):
            service.documenti.salva(sessione, b"x" * (1024 * 1024 + 1), "anagrafiche", "grande.bin")
    finally:
        monkeypatch.delenv("CRM_MAX_FILE_MB")
        impostazioni.cache_clear()


def test_modulo_sconosciuto(sessione):
    with pytest.raises(service.ErroreCore):
        service.documenti.salva(sessione, b"x", "inventato", "a.txt")


def test_archiviazione_non_cancella_il_file(sessione):
    riferimento = uuid.uuid4()
    doc_id = service.documenti.salva(sessione, b"dati", "anagrafiche", "nota.txt", riferimento)
    service.documenti.archivia(sessione, doc_id)
    _, percorso = service.documenti.scarica(sessione, doc_id)
    assert percorso.exists()
    assert service.documenti.di(sessione, "anagrafiche", riferimento) == []
    assert service.documenti.get(sessione, doc_id).stato == "archiviato"


class ConvertitoreFinto:
    def converti_in_pdf(self, contenuto: bytes, estensione: str) -> bytes:
        return b"%PDF-finto " + contenuto


class ConvertitoreRotto:
    def converti_in_pdf(self, contenuto: bytes, estensione: str) -> bytes:
        raise ErroreConversione("file danneggiato")


def test_dwg_in_attesa_senza_convertitore(sessione):
    doc_id = service.documenti.salva(sessione, b"dwg", "anagrafiche", "pianta.DWG")
    assert service.documenti.get(sessione, doc_id).stato_conversione == "in_corso"
    assert service.documenti.converti_in_sospeso(sessione) == 0


def test_conversione_riuscita(sessione):
    riferimento = uuid.uuid4()
    doc_id = service.documenti.salva(sessione, b"dwg", "anagrafiche", "pianta.dwg", riferimento)
    service.registra_convertitore(ConvertitoreFinto())
    assert service.documenti.converti_in_sospeso(sessione) == 1

    assert service.documenti.get(sessione, doc_id).stato_conversione == "riuscita"
    elenco = service.documenti.di(sessione, "anagrafiche", riferimento)
    pdf = next(d for d in elenco if d.origine_id == doc_id)
    assert pdf.nome_originale == "pianta.pdf"
    assert pdf.stato_conversione == "nessuna"
    _, percorso = service.documenti.scarica(sessione, pdf.id)
    assert percorso.read_bytes().startswith(b"%PDF")
    # L'originale resta scaricabile
    _, originale = service.documenti.scarica(sessione, doc_id)
    assert originale.read_bytes() == b"dwg"


def test_conversione_non_riuscita(sessione):
    doc_id = service.documenti.salva(sessione, b"dxf", "anagrafiche", "sezione.dxf")
    service.registra_convertitore(ConvertitoreRotto())
    service.documenti.converti_in_sospeso(sessione)

    assert service.documenti.get(sessione, doc_id).stato_conversione == "non_riuscita"
    _, originale = service.documenti.scarica(sessione, doc_id)
    assert Path(originale).read_bytes() == b"dxf"
    eventi = sessione.scalars(
        select(Evento).where(Evento.cor_eve_nome == events.CONVERSIONE_COMPLETATA)
    ).all()
    assert eventi[-1].cor_eve_dati["esito"] == "non_riuscita"


def test_api_carica_e_scarica(client, token_di):
    intestazioni = token_di(client, Ruolo.UFFICIO, "doc@esempio.test")
    r = client.post(
        "/api/core/documenti",
        files={"file": ("foto.jpg", b"jpeg-finto", "image/jpeg")},
        data={"modulo": "anagrafiche"},
        headers=intestazioni,
    )
    assert r.status_code == 201, r.text
    doc_id = r.json()["id"]
    r = client.get(f"/api/core/documenti/{doc_id}/file", headers=intestazioni)
    assert r.status_code == 200
    assert r.content == b"jpeg-finto"
    assert client.get(f"/api/core/documenti/{doc_id}/file").status_code == 401


def test_dwg_in_coda_evento_per_integrazioni(sessione):
    doc_id = service.documenti.salva(sessione, b"dwg", "anagrafiche", "pianta.dwg")
    evento = sessione.scalars(
        select(Evento).where(Evento.cor_eve_nome == events.DOCUMENTO_SALVATO).order_by(Evento.cor_eve_data_ora.desc())
    ).first()
    assert evento.cor_eve_dati["documento_id"] == str(doc_id)
    assert evento.cor_eve_dati["estensione"] == "dwg"
    assert evento.cor_eve_dati["da_convertire"] is True
    assert service.documenti.leggi(sessione, doc_id) == b"dwg"
    # Al caricamento non si converte nulla, nemmeno con un convertitore registrato
    service.registra_convertitore(ConvertitoreFinto())
    assert service.documenti.get(sessione, doc_id).stato_conversione == "in_corso"


def test_registra_conversione_riuscita_e_idempotente(sessione):
    riferimento = uuid.uuid4()
    doc_id = service.documenti.salva(sessione, b"dxf", "anagrafiche", "sezione.dxf", riferimento)
    pdf_id = service.documenti.registra_conversione(sessione, doc_id, b"%PDF-finto")
    assert pdf_id is not None
    assert service.documenti.get(sessione, doc_id).stato_conversione == "riuscita"
    pdf = service.documenti.get(sessione, pdf_id)
    assert pdf.origine_id == doc_id and pdf.nome_originale == "sezione.pdf"
    # Integrazioni riprova: nessun doppione
    assert service.documenti.registra_conversione(sessione, doc_id, b"%PDF-altro") == pdf_id
    eventi = sessione.scalars(
        select(Evento).where(Evento.cor_eve_nome == events.CONVERSIONE_COMPLETATA)
    ).all()
    assert len(eventi) == 1
    assert eventi[0].cor_eve_dati == {"documento_id": str(doc_id), "pdf_id": str(pdf_id), "esito": "riuscita"}


def test_registra_conversione_non_riuscita(sessione):
    doc_id = service.documenti.salva(sessione, b"dwg", "anagrafiche", "rotto.dwg")
    assert service.documenti.registra_conversione(sessione, doc_id, None, "file danneggiato") is None
    assert service.documenti.get(sessione, doc_id).stato_conversione == "non_riuscita"
    assert service.documenti.leggi(sessione, doc_id) == b"dwg"  # l'originale resta
    assert service.audit.storico(sessione, doc_id)[-1]["dopo"]["errore"] == "file danneggiato"
