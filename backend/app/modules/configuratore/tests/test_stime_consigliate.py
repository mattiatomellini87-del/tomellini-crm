"""Aggiornamento mensile dei prezzi consigliati (specifica 03, Allegato P.8)."""

from datetime import date
from decimal import Decimal

import pytest

from app.modules.configuratore import prezzi, service
from app.modules.configuratore.migrations import stime
from app.modules.configuratore.schemas import DatiConfigurazione, NuovoPrezzo, NuovoPrezzoVariante

FONTE = "Prova: prezzario finto gennaio 2027"


def _anteprima(sessione):
    p = next(p for p in service.elenca_prodotti(sessione) if p.codice_esterno == "SERR 1 ANTA DK TEST")
    p = service.get_prodotto(sessione, p.id)
    scelte = [{"opzione": o.codice, "valori": [v.codice for v in o.valori if v.id == o.predefinito_id]}
              for o in p.opzioni]
    dati = DatiConfigurazione(prodotto_id=p.id, quantita=3, larghezza_mm=980, altezza_mm=1260, scelte=scelte)
    esito = service.anteprima(sessione, dati)
    return next(v for v in esito.prezzo.voci if "C77K" in v.descrizione), esito.prezzo


def test_nuova_stima_non_tocca_il_prezzo_nostro(sessione):
    prima, totale_prima = _anteprima(sessione)
    assert prima.importo_consigliato == Decimal("1042.50")  # 695 €/m² × 1,5 m² (tornata 2026-12)
    conn = sessione.connection()
    esito = stime.applica_stime(conn, {"C77K TEST": (Decimal("600"), FONTE), "NON ESISTE": (Decimal("1"), FONTE)},
                                date.today())
    assert esito.righe_aggiunte >= 1
    assert esito.non_trovati == ["NON ESISTE"]
    sessione.expire_all()
    dopo, totale_dopo = _anteprima(sessione)
    assert dopo.importo_consigliato == Decimal("900.00")  # 600 €/m² × 1,5 m²
    assert dopo.importo == prima.importo
    assert totale_dopo.prezzo_totale == totale_prima.prezzo_totale
    # La riga vecchia resta: il prezzo passato non si sovrascrive.
    vecchie = conn.exec_driver_sql(
        "SELECT count(*) FROM configuratore.prezzi z JOIN configuratore.valori v ON v.cfg_val_id = z.cfg_prz_cfg_val_id "
        "WHERE v.cfg_val_codice_esterno = 'C77K TEST' AND z.cfg_prz_importo_consigliato = 590").scalar()
    assert vecchie >= 1


def test_stessa_stima_non_aggiunge_righe(sessione):
    conn = sessione.connection()
    nuova = {"C77K TEST": (Decimal("600"), FONTE)}
    assert stime.applica_stime(conn, nuova, date.today()).righe_aggiunte >= 1
    esito = stime.applica_stime(conn, nuova, date.today())
    assert esito.righe_aggiunte == 0
    assert esito.invariati == ["C77K TEST"]


def test_stima_futura_vale_dalla_sua_data(sessione):
    stime.applica_stime(sessione.connection(), {"C77K TEST": (Decimal("600"), FONTE)}, date(2099, 1, 1))
    sessione.expire_all()
    voce, _ = _anteprima(sessione)
    assert voce.importo_consigliato == Decimal("1042.50")


def test_file_non_valido(tmp_path):
    f = tmp_path / "2027-01.csv"
    f.write_text("codice_articolo;importo;fonte\nC77K TEST;12,5;Fonte\nZANZ VERT;-1;Fonte\n", encoding="utf-8")
    with pytest.raises(ValueError):
        stime.leggi_file(f)
    f.write_text("codice_articolo;importo;fonte\nC77K TEST;12,5;Fonte\n", encoding="utf-8")
    assert stime.leggi_file(f) == {"C77K TEST": stime.Stima(Decimal("12.50"), "Fonte")}


# ---------- Fonte e composizione (Allegato P.13) ----------


def _somma(v):
    return v.costo_materiale + v.manodopera + v.costi_generali + v.utile


