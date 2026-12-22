"""Routes du simulateur : projet d'exemple, import, et le spectacle de chaque projet padloom2
(état courant, versions, rendus). La logique est dans `store.py` ; ici, seulement la
traduction en HTTP."""

from typing import Any

from fastapi import APIRouter, Body, Depends, HTTPException, Request, Response, WebSocket
from pydantic import BaseModel, ValidationError
from sqlmodel import Session

from db import get_session

from . import live, schema, store

router = APIRouter(prefix="/api/simu", tags=["simu"])


def _invalid(exc: Exception) -> HTTPException:
    if isinstance(exc, ValidationError):
        first = exc.errors()[0]
        where = ".".join(str(p) for p in first["loc"])
        return HTTPException(status_code=422, detail=f"Projet invalide ({where}) : {first['msg']}")
    if isinstance(exc, store.NotFound):
        return HTTPException(status_code=404, detail=f"Introuvable : {exc}")
    return HTTPException(status_code=422, detail=str(exc))


def _call(fn, *args):
    try:
        return fn(*args)
    except (ValidationError, schema.SchemaVersionError, store.StoreError) as exc:
        raise _invalid(exc)


@router.post("/import")
def import_project(doc: Any = Body(...)) -> dict:
    return _call(lambda d: schema.load(d).model_dump(exclude_none=True), doc)


@router.get("/exemple")
def example() -> dict:
    return _call(lambda d: schema.load(d).model_dump(exclude_none=True), store.example())


@router.get("/projets/{project_id}")
def read_show(project_id: int, session: Session = Depends(get_session)) -> dict:
    return _call(store.read_show, session, project_id)


@router.put("/projets/{project_id}")
def save_show(project_id: int, doc: Any = Body(...), session: Session = Depends(get_session)) -> dict:
    return {"enregistre": _call(store.save_show, session, project_id, doc)}


@router.get("/projets/{project_id}/versions")
def list_versions(project_id: int, session: Session = Depends(get_session)) -> list[dict]:
    return _call(store.list_versions, session, project_id)


class NewVersion(BaseModel):
    nom: str = ""


@router.post("/projets/{project_id}/versions", status_code=201)
def create_version(project_id: int, body: NewVersion, session: Session = Depends(get_session)) -> dict:
    return {"id": _call(store.create_version, session, project_id, body.nom)}


@router.patch("/projets/{project_id}/versions/{vid}")
def rename_version(project_id: int, vid: str, body: NewVersion, session: Session = Depends(get_session)) -> dict:
    return {"id": vid, "nom": _call(store.rename_version, session, project_id, vid, body.nom)}


@router.post("/projets/{project_id}/versions/{vid}/restaurer")
def restore_version(project_id: int, vid: str, session: Session = Depends(get_session)) -> dict:
    return _call(store.restore_version, session, project_id, vid)


@router.post("/projets/{project_id}/rendus", status_code=201)
async def save_render(
    project_id: int, nom: str, request: Request, tableau: str | None = None, session: Session = Depends(get_session)
) -> dict:
    """Corps : les octets de l'image ou du PDF ; `nom` : le nom de fichier voulu ; `tableau` :
    l'identifiant du tableau dont c'est l'image de référence."""
    return _call(store.save_render, session, project_id, nom, await request.body(), tableau)


@router.get("/projets/{project_id}/references")
def references(project_id: int, session: Session = Depends(get_session)) -> dict[str, str]:
    """`{id du tableau: fichier}` : l'image de référence de chaque tableau qui en a une."""
    return _call(store.references, session, project_id)


@router.get("/projets/{project_id}/rendus/{fichier}")
def get_render(project_id: int, fichier: str, session: Session = Depends(get_session)) -> Response:
    data, media = _call(store.read_render, session, project_id, fichier)
    return Response(data, media_type=media)


@router.post("/projets/{project_id}/modeles", status_code=201)
async def save_model(project_id: int, nom: str, request: Request, session: Session = Depends(get_session)) -> dict:
    """Corps : les octets du `.glb` ; `nom` : le nom affiché. Rend l'empreinte qui le désigne."""
    return {"hash": _call(store.save_model, session, project_id, nom, await request.body())}


@router.get("/projets/{project_id}/modeles/{empreinte}")
def get_model(project_id: int, empreinte: str, session: Session = Depends(get_session)) -> Response:
    data = _call(store.read_model, session, project_id, empreinte)
    # L'adresse nomme le contenu : il ne changera jamais.
    headers = {"Cache-Control": "private, max-age=31536000, immutable"}
    return Response(data, media_type="model/gltf-binary", headers=headers)


# Sous `/ws` et pas `/api` : c'est là que le serveur de dev relaie les WebSocket.
live_router = APIRouter(tags=["simu"])


@live_router.websocket("/ws/simu")
async def direct(ws: WebSocket) -> None:
    await live.serve(ws)
