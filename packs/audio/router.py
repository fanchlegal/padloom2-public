import asyncio
from pathlib import Path

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from pydantic import BaseModel
from sqlmodel import Session

import extensions
from db import get_session
from packs.audio import corrections, engine as audio, loudness, sortie, usages
from packs.audio import files as audio_files
from schemas.audio import AudioDeviceOut, AudioFileEntry, AudioFilesListing, AudioSeekRequest, OutputDeviceState
from packs.audio import channels as audio_service

router = APIRouter(prefix="/api/audio", tags=["audio"])

_CONVERT = "Convertis-le en WAV, FLAC ou MP3 avec un logiciel de son, puis importe le résultat"


@router.get("/waveform")
async def get_waveform(file: str, bars: int = 80) -> dict:
    """Pour le widget AudioPlayer — cf. WIDGET-AUDIOPLAYER-01, repris de padloom v1."""
    try:
        bars_values = await asyncio.to_thread(audio.compute_waveform, file, bars)
    except FileNotFoundError:
        raise HTTPException(status_code=404, detail="Fichier introuvable")
    except Exception as exc:
        raise HTTPException(status_code=422, detail=str(exc))
    return {"bars": bars_values}


@router.get("/metadata")
async def get_metadata(file: str) -> dict:
    """Pour le widget AudioPlayer — cf. WIDGET-AUDIOPLAYER-01, repris de padloom v1."""
    try:
        return await asyncio.to_thread(audio.read_metadata, file)
    except FileNotFoundError:
        raise HTTPException(status_code=404, detail="Fichier introuvable")


class OutputState(OutputDeviceState):  # `device` nul : la sortie par défaut du système
    missing: str | None  # la sortie choisie, si elle n'est pas là : le son sort par celle par défaut


@router.get("/output-devices", response_model=list[AudioDeviceOut])
def list_output_devices() -> list[dict]:
    return sortie.devices()


@router.get("/output-device", response_model=OutputState)
def get_output_device() -> dict:
    return {"device": sortie.index(), "missing": sortie.missing()}


@router.put("/output-device", response_model=OutputState)
def set_output_device(data: OutputDeviceState) -> dict:
    try:
        sortie.choose(data.device)
    except OSError as exc:
        detail = f"Sortie changée, mais pas enregistrée : elle sera à choisir de nouveau après un redémarrage ({exc})"
        raise HTTPException(status_code=507, detail=detail)
    return get_output_device()


@router.get("/channels", response_model=list[str])
def list_channels(session: Session = Depends(get_session)) -> list[str]:
    return audio_service.list_channels(session)


@router.get("/files", response_model=AudioFilesListing)
def list_files(dir: str = "") -> dict:
    try:
        return audio.list_files(dir)
    except audio.InvalidAudioPathError:
        raise HTTPException(status_code=400, detail="Chemin invalide")


@router.post("/seek")
def seek(data: AudioSeekRequest) -> dict:
    """Pour le widget AudioPlayer (clic/drag sur la forme d'onde) — même mécanisme
    de "canal" que les blocs `audio_output`/`audio_stop`/`audio_toggle`, pas une
    action passant par un BlockFlow (rien à déclencher, juste une position à
    changer sur une lecture déjà en cours) — même précédent que le MIDI Learn."""
    audio.seek(data.channel, data.seconds)
    return {"status": "ok"}


@router.post("/files/upload", response_model=AudioFileEntry, status_code=201)
async def upload_file(file: UploadFile = File(...), dir: str = Form("")) -> dict:
    content = await file.read()
    given = file.filename or "fichier"
    try:
        name = audio.save_uploaded_file(given, content, dir)
    except audio.UnsupportedAudioFileError as exc:
        kind = str(exc).removeprefix(".").upper() or "sans extension"
        raise HTTPException(status_code=415, detail=f"« {given} » : format non pris en charge ({kind}). {_CONVERT}")
    except audio.UnreadableAudioFileError:
        reason = "fichier abîmé, ou d'un autre format que ce que dit son nom"
        raise HTTPException(status_code=415, detail=f"« {given} » ne se lit pas : {reason}. {_CONVERT}")
    except audio.AudioFileTooLargeError:
        raise HTTPException(status_code=413, detail="Fichier trop volumineux")
    except audio.InvalidAudioPathError:
        raise HTTPException(status_code=400, detail="Chemin invalide")
    return {"name": Path(name).name, "path": name, "is_dir": False}


