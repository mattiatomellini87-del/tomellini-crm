"""Configuratore tapparelle (specifica 03, Allegato Z): da sola e come variante del serramento."""

from app.modules.configuratore import disegno, service, tapparelle
from app.modules.configuratore.schemas import Anta, Gravita, VarianteDisegno
from app.modules.configuratore.tests.test_aperture_disegno import _tom

T = tapparelle.Tapparella


def test_lettura_del_nome():
    leggi = tapparelle.leggi_tapparella
    assert leggi("Tapparella in pvc verticale apribile + 150 mm H") == T("pvc", 55)
    assert leggi("Tapparella in alluminio coibentato verticale apribile + 150 mm H") == T("alluminio", 55)
    assert leggi("Tapparella in alluminio BLINDATO SECURE 2 verticale apribile + 150 mm H") == T("blindata", 40)
    assert leggi("Tapparella ELEPHANT in acciaio verticale apribile + 150 mm H SOLO PER DIMENSIONI OLTRE 4 M") == \
        T("acciaio", 80)
    # Accessori del gruppo: niente disegno.
    assert leggi("Guide in alluminio complete di spazzolini per tapparelle con distanziale") is None
    assert leggi("Motore per tapparella in pvc o alluminio 50 NM") is None
    assert leggi("Kit motorizzazione tapparelle completo di motore a comando radio, pali e supporti") is None
    assert tapparelle.motorizzata(["Kit motorizzazione tapparelle completo di motore a comando radio"])
    assert not tapparelle.motorizzata(["Kit rullo, puleggia, supporti cuscinetti, palo, corda e avvolgitore"])


def test_disegno_da_sola():
    manuale = disegno.svg_tapparella(1200, 1400, 55, "#FFFFFF", False, "destra", "interno")
    assert "Tapparella 1200" in manuale and ">M<" not in manuale
    motore = disegno.svg_tapparella(1200, 1400, 55, "#FFFFFF", True, "destra", "interno")
    assert ">M<" in motore
    # Dall'esterno la cinghia non si vede; stecche più fitte con il passo più piccolo.
    assert disegno.svg_tapparella(1200, 1400, 55, None, False, "destra", "esterno").count("<rect") < \
        manuale.count("<rect")
    assert disegno.svg_tapparella(1200, 1400, 40, None, False, None).count("<line") > \
        disegno.svg_tapparella(1200, 1400, 80, None, False, None).count("<line")


def test_tapparella_da_sola(sessione):
    p = next(x for x in service.elenca_prodotti(sessione) if x.codice_esterno == "TAPP PVC")
    assert p.tipo_disegno == "tapparella" and p.tapparella.tipo == "pvc"
    accessorio = next(x for x in service.elenca_prodotti(sessione) if x.codice_esterno == "GUIDE TAPP ALL")
    assert accessorio.tipo_disegno is None
    # Senza indicazioni il comando è a destra (Mattia, 18/12/2026).
    d = _tom(sessione, "TAPP PVC", 1200, 1400, [])
    esito = service.anteprima(sessione, d)
    assert "Tapparella 1200" in esito.disegno_interno
    assert "Comando a destra (vista interna)" in esito.descrizione
    d = _tom(sessione, "TAPP PVC", 1200, 1400, [Anta(apertura="fissa", lato="sinistra")],
             {"TOM_TAPPARELLE": ["MOTO_TAPP_RADIO"]})
    esito = service.anteprima(sessione, d)
    assert ">M<" in esito.disegno_interno and "Comando a sinistra" in esito.descrizione
    c = service.salva_configurazione(sessione, d)
    assert [a.lato.value for a in c.ante] == ["sinistra"]
    assert ">M<" in service.disegno_configurazione(sessione, c.id, "esterno")


def test_tapparella_variante_del_serramento(sessione):
    ante = [Anta(apertura="anta_ribalta", lato="sinistra")]
    senza = service.anteprima(sessione, _tom(sessione, "SERR 1 ANTA DK PVC", 1200, 1400, ante))
    d = _tom(sessione, "SERR 1 ANTA DK PVC", 1200, 1400, ante, {"TOM_TAPPARELLE": ["TAPP_PVC"]})
    esito = service.anteprima(sessione, d)
    # Vista esterna: telo abbassato con le stecche; vista interna: cinghia sul lato del comando.
    assert esito.disegno_esterno.count("<line") > senza.disegno_esterno.count("<line") + 3
    assert esito.disegno_interno.count("<rect") > senza.disegno_interno.count("<rect")
    assert "Tapparella: comando a destra (vista interna)" in esito.descrizione
    d = d.model_copy(update={"varianti_disegno": {"TOM_TAPPARELLE": VarianteDisegno(lato="sinistra")}})
    c = service.salva_configurazione(sessione, d)
    assert c.varianti_disegno["TOM_TAPPARELLE"].lato.value == "sinistra"
    assert service.disegno_configurazione(sessione, c.id, "esterno").count("<line") > 5
    # Due teli: si disegna il primo e compare un avviso che non blocca.
    due = _tom(sessione, "SERR 1 ANTA DK PVC", 1200, 1400, ante, {"TOM_TAPPARELLE": ["TAPP_PVC", "TAPP_ALL_COIB"]})
    problemi = service.anteprima(sessione, due).validazione.problemi
    assert any(p.gravita == Gravita.AVVISO and "due teli" in p.messaggio for p in problemi)
    # Solo accessori (motore senza telo): nessuna scelta di disegno.
    solo_motore = _tom(sessione, "SERR 1 ANTA DK PVC", 1200, 1400, ante, {"TOM_TAPPARELLE": ["MOTORIZ_TAPPARELLE"]})
    assert service.salva_configurazione(sessione, solo_motore).varianti_disegno == {}
