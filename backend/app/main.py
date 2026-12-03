"""App FastAPI del CRM: registra le API del Core e di ogni modulo presente.

Avvio in sviluppo (dalla cartella backend/):
    python -m app.core.migrazioni aggiorna
    uvicorn app.main:app --reload
"""

import importlib
import logging
import threading
from contextlib import asynccontextmanager

from fastapi import FastAPI

from app.core import api as core_api
from app.core.config import impostazioni
from app.core.migrazioni import ORDINE_MODULI
from app.core.service import elabora_in_sottofondo

log = logging.getLogger("crm")

INTERVALLO_SOTTOFONDO_SECONDI = 2.0


def _importa_se_esiste(nome: str):
    try:
        return importlib.import_module(nome)
    except ModuleNotFoundError as e:
        # Manca il modulo stesso (non ancora sviluppato): si salta.
        # Se manca qualcos'altro dentro il modulo, l'errore è vero e si propaga.
        if e.name and nome.startswith(e.name):
            return None
        raise


def _ciclo_sottofondo(stop: threading.Event) -> None:
    while not stop.wait(INTERVALLO_SOTTOFONDO_SECONDI):
        try:
            elabora_in_sottofondo()
        except Exception:  # noqa: BLE001 - il ciclo non deve fermarsi
            log.exception("Errore nell'elaborazione in sottofondo")


@asynccontextmanager
async def _ciclo_di_vita(_app: FastAPI):
    stop = threading.Event()
    filo = None
    if impostazioni().elabora_eventi:
        filo = threading.Thread(target=_ciclo_sottofondo, args=(stop,), daemon=True, name="eventi")
        filo.start()
    yield
    stop.set()
    if filo:
        filo.join(timeout=10)


def crea_app() -> FastAPI:
    app = FastAPI(title="CRM Tomellini Corp", lifespan=_ciclo_di_vita)
    app.include_router(core_api.router)

    for modulo in ORDINE_MODULI[1:]:
        # events.py si importa per primo: lì il modulo si iscrive agli eventi degli altri.
        _importa_se_esiste(f"app.modules.{modulo}.events")
        api = _importa_se_esiste(f"app.modules.{modulo}.api")
        if api is not None:
            app.include_router(api.router)

    @app.get("/salute", tags=["sistema"])
    def salute() -> dict:
        return {"stato": "ok"}

    return app


app = crea_app()
