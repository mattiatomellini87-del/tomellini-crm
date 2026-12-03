"""Migrazioni Alembic separate per modulo.

Ogni modulo ha la cartella `migrations/` e la sua tabella di versione
(`alembic_version`) dentro il proprio schema Postgres.

Uso (dalla cartella backend/):
    python -m app.core.migrazioni aggiorna                    # porta tutti i moduli all'ultima versione
    python -m app.core.migrazioni revisione core "messaggio"  # nuova migrazione vuota per un modulo
"""

import sys
from pathlib import Path

from sqlalchemy import MetaData, create_engine, pool, text

from app.core.config import impostazioni

CARTELLA_APP = Path(__file__).resolve().parent.parent

# Ordine di applicazione: rispetta le dipendenze tra moduli (CLAUDE.md, sezione 4).
ORDINE_MODULI = [
    "core",
    "anagrafiche",
    "agenti",
    "configuratore",
    "preventivi",
    "commesse",
    "cantieri",
    "integrazioni",
    "agenti_ia",
]


def cartella_migrazioni(modulo: str) -> Path:
    if modulo == "core":
        return CARTELLA_APP / "core" / "migrations"
    return CARTELLA_APP / "modules" / modulo / "migrations"


def esegui_migrazioni(schema: str, metadata: MetaData) -> None:
    """Da chiamare nel file env.py della cartella migrations/ di ogni modulo."""
    from alembic import context

    def solo_questo_schema(nome, tipo, _genitori):
        return nome == schema if tipo == "schema" else True

    opzioni = dict(
        target_metadata=metadata,
        version_table="alembic_version",
        version_table_schema=schema,
        include_schemas=True,
        include_name=solo_questo_schema,
    )
    url = impostazioni().database_url

    if context.is_offline_mode():
        context.configure(url=url, literal_binds=True, **opzioni)
        with context.begin_transaction():
            context.execute(f'CREATE SCHEMA IF NOT EXISTS "{schema}"')
            context.run_migrations()
        return

    motore = create_engine(url, poolclass=pool.NullPool)
    with motore.connect() as connessione:
        connessione.execute(text(f'CREATE SCHEMA IF NOT EXISTS "{schema}"'))
        connessione.commit()
        context.configure(connection=connessione, **opzioni)
        with context.begin_transaction():
            context.run_migrations()


def _config(modulo: str):
    from alembic.config import Config

    config = Config()
    config.set_main_option("script_location", str(cartella_migrazioni(modulo)))
    return config


def aggiorna_tutto() -> None:
    from alembic import command

    for modulo in ORDINE_MODULI:
        if (cartella_migrazioni(modulo) / "env.py").exists():
            print(f"Migrazioni del modulo {modulo}...")
            command.upgrade(_config(modulo), "head")


def nuova_revisione(modulo: str, messaggio: str) -> None:
    from alembic import command

    command.revision(_config(modulo), message=messaggio)


if __name__ == "__main__":
    if len(sys.argv) >= 2 and sys.argv[1] == "aggiorna":
        aggiorna_tutto()
    elif len(sys.argv) == 4 and sys.argv[1] == "revisione":
        nuova_revisione(sys.argv[2], sys.argv[3])
    else:
        print(__doc__)
        sys.exit(1)
