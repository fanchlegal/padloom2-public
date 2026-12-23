"""Bibliothèque de fichiers audio : où ils sont, comment on les liste, les lit (forme d'onde,
métadonnées) et les importe. Séparé du moteur de lecture (`audio.py`) — cf. .dev/TASKS.md REFACTOR-01.

Les fichiers sont cherchés dans `AUDIO_FILES_DIR` (chemin relatif) ou tels quels (chemin absolu,
rétrocompatibilité). Un fichier peut aussi être importé depuis l'ordinateur de l'opérateur
(`save_uploaded_file`, via `POST /api/audio/files/upload`) — même principe que le picker "Depuis cet
ordinateur" de padloom v1, stockage à plat, jamais d'écrasement.
"""

import os
from pathlib import Path

from db import DATA_DIR

AUDIO_FILES_DIR = Path(os.environ.get("AUDIO_FILES_DIR") or DATA_DIR / "audio").resolve()
_PLAYABLE = {".mp3", ".wav", ".ogg", ".flac", ".aiff", ".aif"}
# Ce que montre le navigateur de fichiers. libsndfile ne lit pas le M4A : refusé à l'import, mais un
# fichier déjà là reste visible, sinon on ne pourrait ni le voir ni le supprimer.
_AUDIO_EXTENSIONS = _PLAYABLE | {".m4a"}
_MAX_UPLOAD_BYTES = int(os.environ.get("MAX_AUDIO_UPLOAD_MB", "200")) * 1024 * 1024


class InvalidAudioPathError(Exception):
    pass


def resolve_audio_path(file_path: str) -> str:
    """Un chemin absolu est utilisé tel quel (rétrocompatibilité avec les configs
    saisies à la main) ; un chemin relatif est résolu depuis `AUDIO_FILES_DIR`
    (sélectionné via le browser de fichiers)."""
    path = Path(file_path)
    if path.is_absolute():
        return str(path)
    return str((AUDIO_FILES_DIR / path).resolve())


def list_files(relative_dir: str = "") -> dict:
    AUDIO_FILES_DIR.mkdir(parents=True, exist_ok=True)
    target = (AUDIO_FILES_DIR / relative_dir).resolve()
    if not target.is_relative_to(AUDIO_FILES_DIR) or not target.is_dir():
        raise InvalidAudioPathError(relative_dir)

    entries = []
    for entry in sorted(target.iterdir(), key=lambda p: (not p.is_dir(), p.name.lower())):
        if entry.is_dir():
            entries.append({"name": entry.name, "path": str(entry.relative_to(AUDIO_FILES_DIR)), "is_dir": True})
        elif entry.suffix.lower() in _AUDIO_EXTENSIONS:
            entries.append({"name": entry.name, "path": str(entry.relative_to(AUDIO_FILES_DIR)), "is_dir": False})

    def _normalize(p: Path) -> str:
        rel = str(p.relative_to(AUDIO_FILES_DIR))
        return "" if rel == "." else rel

    return {
        "base": str(AUDIO_FILES_DIR),
        "current": _normalize(target),
        "parent": None if target == AUDIO_FILES_DIR else _normalize(target.parent),
        "entries": entries,
    }


