"""Regole del C77K (Allegato A, §3) e funzioni pure del motore delle regole."""

from decimal import Decimal

import pytest

from app.modules.configuratore import regole, service
from app.modules.configuratore.schemas import EsitoTecnico, Gravita


def _messaggi(esito, gravita=None):
    return [p.messaggio for p in esito.problemi if gravita is None or p.gravita == gravita]


def test_finestra_standard_senza_problemi(sessione, dati):
    esito = service.valida_configurazione(sessione, dati())
    assert esito.problemi == []
    assert esito.esito == EsitoTecnico.DA_CONTROLLARE
    assert not esito.bloccante


def test_r1_anta_troppo_larga_fuori_standard(sessione, dati):
    # 1 anta larga 1.600 mm: oltre i 1.500 mm per anta.
    esito = service.valida_configurazione(sessione, dati(larghezza=1600, scelte={"TIPOLOGIA": ["ANTE_1"]}))
    assert esito.esito == EsitoTecnico.FUORI_STANDARD
    assert any("Larghezza anta" in m for m in _messaggi(esito, Gravita.FUORI_STANDARD))
    # Su 2 ante la stessa larghezza va bene (800 mm per anta).
    assert service.valida_configurazione(sessione, dati(larghezza=1600)).esito == EsitoTecnico.DA_CONTROLLARE


def test_r2_altezza_oltre_2500(sessione, dati):
    esito = service.valida_configurazione(sessione, dati(altezza=2600))
    assert esito.esito == EsitoTecnico.FUORI_STANDARD


def test_kit_peso_compreso_fino_a_180_kg(sessione, dati, c77k):
    # Mattia 14/12/2026: kit peso aggiuntivo archiviato e compreso; R3 archiviata, il limite resta 180 kg.
    accessori = {o.codice: o for o in service.get_prodotto(sessione, c77k).opzioni}["ACCESSORI"]
    assert "KIT_PESO" not in {v.codice for v in accessori.valori}
    # 1 anta 1.500 × 2.500 con triplo vetro: circa 132 kg stimati.
    pesante = dict(larghezza=1500, altezza=2500, scelte={"TIPOLOGIA": ["ANTE_1"], "VETRO": ["TRIPLO"]})
    esito = service.valida_configurazione(sessione, dati(**pesante))
    assert not esito.bloccante
    assert not any("kit" in m for m in _messaggi(esito))


def test_r6_fisso_solo_senza_apertura(sessione, dati):
    esito = service.valida_configurazione(sessione, dati(scelte={"TIPOLOGIA": ["FISSO"], "APERTURA": ["BATTENTE"]}))
    assert esito.bloccante
    ok = service.valida_configurazione(sessione, dati(scelte={"TIPOLOGIA": ["FISSO"], "APERTURA": ["NESSUNA"]}))
    assert not ok.bloccante
    # R6B: 'Nessuna' solo per il fisso.
    assert service.valida_configurazione(sessione, dati(scelte={"APERTURA": ["NESSUNA"]})).bloccante


def test_r8_bicolore_chiede_colore_esterno(sessione, dati):
    bicolore = {"FINITURA": ["VERNICIATO_BICOLORE"]}
    assert service.valida_configurazione(sessione, dati(scelte=bicolore)).bloccante
    ok = service.valida_configurazione(sessione, dati(scelte={**bicolore, "COLORE_ESTERNO": ["RAL_7016"]}))
    assert not ok.bloccante


def _catalogo_crm(sessione):
    """Prodotti del catalogo del CRM; quelli del listino Tomellini (Allegato P) hanno le loro varianti."""
    return [p for p in service.elenca_prodotti(sessione) if not p.codice_esterno]


def test_spessore_vetro_archiviato(sessione, dati):
    # Mattia 14/12/2026: lo spessore del vetro non si chiede più; le regole R5 e R9 sono archiviate.
    for prodotto in _catalogo_crm(sessione):
        opzioni = {o.codice for o in service.get_prodotto(sessione, prodotto.id).opzioni}
        assert "SPESSORE_VETRO" not in opzioni
    esito = service.valida_configurazione(sessione, dati(scelte={"VETRO": ["TRIPLO"]}))
    assert not esito.bloccante
    assert not any("spessore" in m.lower() for m in _messaggi(esito, Gravita.AVVISO))


def test_posa_predefinita_con_rimozione(sessione):
    # Mattia 14/12/2026: di base fornitura, posa e rimozione; le altre scelte restano.
    for prodotto in _catalogo_crm(sessione):
        opzioni = {o.codice: o for o in service.get_prodotto(sessione, prodotto.id).opzioni}
        posa = opzioni["POSA"]
        predefinito = next(v for v in posa.valori if v.id == posa.predefinito_id)
        assert predefinito.codice == "POSA_RIMOZIONE"
        assert {"SOLO_FORNITURA", "POSA"} <= {v.codice for v in posa.valori}


def test_scelte_mancanti_o_sconosciute(sessione, c77k):
    from app.modules.configuratore.schemas import DatiConfigurazione, Scelta

    esito = service.valida_configurazione(
        sessione, DatiConfigurazione(prodotto_id=c77k, larghezza_mm=1000, altezza_mm=1000,
                                     scelte=[Scelta(opzione="COLORE", valori=["ROSSO"])]),
    )
    assert esito.bloccante
    messaggi = _messaggi(esito)
    assert any("Opzione sconosciuta" in m for m in messaggi)
    assert any("Manca la scelta: Tipologia" in m for m in messaggi)


def test_valore_singolo_doppio_rifiutato(sessione, dati):
    assert service.valida_configurazione(sessione, dati(scelte={"VETRO": ["DOPPIO", "TRIPLO"]})).bloccante


@pytest.mark.parametrize(
    ("formula", "atteso"),
    [("2 * (larghezza_m + altezza_m)", Decimal("5.2")), ("numero_ante * 4", Decimal(8)), ("altezza_m / 2", Decimal("0.7"))],
)
def test_formule_distinta(formula, atteso):
    variabili = {"larghezza_m": Decimal("1.2"), "altezza_m": Decimal("1.4"), "numero_ante": Decimal(2)}
    assert regole.valuta_formula(formula, variabili) == atteso


def test_formula_non_ammessa():
    with pytest.raises(ValueError):
        regole.valuta_formula("__import__('os')", {})


def test_scelte_archiviate_ignorate(sessione, dati):
    # Configurazioni salvate prima del 14/12/2026: spessore vetro, profilo estetico e kit peso si ignorano.
    vecchia = dati(scelte={"ESTETICA": ["STONDATO"], "ACCESSORI": ["KIT_PESO", "RC2"]}, testi={"SPESSORE_VETRO": "44"})
    esito = service.valida_configurazione(sessione, vecchia)
    assert not esito.bloccante, _messaggi(esito)
