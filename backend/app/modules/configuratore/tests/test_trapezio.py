"""Finestra a trapezio (specifica 03, Allegato E): forma, regole R16-R21, prezzo e disegno."""

from app.modules.configuratore import disegno, service
from app.modules.configuratore.schemas import Anta, AperturaAnta, Gravita, LatoCerniere, PassoPercorso

BAT, AR = AperturaAnta.BATTENTE, AperturaAnta.ANTA_RIBALTA
SX, DX = LatoCerniere.SINISTRA, LatoCerniere.DESTRA
DUE_BATTENTI = [Anta(apertura=BAT, lato=SX), Anta(apertura=BAT, lato=DX)]
TRAPEZIO = {"FORMA": ["TRAPEZIO"], "LATO_ALTO": ["SINISTRA"]}


def _messaggi(esito):
    return {p.messaggio for p in esito.problemi}


def test_trapezio_buono_maggiorazione_50(sessione, dati):
    base = service.calcola_prezzo(sessione, dati(ante=DUE_BATTENTI))
    trapezio = dati(ante=DUE_BATTENTI, scelte=TRAPEZIO, testi={"ALTEZZA_MINORE": "1000"})
    esito = service.valida_configurazione(sessione, trapezio)
    assert not esito.bloccante, esito.problemi
    prezzo = service.calcola_prezzo(sessione, trapezio)
    assert any(v.calcolo.startswith("50") for v in prezzo.voci)
    assert prezzo.prezzo_unitario > base.prezzo_unitario
    assert "<path" in service.anteprima(sessione, trapezio).disegno_interno


def test_trapezio_dati_obbligatori_e_limiti(sessione, dati):
    esito = service.valida_configurazione(sessione, dati(ante=DUE_BATTENTI, scelte={"FORMA": ["TRAPEZIO"]}))
    problema = next(p for p in esito.problemi if p.messaggio.startswith("Per il trapezio"))
    assert problema.passo == PassoPercorso.MISURE
    limite = "L'altezza del lato più basso va da 300 mm all'altezza totale"
    for minore in ("200", "1400", "1600"):
        esito = service.valida_configurazione(
            sessione, dati(ante=DUE_BATTENTI, scelte=TRAPEZIO, testi={"ALTEZZA_MINORE": minore})
        )
        assert limite in _messaggi(esito), minore


def test_trapezio_con_sopraluce(sessione, dati):
    # Dislivello 600 mm su un sopraluce di 500 mm: non ci sta.
    esito = service.valida_configurazione(sessione, dati(
        altezza=2000, ante=[Anta(apertura=AR, lato=SX), Anta(apertura=BAT, lato=DX)], sopraluce_mm=500,
        scelte={**TRAPEZIO, "SOPRALUCE": ["SOPRALUCE_FISSO"]}, testi={"ALTEZZA_MINORE": "1400"},
    ))
    assert "L'inclinazione è più alta del sopraluce: aumenta il sopraluce" in _messaggi(esito)
    # Con il sopraluce abbastanza alto le ante sotto possono essere anta-ribalta.
    esito = service.valida_configurazione(sessione, dati(
        altezza=2000, ante=[Anta(apertura=AR, lato=SX), Anta(apertura=BAT, lato=DX)], sopraluce_mm=800,
        scelte={**TRAPEZIO, "SOPRALUCE": ["SOPRALUCE_FISSO"]}, testi={"ALTEZZA_MINORE": "1600"},
    ))
    assert not esito.bloccante, esito.problemi
    vasistas = service.valida_configurazione(sessione, dati(
        altezza=2000, ante=DUE_BATTENTI, sopraluce_mm=800,
        scelte={**TRAPEZIO, "SOPRALUCE": ["SOPRALUCE_VASISTAS"]}, testi={"ALTEZZA_MINORE": "1600"},
    ))
    assert "Il sopraluce a trapezio può essere solo fisso" in _messaggi(vasistas)


def test_anta_a_trapezio_solo_battente(sessione, dati):
    esito = service.valida_configurazione(sessione, dati(
        ante=[Anta(apertura=AR, lato=SX), Anta(apertura=BAT, lato=DX)], scelte=TRAPEZIO,
        testi={"ALTEZZA_MINORE": "1000"},
    ))
    problema = next(p for p in esito.problemi if p.messaggio.startswith("Un'anta a trapezio"))
    assert problema.gravita == Gravita.BLOCCA and problema.passo == PassoPercorso.APERTURA


def test_inclinazione_oltre_45_fuori_standard(sessione, dati):
    # Larghezza 800, dislivello 1.000 mm: circa 51°.
    esito = service.valida_configurazione(sessione, dati(
        larghezza=800, altezza=1400, ante=[Anta(apertura=BAT, lato=SX)], scelte=TRAPEZIO,
        testi={"ALTEZZA_MINORE": "400"},
    ))
    problema = next(p for p in esito.problemi if p.messaggio.startswith("Inclinazione oltre 45°"))
    assert problema.gravita == Gravita.FUORI_STANDARD


def test_disegno_trapezio_specchiato():
    ante = [disegno.AntaDisegno(1000, "fissa", None)]
    interno = disegno.svg(1000, 1400, ante, trapezio=("sinistra", 1000))
    esterno = disegno.svg(1000, 1400, ante, trapezio=("sinistra", 1000), lato_vista="esterno")
    # Telaio: dall'interno il lato sinistro parte da 0 (più alto), dall'esterno da 400 mm.
    assert 'L0.0 0.0 L1000.0 400.0' in interno
    assert 'L0.0 400.0 L1000.0 0.0' in esterno
