"""Sezione Articoli (specifica 03, Allegato R). Solo dati finti.

Gli articoli creati qui restano nel database di prova: ogni test usa codici nuovi e cambia i prezzi
solo sulle copie, così gli articoli caricati dalla migrazione non cambiano.
"""

import uuid
from datetime import timedelta
from decimal import Decimal

import pytest
from sqlalchemy import text

from app.core.db import motore
from app.core.schemas import Ruolo
from app.modules.configuratore import service
from app.modules.configuratore.schemas import (
    CopiaArticolo,
    DatiArticolo,
    DatiConfigurazione,
    FiltriArticoli,
    NuovoArticolo,
    NuovoPrezzo,
    StatoArticolo,
)


@pytest.fixture(autouse=True)
def togli_articoli_di_prova():
    """Solo nel database di prova: toglie gli articoli creati dai test, così gli altri test trovano il catalogo
    della migrazione (es. 350 articoli Tomellini)."""
    yield
    prodotti = "SELECT cfg_prd_id FROM configuratore.prodotti WHERE cfg_prd_codice LIKE 'TEST-ART-%' OR cfg_prd_codice LIKE 'TEST-COPIA-%'"
    with motore().begin() as conn:
        conn.execute(text("TRUNCATE configuratore.configurazioni_distinte, configuratore.configurazioni_righe, "
                          "configuratore.configurazioni CASCADE"))
        conn.execute(text(f"DELETE FROM configuratore.prezzi WHERE cfg_prz_cfg_prd_id IN ({prodotti})"))
        conn.execute(text(f"DELETE FROM configuratore.regole WHERE cfg_reg_cfg_prd_id IN ({prodotti})"))
        conn.execute(text("DELETE FROM configuratore.valori WHERE cfg_val_cfg_opz_id IN (SELECT cfg_opz_id FROM "
                          f"configuratore.opzioni WHERE cfg_opz_cfg_prd_id IN ({prodotti}))"))
        conn.execute(text(f"DELETE FROM configuratore.opzioni WHERE cfg_opz_cfg_prd_id IN ({prodotti})"))
        conn.execute(text(f"DELETE FROM configuratore.distinte WHERE cfg_dst_cfg_prd_id IN ({prodotti})"))
        conn.execute(text(f"DELETE FROM configuratore.prodotti WHERE cfg_prd_id IN ({prodotti})"))


def _codice(prefisso="TEST-ART"):
    return f"{prefisso}-{uuid.uuid4().hex[:8]}".upper()


def _gruppo(sessione):
    return next(c for c in service.elenca_categorie(sessione) if c.codice.startswith("TOM_"))


def _dati(prodotto_id, larghezza=1000, altezza=1000, quantita=1, scelte=None, sessione=None):
    if scelte is None and sessione is not None:
        p = service.get_prodotto(sessione, prodotto_id)
        scelte = {o.codice: [v.codice for v in o.valori if v.id == o.predefinito_id] for o in p.opzioni}
    return DatiConfigurazione(prodotto_id=prodotto_id, larghezza_mm=larghezza, altezza_mm=altezza, quantita=quantita,
                              scelte=[{"opzione": k, "valori": v} for k, v in (scelte or {}).items() if v])


def test_nuovo_articolo_a_corpo_con_bandierine(sessione):
    a = service.crea_articolo(sessione, NuovoArticolo(
        codice=_codice(), categoria_id=_gruppo(sessione).id, nome="Smaltimento serramenti vecchi",
        descrizione="Smaltimento in discarica autorizzata", descrizione_interna="Costo discarica Verona",
        unita_misura="corpo", tipo_calcolo="corpo", importo=Decimal("150"), nascondi_pdf=True, importo_compreso=True,
    ))
    sessione.commit()
    assert a.codice_esterno == a.codice and a.stato == "attivo"
    assert a.descrizione_interna == "Costo discarica Verona"
    assert [(p.tipo, p.importo) for p in a.prezzi] == [("corpo", Decimal("150.00"))]
    # Compare nel configuratore e nella ricerca.
    assert any(p.id == a.id and p.nascondi_pdf and p.importo_compreso for p in service.elenca_prodotti(sessione))
    assert [x.id for x in service.elenca_articoli(sessione, FiltriArticoli(testo="discarica"))] == [a.id]
    # Prezzo a corpo: fisso a riga, non cambia con le misure.
    esito = service.anteprima(sessione, _dati(a.id, 3000, 2000))
    assert esito.prezzo.prezzo_unitario == Decimal("150.00")
    # Le bandierine arrivano anche a Preventivi con la configurazione.
    c = service.salva_configurazione(sessione, _dati(a.id), None, None)
    assert c.nascondi_pdf and c.importo_compreso


