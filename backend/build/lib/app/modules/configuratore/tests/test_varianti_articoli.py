"""Profili e tinte nell'elenco Articoli; profilo sempre obbligatorio sui serramenti (specifica 03, Allegato AC).

Solo dati finti. I prezzi nuovi dei test valgono da domani e si cancellano alla fine, così i prezzi di oggi
del catalogo della migrazione non cambiano per gli altri test.
"""

from datetime import timedelta
from decimal import Decimal

import pytest
from sqlalchemy import text

from app.core.db import motore
from app.core.schemas import Ruolo
from app.modules.configuratore import repository, service
from app.modules.configuratore.schemas import (
    DatiConfigurazione,
    DatiVariante,
    FiltriVarianti,
    NuovaVariante,
    NuovoPrezzoVariante,
    StatoArticolo,
    TrasmittanzaProfilo,
)

GRUPPO_PROVA = "TOM_PROFILO_REI"


@pytest.fixture(autouse=True)
def togli_prezzi_futuri():
    yield
    with motore().begin() as conn:
        # Varianti create dai test delle API (codice TEST_...), con i loro prezzi.
        conn.execute(text("DELETE FROM configuratore.prezzi WHERE cfg_prz_cfg_val_id IN "
                          "(SELECT cfg_val_id FROM configuratore.valori WHERE cfg_val_codice LIKE 'TEST\\_%')"))
        conn.execute(text("DELETE FROM configuratore.valori WHERE cfg_val_codice LIKE 'TEST\\_%'"))
        conn.execute(text("DELETE FROM configuratore.prezzi WHERE cfg_prz_valido_dal > CURRENT_DATE + 0 "
                          "AND cfg_prz_cfg_val_id IN (SELECT v.cfg_val_id FROM configuratore.valori v JOIN "
                          "configuratore.opzioni o ON o.cfg_opz_id = v.cfg_val_cfg_opz_id WHERE o.cfg_opz_codice = :g)"),
                     {"g": GRUPPO_PROVA})


def _articoli_del_gruppo(sessione, codice_categoria):
    categoria = next(c for c in service.elenca_categorie(sessione) if c.codice == codice_categoria)
    return service.elenca_prodotti(sessione, categoria.id)


def test_gruppi_di_varianti(sessione):
    gruppi = {g.codice: g for g in service.gruppi_varianti(sessione)}
    assert {"TOM_PROFILI_NEW", "TOM_PROFILI_PVC_NEW", "TOM_PROFILI_ACCIAIO", "TOM_TINTA_NEW"} <= set(gruppi)
    assert gruppi["TOM_PROFILI_NEW"].nome == "Profili alluminio" and gruppi["TOM_PROFILI_NEW"].varianti > 10


def test_elenco_profili_con_prezzo_e_articoli(sessione):
    varianti = service.elenca_varianti(sessione, FiltriVarianti(gruppo="TOM_PROFILI_NEW"))
    profilo = next(v for v in varianti if v.codice == "77IW")
    assert profilo.nome == "Profilo ALUK 77IW" and profilo.articoli > 1
    assert profilo.tipo == "mq" and profilo.importo_min > 0
    filtrate = service.elenca_varianti(sessione, FiltriVarianti(gruppo="TOM_PROFILI_NEW", testo="77iw"))
    assert [v.codice for v in filtrate] == ["77IW"]
    dettaglio = service.get_variante(sessione, "TOM_PROFILI_NEW", "77IW")
    assert len(dettaglio.usi) == profilo.articoli
    assert all(u.articolo_codice.startswith("TOM-") for u in dettaglio.usi)


def test_gruppo_sconosciuto(sessione):
    with pytest.raises(service.NonTrovato):
        service.elenca_varianti(sessione, FiltriVarianti(gruppo="TOM_SERRAMENTI"))


def test_prezzo_nuovo_in_tutti_gli_articoli(sessione):
    variante = service.elenca_varianti(sessione, FiltriVarianti(gruppo=GRUPPO_PROVA))[0]
    prima = service.get_variante(sessione, GRUPPO_PROVA, variante.codice)
    domani = service._oggi() + timedelta(days=1)
    dopo = service.nuovo_prezzo_variante(sessione, GRUPPO_PROVA, variante.codice,
                                         NuovoPrezzoVariante(importo=Decimal("123.45"), valido_dal=domani))
    # Oggi non cambia niente: il prezzo nuovo vale da domani.
    assert [u.importo for u in dopo.usi] == [u.importo for u in prima.usi]
    for uso in prima.usi:
        listino = repository.listino_in_vigore(sessione, uso.articolo_id, service._oggi())
        righe = repository.prezzi(sessione, listino.cfg_lis_id, uso.articolo_id, domani)
        nuova = [r for r in righe if r.cfg_prz_valido_dal == domani]
        assert len(nuova) == 1 and nuova[0].cfg_prz_importo == Decimal("123.45")
        assert uso.tipo is None or nuova[0].cfg_prz_tipo == uso.tipo
        # Lo storico resta: la riga di oggi c'è ancora.
        if uso.importo is not None:
            assert any(r.cfg_prz_importo == uso.importo for r in repository.tutti_i_prezzi(sessione, uso.articolo_id))
    sessione.rollback()


