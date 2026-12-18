"""Trasporto e smaltimento su serramenti e persiane del listino Tomellini (specifica 03, Allegato P.12)."""

from decimal import Decimal

from app.modules.configuratore import service
from app.modules.configuratore.schemas import Anta
from app.modules.configuratore.tests.test_aperture_disegno import _tom

FINESTRA = "SERR 1 ANTA DK PVC"
ANTE = [Anta(apertura="anta_ribalta", lato="sinistra")]


def _opzioni(sessione, codice_esterno):
    p = next(x for x in service.elenca_prodotti(sessione) if x.codice_esterno == codice_esterno)
    return {o.codice: o for o in service.get_prodotto(sessione, p.id).opzioni}


def _gruppo(sessione, codice_esterno):
    p = next(x for x in service.elenca_prodotti(sessione) if x.codice_esterno == codice_esterno)
    return service.repository.codici_categorie(sessione)[service.repository.prodotto(sessione, p.id).cfg_prd_cfg_cat_id]


def test_su_tutti_i_serramenti_e_le_persiane_trasporto_gia_spuntato(sessione):
    gruppi = set(service.GRUPPI_SERRAMENTI) | {"TOM_PERSIANE_NEW"}
    articoli = [p for p in service.elenca_prodotti(sessione)
                if p.codice_esterno and _gruppo(sessione, p.codice_esterno) in gruppi]
    assert len(articoli) >= 70
    for p in articoli:
        o = {x.codice: x for x in service.get_prodotto(sessione, p.id).opzioni}
        assert o["TOM_TRASPORTO"].valori_proposti == ["TRASPORTO"]
        assert o["TOM_SMALTIMENTO"].valori_proposti == []  # smaltimento fuori di base (Mattia, 18/12)
        assert not o["TOM_TRASPORTO"].obbligatoria and not o["TOM_SMALTIMENTO"].obbligatoria


def test_non_sugli_altri_articoli(sessione):
    altro = next(p for p in service.elenca_prodotti(sessione)
                 if p.codice_esterno and _gruppo(sessione, p.codice_esterno) == "TOM_TAPPARELLE")
    codici = {o.codice for o in service.get_prodotto(sessione, altro.id).opzioni}
    assert "TOM_TRASPORTO" not in codici and "TOM_SMALTIMENTO" not in codici


def test_prezzi_e_voci(sessione):
    scelte = {"TOM_TRASPORTO": ["TRASPORTO"], "TOM_SMALTIMENTO": ["SMALTIMENTO"]}
    con = service.anteprima(sessione, _tom(sessione, FINESTRA, 800, 1000, ANTE, scelte))
    senza = service.anteprima(sessione, _tom(sessione, FINESTRA, 800, 1000, ANTE,
                                             {"TOM_TRASPORTO": [], "TOM_SMALTIMENTO": []}))
    voci = {v.descrizione: v for v in con.prezzo.voci}
    assert voci["Trasporto"].importo == Decimal("10.00")
    # Superficie vera 0,8 m², senza il minimo fatturato della finestra.
    assert voci["Smaltimento"].importo == Decimal("20.00")
    assert "stima" not in voci["Smaltimento"].calcolo
    assert con.prezzo.prezzo_unitario == senza.prezzo.prezzo_unitario + Decimal("30.00")
    # Voci a sé: non si ripetono nel testo dell'articolo.
    assert "Trasporto" not in con.descrizione and "Smaltimento" not in con.descrizione


def test_quantita(sessione):
    d = _tom(sessione, FINESTRA, 1000, 1000, ANTE, {"TOM_TRASPORTO": ["TRASPORTO"], "TOM_SMALTIMENTO": ["SMALTIMENTO"]})
    d2 = d.model_copy(update={"quantita": Decimal(3)})
    uno = service.anteprima(sessione, d).prezzo
    tre = service.anteprima(sessione, d2).prezzo
    assert tre.prezzo_totale == uno.prezzo_unitario * 3
    assert {v.descrizione: v.importo for v in uno.voci}["Smaltimento"] == Decimal("25.00")
