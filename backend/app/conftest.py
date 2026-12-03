"""Impostazioni comuni dei test.

I test usano un database dedicato (TEST_DATABASE_URL, il cui nome deve finire con "_test")
e una cartella temporanea al posto del volume /data. Solo dati finti, mai dati reali.
"""

import os
import tempfile

import pytest

_URL_TEST = os.environ.get("TEST_DATABASE_URL", "postgresql+psycopg://postgres@localhost:5432/crm_test")
os.environ["DATABASE_URL"] = _URL_TEST
os.environ["CRM_CARTELLA_DATI"] = tempfile.mkdtemp(prefix="crm-dati-test-")
os.environ["CRM_ELABORA_EVENTI"] = "0"
os.environ.setdefault("CRM_CHIAVE_SEGRETA", "chiave-per-i-test-lunga-almeno-32-caratteri")

from sqlalchemy import text  # noqa: E402

from app.core.config import impostazioni  # noqa: E402
from app.core.db import motore, nuova_sessione  # noqa: E402
from app.core.migrazioni import ORDINE_MODULI, aggiorna_tutto  # noqa: E402


def _controlla_database_di_test() -> None:
    nome = motore().url.database or ""
    if not nome.endswith("_test"):
        raise RuntimeError(f"I test girano solo su un database il cui nome finisce con _test (trovato: {nome})")


@pytest.fixture(scope="session", autouse=True)
def database_di_test():
    _controlla_database_di_test()
    # Database di test usa e getta: si riparte da zero a ogni esecuzione.
    with motore().begin() as conn:
        for schema in ORDINE_MODULI:
            conn.execute(text(f'DROP SCHEMA IF EXISTS "{schema}" CASCADE'))
    aggiorna_tutto()
    yield


@pytest.fixture
def sessione():
    s = nuova_sessione()
    try:
        yield s
    finally:
        s.rollback()
        s.close()


@pytest.fixture
def cartella_dati():
    return impostazioni().cartella_dati
