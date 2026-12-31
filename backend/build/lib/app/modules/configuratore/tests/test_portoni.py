"""Configuratore portoni e serrande (specifica 03, Allegato AD): lettura dei nomi, disegni, scelte e prezzi."""

from decimal import Decimal

from app.modules.configuratore import disegno, portoni, service
from app.modules.configuratore.schemas import Anta, DatiConfigurazione

P = portoni.Portone


def _dati(sessione, codice, larghezza, altezza, ante):
    p = next(x for x in service.elenca_prodotti(sessione) if x.codice == codice)
    dettaglio = service.get_prodotto(sessione, p.id)
    scelte = {o.codice: [v.codice for v in o.valori if v.id == o.predefinito_id] for o in dettaglio.opzioni}
    return DatiConfigurazione(prodotto_id=p.id, larghezza_mm=larghezza, altezza_mm=altezza, ante=ante,
                              scelte=[{"opzione": k, "valori": v} for k, v in scelte.items()])


def test_lettura_dei_nomi():
    leggi = portoni.leggi_portone
    assert leggi("Portone sezionale") == P("sezionale", motorizzato=True, finitura="doghe")
    assert leggi("Portone sezionale CON PORTA MOTORIZZATO NO VETRI").porta_pedonale
    assert leggi("Basculante MANUALE IN LAMIERA ZINCATA") == P("basculante", finitura="lamiera")
    assert leggi("Basculante MOTORIZZATA") == P("basculante", motorizzato=True, finitura="doghe")
    assert leggi("Basculante MOTORIZZATA SOLO ACCIAIO").finitura == "lamiera"
    assert leggi("Portone scorrevole cieco NO MOTORE") == P("scorrevole", finitura="lamiera")
    assert leggi("Portone scorrevole REI 120").sigla == "REI 120"
    assert leggi("Porta rapida ad avvolgimento rapido").tipo == "rapida"
    assert leggi("Serranda zincata avvolgibile A TUBOLARI motorizzata spessore D 14 passo 77").finitura == "tubolari"
    assert leggi("Serranda zincata avvolgibile CIECA motorizzzata spessore 10/10") == \
        P("serranda", motorizzato=True, finitura="cieca")
    assert leggi("Portone a battente 2 ante in acciaio zincato") == P("battente", ante=2)
    assert leggi("Maniglia per portone") is None
    assert [leggi(n).scelta for n in ("Portone sezionale", "Portone sezionale CON PORTA", "Portone scorrevole",
                                      "Porta rapida", "Portone a battente 1 anta")] == \
        [None, "porta_pedonale", "verso", "lato_motore", "battente"]


def test_disegni():
    sez = disegno.svg_portone(3000, 2500, portoni.leggi_portone("Portone sezionale CON PORTA"),
                              {"porta_pedonale": "centro"})
    assert "Portone sezionale 3000" in sez and ">M<" in sez
    assert ">M<" not in disegno.svg_portone(3000, 2500, portoni.leggi_portone("Basculante MANUALE"))
    rei = disegno.svg_portone(3000, 2500, portoni.leggi_portone("Portone scorrevole REI 120"), {"verso": "destra"})
    assert "REI 120" in rei and "Portone scorrevole" in rei
    tub = disegno.svg_portone(3000, 2500, portoni.leggi_portone("Serranda A TUBOLARI motorizzata"))
    cieca = disegno.svg_portone(3000, 2500, portoni.leggi_portone("Serranda CIECA motorizzata"))
    assert tub.count("<line") > cieca.count("<line")
    # Battente: verso l'interno tratteggiato dall'esterno, pieno dall'interno.
    batt = portoni.leggi_portone("Portone a battente 1 anta")
    assert "stroke-dasharray" in disegno.svg_portone(2000, 2200, batt, {"verso_apertura": "interno"}, "esterno")
    assert "stroke-dasharray" not in disegno.svg_portone(2000, 2200, batt, {"verso_apertura": "interno"}, "interno")


def test_tipo_disegno_del_listino(sessione):
    prodotti = {x.codice: x for x in service.elenca_prodotti(sessione)}
    for codice in ("TOM-PORTONE-SEZIONALE", "TOM-BASCULANTE-MANUALE", "TOM-PORTONE-RAPIDO", "TOM-SARAC-ZINC",
                   "TOM-PORTONE-BATT-1", "TOM-PORTONE-BATT-2"):
        assert prodotti[codice].tipo_disegno == "portone", codice
    # Il portone scorrevole REI resta nel gruppo Porte REI ma ha il disegno del portone (AD.9).
    rei = prodotti["TOM-PORTONE-SCORR-REI"]
    assert rei.tipo_disegno == "portone" and rei.portone.sigla == "REI 120" and rei.porta is None


def test_scelte_e_descrizione(sessione):
    d = _dati(sessione, "TOM-POR-SEZ-PORT", 3000, 2500, [])
    assert "Porta pedonale a sinistra (vista esterna)" in service.anteprima(sessione, d).descrizione
    d = _dati(sessione, "TOM-POR-SEZ-PORT", 3000, 2500, [Anta(apertura="fissa", lato=None)])
    assert "Porta pedonale al centro" in service.anteprima(sessione, d).descrizione
    d = _dati(sessione, "TOM-PORTONE-SCORR-CIECO", 3000, 2500, [Anta(apertura="scorrevole", lato="destra")])
    c = service.salva_configurazione(sessione, d)
    assert [(a.apertura.value, a.lato.value) for a in c.ante] == [("scorrevole", "destra")]
    assert "Portone scorrevole" in service.disegno_configurazione(sessione, c.id, "esterno")
    d = _dati(sessione, "TOM-PORTONE-RAPIDO", 3000, 3000, [])
    assert "Motore a destra (vista esterna)" in service.anteprima(sessione, d).descrizione
    d = _dati(sessione, "TOM-PORTONE-BATT-1", 1200, 2200, [Anta(apertura="battente_esterna", lato="destra")])
    assert "si apre verso l'esterno, cerniere a destra" in service.anteprima(sessione, d).descrizione
    due = service._Lavoro(sessione, _dati(sessione, "TOM-PORTONE-BATT-2", 3000, 2500, []))
    assert [(a.lato.value, a.semifissa) for a in due.ante] == [("sinistra", True), ("destra", False)]
    # Basculanti e serrande non hanno scelte.
    assert service._Lavoro(sessione, _dati(sessione, "TOM-SARAC-ZINC", 3000, 2500, [])).ante == []


def test_prezzi_corretti(sessione):
    def prezzo(codice, larghezza, altezza):
        return service.anteprima(sessione, _dati(sessione, codice, larghezza, altezza, [])).prezzo.prezzo_unitario

    # AD.10: riga e colonna 1750 con la regola della tabella; con porta × 630/560, scorrevole × 530/560.
    assert prezzo("TOM-PORTONE-SEZIONALE", 1750, 1750) == Decimal("3000")
    assert prezzo("TOM-PORTONE-SEZIONALE", 3000, 2500) == Decimal("3800")
    assert prezzo("TOM-POR-SEZ-PORT", 3000, 2500) == Decimal("4280")
    assert prezzo("TOM-PORTONE-SCORR-CIECO", 3000, 2500) == Decimal("3600")
    # AD.8: battente 290 €/m², minimo 2 m² (1 anta) e 3 m² (2 ante).
    assert prezzo("TOM-PORTONE-BATT-1", 2000, 2500) == Decimal("1450")
    assert prezzo("TOM-PORTONE-BATT-2", 1000, 2000) == Decimal("870")