def test_ore_e_metri_lineari(sessione):
    gruppo = _gruppo(sessione).id
    ore = service.crea_articolo(sessione, NuovoArticolo(codice=_codice(), categoria_id=gruppo, nome="Manodopera",
                                                        unita_misura="ore", tipo_calcolo="ore", importo=Decimal("35")))
    assert service.anteprima(sessione, _dati(ore.id, quantita=Decimal("3"))).prezzo.prezzo_totale == Decimal("105.00")
    ml = service.crea_articolo(sessione, NuovoArticolo(codice=_codice(), categoria_id=gruppo, nome="Bancale",
                                                       unita_misura="ml", tipo_calcolo="ml_larghezza",
                                                       importo=Decimal("40"), minimo=Decimal("1")))
    # Metri lineari in automatico dalla larghezza, con il minimo.
    assert service.anteprima(sessione, _dati(ml.id, 1500, 900)).prezzo.prezzo_unitario == Decimal("60.00")
    assert service.anteprima(sessione, _dati(ml.id, 600, 900)).prezzo.prezzo_unitario == Decimal("40.00")


def test_codice_unico_e_tipo_non_ammesso(sessione):
    gruppo = _gruppo(sessione).id
    codice = _codice()
    service.crea_articolo(sessione, NuovoArticolo(codice=codice, categoria_id=gruppo, nome="A"))
    with pytest.raises(service.ErroreConfiguratore):
        service.crea_articolo(sessione, NuovoArticolo(codice=codice, categoria_id=gruppo, nome="B"))
    with pytest.raises(service.ErroreConfiguratore):
        service.crea_articolo(sessione, NuovoArticolo(codice=_codice(), categoria_id=gruppo, nome="C", tipo_calcolo="tabella"))


def _copia_serramento(sessione):
    originale = next(p for p in service.elenca_prodotti(sessione) if p.codice_esterno == "SERR 1 ANTA DK TEST")
    copia = service.duplica_articolo(sessione, originale.id, CopiaArticolo(codice=_codice("TEST-COPIA")))
    sessione.commit()
    return originale, copia


def test_duplica_con_varianti_regole_e_prezzi(sessione):
    originale, copia = _copia_serramento(sessione)
    assert copia.id != originale.id and copia.nome.endswith("(copia)")
    assert {o.codice for o in copia.opzioni} == {o.codice for o in service.get_prodotto(sessione, originale.id).opzioni}
    prezzo_originale = service.anteprima(sessione, _dati(originale.id, 980, 1260, sessione=sessione)).prezzo
    prezzo_copia = service.anteprima(sessione, _dati(copia.id, 980, 1260, sessione=sessione)).prezzo
    assert prezzo_copia.prezzo_unitario == prezzo_originale.prezzo_unitario


def test_prezzo_nuovo_non_sovrascrive(sessione):
    originale, copia = _copia_serramento(sessione)
    profilo = next(o for o in copia.opzioni if o.codice == "TOM_PROFILI_NEW")
    riga = next(p for p in copia.prezzi if p.valore_id == profilo.predefinito_id)
    prima = service.anteprima(sessione, _dati(copia.id, 980, 1260, sessione=sessione)).prezzo.prezzo_unitario
    domani = service._oggi() + timedelta(days=1)
    service.nuovo_prezzo_articolo(sessione, copia.id, NuovoPrezzo(valore_id=riga.valore_id, tipo=riga.tipo,
                                                                   importo=riga.importo + 100, valido_dal=domani))
    sessione.commit()
    # Oggi vale ancora il vecchio, da domani il nuovo (100 €/m² × 1,5 m² minimi).
    assert service.anteprima(sessione, _dati(copia.id, 980, 1260, sessione=sessione)).prezzo.prezzo_unitario == prima
    dopo = service.calcola_prezzo(sessione, _dati(copia.id, 980, 1260, sessione=sessione), domani).prezzo_unitario
    assert dopo == prima + Decimal("150.00")
    # Le righe vecchie restano nel database; l'originale non cambia.
    assert len([p for p in service.get_articolo(sessione, copia.id).prezzi if p.valore_id == riga.valore_id]) == 1
    assert service.anteprima(sessione, _dati(originale.id, 980, 1260, sessione=sessione)).prezzo.prezzo_unitario == prima
    with pytest.raises(service.ErroreConfiguratore):
        service.nuovo_prezzo_articolo(sessione, copia.id, NuovoPrezzo(tipo="pezzo", importo=1,
                                                                       valido_dal=service._oggi() - timedelta(days=1)))


