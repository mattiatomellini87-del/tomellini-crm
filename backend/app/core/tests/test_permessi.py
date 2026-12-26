from datetime import UTC, datetime, timedelta

from app.core import service
from app.core.db import nuova_sessione
from app.core.schemas import Ruolo

INIZIO = datetime(2027, 2, 10, 9, 0, tzinfo=UTC)
PERIODO = {"dal": INIZIO.isoformat(), "al": (INIZIO + timedelta(days=1)).isoformat()}


def _id(client, intestazioni) -> str:
    return client.get("/api/core/me", headers=intestazioni).json()["id"]


def _appuntamento(organizzatore, partecipanti=(), modulo=None, titolo="Sopralluogo"):
    s = nuova_sessione()
    try:
        a = service.calendario.crea_evento(
            s, titolo=titolo, inizio=INIZIO, fine=INIZIO + timedelta(hours=1),
            partecipanti=list(partecipanti), modulo=modulo, utente_id=organizzatore,
        )
        s.commit()
        return str(a)
    finally:
        s.close()


def _modifica(client, a, intestazioni):
    return client.patch(f"/api/core/calendario/{a}", json={"titolo": "Cambiato"}, headers=intestazioni)


def test_modifica_e_annullamento_solo_per_chi_puo(client, token_di):
    autore = token_di(client, Ruolo.AGENTE, "autore@esempio.test")
    altro_agente = token_di(client, Ruolo.AGENTE, "altro@esempio.test")
    ufficio_invitato = token_di(client, Ruolo.UFFICIO, "invitato@esempio.test")
    ufficio_estraneo = token_di(client, Ruolo.UFFICIO, "estraneo@esempio.test")
    admin = token_di(client, Ruolo.AMMINISTRATORE, "capo@esempio.test")
    a = _appuntamento(_id(client, autore), [_id(client, ufficio_invitato)])

    assert _modifica(client, a, altro_agente).status_code == 403
    assert _modifica(client, a, ufficio_estraneo).status_code == 403
    assert client.post(f"/api/core/calendario/{a}/annulla", headers=altro_agente).status_code == 403
    assert _modifica(client, a, autore).status_code == 200
    assert _modifica(client, a, ufficio_invitato).status_code == 200
    assert _modifica(client, a, admin).status_code == 200
    assert client.post(f"/api/core/calendario/{a}/annulla", headers=autore).status_code == 204


def test_uscite_di_cantiere_solo_da_cantieri(client, token_di):
    admin = token_di(client, Ruolo.AMMINISTRATORE, "capo2@esempio.test")
    a = _appuntamento(_id(client, admin), modulo="cantieri")
    assert _modifica(client, a, admin).status_code == 403
    assert client.post(f"/api/core/calendario/{a}/annulla", headers=admin).status_code == 403


def test_ruolo_cantiere_vede_solo_le_uscite(client, token_di):
    tecnico = token_di(client, Ruolo.CANTIERE, "tecnico@esempio.test")
    ufficio = token_di(client, Ruolo.UFFICIO, "uff@esempio.test")
    id_tecnico = _id(client, tecnico)
    uscita = _appuntamento(_id(client, ufficio), [id_tecnico], modulo="cantieri", titolo="Uscita")
    _appuntamento(_id(client, ufficio), [id_tecnico], titolo="Banca")

    visti = client.get("/api/core/calendario", params=PERIODO, headers=tecnico).json()
    assert [v["id"] for v in visti] == [uscita]
    assert len(client.get("/api/core/calendario", params=PERIODO, headers=ufficio).json()) == 2

    s = nuova_sessione()
    try:
        ics = service.calendario.ics_per_token(s, service.calendario.link_personale(s, id_tecnico))
        s.commit()
    finally:
        s.close()
    assert "SUMMARY:Uscita" in ics and "Banca" not in ics

    nuovo = {"titolo": "Mio", "inizio": INIZIO.isoformat(), "fine": (INIZIO + timedelta(hours=1)).isoformat()}
    assert client.post("/api/core/calendario", json=nuovo, headers=tecnico).status_code == 403
    assert _modifica(client, uscita, tecnico).status_code == 403


def test_ruolo_cantiere_non_scarica_dal_core(client, token_di):
    ufficio = token_di(client, Ruolo.UFFICIO, "docuff@esempio.test")
    tecnico = token_di(client, Ruolo.CANTIERE, "doctec@esempio.test")
    r = client.post(
        "/api/core/documenti",
        files={"file": ("fattura.pdf", b"%PDF-finto", "application/pdf")},
        data={"modulo": "commesse"},
        headers=ufficio,
    )
    doc = r.json()["id"]
    foto = client.post(
        "/api/core/documenti",
        files={"file": ("foto.jpg", b"jpeg-finto", "image/jpeg")},
        data={"modulo": "anagrafiche"},
        headers=ufficio,
    ).json()["id"]
    assert client.get(f"/api/core/documenti/{doc}/file", headers=ufficio).status_code == 200
    assert client.get(f"/api/core/documenti/{doc}/file", headers=tecnico).status_code == 403
    assert client.get(f"/api/core/documenti/{doc}", headers=tecnico).status_code == 403
    assert client.get(f"/api/core/documenti/{foto}/file", headers=tecnico).status_code == 403

    service.documenti.registra_visibile_ai_tecnici("anagrafiche", lambda _s, d: d.mime.startswith("image/"))
    assert client.get(f"/api/core/documenti/{foto}/file", headers=tecnico).status_code == 200
    assert client.get(f"/api/core/documenti/{foto}", headers=tecnico).status_code == 200
    assert client.get(f"/api/core/documenti/{doc}/file", headers=tecnico).status_code == 403
