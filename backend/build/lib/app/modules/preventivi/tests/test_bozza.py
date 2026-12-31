"""Bozza dalle indicazioni del cliente (specifica 04, §4.11). Modello IA finto, solo dati finti."""

import pytest
from sqlalchemy import func, select

from app.core import service as core
from app.modules.preventivi import service
from app.modules.preventivi.models import Preventivo
from app.modules.preventivi.schemas import CanaleInvio, DatiTrasformaInCommessa, Destinatario, RichiestaInvio, TipoRiga
from app.modules.preventivi.tests.test_allegati import (  # noqa: F401 - fixture
    MOTORE,
    POLICARBONATO,
    _png,
    _posizione,
    modello,
    pulizia_configurazioni,
)

A_MANO = RichiestaInvio(destinatari=[Destinatario(canale=CanaleInvio.A_MANO)])


def _foto(sessione, nome="whatsapp-image-1.jpg", mime="image/png"):
    return core.documenti.salva(sessione, _png(), "integrazioni", nome, mime=mime)


def test_bozza_con_prezzi_del_listino_e_parti_da_completare(sessione, cliente, modello):  # noqa: F811
    modello.posizioni = {"posizioni": [
        _posizione(POLICARBONATO, 1000, 2000, 2, ipotesi=["Spessore non indicato: messo 10 mm"]),
        _posizione(POLICARBONATO, descrizione="Copertura del portico"),
    ], "domande": ["Quanto misura il portico?"], "note": None}
    foto, audio = _foto(sessione), _foto(sessione, "whatsapp-audio-2.ogg", "audio/ogg")
    info = service.bozza_da_richiesta(sessione, cliente["id"], "2 lastre 100x200\ne il portico", [foto, audio])

    assert info.stato == "bozza" and info.da_richiesta_il and info.soggetto_id == cliente["id"]
    _, istruzioni, documenti = modello.chiamate[0]
    assert len(documenti) == 1 and "2 lastre 100x200" in istruzioni
    assert core.documenti.get(sessione, foto).modulo == "integrazioni"  # l'originale non si tocca
    p = service.get_preventivo(sessione, info.id)
    prodotto, manca = p.versione_corrente.righe[0], p.versione_corrente.righe[-1]
    assert prodotto.tipo == TipoRiga.PRODOTTO_CONFIGURATO and p.versione_corrente.totale_imponibile > 0
    assert manca.descrizione == "DA COMPLETARE: Copertura del portico" and not manca.imponibile
    assert "Spessore non indicato" in p.note_interne and "Quanto misura il portico?" in p.note_interne

    for azione, dati in ((service.invia, A_MANO), (service.trasforma_in_commessa, DatiTrasformaInCommessa())):
        with pytest.raises(service.ErrorePreventivi, match="da completare"), sessione.begin_nested():
            azione(sessione, p.versione_corrente_id, dati)
    righe = service.righe_da_modificare(service.get_versione(sessione, p.versione_corrente_id))[:-1]
    service.imposta_righe(sessione, p.versione_corrente_id, righe)
    assert service.invia(sessione, p.versione_corrente_id, A_MANO).stato == "inviata"


def test_solo_testo(sessione, cliente, modello):  # noqa: F811
    modello.posizioni = {"posizioni": [_posizione(MOTORE)], "domande": [], "note": None}
    info = service.bozza_da_richiesta(sessione, cliente["id"], "Un motore per la tapparella")
    assert modello.chiamate[0][0] == "testo" and info.totale > 0


@pytest.mark.parametrize("testo", ["  ", "Buongiorno"])
def test_senza_lavori_non_resta_niente(sessione, cliente, modello, testo):  # noqa: F811
    with pytest.raises(service.ErrorePreventivi):
        service.bozza_da_richiesta(sessione, cliente["id"], testo)
    assert sessione.scalar(select(func.count()).select_from(Preventivo)) == 0
