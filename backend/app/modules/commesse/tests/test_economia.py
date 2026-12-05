"""Costi, ricavi, parametri economici e storico (specifica 05, sezione 4.4)."""

from datetime import date
from decimal import Decimal

import pytest

from app.modules.anagrafiche import service as anagrafiche
from app.modules.anagrafiche.schemas import DatiSoggetto, RuoloSoggetto, TipoSoggetto
from app.modules.commesse import service
from app.modules.commesse.schemas import (
    CategoriaCosto,
    FiltriStorico,
    FonteCosto,
    FontePrezzo,
    ModificaParametri,
    NuovoCosto,
    StatoRiga,
)

OGGI = date(2026, 12, 5)


def test_parametri_generali_iniziali(sessione):
    p = service.parametri_economici(sessione)
    assert (p.tariffa_officina, p.tariffa_cantiere, p.perc_costi_generali, p.perc_utile_target) == (
        Decimal("35.00"), Decimal("35.00"), Decimal("10.00"), Decimal("20.00"),
    )
    assert not p.personalizzati


def test_ore_alla_tariffa_in_vigore(sessione, commessa):
    officina = service.registra_costo(
        sessione, commessa.id, NuovoCosto(categoria=CategoriaCosto.ORE_OFFICINA, data=OGGI, quantita=Decimal("10"))
    )
    assert (officina.prezzo_unitario, officina.importo, officina.unita) == (Decimal("35.00"), Decimal("350.00"), "h")
    assert officina.fonte_prezzo == FontePrezzo.TARIFFA_ORARIA

    # Eccezione sulla commessa: vale da qui in avanti, i costi già registrati non cambiano.
    p = service.modifica_parametri_commessa(sessione, commessa.id, ModificaParametri(tariffa_cantiere=Decimal("40")))
    assert p.tariffa_cantiere == Decimal("40.00") and p.tariffa_officina == Decimal("35.00") and p.personalizzati
    cantiere = service.registra_costo(
        sessione, commessa.id, NuovoCosto(categoria=CategoriaCosto.ORE_CANTIERE, data=OGGI, quantita=Decimal("8"))
    )
    assert cantiere.importo == Decimal("320.00")
    assert service.dettaglio_commessa(sessione, commessa.id).costi[0].importo == Decimal("350.00")

    # Tolta l'eccezione si torna ai valori generali.
    assert not service.modifica_parametri_commessa(sessione, commessa.id, ModificaParametri()).personalizzati


def test_impostazioni_generali(sessione, commessa):
    service.modifica_impostazioni(sessione, ModificaParametri(perc_utile_target=Decimal("25")))
    p = service.parametri_economici(sessione, commessa.id)
    assert p.perc_utile_target == Decimal("25.00") and p.tariffa_officina == Decimal("35.00")


def test_materiali_con_prezzo_e_fonte(sessione, commessa):
    fornitore = anagrafiche.crea_soggetto(
        sessione, DatiSoggetto(tipo=TipoSoggetto.AZIENDA, ragione_sociale="Fornitore Finto", ruoli=[RuoloSoggetto.FORNITORE])
    )
    email = anagrafiche.aggiungi_nota(sessione, fornitore.id, "Offerta profili: 12,50 €/m")
    c = service.registra_costo(
        sessione,
        commessa.id,
        NuovoCosto(
            categoria=CategoriaCosto.MATERIALI,
            descrizione="Profili alluminio",
            data=OGGI,
            quantita=Decimal("40"),
            unita="m",
            prezzo_unitario=Decimal("12.50"),
            fonte_prezzo=FontePrezzo.OFFERTA_FORNITORE,
            contatto_id=email.id,
            fornitore_id=fornitore.id,
        ),
    )
    assert c.importo == Decimal("500.00") and c.contatto_id == email.id

    prezzario = service.registra_costo(
        sessione,
        commessa.id,
        NuovoCosto(
            categoria=CategoriaCosto.MATERIALI,
            data=OGGI,
            importo=Decimal("99.99"),
            fonte_prezzo=FontePrezzo.PREZZARIO_REGIONALE,
            riferimento_prezzo="Prezzario regionale 2026, voce finta 01.02",
        ),
    )
    assert prezzario.importo == Decimal("99.99")

    with pytest.raises(service.ErroreCommesse, match="offerta del fornitore"):
        service.registra_costo(
            sessione,
            commessa.id,
            NuovoCosto(categoria=CategoriaCosto.MATERIALI, data=OGGI, importo=1, fonte_prezzo=FontePrezzo.OFFERTA_FORNITORE),
        )
    with pytest.raises(service.ErroreCommesse, match="importo"):
        service.registra_costo(sessione, commessa.id, NuovoCosto(categoria=CategoriaCosto.ALTRO, data=OGGI))


