"""De quoi écrire le projet « Exemples » en Python, et le ranger dans une archive de projet.

L'archive passe par l'import ordinaire (`services/project_import.py`) : ce pack n'écrit jamais
lui-même dans la base, et le projet installé est exactement ce qu'un utilisateur aurait pu importer.
"""

import io
import zipfile
from dataclasses import dataclass, field
from itertools import count
from pathlib import Path

from schemas.project_archive import (
    ArchiveDevice,
    ArchiveEntity,
    ArchiveProject,
    ArchiveView,
    ArchiveWidget,
    ProjectArchive,
)

_MEDIAS = Path(__file__).parent / "medias"
_COLUMN, _LINE = 300, 150  # écart entre deux blocs dans l'éditeur, en pixels


@dataclass
class Bloc:
    """Un bloc et ce qui le suit : `suite` donne, par sortie, les blocs qu'elle déclenche."""

    kind: str
    data: dict = field(default_factory=dict)
    suite: dict[str, list["Bloc"]] = field(default_factory=dict)


def flow(*blocs: Bloc, entrees: dict[str, list[Bloc]] | None = None) -> dict:
    """Le graphe d'un widget : tout ce que le Déclencheur lance, rangé de gauche à droite, puis ce que
    lance chaque point d'entrée nommé (`pl.call_local`)."""
    nodes = [{"id": "trigger", "type": "trigger", "position": {"x": 40, "y": 40}, "data": {}}]
    edges: list[dict] = []

    def place(bloc: Bloc, source: str, handle: str, depth: int, line: int) -> int:
        """Pose le bloc et sa suite à partir de `line` ; renvoie la première ligne libre dessous."""
        node = f"b{len(nodes)}"
        position = {"x": 40 + depth * _COLUMN, "y": 40 + line * _LINE}
        nodes.append({"id": node, "type": bloc.kind, "position": position, "data": bloc.data})
        edges.append({"id": f"e-{node}", "source": source, "target": node, "sourceHandle": handle})
        below = line
        for output, following in bloc.suite.items():
            for child in following:
                below = place(child, node, output, depth + 1, below)
        return max(below, line + 1)

    line = 0
    for bloc in blocs:
        line = place(bloc, "trigger", "default", 1, line)
    for name, following in (entrees or {}).items():
        entry = f"e{len(nodes)}"
        nodes.append({
            "id": entry, "type": "call_entry", "position": {"x": 40, "y": 40 + line * _LINE}, "data": {"name": name},
        })
        for bloc in following:
            line = place(bloc, entry, "default", 1, line)
    return {"nodes": nodes, "edges": edges}


@dataclass
class Vue:
    projet: "Projet"
    archive: ArchiveView

    @property
    def id(self) -> int:
        return self.archive.id

    @property
    def prochain_no(self) -> int:
        """Le numéro du prochain widget posé : certains blocs désignent une rangée par son premier numéro."""
        return len(self.archive.widgets) + 1

    def widget(
        self, kind: str, col: int, row: int, w: int = 1, h: int = 1, *blocs: Bloc,
        entrees: dict[str, list[Bloc]] | None = None, **style,
    ) -> ArchiveWidget:
        widget = ArchiveWidget(
            id=self.projet.new_id(),
            local_no=self.prochain_no,
            kind=kind,
            layout={"col": col, "row": row, "colspan": w, "rowspan": h},
            style=style,
            flow=flow(*blocs, entrees=entrees) if blocs else None,
        )
        self.archive.widgets.append(widget)
        return widget


class Projet:
    def __init__(self, name: str) -> None:
        self._ids = count(1)
        self.sounds: dict[str, bytes] = {}
        self.archive = ProjectArchive(exported_at="", project=ArchiveProject(name=name))

    def new_id(self) -> int:
        return next(self._ids)

    def device(self, name: str, kind: str, **config) -> int:
        device = ArchiveDevice(id=self.new_id(), name=name, kind=kind, config=config)
        self.archive.devices.append(device)
        return device.id

    def entity(self, kind: str, name: str, **data) -> int:
        entity = ArchiveEntity(id=self.new_id(), kind=kind, name=name, data=data)
        self.archive.entities.append(entity)
        return entity.id

    def sequence(self, name: str, pistes: dict[str, list[tuple[float, float, str, str, dict]]]) -> int:
        """Une timeline. Par piste, ses blocs : (début, durée, nom, bloc, réglages), en secondes."""
        tracks, blocks = [], []
        for piste, contenu in pistes.items():
            track = f"t{len(tracks) + 1}"
            tracks.append({"id": track, "name": piste, "muted": False, "color": None})
            for start, duration, nom, kind, config in contenu:
                blocks.append({
                    "id": f"b{len(blocks) + 1}", "track_id": track, "name": nom, "timing_mode": "absolute",
                    "start": start, "duration": duration, "relative_to": None, "relative_offset": 0,
                    "type": kind, "config": config,
                })
        return self.entity("sequence", name, tracks=tracks, blocks=blocks)

    def sound(self, name: str, content: bytes) -> str:
        self.sounds[name] = content
        self.archive.audio.append(name)
        return name

    def media(self, name: str) -> str:
        """Une image ou une vidéo du dossier `medias/`. L'archive range tous les fichiers ensemble, et
        le pack `projection` cherche les siens dans ce sous-dossier-là."""
        return self.sound(f"projection/{name}", (_MEDIAS / name).read_bytes())

    def vue(
        self, name: str, description: str, cols: int, rows: int, cell: int, script: str | None = None
    ) -> Vue:
        """`script` : joué par le serveur quand la vue s'ouvre (« script de démarrage »)."""
        view = ArchiveView(
            id=self.new_id(),
            name=name,
            description=description,
            canvas_config={"cols": cols, "rows": rows, "cell_size": cell, "gap": 10},
            init_script=script,
        )
        self.archive.views.append(view)
        return Vue(self, view)

    def zip(self) -> io.BytesIO:
        out = io.BytesIO()
        with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as zf:
            zf.writestr("project.json", self.archive.model_dump_json())
            for name, content in self.sounds.items():
                zf.writestr(f"audio/{name}", content)
        out.seek(0)
        return out
