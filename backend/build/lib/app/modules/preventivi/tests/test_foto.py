"""Foto e video interni del preventivo (specifica 04, §4.2-nonies). Immagini finte."""

import uuid
from io import BytesIO

import pytest
from PIL import Image

from app.core import service as core
from app.core.schemas import Ruolo
from app.modules.anagrafiche import service as anagrafiche
from app.modules.anagrafiche.schemas import DatiSoggetto, TipoSoggetto
from app.modules.preventivi import ascoltatori, foto, service
from app.modules.preventivi.models import Preventivo
from app.modules.preventivi.schemas import (
    CanaleInvio,
    Destinatario,
    ModificaPreventivo,
    NuovoPreventivo,
    RichiestaInvio,
)


def _jpg() -> bytes:
    uscita = BytesIO()
    Image.new("RGB", (1600, 1200), "red").save(uscita, "JPEG")
    return uscita.getvalue()


@pytest.fixture
def del_cliente(sessione, cliente):
    def _salva(nome="cucina.jpg", contenuto=None):
        return anagrafiche.salva_documento_soggetto(sessione, cliente["id"], contenuto or _jpg(), nome).id

    return _salva


def _secondo(sessione, cliente):
    return service.crea_preventivo(sessione, NuovoPreventivo(soggetto_id=cliente["id"]))


def _p(sessione, preventivo) -> Preventivo:
    return sessione.get(Preventivo, preventivo.id)


def _evento(cliente, documento_id, **altro):
    return {"documento_id": str(documento_id), "soggetto_id": str(cliente["id"]), "cantiere_id": None, "codice": None,
            "fase": None, "tipo": "foto", "preventivo_id": None, **altro}


def test_un_solo_preventivo_valgono_tutte(sessione, cliente, preventivo, del_cliente):
    a, b = del_cliente(), del_cliente("giro.MP4", b"video finto")
    del_cliente("contratto.pdf", b"%PDF-1.4")
    e = foto.elenco(sessione, _p(sessione, preventivo))
    assert e.unico and {(f.documento_id, f.video) for f in e.foto} == {(a, False), (b, True)}
    assert set(service.foto_preventivo(sessione, preventivo.id)) == {a, b}
    assert service.foto_preventivo(sessione, uuid.uuid4()) == []


def test_con_piu_preventivi_solo_le_spuntate(sessione, cliente, preventivo, del_cliente):
    a, _b = del_cliente(), del_cliente("bagno.jpg")
    altro = _secondo(sessione, cliente)
    p = _p(sessione, preventivo)
    assert not foto.elenco(sessione, p).unico and service.foto_preventivo(sessione, p.pre_pre_id) == []
    assert foto.spunta(sessione, p, a, True)
    assert service.foto_preventivo(sessione, p.pre_pre_id) == [a]
    assert service.foto_preventivo(sessione, altro.id) == []
    foto.spunta(sessione, p, a, False)
    assert service.foto_preventivo(sessione, p.pre_pre_id) == []


def test_solo_foto_del_cliente(sessione, cliente, preventivo):
    altro = anagrafiche.crea_soggetto(sessione, DatiSoggetto(tipo=TipoSoggetto.PRIVATO, nome="Luca", cognome="Finto"))
    d = anagrafiche.salva_documento_soggetto(sessione, altro.id, _jpg(), "altro.jpg")
    p = _p(sessione, preventivo)
    assert not foto.spunta(sessione, p, d.id, True)
    assert foto.miniatura(sessione, p, d.id) is None


def test_caricata_dal_preventivo_e_cambio_cliente(sessione, cliente, preventivo):
    _secondo(sessione, cliente)
    p = _p(sessione, preventivo)
    foto.carica(sessione, p, _jpg(), "terrazzo.jpg")
    [d] = service.foto_preventivo(sessione, p.pre_pre_id)
    assert d in {x.id for x in anagrafiche.documenti_soggetto(sessione, cliente["id"])}
    nuovo = anagrafiche.crea_soggetto(sessione, DatiSoggetto(tipo=TipoSoggetto.PRIVATO, nome="Luca", cognome="Finto"))
    service.modifica_preventivo(sessione, p.pre_pre_id, ModificaPreventivo(soggetto_id=nuovo.id))
    assert service.foto_preventivo(sessione, p.pre_pre_id) == []


