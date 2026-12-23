"""Pack Projection : ce que voit le public sur un vidéoprojecteur.

`screen.py` tient ce qui est à l'écran et le pousse à la page `/p/projection/ecran` ;
`files.py` range les images et les vidéos importées ; `launch.py` est la part commune des trois
blocs vidéo ; `surtitles.py` tient les surtitres et la place dans chaque liste ; `router.py` ne fait
que traduire en HTTP. N'importe aucun autre pack.
"""

import db
import entities as entity_registry
import extensions

from . import files, router, screen, surtitles


def _list_files(_session, _project_id) -> list[dict]:
    # Type d'entité « virtuel » : l'id EST le chemin du fichier dans le magasin (cf. files.STORE).
    # `media` : chaque bloc filtre dessus, pour ne proposer que des images ou que des vidéos.
    return [{"id": f["id"], "name": f["name"], "media": f["media"]} for f in files.list_files()]


async def _panic(_session) -> None:
    screen.show(None)
    surtitles.clear()


def _file_moving(path, refusals: list[str]) -> None:
    """Le pack Son montre aussi notre dossier dans son navigateur de fichiers. Sous un autre nom, plus
    aucune image ni vidéo ne serait trouvée."""
    if files.folder().is_dir() and path.exists() and path.samefile(files.folder()):
        refusals.append("Ce dossier contient les images et les vidéos de projection : il garde son nom et sa place")


def setup(app) -> None:
    # Le magasin commun de fichiers : celui déjà déclaré s'il y en a un, sinon le nôtre.
    if files.STORE not in extensions.file_stores():
        extensions.register_file_store(files.STORE, lambda: db.DATA_DIR / files.STORE)
    entity_registry.register(files.STORE, _list_files, label="Images et vidéos de projection", scoped=False)
    entity_registry.register(
        surtitles.KIND, surtitles.list_names, surtitles.validate,
        label="Surtitres", fields=surtitles.FIELDS, editable=True, page="/p/surtitres",
    )
    extensions.on("panic", _panic)
    extensions.on("file_moving", _file_moving)
    if app is not None:
        app.include_router(router.router)
        app.include_router(router.live_router)