def test_componi_torna_al_centesimo():
    parti = prezzi.componi(Decimal("695"), Decimal("2.98"), Decimal("2.47"))
    assert parti == {
        "costo_materiale": Decimal("335.77"), "ore_officina": Decimal("2.98"), "ore_montaggio": Decimal("2.47"),
        "manodopera": Decimal("190.75"), "costi_generali": Decimal("52.65"), "utile": Decimal("115.83"),
    }
    assert prezzi.componi(Decimal("0"), Decimal(0), Decimal(0)) is None
    assert prezzi.componi(Decimal("40"), Decimal(1), Decimal(0)) is None  # le ore costano più del prezzo


def test_voce_con_fonte_e_composizione(sessione):
    voce, prezzo = _anteprima(sessione)
    assert (voce.tipo_fonte, voce.fonte_breve) == ("listino_fornitore", "Listino AluK profili 06/2026")
    assert voce.fonte.startswith("Listino AluK profili B")
    assert (voce.opzione_codice, voce.ore_officina, voce.ore_montaggio) == ("TOM_PROFILI_NEW", Decimal("4.47"), Decimal("3.71"))
    assert _somma(voce) == voce.importo_consigliato == Decimal("1042.50")
    for v in prezzo.voci:
        assert v.stima or (v.tipo_fonte is None and v.costo_materiale is None)
        if v.costo_materiale is not None:
            assert _somma(v) == v.importo_consigliato
    t = prezzo.composizione
    totale = (t.costo_materiale + t.costo_officina + t.costo_montaggio + t.costi_generali + t.utile + t.senza_composizione)
    assert totale == prezzo.prezzo_totale_consigliato


def test_tutte_le_stime_hanno_fonte_e_composizione(sessione):
    conn = sessione.connection()
    righe = conn.exec_driver_sql(
        """SELECT DISTINCT ON (z.cfg_prz_cfg_prd_id, z.cfg_prz_cfg_val_id, z.cfg_prz_larghezza_fino_mm,
                               z.cfg_prz_altezza_fino_mm, z.cfg_prz_larghezza_da_mm)
                  z.cfg_prz_importo_consigliato AS importo, z.cfg_prz_tipo_fonte_consigliato AS tipo,
                  z.cfg_prz_fonte_breve_consigliato AS breve, z.cfg_prz_composizione_consigliato AS composizione,
                  z.cfg_prz_costo_materiale_consigliato AS materiale, z.cfg_prz_ore_officina_consigliato AS officina,
                  z.cfg_prz_ore_montaggio_consigliato AS montaggio, z.cfg_prz_tipo AS calcolo
           FROM configuratore.prezzi z JOIN configuratore.listini l ON l.cfg_lis_id = z.cfg_prz_cfg_lis_id
           WHERE l.cfg_lis_codice = 'LIS-TOM-2026'
           ORDER BY z.cfg_prz_cfg_prd_id, z.cfg_prz_cfg_val_id, z.cfg_prz_larghezza_fino_mm, z.cfg_prz_altezza_fino_mm,
                    z.cfg_prz_larghezza_da_mm, z.cfg_prz_valido_dal DESC NULLS LAST, z.cfg_prz_creato_il DESC""").all()
    con_stima = [r for r in righe if r.importo is not None]
    assert con_stima
    for r in con_stima:
        assert r.tipo in stime.TIPI_FONTE and r.breve
        if r.importo:
            parti = prezzi.componi(r.importo, r.officina, r.montaggio)
            assert r.composizione in stime.COMPOSIZIONI and parti["costo_materiale"] == r.materiale > 0


def test_tornata_nuova_vuole_fonte_e_ore(sessione, tmp_path, monkeypatch):
    monkeypatch.setattr(stime, "CARTELLA", tmp_path)
    f = tmp_path / "2027-01.csv"
    testata = "codice_articolo;importo;fonte;tipo_fonte;fonte_breve;ore_officina;ore_montaggio;composizione\n"
    conn = sessione.connection()
    for riga in ("C77K TEST;600;Prova;;;1;1;calcolata", "C77K TEST;600;Prova;internet;Prova;;;calcolata",
                 "C77K TEST;600;Prova;internet;Prova;20;0;calcolata"):
        f.write_text(testata + riga + "\n", encoding="utf-8")
        with pytest.raises(ValueError):
            stime.applica_tornata(conn, "2027-01", date.today())
    f.write_text(testata + "C77K TEST;600;Prova;internet;Internet: prova.it;2;1,5;stimata\n", encoding="utf-8")
    assert stime.applica_tornata(conn, "2027-01", date.today()).righe_aggiunte >= 1
    assert stime.applica_tornata(conn, "2027-01", date.today()).righe_aggiunte == 0
    sessione.expire_all()
    voce, _ = _anteprima(sessione)
    assert (voce.tipo_fonte, voce.fonte_breve, voce.ore_officina, voce.composizione_stimata) == (
        "internet", "Internet: prova.it", Decimal("3.00"), True)


