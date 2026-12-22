"""Les images et les vidéos importées : où elles sont, comment on les vérifie.

Elles vivent dans le sous-dossier `projection` du magasin de fichiers `files`. Ce nom n'est pas
libre : c'est le seul dont l'export et l'import d'un projet savent emporter le contenu et réécrire
les chemins (`services/archive_refs.py`), et l'import copie tout dans le premier magasin déclaré.
Un champ `ref` vers l'entité `files` porte donc un chemin relatif (`projection/affiche.jpg`) et
voyage comme un son. Le pack ne sait pas qui a déclaré ce magasin (DEC-167).

Une vidéo pèse vite un gigaoctet : elle n'est jamais en mémoire, ni à l'import ni à la lecture.
"""

import filecmp
import re
import secrets
import time
import unicodedata
from collections.abc import AsyncIterator
from pathlib import Path
from urllib.parse import quote

from starlette.concurrency import run_in_threadpool

import extensions

STORE = "files"
FOLDER = "projection"
IMAGE, VIDEO = "image", "video"
MAX_BYTES = 30 * 1024 * 1024
# La limite d'import d'un projet (`MAX_IMPORT_MB`) : au-delà, une vidéo ne pourrait pas voyager.
MAX_VIDEO_BYTES = 2000 * 1024 * 1024
_HEAD = 64
_STALE_PART = 24 * 3600

# Le conteneur « ftyp » sert aussi à des photos (HEIC, AVIF) et à du son (M4A).
_FTYP_NOT_VIDEO = {b"heic", b"heix", b"heim", b"heis", b"mif1", b"msf1", b"avif", b"avis", b"M4A ", b"M4B "}


class FileMissing(Exception):
    pass


class WrongType(Exception):
    pass


class FileTooLarge(Exception):
    pass


def file_type(head: bytes) -> tuple[str, str] | None:
    """`(extension, type MIME)` d'après les premiers octets, jamais d'après le nom. Un SVG peut
    contenir du script : il n'est pas reconnu, donc ni importé ni servi."""
    if head.startswith(b"\xff\xd8\xff"):
        return ".jpg", "image/jpeg"
    if head.startswith(b"\x89PNG\r\n\x1a\n"):
        return ".png", "image/png"
    if head.startswith((b"GIF87a", b"GIF89a")):
        return ".gif", "image/gif"
    if head[:4] == b"RIFF" and head[8:12] == b"WEBP":
        return ".webp", "image/webp"
    if head[4:8] == b"ftyp" and head[8:12] not in _FTYP_NOT_VIDEO:
        # Un .mov est servi comme un MP4, son proche parent : certains navigateurs refusent sinon
        # un fichier qu'ils savent lire.
        return (".mov" if head[8:12] == b"qt  " else ".mp4"), "video/mp4"
    if head.startswith(b"\x1a\x45\xdf\xa3") and b"webm" in head[:_HEAD]:  # pas un .mkv
        return ".webm", "video/webm"
    return None


def _media(kind: tuple[str, str]) -> str:
    return kind[1].split("/")[0]


def folder() -> Path:
    return extensions.file_stores()[STORE] / FOLDER


def _type_of(path: Path) -> tuple[str, str] | None:
    try:
        with path.open("rb") as handle:
            return file_type(handle.read(_HEAD))
    except OSError:
        return None


def find(file_id: str, media: str) -> tuple[Path, str]:
    """`(chemin, type MIME)` d'une image ou d'une vidéo de la bibliothèque. L'identifiant vient d'un
    bloc ou d'une adresse : rien d'autre qu'un nom directement dans le dossier n'est accepté."""
    name = file_id.removeprefix(f"{FOLDER}/")
    path = folder() / name
    inside = path.resolve().parent == folder().resolve()  # ni « .. », ni lien vers l'extérieur
    kind = _type_of(path) if inside and not name.startswith(".") else None
    if kind is None or _media(kind) != media:
        raise FileMissing(name)
    return path, kind[1]


