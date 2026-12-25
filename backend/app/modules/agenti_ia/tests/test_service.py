"""Proposte, doppioni, rilancio e ricontrollo una tantum. Solo dati finti."""

import pytest

from app.core import service as core
from app.modules.agenti_ia import data_quality, repository, service
from app.modules.agenti_ia.schemas import Agente, StatoDuplicato, StatoModifica
from app.modules.anagrafiche import service as anagrafiche
from app.modules.anagrafiche.schemas import (
    DatiSoggetto,
    ModificaSoggetto,
    StatoValidazione,
    TipoSoggetto,
)

PIVA = "01234567897"
PIVA_2 = "09876543217"


def _azienda(sessione, ragione_sociale="Infissi Finti Srl", **altri):
    return anagrafiche.crea_soggetto(sessione, DatiSoggetto(tipo=TipoSoggetto.AZIENDA, ragione_sociale=ragione_sociale, **altri))


def _con_proposta(sessione, vies, modello):
    vies.archivio[PIVA] = "SERRAMENTI FINTI DI ROSSI SRL"
    s = _azienda(sessione, "Serramenti Finti", partita_iva=PIVA)
    modello.risposta = {
        "esito": "richiede_revisione", "certezza_esito": 90, "motivo": "Ragione sociale incompleta", "duplicati": [],
        "proposte": [{"campo": "ragione_sociale", "valore": "Serramenti Finti di Rossi Srl", "certezza": 92, "spiegazione": "VIES"}],
    }
    data_quality.esegui(sessione, s.id, "test")
    [m] = service.proposte_da_confermare(sessione).modifiche
    return s, m


def test_conferma_proposta(sessione, vies, modello, utente):
    s, m = _con_proposta(sessione, vies, modello)
    assert m.riferimento_id == s.id and m.modulo == "anagrafiche"
    info = service.conferma_proposta(sessione, m.id, utente.id)
    assert info.stato == StatoModifica.CONFERMATA and info.deciso_da == utente.id
    riga = repository.modifica(sessione, m.id)
    assert riga.aia_mod_decisore_cor_ute_id == utente.id and riga.aia_mod_deciso_da is None  # colonna DEPRECATA
    assert anagrafiche.get_soggetto(sessione, s.id).ragione_sociale == "Serramenti Finti di Rossi Srl"
    assert core.audit.storico(sessione, m.id)[-1]["utente_id"] == utente.id
    assert service.proposte_da_confermare(sessione).modifiche == []
    with pytest.raises(service.ErroreAgentiIA):
        service.conferma_proposta(sessione, m.id, utente.id)
    # Il cambio della ragione sociale fa ripartire il controllo.
    core.eventi.elabora(sessione)
    origini = [e.aia_ese_ingresso["origine"] for e in repository.esecuzioni_di(sessione, "anagrafiche", s.id)]
    assert origini.count("anagrafiche.soggetto_modificato") == 1
    assert anagrafiche.get_soggetto(sessione, s.id).stato_validazione == StatoValidazione.VERIFICATO


def test_rifiuta_proposta(sessione, vies, modello, utente):
    s, m = _con_proposta(sessione, vies, modello)
    assert service.rifiuta_proposta(sessione, m.id, utente.id).stato == StatoModifica.RIFIUTATA
    assert anagrafiche.get_soggetto(sessione, s.id).ragione_sociale == "Serramenti Finti"


def test_conferma_non_sovrascrive_l_operatore(sessione, vies, modello, utente):
    s, m = _con_proposta(sessione, vies, modello)
    anagrafiche.modifica_soggetto(sessione, s.id, ModificaSoggetto(ragione_sociale="Scritta a mano Srl"), utente.id)
    with pytest.raises(service.ErroreAgentiIA):
        service.conferma_proposta(sessione, m.id, utente.id)
    assert anagrafiche.get_soggetto(sessione, s.id).ragione_sociale == "Scritta a mano Srl"
    with pytest.raises(service.NonTrovato):
        service.conferma_proposta(sessione, s.id, utente.id)


def _con_doppione(sessione, vies, modello):
    vies.archivio[PIVA] = "Serramenti Finti Srl"
    altro = _azienda(sessione, "Serramenti Finti S.r.l.", partita_iva=PIVA_2)
    s = _azienda(sessione, "Serramenti Finti Srl", partita_iva=PIVA)
    modello.risposta = {
        "esito": "richiede_revisione", "certezza_esito": 50, "motivo": "Possibile doppione", "proposte": [],
        "duplicati": [{"soggetto_id": str(altro.id), "certezza": 60, "motivo": "stesso nome"}],
    }
    data_quality.esegui(sessione, s.id, "test")
    [d] = service.proposte_da_confermare(sessione, "anagrafiche").duplicati
    return s, altro, d