def _salva(sessione):
    p = next(p for p in service.elenca_prodotti(sessione) if p.codice_esterno == "SERR 1 ANTA DK TEST")
    p = service.get_prodotto(sessione, p.id)
    scelte = [{"opzione": o.codice, "valori": [v.codice for v in o.valori if v.id == o.predefinito_id]}
              for o in p.opzioni]
    return p, service.salva_configurazione(sessione, DatiConfigurazione(
        prodotto_id=p.id, quantita=3, larghezza_mm=980, altezza_mm=1260, scelte=scelte))


def test_fonti_consigliate_per_la_stampa(sessione):
    p, c = _salva(sessione)
    fonti = service.fonti_consigliate(sessione, c.id)
    profilo = next(f for f in fonti if f.opzione_codice == "TOM_PROFILI_NEW")
    assert profilo.valore_codice and profilo.importo_consigliato == Decimal("1042.50")  # per un'unità
    assert profilo.fonte_breve == "Listino AluK profili 06/2026" and _somma(profilo) == profilo.importo_consigliato
    trasporto = [f for f in fonti if f.importo_consigliato is None]
    assert all(f.tipo_fonte is None and f.costo_materiale is None for f in trasporto)
    service.archivia_articolo(sessione, p.id)
    assert service.fonti_consigliate(sessione, c.id) == []


def _riga_profilo(sessione, p):
    return next(r for r in service.get_articolo(sessione, p.id).prezzi if "C77K" in (r.valore_nome or "")
                and r.importo_consigliato == Decimal("695"))


def test_prezzo_a_mano_tiene_o_cambia_la_composizione(sessione):
    p, _c = _salva(sessione)
    r = _riga_profilo(sessione, p)
    base = dict(valore_id=r.valore_id, tipo=r.tipo, importo=r.importo + 1, fonte_consigliato=r.fonte_consigliato)

    def cambia(**dati):
        a = service.nuovo_prezzo_articolo(sessione, p.id, NuovoPrezzo(**{**base, **dati}))
        return next(x for x in a.prezzi if x.valore_id == r.valore_id)

    # Cambia solo il prezzo nostro: fonte e composizione restano.
    x = cambia(importo_consigliato=r.importo_consigliato)
    assert (x.tipo_fonte, x.fonte_breve, x.costo_materiale) == (r.tipo_fonte, r.fonte_breve, r.costo_materiale)
    assert x.composizione_stimata == r.composizione_stimata
    # Consigliato nuovo senza dati: niente si eredita.
    x = cambia(importo_consigliato=Decimal("500"), fonte_consigliato="Altro")
    assert (x.tipo_fonte, x.fonte_breve, x.costo_materiale) == (None, None, None)
    # Consigliato nuovo con le ore.
    x = cambia(importo_consigliato=Decimal("500"), tipo_fonte="internet", fonte_breve="Internet: prova.it",
               ore_officina=Decimal(2), ore_montaggio=Decimal(1))
    assert x.composizione_stimata and x.manodopera == Decimal("105.00") and _somma(x) == Decimal("500")
    with pytest.raises(service.ErroreConfiguratore):
        cambia(importo_consigliato=Decimal("50"), ore_officina=Decimal(2))


def test_prezzo_della_variante_tiene_la_fonte(sessione):
    prima = service.get_variante(sessione, "TOM_PROFILI_NEW", service.elenca_varianti(
        sessione, service.FiltriVarianti(gruppo="TOM_PROFILI_NEW", testo="C77K"))[0].codice)
    dopo = service.nuovo_prezzo_variante(sessione, "TOM_PROFILI_NEW", prima.codice, NuovoPrezzoVariante(importo=Decimal("1")))
    for a, b in zip(prima.usi, dopo.usi, strict=True):
        assert (a.tipo_fonte, a.fonte_breve, a.costo_materiale) == (b.tipo_fonte, b.fonte_breve, b.costo_materiale)
    assert any(u.fonte_breve for u in dopo.usi)
