"""Schede tecniche dei materiali (specifica 03, Allegato AF). Solo PDF finti."""

import io
import uuid

import pypdfium2 as pdfium
import pytest
from reportlab.lib.pdfencrypt import StandardEncryption
from reportlab.pdfgen import canvas
from sqlalchemy import text

from app.core import service as core
from app.core.db import motore
from app.core.schemas import Ruolo
from app.core.service import documenti
from app.modules.configuratore import service
from app.modules.configuratore.schemas import Anta, DatiScheda, NonServe, RifVoce
from app.modules.configuratore.tests.test_aperture_disegno import _tom

FINESTRA = "SERR 1 ANTA DK PVC"
ANTE = [Anta(apertura="anta_ribalta", lato="sinistra")]
PROFILI = "TOM_PROFILI_PVC_NEW"
VEKA = RifVoce(gruppo=PROFILI, codice="VEKA SOFTLINE 76 MD")
SALAMANDER = RifVoce(gruppo=PROFILI, codice="SALAMAN PREM LINE MD")
VETRO = RifVoce(gruppo="TOM_VETRI", codice="VETRO 33 NOR CC TEST")
SCELTE = {PROFILI: ["VEKA_SOFTLINE_76_MD"], "TOM_VETRI": ["VETRO_33_NOR_CC_TEST"]}


class _Anteprima:
    """Come core.anteprima_documenti di Integrazioni, senza importare un altro modulo."""

    def pagina_come_immagine(self, contenuto_pdf, pagina, dpi=150):
        try:
            documento = pdfium.PdfDocument(contenuto_pdf)
        except pdfium.PdfiumError as e:
            raise ValueError("PDF illeggibile") from e
        try:
            if not 1 <= pagina <= len(documento):
                raise ValueError("pagina inesistente")
            return b"png"
        finally:
            documento.close()


@pytest.fixture(autouse=True)
def anteprima(monkeypatch):
    monkeypatch.setitem(core._servizi, "anteprima_documenti", _Anteprima())


@pytest.fixture(autouse=True)
def pulizia_schede():
    yield
    with motore().begin() as conn:
        conn.execute(text("TRUNCATE configuratore.schede_tecniche_voci, configuratore.schede_tecniche, core.documenti CASCADE"))


def _pdf(pagine=1, password=None) -> io.BytesIO:
    b = io.BytesIO()
    c = canvas.Canvas(b, encrypt=StandardEncryption(password) if password else None)
    for n in range(pagine):
        c.drawString(100, 700, f"Scheda finta {n + 1}")
        c.showPage()
    c.save()
    b.seek(0)
    return b


def _scheda(sessione, titolo, *voci, pagine=1):
    s = service.crea_scheda_tecnica(sessione, titolo, _pdf(pagine), f"{titolo}.pdf")
    return service.modifica_scheda_tecnica(sessione, s.id, DatiScheda(titolo=titolo, voci=list(voci)))


def _finestra(sessione, scelte=None):
    return service.salva_configurazione(sessione, _tom(sessione, FINESTRA, 1000, 1200, ANTE, scelte or SCELTE)).id


def _voce(sessione, rif):
    return next(v for v in service.voci_schedabili(sessione) if (v.gruppo, v.codice) == (rif.gruppo, rif.codice))


@pytest.mark.parametrize("pagine", [1, 2, 3, 4, 7, 8, 13])
def test_conta_le_pagine(sessione, pagine):
    assert service.crea_scheda_tecnica(sessione, "Prova", _pdf(pagine), "prova.pdf").pagine == pagine


@pytest.mark.parametrize("file", [io.BytesIO(b""), io.BytesIO(b"non sono un pdf"), io.BytesIO(b"%PDF-1.4 rotto"), _pdf(password="segreta")])
def test_rifiuta_file_non_leggibili(sessione, file):
    with pytest.raises(service.ErroreConfiguratore, match="PDF leggibile"):
        service.crea_scheda_tecnica(sessione, "Prova", file, "prova.pdf")
    assert service.elenca_schede_tecniche(sessione) == []


