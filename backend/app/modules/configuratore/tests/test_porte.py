"""Configuratore porte (specifica 03, Allegato T): porta letta dal nome della voce, disegno e verso."""

import json
from pathlib import Path

from app.modules.configuratore import disegno, porte, service
from app.modules.configuratore.schemas import AperturaAnta, Anta
from app.modules.configuratore.tests.test_aperture_disegno import _tom

DATI = Path(__file__).parents[1] / "migrations" / "dati" / "listino_tomellini_2026.json"


def test_tutte_le_porte_del_listino_si_leggono():
    voci = [p for p in json.loads(DATI.read_text())["prodotti"]
            if p["gruppo"] in ("PORTE INT NEW", "PORTE BLIND NEW", "PORTE REI")]
    lette = {p["nome"]: porte.leggi_porta(p["nome"]) for p in voci}
    assert sum(1 for x in lette.values() if x) >= 45
    # Accessori dei gruppi porte: niente disegno.
    assert lette["Battiscopa in legno H 10CM"] is None
    assert lette["Serratura motorizzata Iseo X1R Smart"] is None
    assert lette["Maggiorazione per cassa in alluminio"] is None


def test_lettura_del_nome():
    p = porte.leggi_porta("Porta interna lavorata scorrevole 2 ante A RIDOSSO")
    assert (p.ante, p.tipo, p.lavorata) == (2, porte.RIDOSSO, True)
    assert porte.leggi_porta("Porta interna liscia scorrevole 1 anta").tipo == porte.SCOMPARSA
    p = porte.leggi_porta("Porta interna REI 60 2 ante con oblò")
    assert (p.ante, p.oblo, p.sigla) == (2, True, "REI 60")
    p = porte.leggi_porta("Portoncino blindato 1 anta NO VETRO LISCIA STANDARD")
    assert p.blindata and not p.vetro
    assert porte.leggi_porta("Porta interna liscia a SOFFIETTO 1 anta").tipo == porte.SOFFIETTO
    assert porte.leggi_porta("Portone scorrevole REI 120").tipo == porte.RIDOSSO


def test_disegni_porta():
    A = disegno.AntaDisegno
    svg = disegno.svg_porta(900, 2100, porte.leggi_porta("Porta interna REI 60 1 anta con oblò"),
                            [A(900, "battente_esterna", "destra")])
    assert "<circle" in svg and "REI 60" in svg and "stroke-dasharray" in svg
    # A scomparsa: controtelaio tratteggiato fuori dalla cassa, il viewBox si allarga.
    svg = disegno.svg_porta(900, 2100, porte.leggi_porta("Porta interna liscia scorrevole 1 anta"),
                            [A(900, "scorrevole", "sinistra")])
    assert float(svg.split('viewBox="')[1].split()[0]) < -800


def test_prodotto_porta_e_ante_dal_nome(sessione):
    p = next(x for x in service.elenca_prodotti(sessione) if x.codice_esterno == "PO IN 2A LAVOR")
    assert p.tipo_disegno == "porta" and p.con_disegno and p.porta.ante == 2
    # Le ante inviate non bastano: si completano dal nome; una sola semifissa.
    d = _tom(sessione, "PO IN 2A LAVOR", 1600, 2100, [Anta(apertura="battente_esterna", lato="destra")])
    esito = service.anteprima(sessione, d)
    assert not esito.validazione.bloccante
    assert "Porta" in esito.disegno_interno
    assert "1) a spingere, cerniere a sinistra, principale" in esito.descrizione
    assert "2) a tirare, cerniere a destra, semifissa" in esito.descrizione
    c = service.salva_configurazione(sessione, d)
    assert [a.semifissa for a in c.ante] == [False, True]
    assert service.disegno_configurazione(sessione, c.id, "esterno").startswith("<svg")


def test_porta_scorrevole_solo_scorrevole(sessione):
    d = _tom(sessione, "PORTA SCORR STD", 900, 2100, [Anta(apertura="battente", lato="destra")])
    lavoro = service._Lavoro(sessione, d)
    assert [(a.apertura, a.lato.value) for a in lavoro.ante] == [(AperturaAnta.SCORREVOLE, "destra")]
    assert "si apre verso destra" in lavoro.descrizione()
