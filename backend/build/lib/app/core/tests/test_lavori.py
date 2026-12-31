from datetime import UTC, datetime, timedelta

import pytest

from app.core import service
from app.core.db import nuova_sessione

# 5 dicembre 2026: in Italia è UTC+1
ALLE_0130 = datetime(2026, 12, 5, 0, 30, tzinfo=UTC)  # 01:30 in Italia
ALLE_0215 = datetime(2026, 12, 5, 1, 15, tzinfo=UTC)  # 02:15 in Italia


@pytest.fixture
def s():
    sessione = nuova_sessione()
    yield sessione
    sessione.close()


def _stato(s, nome):
    return next(l for l in service.lavori.stato(s) if l["nome"] == nome)


def test_orario_non_valido():
    for orario in ("2:00", "24:00", "02:60", "notte"):
        with pytest.raises(service.ErroreCore):
            service.lavori.pianifica("prova.x", orario, lambda s: None)


def test_parte_dopo_l_orario_una_volta_al_giorno(s):
    chiamate = []
    service.lavori.pianifica("prova.notte", "02:00", lambda sess: chiamate.append(1))
    assert service.lavori.elabora(s, ALLE_0130) == 0
    assert service.lavori.elabora(s, ALLE_0215) == 1
    assert service.lavori.elabora(s, ALLE_0215 + timedelta(hours=3)) == 0
    assert chiamate == [1]
    stato = _stato(s, "prova.notte")
    assert stato["esito"] == "riuscito" and str(stato["giorno"]) == "2026-12-05"
    # Il giorno dopo riparte
    assert service.lavori.elabora(s, ALLE_0215 + timedelta(days=1)) == 1
    assert len(chiamate) == 2


def test_recupero_se_il_server_era_spento(s):
    chiamate = []
    service.lavori.pianifica("prova.recupero", "02:00", lambda sess: chiamate.append(1))
    # Il server si accende alle 10:00: il lavoro delle 02:00 parte subito
    assert service.lavori.elabora(s, datetime(2026, 12, 5, 9, 0, tzinfo=UTC)) == 1
    assert chiamate == [1]


def test_errore_riprova_dopo_5_minuti_al_massimo_3_volte(s):
    tentativi = []

    def fallisce(_sess):
        tentativi.append(1)
        raise RuntimeError("servizio giù")

    service.lavori.pianifica("prova.errore", "02:00", fallisce)
    t = ALLE_0215
    assert service.lavori.elabora(s, t) == 1
    assert service.lavori.elabora(s, t + timedelta(minutes=1)) == 0  # troppo presto
    assert service.lavori.elabora(s, t + timedelta(minutes=6)) == 1
    assert service.lavori.elabora(s, t + timedelta(minutes=12)) == 1
    assert service.lavori.elabora(s, t + timedelta(minutes=30)) == 0  # 3 tentativi fatti
    stato = _stato(s, "prova.errore")
    assert stato["esito"] == "errore" and stato["tentativi"] == 3
    assert "servizio giù" in stato["errore"]
    assert len(tentativi) == 3


def test_modifiche_del_lavoro_annullate_se_fallisce(s):
    from app.core.schemas import NuovoUtente, Ruolo

    def scrive_e_fallisce(sess):
        service.crea_utente(
            sess, NuovoUtente(email="lavoro@esempio.test", password="password-di-prova", ruolo=Ruolo.UFFICIO)
        )
        raise RuntimeError("a metà")

    service.lavori.pianifica("prova.meta", "02:00", scrive_e_fallisce)
    service.lavori.elabora(s, ALLE_0215)
    assert all(u.email != "lavoro@esempio.test" for u in service.elenco_utenti(s))


def test_una_sola_copia_esegue(s):
    chiamate = []
    service.lavori.pianifica("prova.copie", "02:00", lambda sess: chiamate.append(1))
    service.lavori.elabora(s, ALLE_0130)  # crea la riga
    from app.core import repository

    altra = nuova_sessione()
    try:
        assert repository.lavoro_bloccato(altra, "prova.copie") is not None  # l'altra copia la blocca
        assert service.lavori.elabora(s, ALLE_0215) == 0
    finally:
        altra.rollback()
        altra.close()
    assert service.lavori.elabora(s, ALLE_0215) == 1
    assert chiamate == [1]
