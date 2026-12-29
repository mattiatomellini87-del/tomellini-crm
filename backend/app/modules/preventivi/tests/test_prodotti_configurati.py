"""Righe con i prodotti del Configuratore (specifica 04, §4.2). Catalogo C77K dalla migrazione del Configuratore."""

import uuid
from decimal import Decimal as D

import pytest
from sqlalchemy import text

from app.core.db import motore
from app.modules.configuratore import service as configuratore
from app.modules.configuratore.schemas import (
    Anta,
    DatiConfigurazione,
    EsitoTecnico,
    FiltriConfigurazioni,
    Scelta,
    StatoConfigurazione,
)
from app.modules.preventivi import service
from app.modules.preventivi.schemas import (
    CanaleInvio,
    DatiRiga,
    Destinatario,
    NuovoPreventivo,
    RegimeIva,
    RichiestaInvio,
    TipoRiga,
)
from app.modules.preventivi.tests.conftest import riga

SCELTE = {
    "TIPOLOGIA": ["ANTE_2"], "APERTURA": ["BATTENTE"], "USO": ["FINESTRA"], "ESTETICA": ["PIANO"],
    "CERNIERE": ["VISTA"], "VETRO": ["DOPPIO"], "FINITURA": ["VERNICIATO"], "MANIGLIA": ["STANDARD"],
    "POSA": ["SOLO_FORNITURA"],
}
A_MANO = RichiestaInvio(destinatari=[Destinatario(canale=CanaleInvio.A_MANO)])


@pytest.fixture(autouse=True)
def pulizia_configurazioni():
    yield
    with motore().begin() as conn:
        conn.execute(text(
            "TRUNCATE configuratore.configurazioni_distinte, configuratore.configurazioni_righe, "
            "configuratore.configurazioni CASCADE"
        ))


@pytest.fixture
def configurazione(sessione):
    def _crea(altezza=1400):
        c77k = next(p.id for p in configuratore.elenca_prodotti(sessione) if p.codice == "ALU-C77K")
        return configuratore.salva_configurazione(sessione, DatiConfigurazione(
            prodotto_id=c77k, larghezza_mm=1200, altezza_mm=altezza, quantita=1,
            scelte=[Scelta(opzione=k, valori=v) for k, v in SCELTE.items()],
        ))

    return _crea


def _riga(cfg_id, **altro) -> DatiRiga:
    return DatiRiga(tipo=TipoRiga.PRODOTTO_CONFIGURATO, configurazione_id=cfg_id, regime_iva=RegimeIva.RIDOTTA_10, **altro)


def test_aggiungi_prodotto_con_prezzo_di_listino(sessione, preventivo, configurazione):
    cfg = configurazione()
    assert cfg.prezzo_unitario_listino
    v = service.imposta_righe(sessione, preventivo.versione_corrente_id, [_riga(cfg.id, prezzo_listino=D("1"))])
    r = v.righe[0]
    assert r.configurazione_id == cfg.id and r.codice == cfg.codice
    assert r.prezzo_listino == cfg.prezzo_unitario_listino  # quello del Configuratore, non quello passato
    assert r.prezzo_unitario == cfg.prezzo_unitario_listino
    assert r.configurazione_snapshot["id"] == str(cfg.id)
    assert v.totale_imponibile == (cfg.prezzo_unitario_listino * cfg.quantita).quantize(D("0.01"))


def test_sconto_oltre_20_sul_prezzo_del_configuratore(sessione, preventivo, configurazione):
    cfg = configurazione()
    prezzo = (cfg.prezzo_unitario_listino * D("0.75")).quantize(D("0.01"))
    with pytest.raises(service.ScontoOltreLimite):
        service.imposta_righe(sessione, preventivo.versione_corrente_id, [_riga(cfg.id, prezzo_unitario=prezzo)])
    prezzo = (cfg.prezzo_unitario_listino * D("0.85")).quantize(D("0.01"))
    v = service.imposta_righe(sessione, preventivo.versione_corrente_id, [_riga(cfg.id, prezzo_unitario=prezzo)])
    assert v.righe[0].prezzo_unitario == prezzo


