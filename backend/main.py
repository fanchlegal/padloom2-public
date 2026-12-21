import pack_loader  # noqa: F401  (rend `packs/` importable — doit venir en premier)

import asyncio
import logging
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse

import db
import entity_sources
from errors import (
    BlockLibraryError,
    InvalidArchiveError,
    InvalidEntityError,
    InvalidSequenceError,
    NotFoundError,
)
from routers import (
    bindings,
    block_flows,
    block_library,
    devices,
    entities,
    live,
    macros,
    player_manifest,
    projects,
    view_versions,
    views,
    widgets,
)


@asynccontextmanager
async def _lifespan(app: FastAPI):
    db.upgrade()
    # Chaque pack démarre et arrête ce qui lui appartient (écoute MIDI, serveur OSC…). Le
    # noyau ne sait pas ce qu'il y a à démarrer — il demande.
    await pack_loader.startup()
    try:
        yield
    finally:
        await pack_loader.shutdown()


app = FastAPI(title="padloom2", lifespan=_lifespan)
# Les trois types d'entites du noyau (Device, Vue, Widget) ; tout le reste vient des packs.
entity_sources.register_all()

# Chargement des packs : ils enregistrent leurs types d'entites, leurs kinds de Device, leurs
# helpers `pl`, leur arret d'urgence et montent leur routeur. Un pack en faute est signale mais
# n'empeche pas les autres de tourner (meme garde-fou que pour un bloc invalide, DEC-15).
_pack_errors = pack_loader.load(app)
for _message in _pack_errors:
    logging.getLogger("padloom2.packs").error(_message)

app.include_router(projects.router)
app.include_router(views.router)
app.include_router(view_versions.router)
app.include_router(widgets.router)
app.include_router(devices.router)
app.include_router(entities.router)
app.include_router(bindings.router)
app.include_router(block_flows.router)
app.include_router(live.router)
app.include_router(macros.router)
app.include_router(block_library.router)
app.include_router(player_manifest.router)


@app.exception_handler(NotFoundError)
def handle_not_found(request: Request, exc: NotFoundError) -> JSONResponse:
    return JSONResponse(status_code=404, content={"detail": str(exc)})


@app.exception_handler(InvalidSequenceError)
def handle_invalid_sequence(request: Request, exc: InvalidSequenceError) -> JSONResponse:
    return JSONResponse(status_code=422, content={"detail": str(exc)})


@app.exception_handler(InvalidEntityError)
def handle_invalid_entity(request: Request, exc: InvalidEntityError) -> JSONResponse:
    return JSONResponse(status_code=422, content={"detail": str(exc)})


@app.exception_handler(InvalidArchiveError)
def handle_invalid_archive(request: Request, exc: InvalidArchiveError) -> JSONResponse:
    return JSONResponse(status_code=422, content={"detail": str(exc)})


@app.exception_handler(BlockLibraryError)
def handle_block_library_error(request: Request, exc: BlockLibraryError) -> JSONResponse:
    return JSONResponse(status_code=400, content={"detail": str(exc)})


@app.exception_handler(ValueError)
def handle_value_error(request: Request, exc: ValueError) -> JSONResponse:
    # Un pack qui lève un ValueError (nom ambigu, device du mauvais kind...) veut dire une
    # entrée refusée, pas une panne serveur — BUG-062.
    return JSONResponse(status_code=400, content={"detail": str(exc)})


@app.get("/api/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


# Le frontend compilé (`npm run build`, SPA) : servi par ce même processus, après toutes les
# routes ci-dessus. Une URL qui n'est pas un fichier du build reçoit index.html, pour qu'un
# rechargement de /player/3 ou /p/… ouvre la page au lieu d'un 404. Absent (dev avec `npm run
# dev`, qui sert lui-même le frontend) : rien n'est monté.
FRONTEND_BUILD = Path(__file__).resolve().parent.parent / "frontend" / "build"

if FRONTEND_BUILD.is_dir():

    @app.get("/{path:path}", include_in_schema=False)
    def frontend(path: str) -> FileResponse:
        if path == "api" or path.startswith("api/"):
            raise HTTPException(status_code=404)
        file = (FRONTEND_BUILD / path).resolve()
        if file.is_file() and file.is_relative_to(FRONTEND_BUILD):
            return FileResponse(file)
        # no-cache : après une mise à jour, index.html doit pointer sur les nouveaux fichiers.
        return FileResponse(FRONTEND_BUILD / "index.html", headers={"Cache-Control": "no-cache"})