def test_modifica_e_archivia(sessione):
    gruppo = _gruppo(sessione).id
    a = service.crea_articolo(sessione, NuovoArticolo(codice=_codice(), categoria_id=gruppo, nome="Prima"))
    a = service.modifica_articolo(sessione, a.id, DatiArticolo(categoria_id=gruppo, nome="Dopo", unita_misura="mm",
                                                               descrizione_interna="nota"))
    assert (a.nome, a.unita_misura, a.descrizione_interna) == ("Dopo", "mm", "nota")
    service.archivia_articolo(sessione, a.id)
    assert all(p.id != a.id for p in service.elenca_prodotti(sessione))
    assert [x.id for x in service.elenca_articoli(sessione, FiltriArticoli(testo=a.codice, stato=StatoArticolo.ARCHIVIATO))] == [a.id]
    assert service.ripristina_articolo(sessione, a.id).stato == "attivo"


def test_permessi_api(client, token_di, sessione):
    ufficio = token_di(client, Ruolo.UFFICIO, "ufficio.articoli@example.com")
    admin = token_di(client, Ruolo.AMMINISTRATORE, "admin.articoli@example.com")
    agente = token_di(client, Ruolo.AGENTE, "agente.articoli@example.com")
    corpo = {"codice": _codice(), "categoria_id": str(_gruppo(sessione).id), "nome": "Prova API",
             "tipo_calcolo": "pezzo", "importo": "10"}
    for chi in (agente, ufficio):
        assert client.get("/api/configuratore/articoli", headers=chi).status_code == 403
    assert client.post("/api/configuratore/articoli", json=corpo, headers=ufficio).status_code == 403
    r = client.post("/api/configuratore/articoli", json=corpo, headers=admin)
    assert r.status_code == 201, r.text
    articolo_id = r.json()["id"]
    assert client.get(f"/api/configuratore/articoli/{articolo_id}", headers=ufficio).status_code == 403
    assert client.get(f"/api/configuratore/articoli/{articolo_id}", headers=admin).status_code == 200
    r = client.post(f"/api/configuratore/articoli/{articolo_id}/prezzi", json={"tipo": "pezzo", "importo": "12"},
                    headers=admin)
    assert r.status_code == 201 and Decimal(r.json()["prezzi"][0]["importo"]) == 12
    assert client.post("/api/configuratore/articoli", json=corpo, headers=admin).status_code == 400  # codice già usato


def test_serramenti_senza_serrande_e_parapetti(sessione):
    """Migrazione 0022 (Allegato R.8): tolti dalle varianti dei serramenti in alluminio, restano sulle scale."""
    categorie = {c.id: c.codice for c in service.elenca_categorie(sessione)}
    prodotti = service.elenca_prodotti(sessione)
    serramenti = [p for p in prodotti if categorie.get(p.categoria_id) == "TOM_SERRAMENTI"]
    assert serramenti
    for p in serramenti:
        codici = {o.codice for o in service.get_prodotto(sessione, p.id).opzioni}
        assert not codici & {"TOM_SARACINESCE_NEW", "TOM_PARAPE_E_RECINZ"}
    scale = [p for p in prodotti if categorie.get(p.categoria_id) == "TOM_SCALE"]
    assert any("TOM_PARAPE_E_RECINZ" in {o.codice for o in service.get_prodotto(sessione, p.id).opzioni} for p in scale)


def test_prezzo_base_a_zero_nascosto(sessione):
    """Mattia, 17/12/2026: la riga "Prezzo base" a 0 non si mostra nel dettaglio prezzi."""
    p = next(x for x in service.elenca_prodotti(sessione) if x.codice_esterno == "SERR 1 ANTA DK TEST")
    voci = service.anteprima(sessione, _dati(p.id, 980, 1260, sessione=sessione)).prezzo.voci
    assert voci and all(v.descrizione != "Prezzo base" for v in voci)