def test_serve_configurazione_e_iva(sessione, preventivo, configurazione):
    with pytest.raises(service.ErrorePreventivi, match="configurazione"):
        service.imposta_righe(sessione, preventivo.versione_corrente_id, [
            DatiRiga(tipo=TipoRiga.PRODOTTO_CONFIGURATO, regime_iva=RegimeIva.RIDOTTA_10)
        ])
    with pytest.raises(service.ErrorePreventivi, match="IVA"):
        service.imposta_righe(sessione, preventivo.versione_corrente_id, [
            DatiRiga(tipo=TipoRiga.PRODOTTO_CONFIGURATO, configurazione_id=configurazione().id)
        ])


def test_invio_segna_la_configurazione_in_uso(sessione, preventivo, configurazione):
    cfg = configurazione()
    service.imposta_righe(sessione, preventivo.versione_corrente_id, [_riga(cfg.id)])
    service.invia(sessione, preventivo.versione_corrente_id, A_MANO)
    assert configuratore.get_configurazione(sessione, cfg.id).stato == StatoConfigurazione.IN_USO
    # La nuova versione del preventivo tiene riga e copia; la configurazione resta in uso.
    p = service.nuova_versione(sessione, preventivo.id)
    assert p.versione_corrente.righe[0].configurazione_id == cfg.id
    service.invia(sessione, p.versione_corrente_id, A_MANO)


def test_fuori_standard_non_validato_blocca_invio(sessione, preventivo, configurazione):
    cfg = configurazione(altezza=2600)
    assert cfg.esito_tecnico == EsitoTecnico.FUORI_STANDARD
    service.imposta_righe(sessione, preventivo.versione_corrente_id, [_riga(cfg.id)])
    with pytest.raises(service.ErrorePreventivi, match="validazione"):
        service.invia(sessione, preventivo.versione_corrente_id, A_MANO)


def test_configurazione_sostituita_rifiutata(sessione, preventivo, configurazione):
    cfg = configurazione()
    configuratore.segna_in_uso(sessione, cfg.id)
    nuova = configuratore.nuova_versione(sessione, cfg.id)
    configuratore.segna_in_uso(sessione, nuova.id)
    with pytest.raises(service.ErrorePreventivi, match="sostituita"):
        service.imposta_righe(sessione, preventivo.versione_corrente_id, [_riga(cfg.id)])


def test_elenco_configurazioni(sessione, configurazione):
    cfg = configurazione()
    assert [c.id for c in service.cerca_configurazioni(sessione, FiltriConfigurazioni())] == [cfg.id]


def test_leggi_configurazione(sessione, configurazione):
    cfg = configurazione()
    assert service.leggi_configurazione(sessione, cfg.id).id == cfg.id
    with pytest.raises(service.NonTrovato):
        service.leggi_configurazione(sessione, uuid.uuid4())


def test_duplica_prodotto(sessione, preventivo, configurazione):
    cfg = configurazione()
    configuratore.segna_in_uso(sessione, cfg.id)
    copia = service.duplica_configurazione(sessione, cfg.id)
    assert copia.id != cfg.id and copia.codice != cfg.codice and copia.stato == StatoConfigurazione.BOZZA
    assert configuratore.get_configurazione(sessione, cfg.id).stato == StatoConfigurazione.IN_USO
    v = service.imposta_righe(sessione, preventivo.versione_corrente_id, [_riga(cfg.id), _riga(copia.id)])
    assert [r.configurazione_id for r in v.righe] == [cfg.id, copia.id]
    with pytest.raises(service.NonTrovato):
        service.duplica_configurazione(sessione, uuid.uuid4())


def test_disegno_finestra(sessione, configurazione):
    cfg = configurazione()
    d = service.disegno_finestra(sessione, cfg.id)
    assert d.interno.lstrip().startswith("<svg") and d.esterno.lstrip().startswith("<svg")
    with pytest.raises(service.NonTrovato):
        service.disegno_finestra(sessione, uuid.uuid4())


def test_pdf_con_disegno_della_finestra(sessione, preventivo, configurazione, monkeypatch):
    from app.modules.preventivi import pdf

    cfg = configurazione()
    service.imposta_righe(sessione, preventivo.versione_corrente_id, [_riga(cfg.id)])
    usati = []
    originale = pdf._disegno
    monkeypatch.setattr(pdf, "_disegno", lambda svg: usati.append(svg) or originale(svg))
    contenuto = service.anteprima_pdf(sessione, preventivo.versione_corrente_id)
    assert contenuto.startswith(b"%PDF")
    assert len(usati) == 1 and usati[0] and originale(usati[0]) is not None
    assert pdf._disegno("non è un svg") is None  # disegno illeggibile: PDF senza anteprima


