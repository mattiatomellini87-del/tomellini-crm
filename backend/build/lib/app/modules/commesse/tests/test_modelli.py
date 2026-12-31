from alembic.autogenerate import compare_metadata
from alembic.migration import MigrationContext

from app.core.db import motore
from app.modules.commesse.models import Base


def test_modelli_allineati_alle_migrazioni():
    """Le tabelle create dalle migrazioni corrispondono ai modelli: nessuna migrazione dimenticata."""
    with motore().connect() as conn:
        contesto = MigrationContext.configure(
            conn,
            opts={
                "include_schemas": True,
                "include_name": lambda nome, tipo, _g: nome == "commesse" if tipo == "schema" else True,
                "version_table_schema": "commesse",
            },
        )
        differenze = compare_metadata(contesto, Base.metadata)
    assert differenze == []
