"""Finestra ad arco (specifica 03, Allegato D): forma, freccia, regole R11-R15, prezzo e disegno."""

from decimal import Decimal

from app.modules.configuratore import service
from app.modules.configuratore.schemas import Anta, AperturaAnta, Gravita, LatoCerniere, PassoPercorso

BAT, AR = AperturaAnta.BATTENTE, AperturaAnta.ANTA_RIBALTA
SX, DX = LatoCerniere.SINISTRA, LatoCerniere.DESTRA
DUE_BATTENTI = [Anta(apertura=BAT, lato=SX), Anta(apertura=BAT, lato=DX)]


def _messaggi(esito):
    return {p.messaggio for p in esito.problemi}


def test_forma_nel_passaggio_misure(sessione, c77k):
    opzioni = {o.codice: o for o in service.get_prodotto(sessione, c77k).opzioni}
    assert opzioni["FORMA"].passo == PassoPercorso.MISURE
    assert [v.codice for v in opzioni["FORMA"].valori] [:3] == ["RETTANGOLARE", "ARCO_TUTTO_SESTO", "ARCO_RIBASSATO"]
    assert opzioni["FRECCIA_ARCO"].tipo == "numero"


def test_rettangolare_come_prima(sessione, dati):
    prima = service.calcola_prezzo(sessione, dati(ante=DUE_BATTENTI))
    dopo = service.calcola_prezzo(sessione, dati(ante=DUE_BATTENTI, scelte={"FORMA": ["RETTANGOLARE"]}))
    assert prima.prezzo_unitario == dopo.prezzo_unitario


def test_arco_tutto_sesto_maggiorazione_50(sessione, dati):
    base = service.calcola_prezzo(sessione, dati(ante=DUE_BATTENTI))
    arco = dati(ante=DUE_BATTENTI, scelte={"FORMA": ["ARCO_TUTTO_SESTO"]})
    esito = service.valida_configurazione(sessione, arco)
    assert not esito.bloccante, esito.problemi
    prezzo = service.calcola_prezzo(sessione, arco)
    voce = next(v for v in prezzo.voci if "50" in v.calcolo)
    assert voce.importo > 0
    assert prezzo.prezzo_unitario > base.prezzo_unitario
    svg = service.anteprima(sessione, arco).disegno_interno
    assert "<path" in svg and " A" in svg


def test_ribassato_freccia_obbligatoria_e_limiti(sessione, dati):
    senza = service.valida_configurazione(sessione, dati(ante=DUE_BATTENTI, scelte={"FORMA": ["ARCO_RIBASSATO"]}))
    assert "Per l'arco ribassato scrivi la freccia dell'arco" in _messaggi(senza)
    limite = "La freccia dell'arco va da 100 mm a metà della larghezza"
    for freccia in ("50", "700"):
        esito = service.valida_configurazione(
            sessione, dati(ante=DUE_BATTENTI, scelte={"FORMA": ["ARCO_RIBASSATO"]}, testi={"FRECCIA_ARCO": freccia})
        )
        assert limite in _messaggi(esito) and esito.bloccante
    buona = service.valida_configurazione(
        sessione, dati(ante=DUE_BATTENTI, scelte={"FORMA": ["ARCO_RIBASSATO"]}, testi={"FRECCIA_ARCO": "300"})
    )
    assert not buona.bloccante, buona.problemi


def test_arco_troppo_alto(sessione, dati):
    # Tutto sesto largo 1.200 mm: freccia 600 mm. Altezza 800 → restano 200 mm sotto l'arco, meno di 300.
    esito = service.valida_configurazione(
        sessione, dati(altezza=800, ante=DUE_BATTENTI, scelte={"FORMA": ["ARCO_TUTTO_SESTO"]})
    )
    assert "L'arco è più alto della parte che lo contiene: aumenta l'altezza" in _messaggi(esito)
    # Con il sopraluce fisso l'arco sta nel sopraluce: alto 500 mm non basta per 600 mm di freccia.
    esito = service.valida_configurazione(sessione, dati(
        altezza=2000, ante=DUE_BATTENTI, sopraluce_mm=500,
        scelte={"FORMA": ["ARCO_TUTTO_SESTO"], "SOPRALUCE": ["SOPRALUCE_FISSO"]},
    ))
    assert "L'arco è più alto della parte che lo contiene: aumenta l'altezza" in _messaggi(esito)


def test_anta_ad_arco_solo_battente(sessione, dati):
    ante = [Anta(apertura=AR, lato=SX), Anta(apertura=BAT, lato=DX)]
    esito = service.valida_configurazione(sessione, dati(ante=ante, scelte={"FORMA": ["ARCO_TUTTO_SESTO"]}))
    problema = next(p for p in esito.problemi if p.messaggio.startswith("Un'anta ad arco"))
    assert problema.gravita == Gravita.BLOCCA and problema.passo == PassoPercorso.APERTURA
    # Con un sopraluce fisso ad arco le ante sotto possono essere anta-ribalta.
    esito = service.valida_configurazione(sessione, dati(
        altezza=2000, ante=ante, sopraluce_mm=700,
        scelte={"FORMA": ["ARCO_TUTTO_SESTO"], "SOPRALUCE": ["SOPRALUCE_FISSO"]},
    ))
    assert not esito.bloccante, esito.problemi


def test_sopraluce_ad_arco_solo_fisso(sessione, dati):
    esito = service.valida_configurazione(sessione, dati(
        altezza=2000, ante=DUE_BATTENTI, sopraluce_mm=700,
        scelte={"FORMA": ["ARCO_TUTTO_SESTO"], "SOPRALUCE": ["SOPRALUCE_VASISTAS"]},
    ))
    assert "Il sopraluce ad arco può essere solo fisso" in _messaggi(esito)


def test_arco_largo_fuori_standard(sessione, dati):
    esito = service.valida_configurazione(sessione, dati(
        larghezza=2200, altezza=2400, ante=DUE_BATTENTI, scelte={"FORMA": ["ARCO_RIBASSATO"]},
        testi={"FRECCIA_ARCO": "400"},
    ))
    problema = next(p for p in esito.problemi if p.messaggio.startswith("Arco oltre 2.000 mm"))
    assert problema.gravita == Gravita.FUORI_STANDARD


def test_disegno_salvato_ad_arco(sessione, dati):
    c = service.salva_configurazione(
        sessione, dati(ante=DUE_BATTENTI, scelte={"FORMA": ["ARCO_RIBASSATO"]}, testi={"FRECCIA_ARCO": "300"})
    )
    svg = service.disegno_configurazione(sessione, c.id, "esterno")
    assert "<path" in svg