def test_profilo_obbligatorio_sui_serramenti_acciaio(sessione):
    acciaio = _articoli_del_gruppo(sessione, "TOM_SERRAMENT_ACCIA")
    assert acciaio
    p = acciaio[0]
    opzioni = {o.codice: o for o in service.get_prodotto(sessione, p.id).opzioni}
    assert opzioni["TOM_PROFILI_ACCIAIO"].obbligatoria
    if "TOM_PROFI_LEGNO_NEW" in opzioni:
        assert not opzioni["TOM_PROFI_LEGNO_NEW"].obbligatoria  # rivestimento in legno: facoltativo
    senza = service.anteprima(sessione, DatiConfigurazione(prodotto_id=p.id, larghezza_mm=1000, altezza_mm=1400))
    assert senza.validazione.bloccante
    assert any(x.opzione == "TOM_PROFILI_ACCIAIO" for x in senza.validazione.problemi)


@pytest.mark.parametrize("categoria, profilo", [
    ("TOM_SERRAMENTI", "TOM_PROFILI_NEW"), ("TOM_SERRAMENTI_PVC", "TOM_PROFILI_PVC_NEW"),
    ("TOM_SERRAMENT_LEGNO", "TOM_PROFI_LEGNO_NEW"), ("TOM_SERR_REI", "TOM_PROFILO_REI"),
])
def test_profilo_obbligatorio_sugli_altri_serramenti(sessione, categoria, profilo):
    for p in _articoli_del_gruppo(sessione, categoria):
        opzioni = {o.codice: o for o in service.get_prodotto(sessione, p.id).opzioni}
        if profilo in opzioni:
            assert opzioni[profilo].obbligatoria, p.codice


def test_permessi_api(client, token_di):
    ufficio = token_di(client, Ruolo.UFFICIO, "ufficio.varianti@example.com")
    admin = token_di(client, Ruolo.AMMINISTRATORE, "admin.varianti@example.com")
    agente = token_di(client, Ruolo.AGENTE, "agente.varianti@example.com")
    r = client.get("/api/configuratore/varianti/gruppi", headers=admin)
    assert r.status_code == 200 and any(g["codice"] == "TOM_PROFILI_NEW" for g in r.json())
    for chi in (agente, ufficio):
        for percorso in ("", "/gruppi", "/TOM_PROFILI_NEW/77IW", f"/gruppi/{GRUPPO_PROVA}/articoli"):
            assert client.get(f"/api/configuratore/varianti{percorso}", headers=chi).status_code == 403
    r = client.get("/api/configuratore/varianti", params={"gruppo": "TOM_PROFILI_NEW"}, headers=admin)
    assert r.status_code == 200 and any(v["codice"] == "77IW" for v in r.json())
    assert client.get("/api/configuratore/varianti", params={"gruppo": "NIENTE"}, headers=admin).status_code == 404
    r = client.get("/api/configuratore/varianti/TOM_PROFILI_NEW/77IW", headers=admin)
    assert r.status_code == 200 and r.json()["usi"]
    assert client.get("/api/configuratore/varianti/TOM_PROFILI_NEW/NIENTE", headers=admin).status_code == 404
    codice = client.get("/api/configuratore/varianti", params={"gruppo": GRUPPO_PROVA}, headers=admin).json()[0]["codice"]
    domani = (service._oggi() + timedelta(days=1)).isoformat()
    corpo = {"importo": "99", "valido_dal": domani}
    url = f"/api/configuratore/varianti/{GRUPPO_PROVA}/{codice}/prezzi"
    assert client.post(url, json=corpo, headers=ufficio).status_code == 403
    assert client.post(url, json=corpo, headers=admin).status_code == 201
    ieri = (service._oggi() - timedelta(days=1)).isoformat()
    assert client.post(url, json={"importo": "99", "valido_dal": ieri}, headers=admin).status_code == 400


# ---------- AC.5: modificare tutto (le prove sul servizio si annullano a fine test) ----------


def test_modifica_nome_descrizione_e_uw(sessione):
    prima = service.get_variante(sessione, "TOM_PROFILI_NEW", "77IW")
    uw = TrasmittanzaProfilo(telaio={"uf": "1.5", "mm": 90}, psi_doppio="0.04", fonte="Prova")
    dopo = service.modifica_variante(sessione, "TOM_PROFILI_NEW", "77IW",
                                     DatiVariante(nome="Profilo prova 77", descrizione="Testo di prova", trasmittanza=uw))
    assert dopo.nome == "Profilo prova 77" and dopo.descrizione == "Testo di prova"
    assert dopo.trasmittanza == {"telaio": {"uf": 1.5, "mm": 90}, "psi_doppio": 0.04, "fonte": "Prova"}
    assert dopo.articoli == prima.articoli
    # Il nome nuovo arriva nel Dettaglio articolo di ogni serramento.
    opzioni = {o.codice: o for o in service.get_prodotto(sessione, prima.usi[0].articolo_id).opzioni}
    assert any(v.nome == "Profilo prova 77" for v in opzioni["TOM_PROFILI_NEW"].valori)