def test_dal_telefono_gia_spuntata(sessione, cliente, preventivo, del_cliente):
    a, b = del_cliente(), del_cliente("bagno.jpg")
    ascoltatori.foto_salvata(sessione, _evento(cliente, a))
    p = _p(sessione, preventivo)
    altro = _secondo(sessione, cliente)
    assert service.foto_preventivo(sessione, p.pre_pre_id) == [a]
    # L'ufficio toglie la spunta e l'evento arriva di nuovo: resta tolta.
    foto.spunta(sessione, p, a, False)
    ascoltatori.foto_salvata(sessione, _evento(cliente, a, preventivo_id=str(p.pre_pre_id)))
    assert service.foto_preventivo(sessione, p.pre_pre_id) == []
    # Due preventivi aperti: sceglie l'ufficio.
    ascoltatori.foto_salvata(sessione, _evento(cliente, b))
    assert service.foto_preventivo(sessione, p.pre_pre_id) == service.foto_preventivo(sessione, altro.id) == []


def test_dal_cantiere_con_provenienza(sessione, cliente, preventivo):
    _secondo(sessione, cliente)
    d = core.documenti.salva(sessione, _jpg(), "cantieri", "diario.jpg", uuid.uuid4())
    dati = _evento(cliente, d, cantiere_id=str(uuid.uuid4()), codice="C-2026/004", fase="prima")
    ascoltatori.foto_salvata(sessione, dati)
    p = _p(sessione, preventivo)
    assert foto.elenco(sessione, p).foto == []
    ascoltatori.foto_salvata(sessione, {**dati, "preventivo_id": str(p.pre_pre_id)})
    [f] = foto.elenco(sessione, p).foto
    assert (f.documento_id, f.spuntata, f.provenienza) == (d, True, "Cantiere C-2026/004 · prima")
    ascoltatori.foto_salvata(sessione, {**dati, "preventivo_id": str(uuid.uuid4())})


def test_il_cliente_non_riceve_le_foto(sessione, cliente, preventivo, messaggi):
    p, v_id = _p(sessione, preventivo), preventivo.versione_corrente_id
    prima = service.anteprima_pdf(sessione, v_id)
    foto.carica(sessione, p, _jpg(), "segreta.jpg")
    [d] = service.foto_preventivo(sessione, p.pre_pre_id)
    dopo = service.anteprima_pdf(sessione, v_id)
    assert dopo.count(b"/Subtype /Image") == prima.count(b"/Subtype /Image")
    v = service.invia(sessione, v_id, RichiestaInvio(destinatari=[
        Destinatario(canale=CanaleInvio.EMAIL, destinatario="mario@esempio.test"),
        Destinatario(canale=CanaleInvio.WHATSAPP, destinatario="+393330000000"),
    ]))
    assert len(messaggi.inviati) == 2
    for m in messaggi.inviati:
        assert m.allegati == [v.documento_id] and str(d) not in m.model_dump_json()
    # Neanche nei dati del preventivo letti dagli Agenti e dagli altri moduli.
    for letto in (service.get_preventivo(sessione, p.pre_pre_id), service.get_versione(sessione, v_id)):
        assert str(d) not in letto.model_dump_json() and "segreta" not in letto.model_dump_json()


def test_api_e_permessi(client, token_di, sessione, preventivo):
    sessione.commit()
    base = f"/api/preventivi/{preventivo.id}/foto"
    ufficio = token_di(client, Ruolo.UFFICIO)
    r = client.post(base, headers=ufficio, files={"file": ("cucina.jpg", _jpg(), "image/jpeg")})
    assert r.status_code == 201, r.text
    [f] = r.json()["foto"]
    assert f["spuntata"] and not f["video"]
    una = f"{base}/{f['documento_id']}"
    mini = client.get(f"{una}/miniatura", headers=ufficio)
    assert mini.headers["content-type"] == "image/jpeg"
    assert max(Image.open(BytesIO(mini.content)).size) == foto.LATO_MINIATURA
    assert client.put(una, headers=ufficio, json={"spuntata": False}).json()["foto"][0]["spuntata"] is False
    assert client.put(f"{base}/{uuid.uuid4()}", headers=ufficio, json={"spuntata": True}).status_code == 404
    r = client.post(base, headers=ufficio, files={"file": ("nota.txt", b"ciao", "text/plain")})
    assert r.status_code == 400
    for ruolo in (Ruolo.AGENTE, Ruolo.CANTIERE):
        chi = token_di(client, ruolo)
        assert client.get(base, headers=chi).status_code == 403
        assert client.get(f"{una}/miniatura", headers=chi).status_code == 403
        assert client.put(una, headers=chi, json={"spuntata": True}).status_code == 403
        assert client.post(base, headers=chi, files={"file": ("a.jpg", b"x", "image/jpeg")}).status_code == 403