def url(path: Path, media: str) -> str:
    # La date dans l'adresse : un fichier supprimé puis réimporté sous le même nom n'est pas
    # confondu avec celui que le navigateur a gardé.
    return f"/api/projection/{media}s/{quote(path.name)}?v={path.stat().st_mtime_ns}"


def _row(path: Path, media: str) -> dict:
    return {
        "id": f"{FOLDER}/{path.name}",
        "name": path.name,
        "media": media,
        "url": url(path, media),
        "size": path.stat().st_size,
    }


def list_files(media: str | None = None) -> list[dict]:
    if not folder().is_dir():
        return []
    rows = []
    for path in sorted(folder().iterdir(), key=lambda p: p.name.lower()):
        # Un nom en « . » : un import en cours, ou un fichier du système.
        kind = _type_of(path) if path.is_file() and not path.name.startswith(".") else None
        if kind and media in (None, _media(kind)):
            rows.append(_row(path, _media(kind)))
    return rows


def _safe_stem(filename: str, default: str) -> str:
    name = unicodedata.normalize("NFC", re.split(r"[\\/]", filename)[-1])
    stem = re.sub(r"[^\w\- ]+", "_", Path(name).stem).strip(" _")
    return stem[:80].strip() or default


def _new_part() -> Path:
    """Où écrire un fichier tant qu'il n'est pas entier : la bibliothèque ne montre jamais une moitié
    de fichier. Efface au passage ce qu'un arrêt brutal aurait laissé."""
    folder().mkdir(parents=True, exist_ok=True)
    for old in folder().glob(".*.part"):
        if time.time() - old.stat().st_mtime > _STALE_PART:
            old.unlink(missing_ok=True)
    return folder() / f".{secrets.token_hex(8)}.part"


def _place(part: Path, filename: str, media: str) -> dict:
    """Donne son nom à un fichier entier, sans jamais en écraser un autre. Le même fichier du même
    nom n'est pas rangé deux fois."""
    kind = _type_of(part)
    if kind is None or _media(kind) != media:
        raise WrongType
    stem, n = _safe_stem(filename, media), 1
    while True:
        dest = folder() / f"{stem}{'' if n == 1 else f'_{n}'}{kind[0]}"
        try:
            dest.open("xb").close()  # réserve le nom
        except FileExistsError:
            if dest.is_file() and filecmp.cmp(dest, part, shallow=False):
                return _row(dest, media)
            n += 1
            continue
        try:
            part.replace(dest)
        except OSError:
            dest.unlink(missing_ok=True)
            raise
        return _row(dest, media)


def save_image(filename: str, content: bytes) -> dict:
    if len(content) > MAX_BYTES:
        raise FileTooLarge
    kind = file_type(content[:_HEAD])
    if kind is None or _media(kind) != IMAGE:
        raise WrongType
    part = _new_part()
    try:
        part.write_bytes(content)
        return _place(part, filename, IMAGE)
    finally:
        part.unlink(missing_ok=True)


async def save_video(filename: str, chunks: AsyncIterator[bytes]) -> dict:
    """Range une vidéo au fil de son arrivée. Trop lourde, d'un autre type, envoi interrompu ou
    disque plein : il n'en reste rien. Le type est vérifié dès les premiers octets."""
    part, head, size = await run_in_threadpool(_new_part), b"", 0
    try:
        with part.open("xb") as handle:
            async for chunk in chunks:
                size += len(chunk)
                if size > MAX_VIDEO_BYTES:
                    raise FileTooLarge
                if len(head) < _HEAD:
                    head += chunk[: _HEAD - len(head)]
                    kind = file_type(head)
                    if len(head) == _HEAD and (kind is None or _media(kind) != VIDEO):
                        raise WrongType
                await run_in_threadpool(handle.write, chunk)
        return await run_in_threadpool(_place, part, filename, VIDEO)
    finally:
        part.unlink(missing_ok=True)


def delete(file_id: str, media: str) -> None:
    find(file_id, media)[0].unlink()