@router.post("/files/folder", response_model=AudioFileEntry, status_code=201)
def create_folder(dir: str = Form(""), name: str = Form(...)) -> dict:
    try:
        path = audio.create_folder(dir, name)
    except audio.InvalidAudioPathError:
        raise HTTPException(status_code=400, detail="Nom ou chemin invalide")
    return {"name": Path(path).name, "path": path, "is_dir": True}


class FileUsage(BaseModel):
    blocks: int  # tous projets, modèles et versions de vue compris
    places: list[str]
    scripts: list[str]  # où un script écrit ce nom : à changer à la main


class MovedFile(AudioFileEntry):
    usage: FileUsage  # les blocs réécrits, et les scripts qui ne l'ont pas été


def _inside(path: str) -> Path:
    target = (audio_files.AUDIO_FILES_DIR / path).resolve()
    if target == audio_files.AUDIO_FILES_DIR or not target.is_relative_to(audio_files.AUDIO_FILES_DIR):
        raise HTTPException(status_code=400, detail="Chemin invalide")
    return target


@router.get("/files/usage", response_model=FileUsage)
def file_usage(path: str, session: Session = Depends(get_session)) -> dict:
    """Ce qui joue ce fichier, ou ceux de ce dossier : à montrer avant de le supprimer."""
    return usages.find(session, _inside(path))


@router.post("/files/move", response_model=MovedFile)
def move_file(
    path: str = Form(...),
    dir: str = Form(""),
    name: str | None = Form(None),
    session: Session = Depends(get_session),
) -> dict:
    """Renomme (`name`) et/ou déplace (`dir`) un fichier ou dossier. Les blocs qui le jouent suivent."""
    old = _inside(path)
    # Un autre pack range peut-être ses fichiers là, à un nom qui ne doit pas changer : il le dit.
    refusals: list[str] = []
    extensions.emit("file_moving", old, refusals)
    if refusals:
        raise HTTPException(status_code=409, detail=refusals[0])
    try:
        new_path = audio.move_entry(path, dir, name)
    except audio.InvalidAudioPathError:
        raise HTTPException(status_code=400, detail="Chemin ou nom invalide")
    except audio.UnsupportedAudioFileError as exc:
        raise HTTPException(status_code=415, detail=f"Extension non supportée : {exc}")
    except audio.AudioPathExistsError:
        raise HTTPException(status_code=409, detail="Un élément porte déjà ce nom à cet endroit")
    new = audio_files.AUDIO_FILES_DIR / new_path
    try:
        usage = usages.follow(session, old, new) if new != old else {"blocks": 0, "places": [], "scripts": []}
        session.commit()
    except Exception:
        # Tout ou rien : le fichier reprend son nom, celui que les blocs ont gardé.
        session.rollback()
        new.rename(old)
        raise
    return {"name": new.name, "path": new_path, "is_dir": new.is_dir(), "usage": usage}


@router.delete("/files", status_code=204)
def delete_file(path: str) -> None:
    try:
        audio.delete_entry(path)
    except audio.InvalidAudioPathError:
        raise HTTPException(status_code=400, detail="Chemin invalide")
    except audio.AudioFolderNotEmptyError:
        raise HTTPException(status_code=409, detail="Le dossier n'est pas vide")


class SoundLevel(BaseModel):
    file: str
    state: str  # measured, pending, silent, missing, unreadable, unused
    sound: str | None
    lufs: float | None
    proposal: float
    gain: float | None
    here: bool


class SoundLevels(BaseModel):
    target: float
    sounds: list[SoundLevel]


class AcceptLevels(BaseModel):
    project_id: int
    files: list[str]


class RemoveLevels(BaseModel):
    project_id: int
    sounds: list[str]


@router.get("/levels", response_model=SoundLevels)
def list_levels(project_id: int, session: Session = Depends(get_session)) -> dict:
    """Répond tout de suite : ce qui n'est pas encore mesuré l'est en arrière-plan (`pending`)."""
    return {"target": loudness.TARGET_LUFS, "sounds": corrections.levels(session, project_id)}


@router.post("/levels/accept", response_model=SoundLevels)
def accept_levels(data: AcceptLevels, session: Session = Depends(get_session)) -> dict:
    corrections.accept(session, data.project_id, data.files)
    return list_levels(data.project_id, session)


@router.post("/levels/remove", response_model=SoundLevels)
def remove_levels(data: RemoveLevels, session: Session = Depends(get_session)) -> dict:
    corrections.remove(session, data.sounds)
    return list_levels(data.project_id, session)
