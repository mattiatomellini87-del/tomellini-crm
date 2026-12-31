import io

import pytest
from openpyxl import Workbook

from app.core.service import documenti
from app.modules.anagrafiche import service
from app.modules.anagrafiche.schemas import DatiSoggetto, FiltriSoggetti, TipoSoggetto


def _excel(righe: list[list]) -> bytes:
    libro = Workbook()
    foglio = libro.active
    for riga in righe:
        foglio.append(riga)
    buffer = io.BytesIO()
    libro.save(buffer)
    return buffer.getvalue()


INTESTAZIONI = ["Ragione sociale", "Nome", "Cognome", "P.IVA", "Codice Fiscale", "PEC", "Telefono", "Cellulare", "E-mail", "Indirizzo", "CAP", "Città", "Prov", "Ruolo"]


def test_import_con_doppioni_e_dati_incompleti(sessione, utente):
    gia_presente = service.crea_soggetto(
        sessione, DatiSoggetto(tipo=TipoSoggetto.AZIENDA, ragione_sociale="Esistente Srl", partita_iva="11111111111")
    )
    contenuto = _excel([
        INTESTAZIONI,
        ["Alfa Finta Srl", None, None, "22222222222", None, "alfa@pec.esempio.test", "045 1111111", None, "info@alfa.esempio.test", "Via Uno 1", 37100, "Verona", "vr", "cliente"],
        [None, "Bruno", "Prova", None, "PRVBRN80A01L781X", None, None, "333 2222222", None, "Via Due 2", None, "Verona", "VR", None],
        ["Esistente S.r.l.", None, None, "11111111111", None, None, None, None, None, None, None, None, None, None],
        ["Alfa Bis", None, None, None, None, None, "0451111111", None, None, None, None, None, None, None],
        [None, "Solo", "Nome", None, None, None, "telefono sbagliato", None, None, None, None, None, None, "boh"],
        [None, None, None, None, None, None, None, None, None, None, None, None, None, None],
    ])

    esito = service.importa_excel(sessione, contenuto, "anagrafiche.xlsx", utente.id)

    assert esito.creati == 3
    motivi = {(r.riga, r.importata): r for r in esito.da_controllare}
    assert motivi[(4, False)].soggetto_id == gia_presente.id  # stessa partita IVA
    assert (5, False) in motivi  # stesso telefono della riga 2
    assert {r.riga for r in esito.da_controllare if r.importata} == {6}  # telefono e ruolo non validi

    alfa = service.cerca_soggetti(sessione, FiltriSoggetti(testo="Alfa Finta"))[0]
    scheda = service.get_soggetto(sessione, alfa.id)
    assert alfa.tipo == TipoSoggetto.AZIENDA and alfa.pec == "alfa@pec.esempio.test"
    assert {r.valore for r in scheda.recapiti} == {"+390451111111", "info@alfa.esempio.test"}
    assert scheda.indirizzi[0].tipo == "sede legale" and scheda.indirizzi[0].cap == "37100"

    bruno = service.cerca_soggetti(sessione, FiltriSoggetti(testo="Bruno Prova"))[0]
    assert bruno.tipo == TipoSoggetto.PRIVATO
    assert service.get_soggetto(sessione, bruno.id).indirizzi[0].tipo == "residenza"

    # Il file originale resta salvato.
    assert documenti.get(sessione, esito.documento_id).nome_originale == "anagrafiche.xlsx"


def test_file_non_excel(sessione):
    with pytest.raises(service.ErroreAnagrafiche):
        service.importa_excel(sessione, b"non sono un excel", "finto.xlsx")
