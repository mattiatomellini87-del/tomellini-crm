"""Configuratore zanzariere (specifica 03, Allegato Y): da sola e come variante del serramento."""

from app.modules.configuratore import disegno, service, zanzariere
from app.modules.configuratore.schemas import Anta, VarianteDisegno
from app.modules.configuratore.tests.test_aperture_disegno import _tom


def test_lettura_del_nome():
    Z = zanzariere.Zanzariera
    assert zanzariere.leggi_zanzariera("Zanzariera verticale apribile") == Z("verticale")
    assert zanzariere.leggi_zanzariera("Zanzariera orizzontale apribile ECOBONUS") == Z("orizzontale")
    assert zanzariere.leggi_zanzariera("Zanzariera verticale apribile motorizzata grandi dimensioni") == \
        Z("verticale", True)
    assert zanzariere.leggi_zanzariera("Zanzariera fissa") == Z("fissa")
    assert zanzariere.leggi_zanzariera("Inferriata fissa") is None
    assert zanzariere.ante_proposte(1800) == 2 and zanzariere.ante_proposte(1200) == 1


def test_disegni_da_sola():
    vert = disegno.svg_zanzariera(1000, 1400, "verticale")
    assert "Zanzariera 1000" in vert and "rete-zanzariera" in vert and ">M</text>" not in vert
    assert ">M</text>" in disegno.svg_zanzariera(1000, 1400, "verticale", motorizzata=True)
    # Orizzontale: 2 ante = due cassonetti e due barre; con 1 anta il cassonetto cambia lato dall'interno.
    assert disegno.svg_zanzariera(2000, 1400, "orizzontale", ante=2).count("<rect") > \
        disegno.svg_zanzariera(2000, 1400, "orizzontale", ante=1).count("<rect") - 1
    esterno = disegno.svg_zanzariera(1000, 1400, "orizzontale", ante=1, lato="destra")
    interno = disegno.svg_zanzariera(1000, 1400, "orizzontale", ante=1, lato="destra", lato_vista="interno")
    assert '<rect x="950.0" y="0.0" width="50.0"' in esterno and '<rect x="0.0" y="0.0" width="50.0"' in interno


def test_zanzariera_da_sola(sessione):
    p = next(x for x in service.elenca_prodotti(sessione) if x.codice_esterno == "ZANZ ORIZZ")
    assert p.tipo_disegno == "zanzariera" and p.zanzariera.tipo == "orizzontale"
    d = _tom(sessione, "ZANZ ORIZZ", 1000, 1400, [Anta(apertura="scorrevole", lato="destra")])
    esito = service.anteprima(sessione, d)
    assert "Zanzariera 1000" in esito.disegno_esterno
    assert "Apertura: 1 anta, cassonetto a destra (vista esterna)" in esito.descrizione
    # Prezzo dal listino al m², con il minimo di 1,8 m²: le scelte non lo cambiano.
    due = service.anteprima(sessione, d.model_copy(update={"ante": [Anta(apertura="scorrevole"),
                                                                     Anta(apertura="scorrevole")]}))
    assert due.prezzo.prezzo_totale == esito.prezzo.prezzo_totale == 170 * 1.8
    assert "2 ante, chiusura al centro" in due.descrizione
    c = service.salva_configurazione(sessione, d)
    assert [a.lato.value for a in c.ante] == ["destra"]
    assert "Zanzariera" in service.disegno_configurazione(sessione, c.id, "esterno")
    # Larga: 2 ante proposte se non si indica nulla; verticale senza scelte.
    assert len(service._Lavoro(sessione, _tom(sessione, "ZANZ ORIZZ", 2000, 1400, [])).ante) == 2
    vert = service.anteprima(sessione, _tom(sessione, "ZANZ MOTO", 1000, 1400, []))
    assert ">M</text>" in vert.disegno_esterno and "Apertura:" not in vert.descrizione


def test_zanzariera_variante_del_serramento(sessione):
    ante = [Anta(apertura="anta_ribalta", lato="sinistra")]
    senza = service.anteprima(sessione, _tom(sessione, "SERR 1 ANTA DK PVC", 1200, 1400, ante)).disegno_esterno
    vert = service.anteprima(sessione, _tom(sessione, "SERR 1 ANTA DK PVC", 1200, 1400, ante,
                                            {"TOM_ZANZARIERE_NEW": ["ZANZ_VERT"]}))
    assert 'url(#rete)' in vert.disegno_esterno and 'url(#rete)' not in senza
    assert "Zanzariera:" not in vert.descrizione  # la verticale non ha scelte
    d = _tom(sessione, "SERR 1 ANTA DK PVC", 1200, 1400, ante, {"TOM_ZANZARIERE_NEW": ["ZANZ_ORIZZ"]})
    assert "Zanzariera: 1 anta, cassonetto a sinistra" in service.anteprima(sessione, d).descrizione
    d = d.model_copy(update={"varianti_disegno": {"TOM_ZANZARIERE_NEW": VarianteDisegno(ante=2)}})
    esito = service.anteprima(sessione, d)
    assert "Zanzariera: 2 ante, chiusura al centro" in esito.descrizione
    c = service.salva_configurazione(sessione, d)
    assert c.varianti_disegno["TOM_ZANZARIERE_NEW"].ante == 2
    assert 'url(#rete)' in service.disegno_configurazione(sessione, c.id, "esterno")