def test_rifiuta_file_pesanti(sessione):
    with pytest.raises(service.ErroreConfiguratore, match="5 MB"):
        service.crea_scheda_tecnica(sessione, "Prova", io.BytesIO(b"%PDF-" + b"0" * 5 * 1024 * 1024), "prova.pdf")


def test_una_scheda_per_piu_voci_e_ordine(sessione):
    vetro = _scheda(sessione, "Vetro", VETRO)
    profilo = _scheda(sessione, "PVC", VEKA, SALAMANDER)
    prima = _finestra(sessione)
    seconda = _finestra(sessione, {**SCELTE, PROFILI: ["SALAMAN_PREM_LINE_MD"]})
    esito = service.schede_tecniche(sessione, [prima, seconda])
    assert [(s.documento_id, s.tipo) for s in esito.schede] == [(profilo.documento_id, "profilo"), (vetro.documento_id, "vetro")]
    assert len(esito.schede[0].voci) == 2 and len(esito.schede[1].voci) == 1
    assert not {(m.gruppo, m.codice) for m in esito.mancanti} & {(v.gruppo, v.codice) for v in (VEKA, SALAMANDER, VETRO)}


def test_mancanti_solo_dove_ha_senso(sessione):
    cnf = _finestra(sessione)
    mancanti = service.schede_tecniche(sessione, [cnf]).mancanti
    assert {VEKA.codice, VETRO.codice} <= {m.codice for m in mancanti}
    # Il serramento in sé e la tinta non danno avviso.
    assert {m.gruppo for m in mancanti} <= service.GRUPPI_AVVISO_SCHEDA
    service.segna_non_serve(sessione, NonServe(**VETRO.model_dump(), non_serve=True))
    assert _voce(sessione, VETRO).non_serve
    assert VETRO.codice not in {m.codice for m in service.schede_tecniche(sessione, [cnf]).mancanti}
    service.segna_non_serve(sessione, NonServe(**VETRO.model_dump(), non_serve=False))
    assert VETRO.codice in {m.codice for m in service.schede_tecniche(sessione, [cnf]).mancanti}


def test_scheda_anche_su_voce_senza_avviso(sessione):
    articolo = next(p for p in service.elenca_prodotti(sessione) if p.codice_esterno == FINESTRA)
    _scheda(sessione, "Finestra", RifVoce(gruppo="TOM_SERRAMENTI_PVC", codice=articolo.codice_esterno))
    assert [s.tipo for s in service.schede_tecniche(sessione, [_finestra(sessione)]).schede] == ["altro"]


def test_senza_configurazioni(sessione):
    assert service.schede_tecniche(sessione, []).schede == []


def test_la_voce_passa_a_una_scheda_sola(sessione):
    a, b = _scheda(sessione, "A", VEKA), _scheda(sessione, "B", VEKA)
    assert _voce(sessione, VEKA).scheda_id == b.id
    per_id = {s.id: s for s in service.elenca_schede_tecniche(sessione)}
    assert per_id[a.id].voci == [] and len(per_id[b.id].voci) == 1
    # Non serve: solo se la voce non ha scheda.
    with pytest.raises(service.ErroreConfiguratore):
        service.segna_non_serve(sessione, NonServe(**VEKA.model_dump(), non_serve=True))
    service.modifica_scheda_tecnica(sessione, b.id, DatiScheda(titolo="B", voci=[]))
    assert _voce(sessione, VEKA).scheda_id is None


def test_sostituire_il_pdf_tiene_il_vecchio(sessione):
    s = _scheda(sessione, "PVC", VEKA)
    vecchio = s.documento_id
    nuova = service.sostituisci_pdf_scheda(sessione, s.id, _pdf(3), "nuova.pdf")
    assert nuova.pagine == 3 and nuova.nome_file == "nuova.pdf" and nuova.documento_id != vecchio
    assert [d.id for d in nuova.precedenti] == [vecchio]
    assert documenti.leggi(sessione, vecchio).startswith(b"%PDF")
    assert service.schede_tecniche(sessione, [_finestra(sessione)]).schede[0].documento_id == nuova.documento_id


