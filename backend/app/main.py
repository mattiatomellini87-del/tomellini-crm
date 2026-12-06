"""App FastAPI del CRM: registra le API del Core e di ogni modulo presente.

Avvio in sviluppo (dalla cartella backend/):
    python -m app.core.migrazioni aggiorna
    uvicorn app.main:app --reload
"""

import importlib
import logging
import threading
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse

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

    cartella = impostazioni().cartella_gestionale
    if cartella is not None and (cartella / "index.html").is_file():
        _servi_gestionale(app, cartella)

    return app


# Percorsi che restano sempre al backend, anche se non esistono (404 vero, non la pagina del gestionale).
_PERCORSI_BACKEND = ("api", "salute", "docs", "redoc", "openapi.json")


def _servi_gestionale(app: FastAPI, cartella: Path) -> None:
    """Serve il gestionale compilato (frontend/dist) sullo stesso indirizzo delle API.

    Un file che esiste (es. /assets/index-abc.js) si manda così com'è; ogni altra pagina
    (es. /anagrafiche/123) riceve index.html e la apre il gestionale.
    """
    radice = cartella.resolve()
    indice = radice / "index.html"

    @app.get("/{percorso:path}", include_in_schema=False)
    def gestionale(percorso: str) -> FileResponse:
        if percorso.split("/", 1)[0] in _PERCORSI_BACKEND:
            raise HTTPException(status_code=404, detail="Not Found")
        if percorso:
            file = (radice / percorso).resolve()
            if file.is_relative_to(radice) and file.is_file():
                return FileResponse(file)
        # index.html non va tenuto in cache: dopo un aggiornamento il browser deve vedere i file nuovi.
        return FileResponse(indice, headers={"Cache-Control": "no-cache"})


app = crea_app()
