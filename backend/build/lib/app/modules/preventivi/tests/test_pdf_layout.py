"""PDF nel layout aziendale, voci nell'ordine del Configuratore, casella Mostra IVA (14/12/2026)."""

from app.modules.configuratore import service as configuratore
from app.modules.preventivi import pdf, service
from app.modules.preventivi.schemas import CanaleInvio, Destinatario, ModificaVersione, RichiestaInvio
from app.modules.preventivi.tests.test_voci_e_costi import cfg, pulizia_configurazioni  # noqa: F401


def _testi(flowables) -> str:
    """Testo dei paragrafi e delle tabelle di reportlab, per i controlli."""
    parti = []
    for f in flowables:
        if hasattr(f, "text"):
            parti.append(f.text)
        parti.append(_testi(getattr(f, "_content", [])))  # KeepTogether
        for riga in getattr(f, "_cellvalues", []):
            parti += [getattr(c, "text", str(c)) for c in riga]
    return " | ".join(parti)


def test_voci_nell_ordine_del_configuratore(sessione, cfg):  # noqa: F811
    righe = service.voci_configurazione(sessione, cfg.id)
    catalogo = [o.codice for o in configuratore.get_prodotto(sessione, cfg.prodotto_id).opzioni]
    voci = [r.voce for r in righe[1:]]
    assert voci == sorted(voci, key=catalogo.index)
    assert voci == ["APERTURA", "CERNIERE", "FINITURA", "VETRO", "MANIGLIA", "POSA", "ZANZARIERA", "TAPPARELLA"]


def test_mostra_iva_salvata_e_copiata(sessione, preventivo, senza_servizi):
    v_id = preventivo.versione_corrente_id
    assert service.get_versione(sessione, v_id).mostra_iva is False
    assert service.modifica_versione(sessione, v_id, ModificaVersione(mostra_iva=True)).mostra_iva is True
    service.invia(sessione, v_id, RichiestaInvio(destinatari=[Destinatario(canale=CanaleInvio.A_MANO)]))
    p = service.nuova_versione(sessione, preventivo.id)
    assert p.versione_corrente.mostra_iva is True


def test_pdf_con_e_senza_iva(sessione, preventivo, monkeypatch):
    v_id = preventivo.versione_corrente_id
    dati = []
    vero = pdf.genera
    monkeypatch.setattr(pdf, "genera", lambda d: dati.append(d) or vero(d))

    assert service.anteprima_pdf(sessione, v_id).startswith(b"%PDF")
    stili = pdf._stili()
    senza = _testi(pdf._totali(dati[0], stili) + pdf._note(dati[0], stili))
    assert "Imponibile" in senza and "IVA esclusa" in senza and "IVA 22" not in senza

    service.modifica_versione(sessione, v_id, ModificaVersione(mostra_iva=True))
    assert service.anteprima_pdf(sessione, v_id).startswith(b"%PDF")
    con = _testi(pdf._totali(dati[1], stili) + pdf._note(dati[1], stili))
    assert "IVA 22" in con and "Totale" in con and "IVA esclusa" not in con


def test_schema_iva_agevolata_esempio_di_mattia():
    from decimal import Decimal as D

    from app.modules.preventivi import calcoli
    from app.modules.preventivi.schemas import RegimeIva, TipoRiga

    s = calcoli.schema_iva_agevolata(D("4150.00"), D("20"))
    assert (s.manodopera, s.bene_10, s.bene_22) == (D("830.00"), D("830.00"), D("2490.00"))
    riga = calcoli.RigaDaCalcolare(
        tipo=TipoRiga.LIBERA, quantita=D("1"), prezzo_unitario=D("4150"), regime_iva=RegimeIva.ORDINARIA_22
    )
    r = calcoli.calcola([riga], None, D("20"))  # le aliquote delle righe non contano
    assert (r.totale_imponibile, r.totale_iva, r.totale) == (D("4150.00"), D("713.80"), D("4863.80"))
    assert calcoli.calcola([riga]).totale_iva == D("913.00")  # senza schema: 22% sulla riga
    # Manodopera oltre il 50%: tutto il bene resta al 10%.
    assert calcoli.schema_iva_agevolata(D("1000"), D("60")).bene_22 == D("0")


def test_schema_iva_nella_versione_e_nel_pdf(sessione, preventivo, senza_servizi, monkeypatch):
    from decimal import Decimal as D

    v_id = preventivo.versione_corrente_id
    v = service.modifica_versione(
        sessione, v_id, ModificaVersione(schema_iva_agevolata=True, quota_manodopera=D("30"))
    )
    assert v.schema_iva_agevolata and v.quota_manodopera == D("30")
    # Imponibile 1000: manodopera 300 + bene 300 al 10%, bene 400 al 22% → IVA 60 + 88.
    assert (v.totale_iva, v.totale) == (D("148.00"), D("1148.00"))

    dati = []
    vero = pdf.genera
    monkeypatch.setattr(pdf, "genera", lambda d: dati.append(d) or vero(d))
    assert service.anteprima_pdf(sessione, v_id).startswith(b"%PDF")
    stili = pdf._stili()
    testo = _testi(pdf._totali(dati[0], stili) + pdf._note(dati[0], stili))
    assert "Schema IVA agevolata" in testo and "Totale IVA compresa" in testo and "IVA esclusa" not in testo
    assert "1.148,00 €" in testo

    service.invia(sessione, v_id, RichiestaInvio(destinatari=[Destinatario(canale=CanaleInvio.A_MANO)]))
    nuova = service.nuova_versione(sessione, preventivo.id).versione_corrente
    assert nuova.schema_iva_agevolata and nuova.quota_manodopera == D("30")


