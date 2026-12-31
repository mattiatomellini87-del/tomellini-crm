"""Validità in giorni lavorativi e testi predefiniti (decisioni 07/12/2026)."""

from datetime import date

from app.modules.preventivi import calcoli, service
from app.modules.preventivi.schemas import (
    CanaleInvio,
    Destinatario,
    ModificaVersione,
    NuovoPreventivo,
    RichiestaInvio,
    TipoTesto,
)


def test_giorni_lavorativi():
    assert calcoli.pasqua(2027) == date(2027, 3, 28)
    assert not calcoli.lavorativo(date(2027, 3, 29))  # Pasquetta
    assert not calcoli.lavorativo(date(2026, 12, 8))  # Immacolata
    assert not calcoli.lavorativo(date(2026, 12, 12))  # sabato
    # Da lunedì 7/12/2026: salta 8/12, i fine settimana, Natale, S. Stefano, Capodanno ed Epifania.
    assert calcoli.aggiungi_giorni_lavorativi(date(2026, 12, 7), 30) == date(2027, 1, 22)
    assert calcoli.aggiungi_giorni_lavorativi(date(2026, 12, 11), 1) == date(2026, 12, 14)


def test_validita_30_giorni_dalla_data_del_preventivo():
    # Decisione 18/12/2026: giorni di calendario, festività e fine settimana compresi.
    assert calcoli.scadenza_validita(date(2026, 12, 18), 30) == date(2027, 1, 17)


def test_testi_predefiniti_nella_nuova_versione(sessione, cliente):
    p = service.crea_preventivo(sessione, NuovoPreventivo(soggetto_id=cliente["id"]))
    v = p.versione_corrente
    assert v.pagamento == "50% anticipo, saldo a fine lavori"
    # Dal 09/12/2026 (migrazione 0003) il pagamento non è più tra le condizioni: si sceglie dal menu.
    assert v.condizioni.startswith("1. TEMPI DI CONSEGNA")
    assert "CONDIZIONI DI PAGAMENTO" not in v.condizioni and "12. CLAUSOLA DI RISERVA DI PROPRIETÀ" in v.condizioni
    assert "raccomandata A/R" in v.condizioni
    nomi = {t.nome for t in service.elenco_testi_modello(sessione, TipoTesto.PAGAMENTO)}
    assert "50% anticipo, saldo a fine lavori" in nomi


def test_validita_all_invio_30_giorni_dalla_data_del_preventivo(sessione, preventivo, monkeypatch):
    monkeypatch.setattr(service, "_oggi", lambda: date(2026, 12, 7))
    v = service.invia(sessione, preventivo.versione_corrente_id, RichiestaInvio(destinatari=[Destinatario(canale=CanaleInvio.A_MANO)]))
    assert v.data_emissione == date(2026, 12, 7)
    assert v.valida_fino == date(2027, 1, 6)


def test_pdf_con_condizioni_in_allegato(sessione, preventivo):
    import re

    def pagine(contenuto: bytes) -> int:
        return max(int(n) for n in re.findall(rb"/Count (\d+)", contenuto))

    # Con le condizioni generali: presentazione, preventivo e allegato.
    con = service.anteprima_pdf(sessione, preventivo.versione_corrente_id)
    assert pagine(con) >= 3
    service.modifica_versione(sessione, preventivo.versione_corrente_id, ModificaVersione(condizioni=None))
    senza = service.anteprima_pdf(sessione, preventivo.versione_corrente_id)
    assert pagine(senza) == 2  # presentazione (layout privato, 23/12/2026) e offerta