def test_costo_idempotente_su_id_esterno(sessione, commessa):
    dati = NuovoCosto(
        categoria=CategoriaCosto.ORE_CANTIERE, data=OGGI, quantita=Decimal("8"), fonte=FonteCosto.CANTIERI, id_esterno="evento-1"
    )
    a = service.registra_costo(sessione, commessa.id, dati)
    b = service.registra_costo(sessione, commessa.id, dati)
    assert a.id == b.id
    assert len(service.dettaglio_commessa(sessione, commessa.id).costi) == 1


def test_riepilogo_e_annullamento(sessione, firmato, commessa):
    service.crea_da_preventivo(sessione, firmato(variante_di_pre_pre_id=commessa.preventivo_id, totale_imponibile=Decimal("1000")))
    service.registra_costo(sessione, commessa.id, NuovoCosto(categoria=CategoriaCosto.ORE_OFFICINA, data=OGGI, quantita=Decimal("30")))
    service.registra_costo(sessione, commessa.id, NuovoCosto(categoria=CategoriaCosto.ORE_CANTIERE, data=OGGI, quantita=Decimal("40")))
    service.registra_costo(sessione, commessa.id, NuovoCosto(categoria=CategoriaCosto.MATERIALI, data=OGGI, importo=Decimal("4000")))
    sbagliato = service.registra_costo(
        sessione, commessa.id, NuovoCosto(categoria=CategoriaCosto.TRASPORTI, data=OGGI, importo=Decimal("777"))
    )
    assert service.annulla_costo(sessione, sbagliato.id).stato == StatoRiga.ANNULLATO

    r = service.riepilogo_economico(sessione, commessa.id)
    assert (r.ricavi_contratto, r.ricavi_varianti, r.ricavi_totali) == (
        Decimal("10000.00"), Decimal("1000.00"), Decimal("11000.00"),
    )
    assert r.costi_per_categoria[CategoriaCosto.ORE_OFFICINA] == Decimal("1050.00")
    assert r.costi_per_categoria[CategoriaCosto.ORE_CANTIERE] == Decimal("1400.00")
    assert r.costi_per_categoria[CategoriaCosto.TRASPORTI] == Decimal("0.00")
    assert r.ore_per_categoria[CategoriaCosto.ORE_CANTIERE] == Decimal("40")
    assert r.costi_totali == Decimal("6450.00")
    assert (r.margine, r.margine_perc) == (Decimal("4550.00"), Decimal("41.36"))

    variante = next(x for x in service.dettaglio_commessa(sessione, commessa.id).ricavi if x.tipo == "variante")
    service.annulla_ricavo(sessione, variante.id)
    assert service.riepilogo_economico(sessione, commessa.id).ricavi_totali == Decimal("10000.00")


def test_storico_commesse_chiuse(sessione, firmato, commessa):
    service.registra_costo(sessione, commessa.id, NuovoCosto(categoria=CategoriaCosto.MATERIALI, data=OGGI, importo=Decimal("3000")))
    service.chiudi_commessa(sessione, commessa.id)
    service.crea_da_preventivo(sessione, firmato())  # ancora aperta: non compare
    storico = service.storico_commesse_chiuse(sessione, FiltriStorico())
    assert [s.commessa.id for s in storico] == [commessa.id]
    assert storico[0].riepilogo.margine == Decimal("7000.00")