def test_nuova_variante_e_archivia(sessione):
    articoli = [u.articolo_id for u in service.get_variante(sessione, "TOM_PROFILI_NEW", "77IW").usi][:2]
    nuova = service.crea_variante(sessione, "TOM_PROFILI_NEW", NuovaVariante(
        codice="test_nuovo", nome="Profilo nuovo di prova", tipo="mq", importo=Decimal("321"), articoli=articoli))
    assert nuova.codice == "TEST_NUOVO" and nuova.articoli == 2 and nuova.importo_min == Decimal("321")
    assert nuova.tipo == "mq"
    with pytest.raises(service.ErroreConfiguratore):
        service.crea_variante(sessione, "TOM_PROFILI_NEW", NuovaVariante(codice="TEST_NUOVO", nome="Doppio"))
    archiviata = service.archivia_variante(sessione, "TOM_PROFILI_NEW", "TEST_NUOVO")
    assert archiviata.stato == "archiviato"
    attive = service.elenca_varianti(sessione, FiltriVarianti(gruppo="TOM_PROFILI_NEW"))
    assert "TEST_NUOVO" not in {v.codice for v in attive}
    archiviate = service.elenca_varianti(sessione, FiltriVarianti(gruppo="TOM_PROFILI_NEW", stato=StatoArticolo.ARCHIVIATO))
    assert "TEST_NUOVO" in {v.codice for v in archiviate}
    opzioni = {o.codice: o for o in service.get_prodotto(sessione, articoli[0]).opzioni}
    assert "TEST_NUOVO" not in {v.codice for v in opzioni["TOM_PROFILI_NEW"].valori}
    assert service.ripristina_variante(sessione, "TOM_PROFILI_NEW", "TEST_NUOVO").stato == "attivo"


def test_nuova_variante_su_articolo_sbagliato(sessione):
    altro = _articoli_del_gruppo(sessione, "TOM_SERRAMENT_ACCIA")[0]
    with pytest.raises(service.ErroreConfiguratore):
        service.crea_variante(sessione, "TOM_PROFILI_NEW", NuovaVariante(codice="TEST_X", nome="X", articoli=[altro.id]))


def test_permessi_modifica_api(client, token_di):
    ufficio = token_di(client, Ruolo.UFFICIO, "ufficio.varianti2@example.com")
    admin = token_di(client, Ruolo.AMMINISTRATORE, "admin.varianti2@example.com")
    r = client.get(f"/api/configuratore/varianti/gruppi/{GRUPPO_PROVA}/articoli", headers=admin)
    assert r.status_code == 200 and r.json()
    corpo = {"codice": "TEST_API", "nome": "Profilo API", "tipo": "mq", "importo": "10"}
    assert client.post(f"/api/configuratore/varianti/{GRUPPO_PROVA}", json=corpo, headers=ufficio).status_code == 403
    r = client.post(f"/api/configuratore/varianti/{GRUPPO_PROVA}", json=corpo, headers=admin)
    assert r.status_code == 201 and r.json()["codice"] == "TEST_API"
    url = f"/api/configuratore/varianti/{GRUPPO_PROVA}/TEST_API"
    assert client.put(url, json={"nome": "Nuovo nome"}, headers=ufficio).status_code == 403
    assert client.put(url, json={"nome": "Nuovo nome"}, headers=admin).json()["nome"] == "Nuovo nome"
    assert client.put(url, json={"nome": "X", "colore_hex": "rosso"}, headers=admin).status_code == 422
    assert client.post(f"{url}/archivia", headers=ufficio).status_code == 403
    assert client.post(f"{url}/archivia", headers=admin).json()["stato"] == "archiviato"
    assert client.post(f"{url}/ripristina", headers=admin).json()["stato"] == "attivo"


def test_tutti_i_gruppi_insieme(sessione):
    """AC.6: senza gruppo si leggono profili e tinte di tutti gli 8 gruppi, per l'elenco "Tutti" degli Articoli."""
    tutte = service.elenca_varianti(sessione, FiltriVarianti())
    gruppi = {v.gruppo_codice for v in tutte}
    assert {"TOM_PROFILI_NEW", "TOM_TINTA_NEW"} <= gruppi
    profilo = next(v for v in tutte if v.codice == "77IW" and v.gruppo_codice == "TOM_PROFILI_NEW")
    assert profilo.importo_min == service.get_variante(sessione, "TOM_PROFILI_NEW", "77IW").importo_min
    cercate = service.elenca_varianti(sessione, FiltriVarianti(testo="77iw"))
    assert [v.codice for v in cercate] == ["77IW"]
