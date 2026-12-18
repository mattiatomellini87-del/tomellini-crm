"""Configuratore parapetti, recinzione e cancelli (specifica 03, Allegato X)."""

import json
from pathlib import Path

from app.modules.configuratore import disegno, parapetti, service
from app.modules.configuratore.schemas import Anta
from app.modules.configuratore.tests.test_aperture_disegno import _tom

LISTINO = Path(__file__).parents[1] / "migrations" / "dati" / "listino_tomellini_2026.json"


def test_lettura_di_tutti_i_nomi_del_gruppo():
    voci = {p["codice_esterno"]: p["nome"] for p in json.loads(LISTINO.read_text())["prodotti"]
            if p["gruppo"] == "PARAPE E RECINZ"}
    assert len(voci) == 13
    letti = {c: parapetti.leggi_parapetto(n) for c, n in voci.items()}
    assert all(letti.values())
    led = letti["PAR VETR COR LED"]
    assert led.vetro and led.led and led.corrimano == "inox"
    assert letti["PARAP VETRO"].vetro and letti["PARAP VETRO"].corrimano is None
    legno = letti["PAR DIS SEL ACC INOX"]
    assert (legno.materiale, legno.corrimano, legno.inclinato) == ("ferro", "legno", False)
    assert letti["PARAP SCALA"].materiale == "inox" and letti["PARAP SCALA"].corrimano == "inox"
    assert letti["PAR INC FER ACC"].inclinato and letti["PAR INC FER ACC"].corrimano == "inox"
    assert letti["PARAPET DIS SEMPLICE"].altezza_mm == 700
    assert letti["PAR FERR VERN"].altezza_mm == 1000
    assert letti["RECIN DIS SEMPLICE"].tipo == "recinzione"
    assert letti["CANCELLO PEDO 2 ANTE"].tipo == "cancello_pedonale"
    assert letti["CANCELLO CARR BACC"].tipo == "cancello_carraio"
    assert parapetti.leggi_parapetto("Persiana") is None


def test_disegni():
    ferro = parapetti.leggi_parapetto("Parapetto DRITTO in FERRO verniciato h1000mm, corrimano LEGNO")
    corto, lungo = disegno.svg_parapetto(1000, 1000, ferro), disegno.svg_parapetto(4000, 1000, ferro)
    assert lungo.count("<line") > corto.count("<line") + 20  # più bacchette e montanti
    assert disegno.COLORI_PARAPETTO["legno"] in corto
    inc = parapetti.leggi_parapetto("Parapetto INCLINATO in FERRO verniciato h1000mm, corrimano FERRO")
    assert "Parapetto inclinato" in disegno.svg_parapetto(3000, 1000, inc, "sinistra")
    assert disegno.svg_parapetto(3000, 1000, inc, "sinistra") != disegno.svg_parapetto(3000, 1000, inc, "destra")
    vetro = parapetti.leggi_parapetto("PARAPETTO VETRO 8+8 CON CORRIMANO ACCIAIO INOX E LED")
    svg = disegno.svg_parapetto(3000, 1000, vetro)
    assert svg.count(disegno.VETRO_PARAPETTO) == 3 and disegno.LED in svg  # 3 lastre da circa 1 m
    assert "Cancello" in disegno.svg_cancello(1500, 1800, False, None)
    assert "stroke-dasharray" in disegno.svg_cancello(4000, 1800, True, "sinistra")  # binario


def test_parapetto_dritto_senza_scelte(sessione):
    p = next(x for x in service.elenca_prodotti(sessione) if x.codice_esterno == "PAR FERR VERN")
    assert p.tipo_disegno == "parapetto" and p.parapetto.altezza_mm == 1000
    d = _tom(sessione, "PAR FERR VERN", 3000, 1000, [Anta(apertura="battente", lato="destra")])
    esito = service.anteprima(sessione, d)
    assert "Parapetto 3000" in esito.disegno_esterno
    assert "Sale verso" not in esito.descrizione and "Apertura" not in esito.descrizione
    c = service.salva_configurazione(sessione, d)
    assert c.ante == []  # le ante inviate si ignorano
    assert "Parapetto" in service.disegno_configurazione(sessione, c.id, "esterno")


def test_parapetto_inclinato(sessione):
    d = _tom(sessione, "PAR INC FER", 3000, 1000, [Anta(apertura="fissa", lato="sinistra")])
    esito = service.anteprima(sessione, d)
    assert "Sale verso sinistra" in esito.descrizione
    assert "Parapetto inclinato" in esito.disegno_interno
    c = service.salva_configurazione(sessione, d)
    assert [a.lato.value for a in c.ante] == ["sinistra"]
    # Senza scelta sale verso destra.
    assert "Sale verso destra" in service.anteprima(sessione, _tom(sessione, "PAR INC FER", 3000, 1000, [])).descrizione


def test_cancelli(sessione):
    p = next(x for x in service.elenca_prodotti(sessione) if x.codice_esterno == "CANCELLO CARR BACC")
    assert p.tipo_disegno == "cancello"
    d = _tom(sessione, "CANCELLO CARR BACC", 4000, 1800, [])
    assert "Apertura: 2 ante battenti" in service.anteprima(sessione, d).descrizione
    d = _tom(sessione, "CANCELLO CARR BACC", 4000, 1800, [Anta(apertura="scorrevole", lato="sinistra")])
    esito = service.anteprima(sessione, d)
    assert "Apertura: scorrevole verso sinistra" in esito.descrizione
    c = service.salva_configurazione(sessione, d)
    assert [(a.apertura.value, a.lato.value) for a in c.ante] == [("scorrevole", "sinistra")]
    assert "Cancello" in service.disegno_configurazione(sessione, c.id, "esterno")
    # Il pedonale è sempre a 2 ante battenti, anche se si invia uno scorrevole.
    ped = _tom(sessione, "CANCELLO PEDO 2 ANTE", 1500, 1800, [Anta(apertura="scorrevole", lato="sinistra")])
    assert len(service._Lavoro(sessione, ped).ante) == 2
