"""Persiana scelta come variante del serramento (specifica 03, Allegato W): si vede nel disegno della finestra."""

from app.modules.configuratore import disegno, persiane, service
from app.modules.configuratore.schemas import Anta, VarianteDisegno
from app.modules.configuratore.tests.test_aperture_disegno import _tom

P = persiane.Persiana


def test_lettura_del_nome():
    leggi = persiane.leggi_persiana
    assert leggi("Persiana finestra a 2 ante ANTONE") == P(1, 1, "ANTONE")
    assert leggi("Persiana finestra a 1 anta A LAMELLE") == P(1, 0, "LAMELLE_FISSE")
    assert leggi("Persiana finestra a 2 ante A LAMELLE APRIBILI E BUGNE") == P(1, 1, "LAMELLE_ORIENTABILI")
    assert leggi("Persiana porta finestra 3 ante ANTONE") == P(2, 1, "ANTONE")
    assert leggi("Persiana porta finestra a 3 ante LIBRO") == P(2, 1, "ANTONE", libro=True)
    assert leggi("Persiana porta finestra a 4 ante LIBRO") == P(2, 2, "ANTONE", libro=True)
    assert leggi("Persiana finestra 2 ante LIBRO") == P(2, 2, "ANTONE", libro=True)
    assert leggi("Persiana porta finestra 1 anta e MEZZA LIBRO") == P(2, 0, "ANTONE", libro=True)
    assert leggi("Persiana finestra a 1 anta MONEGINA INTERNA") == P(1, 0, "ANTONE", interna=True)
    assert leggi("OLD non usare") is None and leggi(None) is None
    assert P(2, 1, "ANTONE").con_lato and not P(1, 1, "ANTONE").con_lato
    # Lato visto dall'esterno; dall'interno è specchiato.
    assert persiane.pannelli(P(2, 1, "ANTONE"), "destra", "esterno") == (1, 2)
    assert persiane.pannelli(P(2, 1, "ANTONE"), "destra", "interno") == (2, 1)


def test_disegno_ante_per_lato():
    ante = [disegno.AntaDisegno(1200, "battente", "sinistra")]
    base = disegno.svg(1200, 1400, ante, "#FFFFFF")
    tre = disegno.svg(1200, 1400, ante, "#FFFFFF", complementi=disegno.Complementi(
        scuro=True, scuro_pannelli=(2, 1)))
    due = disegno.svg(1200, 1400, ante, "#FFFFFF", complementi=disegno.Complementi(
        scuro=True, scuro_pannelli=(1, 1)))
    assert tre.count("<rect") > due.count("<rect") > base.count("<rect")


def _serramento(sessione, persiana: str | None, varianti=None):
    scelte = {"TOM_PERSIANE_NEW": [persiana], "TOM_PROFILO_PERSIAN": ["PER_BUGNATA"],
              "TOM_TINTA_SCURI_NEW": ["PVC_TINTA_LEGNO"]} if persiana else {}
    d = _tom(sessione, "SERR 1 ANTA DK LEGNO", 1000, 1400, [Anta(apertura="anta_ribalta", lato="sinistra")], scelte)
    return d.model_copy(update={"varianti_disegno": varianti or {}})


def test_persiana_nel_disegno_del_serramento(sessione):
    senza = service.anteprima(sessione, _serramento(sessione, None))
    con = service.anteprima(sessione, _serramento(sessione, "PERS_FIN_2_ANTE_DOGH"))
    assert con.disegno_esterno.count("<rect") > senza.disegno_esterno.count("<rect") + 1
    assert con.disegno_interno.count("<rect") > senza.disegno_interno.count("<rect") + 1
    assert "Persiana: " not in con.descrizione  # ante uguali sui due lati: niente lato da scegliere
    c = service.salva_configurazione(sessione, _serramento(sessione, "PERS_FIN_2_ANTE_DOGH"))
    assert c.varianti_disegno == {}
    salvato = service.disegno_configurazione(sessione, c.id, "esterno")
    assert salvato.count("<rect") > senza.disegno_esterno.count("<rect") + 1


def test_lato_persiana_con_ante_diverse(sessione):
    d = _serramento(sessione, "PERS_P_FIN_3_ANTE")
    esito = service.anteprima(sessione, d)
    assert "Persiana: 2 ante a sinistra, 1 anta a destra (viste dall'esterno)" in esito.descrizione
    d = _serramento(sessione, "PERS_P_FIN_3_ANTE", {"TOM_PERSIANE_NEW": VarianteDisegno(lato="destra")})
    assert "Persiana: 1 anta a sinistra, 2 ante a destra" in service.anteprima(sessione, d).descrizione
    c = service.salva_configurazione(sessione, d)
    assert c.varianti_disegno["TOM_PERSIANE_NEW"].lato.value == "destra"


def test_monegina_solo_da_dentro(sessione):
    senza = service.anteprima(sessione, _serramento(sessione, None))
    con = service.anteprima(sessione, _serramento(sessione, "PERS_1A_MONEG"))
    assert con.disegno_esterno.count("<rect") == senza.disegno_esterno.count("<rect")
    assert con.disegno_interno.count("<rect") > senza.disegno_interno.count("<rect")
