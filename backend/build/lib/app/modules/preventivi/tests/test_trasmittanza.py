"""Casella "Mostra trasmittanza Uw nel PDF" (specifica 04, §4.4, 18/12/2026): spenta di base."""

from app.modules.preventivi import pdf, service
from app.modules.preventivi.models import Riga
from app.modules.preventivi.schemas import (
    CanaleInvio,
    Destinatario,
    ModificaVersione,
    RegimeIva,
    RichiestaInvio,
)
from app.modules.preventivi.tests.test_voci_e_costi import (  # noqa: F401
    cfg,
    pulizia_configurazioni,
)

TESTO = "Trasmittanza termica Uw 1,19 W/m²K (UNI EN ISO 10077-1)"


def _descrizioni(sessione, v_id, monkeypatch) -> list[str]:
    dati = []
    vero = pdf.genera
    monkeypatch.setattr(pdf, "genera", lambda d: dati.append(d) or vero(d))
    assert service.anteprima_pdf(sessione, v_id).startswith(b"%PDF")
    return [r.descrizione or "" for r in dati[-1].righe]


def _con_uw(sessione, v_id, uw):
    """La Uw arriva dal Configuratore nella copia della configurazione (spec 03, Allegato X)."""
    for r in sessione.query(Riga).filter(Riga.pre_rig_pre_ver_id == v_id):
        if r.pre_rig_tipo == "prodotto_configurato":
            r.pre_rig_configurazione_snapshot = {**r.pre_rig_configurazione_snapshot, "uw": uw}
    sessione.flush()


def test_testo_uw():
    assert service.testo_uw({"uw": "1.186"}) == TESTO
    assert service.testo_uw({"uw": None}) is None
    assert service.testo_uw({}) is None and service.testo_uw(None) is None


def test_spenta_di_base_e_copiata(sessione, preventivo, senza_servizi):
    v_id = preventivo.versione_corrente_id
    assert service.get_versione(sessione, v_id).mostra_uw is False
    assert service.modifica_versione(sessione, v_id, ModificaVersione(mostra_uw=True)).mostra_uw is True
    service.invia(sessione, v_id, RichiestaInvio(destinatari=[Destinatario(canale=CanaleInvio.A_MANO)]))
    assert service.nuova_versione(sessione, preventivo.id).versione_corrente.mostra_uw is True


def test_pdf_con_e_senza_uw(sessione, preventivo, cfg, monkeypatch):  # noqa: F811
    v_id = preventivo.versione_corrente_id
    righe = service.voci_configurazione(sessione, cfg.id)
    righe = [r.model_copy(update={"regime_iva": RegimeIva.RIDOTTA_10}) for r in righe]
    service.imposta_righe(sessione, v_id, righe)
    _con_uw(sessione, v_id, "1.19")

    assert not any(TESTO in d for d in _descrizioni(sessione, v_id, monkeypatch))  # casella spenta
    service.modifica_versione(sessione, v_id, ModificaVersione(mostra_uw=True))
    descrizioni = _descrizioni(sessione, v_id, monkeypatch)
    assert sum(TESTO in d for d in descrizioni) == 1  # solo sul serramento, non sulle voci


def test_posizione_senza_uw(sessione, preventivo, cfg, monkeypatch):  # noqa: F811
    v_id = preventivo.versione_corrente_id
    righe = [r.model_copy(update={"regime_iva": RegimeIva.RIDOTTA_10}) for r in service.voci_configurazione(sessione, cfg.id)]
    service.imposta_righe(sessione, v_id, righe)
    _con_uw(sessione, v_id, None)
    service.modifica_versione(sessione, v_id, ModificaVersione(mostra_uw=True))
    assert not any("Trasmittanza" in d for d in _descrizioni(sessione, v_id, monkeypatch))
