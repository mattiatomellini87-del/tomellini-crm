"""Aggiornamento mensile dei prezzi consigliati (specifica 03, Allegato P.8)."""

from datetime import date
from decimal import Decimal

import pytest

from app.modules.configuratore import service
from app.modules.configuratore.migrations import stime
from app.modules.configuratore.schemas import DatiConfigurazione

FONTE = "Prova: prezzario finto gennaio 2027"


def _anteprima(sessione):
    p = next(p for p in service.elenca_prodotti(sessione) if p.codice_esterno == "SERR 1 ANTA DK TEST")
    p = service.get_prodotto(sessione, p.id)
    scelte = [{"opzione": o.codice, "valori": [v.codice for v in o.valori if v.id == o.predefinito_id]}
              for o in p.opzioni]
    dati = DatiConfigurazione(prodotto_id=p.id, quantita=3, larghezza_mm=980, altezza_mm=1260, scelte=scelte)
    esito = service.anteprima(sessione, dati)
    return next(v for v in esito.prezzo.voci if v.descrizione.startswith("Profili alluminio")), esito.prezzo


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
    assert stime.leggi_file(f) == {"C77K TEST": (Decimal("12.50"), "Fonte")}
