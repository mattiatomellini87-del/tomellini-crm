"""Impostazioni lette dalle variabili d'ambiente (su Railway: Variables).

Password, token e chiavi stanno solo nelle variabili d'ambiente, mai nel repository.
"""

import os
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

MB = 1024 * 1024


@dataclass(frozen=True)
class Impostazioni:
    ambiente: str
    database_url: str
    cartella_dati: Path
    chiave_segreta: str
    durata_token_minuti: int
    dimensione_massima_file: int
    elabora_eventi: bool
    cartella_gestionale: Path | None  # file compilati del gestionale (frontend/dist); None = non servito


def _normalizza_url(url: str) -> str:
    # Railway fornisce postgresql://... ; SQLAlchemy usa il driver psycopg 3.
    for prefisso in ("postgres://", "postgresql://"):
        if url.startswith(prefisso):
            return "postgresql+psycopg://" + url[len(prefisso):]
    return url


@lru_cache
def impostazioni() -> Impostazioni:
    ambiente = os.environ.get("CRM_AMBIENTE", "sviluppo")
    chiave = os.environ.get("CRM_CHIAVE_SEGRETA", "")
    if not chiave:
        if ambiente == "produzione":
            raise RuntimeError("Manca la variabile d'ambiente CRM_CHIAVE_SEGRETA")
        chiave = "chiave-solo-per-sviluppo-non-usare-in-produzione"
    if len(chiave) < 32:
        raise RuntimeError("CRM_CHIAVE_SEGRETA deve essere lunga almeno 32 caratteri")
    return Impostazioni(
        ambiente=ambiente,
        database_url=_normalizza_url(
            os.environ.get("DATABASE_URL", "postgresql+psycopg://postgres@localhost:5432/crm")
        ),
        cartella_dati=Path(os.environ.get("CRM_CARTELLA_DATI", "/data")),
        chiave_segreta=chiave,
        durata_token_minuti=int(os.environ.get("CRM_DURATA_TOKEN_MINUTI", "720")),
        dimensione_massima_file=int(os.environ.get("CRM_MAX_FILE_MB", "50")) * MB,
        elabora_eventi=os.environ.get("CRM_ELABORA_EVENTI", "1") == "1",
        cartella_gestionale=Path(c) if (c := os.environ.get("CRM_CARTELLA_GESTIONALE")) else None,
    )