def test_archivia_e_ripristina(sessione):
    s = _scheda(sessione, "PVC", VEKA)
    cnf = _finestra(sessione)
    service.archivia_scheda_tecnica(sessione, s.id)
    esito = service.schede_tecniche(sessione, [cnf])
    assert esito.schede == [] and VEKA.codice in {m.codice for m in esito.mancanti}
    assert _voce(sessione, VEKA).scheda_id is None
    with pytest.raises(service.ErroreConfiguratore, match="archiviata"):
        service.modifica_scheda_tecnica(sessione, s.id, DatiScheda(titolo="X", voci=[]))
    service.ripristina_scheda_tecnica(sessione, s.id)
    assert len(service.schede_tecniche(sessione, [cnf]).schede) == 1


def test_ripristino_non_riprende_le_voci_passate_ad_altri(sessione):
    a = _scheda(sessione, "A", VEKA)
    service.archivia_scheda_tecnica(sessione, a.id)
    b = _scheda(sessione, "B", VEKA)
    service.ripristina_scheda_tecnica(sessione, a.id)
    assert _voce(sessione, VEKA).scheda_id == b.id


def test_voce_inesistente(sessione):
    s = service.crea_scheda_tecnica(sessione, "PVC", _pdf(), "pvc.pdf")
    with pytest.raises(service.ErroreConfiguratore, match="listino"):
        service.modifica_scheda_tecnica(sessione, s.id, DatiScheda(titolo="PVC", voci=[RifVoce(gruppo=PROFILI, codice="NON ESISTE")]))
    with pytest.raises(service.NonTrovato):
        service.archivia_scheda_tecnica(sessione, uuid.uuid4())


def test_api_solo_amministratore(client, token_di):
    base = "/api/configuratore/schede-tecniche"
    ufficio = token_di(client, Ruolo.UFFICIO, "ufficio@prova.it")
    admin = token_di(client, Ruolo.AMMINISTRATORE, "admin@prova.it")
    file = {"file": ("veka.pdf", _pdf(2).getvalue(), "application/pdf")}
    assert client.get(base, headers=ufficio).status_code == 403
    assert client.post(base, headers=ufficio, data={"titolo": "Veka"}, files=file).status_code == 403
    r = client.post(base, headers=admin, data={"titolo": "Veka"}, files=file)
    assert r.status_code == 201 and r.json()["pagine"] == 2
    percorso = f"{base}/{r.json()['id']}"
    r = client.put(percorso, headers=admin, json={"titolo": "Veka 76", "voci": [VEKA.model_dump()]})
    assert r.status_code == 200 and r.json()["voci"][0]["codice"] == VEKA.codice
    assert client.post(f"{percorso}/pdf", headers=admin, files={"file": ("x.pdf", b"no", "application/pdf")}).status_code == 400
    assert client.post(f"{percorso}/pdf", headers=admin, files=file).status_code == 200
    assert client.post(f"{base}/voci/non-serve", headers=admin, json={**VETRO.model_dump(), "non_serve": True}).status_code == 204
    voci = {(v["gruppo"], v["codice"]): v for v in client.get(f"{base}/voci", headers=admin).json()}
    assert voci[(VEKA.gruppo, VEKA.codice)]["scheda_titolo"] == "Veka 76"
    assert voci[(VETRO.gruppo, VETRO.codice)]["non_serve"]
    assert client.post(f"{percorso}/archivia", headers=admin).json()["stato"] == "archiviato"
    assert client.get(base, headers=admin).json() == []
    assert len(client.get(base, headers=admin, params={"stato": "archiviato"}).json()) == 1
    assert client.post(f"{percorso}/ripristina", headers=admin).json()["stato"] == "attivo"