def test_posa_in_fondo_alla_posizione(sessione, preventivo, cfg, monkeypatch):  # noqa: F811
    service.imposta_righe(sessione, preventivo.versione_corrente_id, service.voci_configurazione(sessione, cfg.id))
    dati = []
    monkeypatch.setattr(pdf, "genera", lambda d: dati.append(d) or b"%PDF")
    service.anteprima_pdf(sessione, preventivo.versione_corrente_id)
    [(tipo, righe)] = pdf._posizioni(dati[0].righe)
    assert [r.voce for r in righe] == [
        "ARTICOLO", "APERTURA", "CERNIERE", "FINITURA", "VETRO", "MANIGLIA", "ZANZARIERA", "TAPPARELLA", "POSA"
    ]
    # Varianti a 0 € (19/12/2026): nel PDF solo il testo, senza quantità e prezzi.
    testo = _testi([pdf._tabella_posizione(1, righe, pdf._stili())])
    assert "Cerniere: A vista" in testo and "0,00 €" not in testo


def test_locale_della_posizione_salvato_e_copiato(sessione, preventivo, senza_servizi):
    from app.modules.preventivi.schemas import DatiRiga

    v_id = preventivo.versione_corrente_id
    righe = [DatiRiga(**r.model_dump(include=set(DatiRiga.model_fields))) for r in service.get_versione(sessione, v_id).righe]
    righe[0].locale = "  Piano terra "
    v = service.imposta_righe(sessione, v_id, righe)
    assert v.righe[0].locale == "Piano terra"
    service.invia(sessione, v_id, RichiestaInvio(destinatari=[Destinatario(canale=CanaleInvio.A_MANO)]))
    assert service.nuova_versione(sessione, preventivo.id).versione_corrente.righe[0].locale == "Piano terra"


def _libera(descrizione, prezzo, **altro):
    from decimal import Decimal as D

    from app.modules.preventivi.schemas import DatiRiga, RegimeIva, TipoRiga

    return DatiRiga(tipo=TipoRiga.LIBERA, descrizione=descrizione, unita_misura="pz", quantita=D("1"),
                    prezzo_unitario=D(prezzo), regime_iva=RegimeIva.ORDINARIA_22, **altro)


def test_nascondi_nel_pdf_e_importo_compreso(sessione, preventivo, senza_servizi, monkeypatch):
    from decimal import Decimal as D

    v_id = preventivo.versione_corrente_id
    v = service.imposta_righe(sessione, v_id, [
        _libera("Finestra", "1000"),
        _libera("Coprifili", "50", compresa_in=1),
        _libera("Trasporto interno", "30", nascondi_pdf=True),
    ])
    assert v.totale_imponibile == D("1080.00")  # il totale non cambia
    assert v.righe[1].compresa_in == 1 and v.righe[1].compresa_in_id == v.righe[0].id
    assert v.righe[2].nascondi_pdf and v.righe[2].compresa_in is None

    dati = []
    monkeypatch.setattr(pdf, "genera", lambda d: dati.append(d) or b"%PDF")
    service.anteprima_pdf(sessione, v_id)
    finestra, coprifili, trasporto = dati[0].righe
    assert (finestra.prezzo_unitario, finestra.totale) == (D("1050.00"), D("1050.00"))
    assert coprifili.compresa and trasporto.nascosta
    stili = pdf._stili()
    testo = _testi([pdf._tabella_posizione(2, [coprifili], stili), *pdf._totali(dati[0], stili)])
    assert "compreso" in testo and "1.080,00 €" in testo  # imponibile, senza contare due volte il compreso
    monkeypatch.undo()
    assert service.anteprima_pdf(sessione, v_id).startswith(b"%PDF")

    # Nuova versione: il collegamento punta alla copia della riga principale.
    service.invia(sessione, v_id, RichiestaInvio(destinatari=[Destinatario(canale=CanaleInvio.A_MANO)]))
    nuova = service.nuova_versione(sessione, preventivo.id).versione_corrente
    assert nuova.righe[1].compresa_in_id == nuova.righe[0].id != v.righe[0].id


def test_compreso_non_valido(sessione, preventivo):
    import pytest

    from app.modules.preventivi.service import ErrorePreventivi

    v_id = preventivo.versione_corrente_id
    for righe in (
        [_libera("A", "10", compresa_in=1)],
        [_libera("A", "10", compresa_in=2), _libera("B", "10", compresa_in=1)],
        [_libera("A", "10", compresa_in=5)],
    ):
        with pytest.raises(ErrorePreventivi):
            service.imposta_righe(sessione, v_id, righe)


def test_articolo_da_nascondere_proposto_nelle_righe(sessione, cfg, monkeypatch):  # noqa: F811
    assert not any(r.nascondi_pdf for r in service.voci_configurazione(sessione, cfg.id))
    vera = service.leggi_configurazione
    monkeypatch.setattr(service, "leggi_configurazione", lambda s, i: vera(s, i).model_copy(update={"nascondi_pdf": True}))
    assert all(r.nascondi_pdf for r in service.voci_configurazione(sessione, cfg.id))


def test_voce_tomellini_senza_nome_del_gruppo():
    from types import SimpleNamespace

    from app.modules.preventivi import stime

    tom = SimpleNamespace(opzione_codice="TOM_TENDE", opzione="Tende - Oscuranti - Veneziane - pellicole",
                          valore="B Box Duo 136mm Oscurante + filtrante e motore radio")
    assert stime.testo_voce(tom) == "B Box Duo 136mm Oscurante + filtrante e motore radio"
    vecchia = SimpleNamespace(opzione_codice="TAPPARELLA", opzione="Tapparella", valore="Seraplastic PVC")
    assert stime.testo_voce(vecchia) == "Tapparella: Seraplastic PVC"