def test_conferma_doppione(sessione, vies, modello, utente):
    s, altro, d = _con_doppione(sessione, vies, modello)
    assert service.conferma_duplicato(sessione, d.id, utente.id).stato == StatoDuplicato.CONFERMATO
    riga = repository.duplicato(sessione, d.id)
    assert riga.aia_dup_decisore_cor_ute_id == utente.id and riga.aia_dup_deciso_da is None  # colonna DEPRECATA
    scheda = anagrafiche.get_soggetto(sessione, s.id)
    assert scheda.stato_validazione == StatoValidazione.DUPLICATO_RILEVATO and scheda.duplicato_di_id == altro.id
    with pytest.raises(service.ErroreAgentiIA):
        service.escludi_duplicato(sessione, d.id, utente.id)


def test_escludi_doppione(sessione, vies, modello, utente):
    s, _altro, d = _con_doppione(sessione, vies, modello)
    assert service.escludi_duplicato(sessione, d.id, utente.id).stato == StatoDuplicato.ESCLUSO
    assert service.proposte_da_confermare(sessione).duplicati == []
    assert anagrafiche.get_soggetto(sessione, s.id).stato_validazione == StatoValidazione.RICHIEDE_REVISIONE


def test_rilancia(sessione, vies, modello):
    vies.archivio[PIVA] = "Infissi Finti Srl"
    s = _azienda(sessione, partita_iva=PIVA)
    e = service.rilancia(sessione, Agente.DATA_QUALITY_ANAGRAFICHE, s.id)
    assert e.esito == "verificato" and "rilancio manuale" in e.log
    assert [x.id for x in service.esecuzioni_di(sessione, "anagrafiche", s.id)] == [e.id]
    with pytest.raises(service.NonTrovato):
        service.rilancia(sessione, Agente.DATA_QUALITY_ANAGRAFICHE, e.id)


def test_ricontrollo_una_tantum(sessione, vies, modello):
    vies.archivio[PIVA] = "Infissi Finti Srl"
    a = _azienda(sessione, partita_iva=PIVA)
    b = _azienda(sessione, "Vetri Finti Srl", partita_iva="01234567890")
    gia_verificato = _azienda(sessione, "Porte Finte Srl")
    anagrafiche.imposta_stato_validazione(sessione, gia_verificato.id, StatoValidazione.VERIFICATO)
    stima = service.stima_ricontrollo(sessione)
    assert stima.schede == 2 and stima.costo_stimato_euro == 0.02
    service.ricontrolla_tutti(sessione)
    # Gli eventi di creazione e di ricontrollo si elaborano uno alla volta, in ordine.
    while core.eventi.elabora(sessione):
        pass
    assert anagrafiche.get_soggetto(sessione, a.id).stato_validazione == StatoValidazione.VERIFICATO
    assert anagrafiche.get_soggetto(sessione, b.id).stato_validazione == StatoValidazione.RICHIEDE_REVISIONE
    assert repository.esecuzioni_di(sessione, "anagrafiche", gia_verificato.id)[-1].aia_ese_ingresso["origine"] == (
        "anagrafiche.soggetto_creato"
    )


def test_tempi_riferimento_c77k(sessione):
    from decimal import Decimal

    tempi = {t.descrizione: t for t in service.tempi_riferimento(sessione, "Finestra AluK C77K")}
    assert len(tempi) == 9
    attesi = {
        "Fisso": ("2.00", "2.00"),
        "1 anta o vasistas": ("3.50", "3.00"),
        "2 ante": ("5.00", "4.00"),
        "3 ante": ("6.50", "5.00"),
        "4 ante": ("8.00", "6.00"),
        "Correzione: portafinestra": ("0.50", "1.00"),
        "Correzione: ogni m² oltre 2,5 m²": ("0.50", "0.00"),
        "Correzione: rimozione del vecchio serramento": ("0.00", "1.50"),
        "Correzione: anta-ribalta": ("0.50", "0.00"),
    }
    for descrizione, (officina, cantiere) in attesi.items():
        t = tempi[descrizione]
        assert (t.ore_officina, t.ore_cantiere) == (Decimal(officina), Decimal(cantiere))
        assert t.fonte == "ricerca_iniziale" and t.stato == "attivo" and "Allegato B" in t.riferimento
    assert tempi["Correzione: anta-ribalta"].unita == "anta"
    assert service.tempi_riferimento(sessione, "Categoria inesistente") == []


