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
    assert voci == sorted(voci, key=catalogo.index) == ["APERTURA", "POSA", "ZANZARIERA", "TAPPARELLA"]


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
