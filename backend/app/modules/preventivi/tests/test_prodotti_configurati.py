"""Righe con i prodotti del Configuratore (specifica 04, §4.2). Catalogo C77K dalla migrazione del Configuratore."""

import uuid
from decimal import Decimal as D

import pytest
from sqlalchemy import text

from app.core.db import motore
from app.modules.configuratore import service as configuratore
from app.modules.configuratore.schemas import (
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
    RegimeIva,
    RichiestaInvio,
    TipoRiga,
)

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