def test_tempi_riferimento_nuovi_prodotti(sessione):
    from decimal import Decimal

    def tempi(categoria):
        return {t.descrizione: (t.ore_officina, t.ore_cantiere) for t in service.tempi_riferimento(sessione, categoria)}

    D = Decimal
    assert tempi("Finestra PVC-VEKA76")["2 ante"] == (D("4.50"), D("4.00"))
    assert tempi("Finestra PVC-VEKA76")["1 anta o vasistas"] == (D("3.15"), D("3.00"))
    assert tempi("Finestra LEG-78")["4 ante"] == (D("9.60"), D("6.00"))
    assert tempi("Finestra ACC-EBE85")["3 ante"] == (D("9.75"), D("5.00"))
    rei = tempi("Finestra REI-ACC")
    assert rei == {"Fisso": (D("3.00"), D("2.60")), "1 anta": (D("5.25"), D("3.90")), "2 ante": (D("7.50"), D("5.20"))}
    for codice in ("PVC-VEKA76", "LEG-78", "ACC-EBE85"):
        assert len(tempi(f"Finestra {codice}")) == 5
    # Le 3 righe dei complementi della migrazione 0004 sono archiviate dalla 0006, non cancellate.
    archiviate = {t.aia_tem_descrizione: t for t in repository.tempi_riferimento(sessione, "Complementi", solo_attivi=False)}
    assert all(archiviate[d].aia_tem_stato == "archiviato" for d in ("Montaggio zanzariera", "Montaggio tapparella", "Montaggio scuro"))
    assert len(service.tempi_riferimento(sessione)) == 9 + 18 + 2 + 14 + 2


def test_tempi_riferimento_porta_d77(sessione):
    from decimal import Decimal

    tempi = {t.descrizione: (t.ore_officina, t.ore_cantiere, t.unita) for t in service.tempi_riferimento(sessione, "Porta AluK D77")}
    assert tempi == {
        "1 anta": (Decimal("6.00"), Decimal("5.00"), "pz"),
        "2 ante": (Decimal("9.00"), Decimal("7.00"), "pz"),
    }


def test_tempi_riferimento_accessori(sessione):
    from decimal import Decimal as D

    tempi = {t.descrizione: (t.ore_officina, t.ore_cantiere) for t in service.tempi_riferimento(sessione, "Complementi")}
    assert len(tempi) == 14 + 2
    assert tempi["Zanzariera verticale"] == (D("0.50"), D("1.00"))
    assert tempi["Tapparella Seraplastic alluminio coibentato"] == (D("1.00"), D("2.00"))
    assert tempi["Cassonetto in legno (fatto e verniciato in officina)"] == (D("4.00"), D("1.50"))
    assert tempi["Scuro alluminio T34, a libro 2+2"] == (D("8.00"), D("3.50"))
    assert tempi["Scuro in legno, 2 ante (fatto in officina)"] == (D("10.00"), D("2.50"))
    assert tempi["Veneziana"] == (D("0.30"), D("0.50"))
    assert tempi["Cerniere a scomparsa"] == (D("0.80"), D("0.00"))
    assert "Montaggio scuro" not in tempi


def test_tempi_riferimento_monoblocco(sessione):
    from decimal import Decimal as D

    tempi = {t.descrizione: t for t in service.tempi_riferimento(sessione, "Complementi")}
    nostro = tempi["Monoblocco Alpac, montaggio Tomellini"]
    alpac = tempi["Monoblocco Alpac, posa Alpac (nostra assistenza)"]
    assert (nostro.ore_officina, nostro.ore_cantiere, nostro.unita) == (D("0.00"), D("1.50"), "pezzo")
    assert (alpac.ore_officina, alpac.ore_cantiere, alpac.unita) == (D("0.00"), D("0.50"), "pezzo")


def test_ricontrollo_dati_non_obbligatori(sessione, vies, modello, utente):
    agente = core.utente_tecnico(sessione, "agente_ia")
    solo_piva = _azienda(sessione, "Infissi Finti Srl").id
    altro_motivo = _azienda(sessione, "Vetri Finti Srl").id
    a_mano = _azienda(sessione, "Porte Finte Srl").id
    while core.eventi.elabora(sessione):  # smaltisce gli eventi di creazione
        pass
    for soggetto_id, nota, autore in (
        (solo_piva, "Partita IVA mancante", agente),
        (altro_motivo, "PEC non valida: x", agente),
        (a_mano, "Partita IVA mancante", agente),
        (a_mano, "Partita IVA mancante", utente.id),  # l'operatore conferma a mano lo stesso motivo
    ):
        anagrafiche.imposta_stato_validazione(sessione, soggetto_id, StatoValidazione.RICHIEDE_REVISIONE, nota, autore)

    assert service.ricontrolla_dati_non_obbligatori(sessione) == 1
    while core.eventi.elabora(sessione):
        pass
    stato = {i: anagrafiche.get_soggetto(sessione, i).stato_validazione for i in (solo_piva, altro_motivo, a_mano)}
    assert stato[solo_piva] == StatoValidazione.VERIFICATO
    assert stato[altro_motivo] == stato[a_mano] == StatoValidazione.RICHIEDE_REVISIONE
    assert service.ricontrolla_dati_non_obbligatori(sessione) == 0  # una volta sola
