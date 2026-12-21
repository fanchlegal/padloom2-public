import asyncio
from pathlib import Path

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from sqlmodel import Session

from db import get_session
from packs.audio import engine as audio
from packs.audio import files as audio_files
from schemas.audio import AudioDeviceOut, AudioFileEntry, AudioFilesListing, AudioSeekRequest, OutputDeviceState
from packs.audio import channels as audio_service

router = APIRouter(prefix="/api/audio", tags=["audio"])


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


@router.get("/output-devices", response_model=list[AudioDeviceOut])
def list_output_devices() -> list[dict]:
    return audio.list_output_devices()


@router.get("/output-device", response_model=OutputDeviceState)
def get_output_device() -> OutputDeviceState:
    return OutputDeviceState(device=audio.get_output_device())


@router.put("/output-device", response_model=OutputDeviceState)
def set_output_device(data: OutputDeviceState) -> OutputDeviceState:
    audio.set_output_device(data.device)
    return OutputDeviceState(device=audio.get_output_device())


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
    try:
        name = audio.save_uploaded_file(file.filename or "fichier", content, dir)
    except audio.UnsupportedAudioFileError as exc:
        raise HTTPException(status_code=415, detail=f"Extension non supportée : {exc}")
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


@router.post("/files/move", response_model=AudioFileEntry)
def move_file(path: str = Form(...), dir: str = Form(""), name: str | None = Form(None)) -> dict:
    """Renomme (`name`) et/ou déplace (`dir`) un fichier ou dossier."""
    try:
        new_path = audio.move_entry(path, dir, name)
    except audio.InvalidAudioPathError:
        raise HTTPException(status_code=400, detail="Chemin ou nom invalide")
    except audio.UnsupportedAudioFileError as exc:
        raise HTTPException(status_code=415, detail=f"Extension non supportée : {exc}")
    except audio.AudioPathExistsError:
        raise HTTPException(status_code=409, detail="Un élément porte déjà ce nom à cet endroit")
    return {"name": Path(new_path).name, "path": new_path, "is_dir": (audio_files.AUDIO_FILES_DIR / new_path).is_dir()}


@router.delete("/files", status_code=204)
def delete_file(path: str) -> None:
    try:
        audio.delete_entry(path)
    except audio.InvalidAudioPathError:
        raise HTTPException(status_code=400, detail="Chemin invalide")
    except audio.AudioFolderNotEmptyError:
        raise HTTPException(status_code=409, detail="Le dossier n'est pas vide")
