"""Tipi di serramento e porta AluK D77 (specifica 03, Allegato J, 14/12/2026)."""

from decimal import Decimal

from app.modules.configuratore import service
from app.modules.configuratore.schemas import Anta, EsitoTecnico
from app.modules.configuratore.tests.test_materiali import BAT, SX, DX, _dati, _prodotto

SCELTE_PORTA = {"VETRO": ["STRATIFICATO"], "FINITURA": ["VERNICIATO"], "COLORE_INTERNO": ["RAL_9010"],
                "MANIGLIA": ["STANDARD"], "SERRATURA": ["MULTIPUNTO"], "VERSO_APERTURA": ["INTERNO"],
                "POSA": ["SOLO_FORNITURA"]}


def test_tipi_dei_prodotti(sessione):
    tipi = {p.codice: set(p.tipi) for p in service.elenca_prodotti(sessione)}
    assert tipi["ALU-C77K"] == {"FINESTRA", "PORTAFINESTRA", "FISSO"}
    assert tipi["ALU-D77"] == {"PORTA"}
    assert tipi["PVC-VEKA76"] == {"FINESTRA", "PORTAFINESTRA", "FISSO"}


def test_porta_d77_opzioni(sessione):
    d77 = service.get_prodotto(sessione, _prodotto(sessione, "ALU-D77").id)
    opzioni = {o.codice: o for o in d77.opzioni}
    assert {v.codice for v in opzioni["TIPOLOGIA"].valori} == {"ANTE_1", "ANTE_2"}
    assert {v.codice for v in opzioni["VETRO"].valori} == {"STRATIFICATO", "PANNELLO"}
    assert {"SERRATURA", "VERSO_APERTURA", "FINITURA", "COLORE_ESTERNO", "POSA"} <= set(opzioni)
    assert not {"TAPPARELLA", "SCURO", "ZANZARIERA", "USO", "FORMA", "CERNIERE"} & set(opzioni)


def test_prezzo_porta_d77(sessione):
    d77 = _prodotto(sessione, "ALU-D77").id
    una = service.calcola_prezzo(sessione, _dati(d77, SCELTE_PORTA, ante=[Anta(apertura=BAT, lato=SX)],
                                                 larghezza=1000, altezza=2200))
    assert una.listino_codice == "LIS-2027-03"
    assert una.prezzo_unitario == Decimal("1430.00")  # 650 × 2,2 m²
    piccola = service.calcola_prezzo(sessione, _dati(d77, SCELTE_PORTA, ante=[Anta(apertura=BAT, lato=SX)],
                                                     larghezza=850, altezza=2100))
    assert piccola.prezzo_unitario == Decimal("1300.00")  # minimo 2 m²
    extra = {**SCELTE_PORTA, "SERRATURA": ["ELETTRICA"], "MANIGLIA": ["MANIGLIONE"], "VETRO": ["PANNELLO"]}
    con = service.calcola_prezzo(sessione, _dati(d77, extra, ante=[Anta(apertura=BAT, lato=SX)],
                                                 larghezza=1000, altezza=2200))
    assert con.prezzo_unitario == Decimal("1800.00")  # + 190 + 180, pannello come il vetro
    due = service.calcola_prezzo(sessione, _dati(d77, SCELTE_PORTA, larghezza=1600, altezza=2200,
                                                 ante=[Anta(apertura=BAT, lato=SX), Anta(apertura=BAT, lato=DX)]))
    assert due.prezzo_unitario == Decimal("2217.60")  # 630 × 3,52 m²


def test_limiti_porta_d77(sessione):
    d77 = _prodotto(sessione, "ALU-D77").id
    ok = service.valida_configurazione(sessione, _dati(d77, SCELTE_PORTA, ante=[Anta(apertura=BAT, lato=SX)],
                                                       larghezza=1000, altezza=2200))
    assert not ok.problemi, [p.messaggio for p in ok.problemi]
    alta = service.valida_configurazione(sessione, _dati(d77, SCELTE_PORTA, ante=[Anta(apertura=BAT, lato=SX)],
                                                         larghezza=1400, altezza=2700))
    assert alta.esito == EsitoTecnico.FUORI_STANDARD
    messaggi = " ".join(p.messaggio for p in alta.problemi)
    assert "1.350" in messaggi and "2550" in messaggi