def test_descrizione_essenziale_nella_riga_e_nel_pdf(sessione, preventivo, configurazione, monkeypatch):
    from app.modules.preventivi import pdf

    cfg = configurazione()
    v = service.imposta_righe(sessione, preventivo.versione_corrente_id, [_riga(cfg.id)])
    breve = v.righe[0].descrizione_essenziale
    assert breve == (
        "Finestra alluminio AluK C77K\n"
        "L 1.200 × H 1.400 mm · 2 ante battente · Cerniere: A vista (AK PLUS) · Vetro: Doppio stratificato 3+3 / argon / 3+3 basso emissivo"
    )
    assert v.righe[0].descrizione == breve  # dal 09/12/2026 la riga parte dal testo breve, modificabile

    righe_pdf = []
    monkeypatch.setattr(pdf, "genera", lambda dati: righe_pdf.extend(dati.righe) or b"%PDF")
    service.anteprima_pdf(sessione, preventivo.versione_corrente_id)
    assert righe_pdf[0].descrizione == breve.replace(" · ", "\n")  # nel PDF una voce per riga

    # Descrizione riscritta dall'ufficio: si mostra quella, intera.
    v = service.imposta_righe(sessione, preventivo.versione_corrente_id, [_riga(cfg.id, descrizione="Finestra su misura")])
    assert v.righe[0].descrizione_essenziale is None
    righe_pdf.clear()
    service.anteprima_pdf(sessione, preventivo.versione_corrente_id)
    assert righe_pdf[0].descrizione == "Finestra su misura"

    # Righe salvate prima del 09/12/2026, con la descrizione completa: si mostra ancora il testo breve.
    v = service.imposta_righe(sessione, preventivo.versione_corrente_id, [_riga(cfg.id, descrizione=cfg.descrizione)])
    assert v.righe[0].descrizione_essenziale == breve


def test_codice_e_unita_di_misura_modificabili(sessione, preventivo, configurazione):
    cfg = configurazione()
    v = service.imposta_righe(sessione, preventivo.versione_corrente_id, [_riga(cfg.id)])
    assert (v.righe[0].codice, v.righe[0].unita_misura) == (cfg.codice, cfg.unita_misura)  # vuoti: dal Configuratore
    v = service.imposta_righe(
        sessione, preventivo.versione_corrente_id, [_riga(cfg.id, codice="F1", unita_misura="cad")]
    )
    r = v.righe[0]
    assert (r.codice, r.unita_misura) == ("F1", "cad")
    assert r.configurazione_id == cfg.id and r.prezzo_listino == cfg.prezzo_unitario_listino  # il listino resta fisso


def test_modifica_misure_di_una_bozza(sessione, configurazione):
    from app.modules.preventivi.schemas import NuoveMisure

    cfg = configurazione()
    nuova = service.modifica_misure(sessione, cfg.id, NuoveMisure(larghezza_mm=1500, altezza_mm=1600))
    assert nuova.id == cfg.id and nuova.versione == cfg.versione  # bozza: stessa configurazione
    assert (nuova.larghezza_mm, nuova.altezza_mm) == (1500, 1600)
    assert nuova.prezzo_unitario_listino > cfg.prezzo_unitario_listino
    assert {(o.opzione_codice, o.valore_codice) for o in nuova.opzioni} == {(o.opzione_codice, o.valore_codice) for o in cfg.opzioni}


def test_modifica_misure_di_un_prodotto_gia_inviato(sessione, preventivo, configurazione):
    from app.modules.preventivi.schemas import NuoveMisure

    cfg = configurazione()
    service.imposta_righe(sessione, preventivo.versione_corrente_id, [_riga(cfg.id)])
    service.invia(sessione, preventivo.versione_corrente_id, A_MANO)
    nuova = service.modifica_misure(sessione, cfg.id, NuoveMisure(larghezza_mm=1000, altezza_mm=1200))
    assert nuova.id != cfg.id and nuova.precedente_id == cfg.id and nuova.versione == cfg.versione + 1
    assert configuratore.get_configurazione(sessione, cfg.id).larghezza_mm == 1200  # la vecchia non cambia


