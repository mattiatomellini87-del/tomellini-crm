"""Il backend serve il gestionale compilato (frontend/dist) sullo stesso indirizzo delle API."""

import pytest
from fastapi.testclient import TestClient

from app.core.config import impostazioni


@pytest.fixture
def client_con_gestionale(tmp_path, monkeypatch):
    (tmp_path / "assets").mkdir()
    (tmp_path / "index.html").write_text("<html>gestionale</html>")
    (tmp_path / "assets" / "app.js").write_text("console.log(1)")
    (tmp_path.parent / "segreto.txt").write_text("fuori dalla cartella")
    monkeypatch.setenv("CRM_CARTELLA_GESTIONALE", str(tmp_path))
    impostazioni.cache_clear()
    from app.main import crea_app

    with TestClient(crea_app()) as c:
        yield c
    impostazioni.cache_clear()


def test_pagine_del_gestionale(client_con_gestionale):
    c = client_con_gestionale
    for pagina in ("/", "/anagrafiche/123", "/calendario"):
        r = c.get(pagina)
        assert r.status_code == 200
        assert "gestionale" in r.text
        assert r.headers["cache-control"] == "no-cache"
    r = c.get("/assets/app.js")
    assert r.status_code == 200
    assert r.text == "console.log(1)"


def test_le_api_restano_al_backend(client_con_gestionale):
    c = client_con_gestionale
    assert c.get("/salute").json() == {"stato": "ok"}
    assert c.get("/api/core/me").status_code == 401
    assert c.get("/api/inesistente").status_code == 404
    assert c.get("/openapi.json").status_code == 200


def test_nessun_file_fuori_dalla_cartella(client_con_gestionale):
    r = client_con_gestionale.get("/..%2Fsegreto.txt")
    assert "fuori dalla cartella" not in r.text


def test_senza_cartella_nessun_gestionale(client):
    assert impostazioni().cartella_gestionale is None
    assert client.get("/anagrafiche").status_code == 404
