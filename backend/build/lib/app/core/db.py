"""Connessione al database e sessione SQLAlchemy condivisa da tutti i moduli.

Ogni modulo crea la propria base con `crea_base("<schema>")`, così le sue tabelle
stanno nel suo schema Postgres e hanno metadati separati (migrazioni separate).
"""

from collections.abc import Iterator
from functools import lru_cache

from sqlalchemy import Engine, MetaData, create_engine
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from app.core.config import impostazioni


def crea_base(schema: str) -> type[DeclarativeBase]:
    """Restituisce la classe base dei modelli di un modulo, legata al suo schema."""

    class Base(DeclarativeBase):
        metadata = MetaData(schema=schema)

    Base.__name__ = f"Base_{schema}"
    return Base


@lru_cache
def motore() -> Engine:
    return create_engine(impostazioni().database_url, pool_pre_ping=True)


@lru_cache
def _fabbrica_sessioni() -> sessionmaker[Session]:
    return sessionmaker(bind=motore(), expire_on_commit=False)


def nuova_sessione() -> Session:
    return _fabbrica_sessioni()()


def get_sessione() -> Iterator[Session]:
    """Dipendenza FastAPI: una sessione per richiesta, commit alla fine, rollback se c'è un errore."""
    sessione = nuova_sessione()
    try:
        yield sessione
        sessione.commit()
    except Exception:
        sessione.rollback()
        raise
    finally:
        sessione.close()