def test_modifica_misure_oltre_i_limiti(sessione, configurazione):
    from app.modules.preventivi.schemas import NuoveMisure

    cfg = configurazione()
    # Dal 14/12/2026 il kit peso è compreso (Configuratore): misure fuori limite non bloccano, vanno validate.
    nuova = service.modifica_misure(sessione, cfg.id, NuoveMisure(larghezza_mm=1200, altezza_mm=9000))
    assert nuova.esito_tecnico.value == "fuori_standard"
    with pytest.raises(service.NonTrovato):
        service.modifica_misure(sessione, uuid.uuid4(), NuoveMisure(larghezza_mm=1200, altezza_mm=1400))


# ---------- Una configurazione per ogni preventivo (§4.2-undecies, 29/12/2026) ----------


def _dati(cfg, altezza=1400, **scelte) -> DatiConfigurazione:
    return DatiConfigurazione(
        prodotto_id=cfg.prodotto_id, larghezza_mm=1200, altezza_mm=altezza, quantita=1,
        scelte=[Scelta(opzione=k, valori=v) for k, v in (SCELTE | scelte).items()],
    )


def _prodotto(sessione, versione_id, cfg_id, **capo):
    righe = [r.model_copy(update={"regime_iva": RegimeIva.RIDOTTA_10}) for r in service.voci_configurazione(sessione, cfg_id)]
    righe[0] = righe[0].model_copy(update=capo)
    return service.imposta_righe(sessione, versione_id, righe)


def _altro_preventivo(sessione, cliente):
    return service.crea_preventivo(sessione, NuovoPreventivo(soggetto_id=cliente["id"])).versione_corrente_id


def _testi(v):
    return [(r.voce, r.descrizione, r.prezzo_unitario, r.sconto_percentuale, r.imponibile) for r in v.righe]


def test_bozza_si_aggiorna_dopo_registra_nel_configuratore(sessione, preventivo, configurazione):
    cfg, vid = configurazione(), preventivo.versione_corrente_id
    prima = _prodotto(sessione, vid, cfg.id, locale="Cucina", sconto_percentuale=D("5"))
    assert not prima.da_allineare
    nuova = configuratore.salva_configurazione(sessione, _dati(cfg, altezza=1800), cfg.id)
    assert service.get_versione(sessione, vid).da_allineare
    esito = service.allinea_configurazioni(sessione, vid)
    capo = esito.versione.righe[0]
    assert (esito.aggiornate, esito.copiate, esito.avvisi) == ([1], [], [])
    assert "H 1.800" in capo.descrizione and capo.configurazione_snapshot["altezza_mm"] == 1800
    assert sum(r.prezzo_unitario for r in esito.versione.righe) == nuova.prezzo_unitario_listino
    assert (capo.locale, capo.sconto_percentuale, capo.regime_iva) == ("Cucina", D("5"), RegimeIva.RIDOTTA_10)
    assert esito.versione.totale_imponibile > prima.totale_imponibile
    assert not esito.versione.da_allineare


def test_modifica_che_non_cambia_le_righe(sessione, preventivo, configurazione):
    """Cambia solo il lato delle cerniere: stesse righe, ma la copia si aggiorna e non resta da allineare."""
    cfg, vid = configurazione(), preventivo.versione_corrente_id
    con_ante = _dati(cfg)
    con_ante.ante = [Anta(apertura="battente", lato="sinistra"), Anta(apertura="battente", lato="destra")]
    configuratore.salva_configurazione(sessione, con_ante, cfg.id)
    _prodotto(sessione, vid, cfg.id)
    con_ante.ante[1].inglesine_righe = 2
    configuratore.salva_configurazione(sessione, con_ante, cfg.id)
    esito = service.allinea_configurazioni(sessione, vid)
    assert esito.aggiornate == [1] and not esito.versione.da_allineare


def test_salvare_le_righe_non_nasconde_la_modifica(sessione, preventivo, configurazione):
    cfg, vid = configurazione(), preventivo.versione_corrente_id
    v = _prodotto(sessione, vid, cfg.id)
    configuratore.salva_configurazione(sessione, _dati(cfg, altezza=1800), cfg.id)
    v = service.imposta_righe(sessione, vid, service.righe_da_modificare(v) + [riga(100)])
    assert v.da_allineare
    v = service.allinea_configurazioni(sessione, vid).versione
    assert "H 1.800" in v.righe[0].descrizione and v.righe[-1].prezzo_unitario == D("100")


