from urllib.parse import unquote, urlsplit

from fastapi import APIRouter, Depends, File, HTTPException, Request, UploadFile, WebSocket
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field
from sqlmodel import Session
from starlette.requests import ClientDisconnect

from db import get_session

from . import files, screen, surtitles, usages

router = APIRouter(prefix="/api/projection", tags=["projection"])
live_router = APIRouter()  # /ws/projection, hors du préfixe /api comme le canal des Players


class FileOut(BaseModel):
    id: str
    name: str
    url: str
    size: int


class FileUsage(BaseModel):
    blocks: int  # tous projets, modèles et versions de vue compris
    places: list[str]
    scripts: list[str]


class ScreenOut(BaseModel):
    etat: str
    son: bool
    camera: str | None
    reglage: bool


class TextIn(BaseModel):
    texte: str = Field(max_length=surtitles.MAX_TEXT)


class ScreensOut(BaseModel):
    projete: str | None
    ecrans: list[ScreenOut]


def _serve(name: str, media: str, missing: str) -> FileResponse:
    try:
        path, media_type = files.find(name, media)
    except files.FileMissing:
        raise HTTPException(status_code=404, detail=missing)
    # `FileResponse` lit par morceaux et répond aux requêtes `Range`.
    return FileResponse(
        path,
        media_type=media_type,
        # Le contenu d'une adresse ne change pas (elle porte la date du fichier).
        headers={"X-Content-Type-Options": "nosniff", "Cache-Control": "max-age=31536000, immutable"},
    )


def _delete(name: str, media: str, missing: str) -> None:
    try:
        files.delete(name, media)
    except files.FileMissing:
        raise HTTPException(status_code=404, detail=missing)


@router.get("/usage", response_model=FileUsage)
def file_usage(name: str, session: Session = Depends(get_session)) -> dict:
    """Ce qui projette cette image ou cette vidéo."""
    return usages.find(session, name)


@router.get("/images", response_model=list[FileOut])
def list_images() -> list[dict]:
    return files.list_files(files.IMAGE)


@router.post("/images", response_model=FileOut, status_code=201)
def upload_image(file: UploadFile = File(...)) -> dict:
    try:
        # Un octet de plus que la limite suffit à la voir dépassée.
        return files.save_image(file.filename or "image", file.file.read(files.MAX_BYTES + 1))
    except files.FileTooLarge:
        raise HTTPException(status_code=413, detail=f"Image trop lourde : {files.MAX_BYTES // 1024 // 1024} Mo au plus")
    except files.WrongType:
        raise HTTPException(status_code=415, detail="Ce fichier n'est pas une image JPEG, PNG, WebP ou GIF")


@router.get("/images/{name}")
def read_image(name: str) -> FileResponse:
    return _serve(name, files.IMAGE, "Image introuvable")


@router.delete("/images/{name}", status_code=204)
def delete_image(name: str) -> None:
    _delete(name, files.IMAGE, "Image introuvable")


@router.get("/videos", response_model=list[FileOut])
def list_videos() -> list[dict]:
    return files.list_files(files.VIDEO)


@router.post("/videos", response_model=FileOut, status_code=201)
async def upload_video(request: Request, name: str = "video") -> dict:
    """Le corps de la requête est le fichier lui-même : un formulaire serait d'abord écrit en entier
    dans un dossier temporaire, avant qu'on puisse en refuser le premier octet."""
    too_large = HTTPException(
        status_code=413, detail=f"Vidéo trop lourde : {files.MAX_VIDEO_BYTES // 1024 // 1024} Mo au plus"
    )
    declared = request.headers.get("content-length", "")
    if declared.isdigit() and int(declared) > files.MAX_VIDEO_BYTES:
        raise too_large
    try:
        return await files.save_video(name, request.stream())
    except files.FileTooLarge:
        raise too_large
    except files.WrongType:
        raise HTTPException(status_code=415, detail="Ce fichier n'est pas une vidéo MP4, WebM ou MOV")
    except ClientDisconnect:  # onglet fermé, câble débranché : plus personne à qui répondre
        raise HTTPException(status_code=400, detail="Envoi interrompu")
    except OSError as exc:
        raise HTTPException(status_code=507, detail=f"Vidéo non enregistrée : {exc.strerror or exc}")


@router.get("/videos/{name}")
def read_video(name: str) -> FileResponse:
    return _serve(name, files.VIDEO, "Vidéo introuvable")


@router.delete("/videos/{name}", status_code=204)
def delete_video(name: str) -> None:
    _delete(name, files.VIDEO, "Vidéo introuvable")


@router.post("/surtitres/decoupe", response_model=list[str])
def split_surtitles(body: TextIn) -> list[str]:
    """Ce qu'un texte donnerait, sans rien enregistrer : la page de saisie en tire ses numéros."""
    return surtitles.split(body.texte)


@router.get("/ecrans", response_model=ScreensOut)
def screens() -> dict:
    asked = screen.asked()
    return {"projete": asked and unquote(urlsplit(asked).path.split("/")[-1]), "ecrans": screen.reports()}


@live_router.websocket("/ws/projection")
async def live(ws: WebSocket, session: Session = Depends(get_session)) -> None:
    await screen.serve(
        ws,
        lambda: {**screen.state(), "surtitre": surtitles.on_screen(session)},
        lambda report: surtitles.recall(session, report.get("surtitre")),
    )


@live_router.websocket("/ws/projection/surtitres")
async def live_booth(ws: WebSocket, vue: int | None = None, session: Session = Depends(get_session)) -> None:
    await screen.serve(ws, lambda: surtitles.booth(session, vue))
