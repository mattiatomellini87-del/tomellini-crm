"""Configuratore inferriate (specifica 03, Allegato U): da sola e come variante del serramento."""

from app.modules.configuratore import disegno, inferriate, service
from app.modules.configuratore.schemas import Anta, VarianteDisegno
from app.modules.configuratore.tests.test_aperture_disegno import _tom


def test_lettura_del_nome():
    assert inferriate.leggi_inferriata("Inferriata fissa a disegno semplice") == inferriate.Inferriata(False)
    assert inferriate.leggi_inferriata("Inferriata apribile a disegno semplice DOPPIO SNODO") == \
        inferriate.Inferriata(True, True)
    assert inferriate.leggi_inferriata("Persiana") is None
    assert inferriate.ante_proposte(1200) == 2 and inferriate.ante_proposte(900) == 1


def test_disegno_inferriata():
    svg = disegno.svg_inferriata(1200, 1500, True, True, 2, None)
    assert "Inferriata 1200" in svg and "stroke-dasharray" in svg  # snodo
    # Più barre su una inferriata più larga.
    assert disegno.svg_inferriata(2000, 1500, False, False, 1, None).count("<rect") > \
        disegno.svg_inferriata(800, 1500, False, False, 1, None).count("<rect")


def test_inferriata_da_sola(sessione):
    p = next(x for x in service.elenca_prodotti(sessione) if x.codice_esterno == "INFER APR DIS SEMPLI")
    assert p.tipo_disegno == "inferriata" and p.inferriata.apribile
    d = _tom(sessione, "INFER APR DIS SEMPLI", 900, 1400, [Anta(apertura="battente", lato="destra")])
    esito = service.anteprima(sessione, d)
    assert "Inferriata 900" in esito.disegno_esterno
    assert "1 anta apribile, cerniere a destra (vista esterna)" in esito.descrizione
    c = service.salva_configurazione(sessione, d)
    assert [a.lato.value for a in c.ante] == ["destra"]
    assert "Inferriata" in service.disegno_configurazione(sessione, c.id, "esterno")
    # Larga: 2 ante proposte se non si indica nulla.
    largo = _tom(sessione, "INFER APR DIS SEMPLI", 1600, 1400, [])
    assert len(service._Lavoro(sessione, largo).ante) == 2


def test_inferriata_variante_del_serramento(sessione):
    d = _tom(sessione, "SERR 1 ANTA DK PVC", 1200, 1400, [Anta(apertura="anta_ribalta", lato="sinistra")],
             {"TOM_INFERRIATE_NEW": ["INFER_APR_DIS_SEMPLI"]})
    # Scelta la variante, l'inferriata si disegna subito con le ante proposte (2, oltre 1.000 mm).
    assert "2 ante apribili" in service.anteprima(sessione, d).descrizione
    senza = service.anteprima(sessione, d.model_copy(update={"scelte": [
        x for x in d.scelte if x.opzione != "TOM_INFERRIATE_NEW"]})).disegno_esterno
    d = d.model_copy(update={"varianti_disegno": {"TOM_INFERRIATE_NEW": VarianteDisegno(ante=1, lato="destra")}})
    esito = service.anteprima(sessione, d)
    assert esito.disegno_esterno.count("<rect") > senza.count("<rect") + 10
    assert 'fill-opacity="0.35"' in esito.disegno_interno  # dall'interno in grigio chiaro
    assert "Inferriata: 1 anta apribile, cerniere a destra" in esito.descrizione
    c = service.salva_configurazione(sessione, d)
    assert c.varianti_disegno["TOM_INFERRIATE_NEW"].ante == 1
    assert service.disegno_configurazione(sessione, c.id, "esterno").count("<rect") > 20
    # Senza la variante niente scelte di disegno salvate.
    d2 = _tom(sessione, "SERR 1 ANTA DK PVC", 1200, 1400, [Anta(apertura="anta_ribalta", lato="sinistra")])
    assert service.salva_configurazione(sessione, d2).varianti_disegno == {}