def test_prezzo_a_mano_non_si_tocca(sessione, preventivo, configurazione):
    cfg, vid = configurazione(), preventivo.versione_corrente_id
    prezzo = service.voci_configurazione(sessione, cfg.id)[0].prezzo_listino - 1
    prima = _prodotto(sessione, vid, cfg.id, prezzo_unitario=prezzo)
    configuratore.salva_configurazione(sessione, _dati(cfg, altezza=1800), cfg.id)
    esito = service.allinea_configurazioni(sessione, vid)
    assert not esito.aggiornate and "a mano" in esito.avvisi[0]
    assert _testi(esito.versione) == _testi(prima) and esito.versione.da_allineare


def test_un_preventivo_non_ne_cambia_un_altro(sessione, preventivo, cliente, configurazione):
    """Due bozze di prima con la stessa configurazione: ognuna prende la sua, testi e prezzi invariati."""
    cfg, uno, due = configurazione(), preventivo.versione_corrente_id, _altro_preventivo(sessione, cliente)
    _prodotto(sessione, uno, cfg.id)
    prima = _prodotto(sessione, due, cfg.id, sconto_percentuale=D("10"))
    esito = service.allinea_configurazioni(sessione, due)
    sua = esito.versione.righe[0].configurazione_id
    assert (esito.copiate, esito.aggiornate, esito.avvisi) == ([1], [], [])
    assert sua != cfg.id and {r.configurazione_id for r in esito.versione.righe} == {sua}
    assert _testi(esito.versione) == _testi(prima) and not esito.versione.da_allineare
    assert not service.get_versione(sessione, uno).da_allineare
    disegno = service.disegno_finestra(sessione, sua).interno
    configuratore.salva_configurazione(sessione, _dati(cfg, altezza=1800), cfg.id)
    assert service.allinea_configurazioni(sessione, uno).aggiornate == [1]
    dopo = service.get_versione(sessione, due)
    assert _testi(dopo) == _testi(prima) and not dopo.da_allineare
    assert service.disegno_finestra(sessione, sua).interno == disegno


def test_configurazione_in_comune_gia_cambiata(sessione, preventivo, cliente, configurazione):
    cfg, vid = configurazione(), preventivo.versione_corrente_id
    prima = _prodotto(sessione, vid, cfg.id)
    altro = _altro_preventivo(sessione, cliente)
    _prodotto(sessione, altro, cfg.id)
    configuratore.salva_configurazione(sessione, _dati(cfg, altezza=1800), cfg.id)
    esito = service.allinea_configurazioni(sessione, vid)
    assert esito.copiate == [1] and "rimasta com'era" in esito.avvisi[0]
    assert _testi(esito.versione) == _testi(prima) and not esito.versione.da_allineare
    sua = configuratore.get_configurazione(sessione, esito.versione.righe[0].configurazione_id)
    assert sua.altezza_mm == 1400
    assert configuratore.get_configurazione(sessione, cfg.id).altezza_mm == 1800
    # Anche l'altra bozza resta com'era e non prende la modifica quando si apre.
    dopo = service.get_versione(sessione, altro)
    assert _testi(dopo) == _testi(prima) and not dopo.da_allineare
    assert dopo.righe[0].configurazione_id not in (cfg.id, sua.id)


def test_preventivo_inviato_non_si_allinea(sessione, preventivo, cliente, configurazione):
    cfg, vid = configurazione(), preventivo.versione_corrente_id
    _prodotto(sessione, vid, cfg.id)
    altro = _altro_preventivo(sessione, cliente)
    _prodotto(sessione, altro, cfg.id)
    service.invia(sessione, vid, A_MANO)
    assert not service.get_versione(sessione, vid).da_allineare
    with pytest.raises(service.ErrorePreventivi, match="già stata inviata"):
        service.allinea_configurazioni(sessione, vid)
    sua = service.allinea_configurazioni(sessione, altro).versione.righe[0].configurazione_id
    assert configuratore.get_configurazione(sessione, sua).stato == StatoConfigurazione.BOZZA
    assert service.get_versione(sessione, vid).righe[0].configurazione_id == cfg.id