def compute_waveform(file_path: str, bars: int = 80) -> list[float]:
    """Amplitude max par tranche, normalisée 0-1 sur `bars` colonnes — repris de
    padloom v1 (`GET /api/waveform`), pour l'affichage du widget AudioPlayer.
    Bloquant (lit tout le fichier) : à appeler via `asyncio.to_thread` côté
    routeur, jamais directement dans une coroutine."""
    import numpy as np
    import soundfile as sf

    resolved = resolve_audio_path(file_path)
    if not Path(resolved).exists():
        raise FileNotFoundError(file_path)

    data, _ = sf.read(resolved)
    mono = np.abs(data).mean(axis=1) if data.ndim > 1 else np.abs(data)
    n = len(mono)
    chunk = max(1, n // bars)
    result = [float(mono[i * chunk : (i + 1) * chunk].max()) if n else 0.0 for i in range(bars)]
    peak = max(result) or 1.0
    return [round(v / peak, 4) for v in result]


def read_metadata(file_path: str) -> dict:
    """Tags (titre/artiste/album/…) + infos techniques — repris de padloom v1
    (`GET /api/audio/metadata`, mutagen). Best-effort : une lib qui échoue sur
    un format ne doit jamais faire planter l'autre. Bloquant, cf. `compute_waveform`."""
    path = Path(resolve_audio_path(file_path))
    if not path.exists():
        raise FileNotFoundError(file_path)

    meta: dict = {"filename": path.name}

    try:
        import soundfile as sf

        info = sf.info(str(path))
        meta["duration"] = round(info.duration, 3)
        meta["samplerate"] = info.samplerate
        meta["channels"] = info.channels
    except Exception:
        pass

    try:
        from mutagen import File as MutagenFile

        mfile = MutagenFile(str(path), easy=True)
        if mfile is not None:
            if "duration" not in meta and mfile.info:
                meta["duration"] = round(mfile.info.length, 3)

            def _first(tag: str) -> str | None:
                values = mfile.tags.get(tag) if mfile.tags else None
                return str(values[0]) if values else None

            meta["title"] = _first("title")
            meta["artist"] = _first("artist")
            meta["album"] = _first("album")
    except Exception:
        pass

    return meta


class UnsupportedAudioFileError(Exception):
    pass


class UnreadableAudioFileError(Exception):
    pass


class AudioFileTooLargeError(Exception):
    pass


def _resolve_dir(relative_dir: str) -> Path:
    target = (AUDIO_FILES_DIR / relative_dir).resolve()
    if not target.is_relative_to(AUDIO_FILES_DIR):
        raise InvalidAudioPathError(relative_dir)
    return target


def create_folder(relative_dir: str, name: str) -> str:
    """Crée le sous-dossier `name` dans `relative_dir` ; renvoie son chemin relatif."""
    if not name.strip() or Path(name).name != name or name in (".", ".."):
        raise InvalidAudioPathError(name)
    dest = _resolve_dir(relative_dir) / name.strip()
    dest.mkdir(parents=True, exist_ok=True)
    return str(dest.relative_to(AUDIO_FILES_DIR))


class AudioPathExistsError(Exception):
    pass


class AudioFolderNotEmptyError(Exception):
    pass


def move_entry(relative_path: str, dest_dir: str, new_name: str | None = None) -> str:
    """Renomme et/ou déplace un fichier ou dossier vers `dest_dir` ; renvoie son nouveau chemin
    relatif. Jamais d'écrasement. Un fichier garde une extension audio (sinon il disparaîtrait
    du browser)."""
    src = _resolve_dir(relative_path)
    folder = _resolve_dir(dest_dir)
    if src == AUDIO_FILES_DIR or not src.exists() or not folder.is_dir():
        raise InvalidAudioPathError(relative_path)
    name = (new_name or src.name).strip()
    if not name or Path(name).name != name or name in (".", ".."):
        raise InvalidAudioPathError(name)
    if src.is_file() and Path(name).suffix.lower() not in _AUDIO_EXTENSIONS:
        raise UnsupportedAudioFileError(Path(name).suffix.lower())
    if folder == src or folder.is_relative_to(src):
        raise InvalidAudioPathError(dest_dir)
    dest = folder / name
    if dest == src:
        return str(src.relative_to(AUDIO_FILES_DIR))
    if dest.exists():
        raise AudioPathExistsError(name)
    src.rename(dest)
    return str(dest.relative_to(AUDIO_FILES_DIR))


def delete_entry(relative_path: str) -> None:
    """Supprime un fichier, ou un dossier vide (jamais de suppression récursive)."""
    target = _resolve_dir(relative_path)
    if target == AUDIO_FILES_DIR or not target.exists():
        raise InvalidAudioPathError(relative_path)
    if target.is_dir():
        if any(target.iterdir()):
            raise AudioFolderNotEmptyError(relative_path)
        target.rmdir()
    else:
        target.unlink()


def is_readable(file_path: str) -> bool:
    """Le moteur saura-t-il ouvrir ce fichier ? Seul le contenu le dit : un M4A renommé en `.mp3` ne se lit
    pas mieux."""
    import soundfile as sf

    try:
        sf.info(resolve_audio_path(file_path))
    except Exception:
        return False
    return True


def save_uploaded_file(filename: str, content: bytes, relative_dir: str = "") -> str:
    """Sauvegarde un fichier importé depuis l'ordinateur de l'opérateur ("Depuis
    cet ordinateur", même principe que padloom v1) — dans `relative_dir` (racine de
    `AUDIO_FILES_DIR` par défaut), jamais d'écrasement : renommage `_1`/`_2`/... en cas de
    collision de nom (comme `server/main.py::upload_file` de padloom)."""
    suffix = Path(filename).suffix.lower()
    if suffix not in _PLAYABLE:
        raise UnsupportedAudioFileError(suffix)
    if len(content) > _MAX_UPLOAD_BYTES:
        raise AudioFileTooLargeError(len(content))

    AUDIO_FILES_DIR.mkdir(parents=True, exist_ok=True)
    folder = _resolve_dir(relative_dir)
    if not folder.is_dir():
        raise InvalidAudioPathError(relative_dir)
    safe_name = Path(filename).name.replace(" ", "_")
    stem, suffix = Path(safe_name).stem, Path(safe_name).suffix
    dest = folder / safe_name
    counter = 1
    while dest.exists():
        dest = folder / f"{stem}_{counter}{suffix}"
        counter += 1
    dest.write_bytes(content)
    if not is_readable(str(dest)):
        dest.unlink()
        raise UnreadableAudioFileError(filename)
    return str(dest.relative_to(AUDIO_FILES_DIR))
