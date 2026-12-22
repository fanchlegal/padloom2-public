"""Schéma d'un projet du simulateur, et sa migration depuis les fichiers du prototype.

Les noms de champs courts (`fx`, `gu`, `lv`…) sont ceux du prototype : les garder laisse le
moteur intact et relit tels quels les fichiers déjà exportés. Leur sens est dans
`engine/types.ts` et `docs/packs/simu.md`.

Versions :
- 1 : le prototype (un seul fichier HTML). Les variantes d'un tableau partagent son nom.
- 2 : chaque tableau a un identifiant stable `id`, et une variante pointe vers son tableau
  d'origine par `de`. Une variante non jouée est en brouillon (`br: true`) ; ce champ est
  facultatif, et `load` le remet d'aplomb à chaque lecture (une seule variante gardée par
  tableau) : les fichiers écrits avant lui s'ouvrent donc sans changer de version.
"""

from typing import Annotated, Any, Literal

from pydantic import BaseModel, ConfigDict, Field

VERSION = 2

Color = Annotated[str, Field(pattern=r"^#[0-9a-fA-F]{6}$")]
Percent = Annotated[float, Field(ge=0, le=100)]
Address = Annotated[int, Field(ge=1, le=512)]
Pose = Literal["debout", "robe", "fete", "assis", "prostre"]


class _Strict(BaseModel):
    # Un champ inconnu est refusé plutôt qu'ignoré : l'ignorer le perdrait au prochain
    # enregistrement, sans que personne ne le voie.
    model_config = ConfigDict(extra="forbid")


class Camera(_Strict):
    az: float
    el: float
    d: float
    ty: float


class Fixture(_Strict):
    id: int
    t: Literal["pc", "par", "dec", "led"]
    n: str
    x: float
    y: float
    z: float
    tx: float
    ty: float
    tz: float
    a: Annotated[float, Field(gt=0, lt=180)]
    g: str
    ad: Address
    rot: float
    net: Percent
    c: Annotated[list[Percent], Field(min_length=4, max_length=4)]
    # La fixture du projet que ce projecteur est (SIMU-05) ; `ad` n'en est alors que le reflet.
    # Nommé comme ailleurs pour que l'import d'un projet le réécrive (`DEEP_ID_FIELDS`).
    fixture_id: int | None = None


class Garland(_Strict):
    id: str
    n: str
    nb: Annotated[int, Field(ge=1)]
    x1: float
    y1: float
    z1: float
    x2: float
    y2: float
    z2: float
    fl: float
    # Ancienne case « ampoules RVB » : lue dans les anciens fichiers, plus écrite (SIMU-05b, toute
    # guirlande est en pixel R, V, B par ampoule).
    rgb: bool | None = None
    ad: Address  # reflet de l'adresse de sa fixture quand elle en a une, comme `Fixture.ad`
    c: list[Color]  # couleur de chaque ampoule quand le tableau n'en donne pas
    # La fixture du projet que cette guirlande est (SIMU-05b), rôles `red_1`, `green_1`…
    fixture_id: int | None = None


class Placement(_Strict):
    x: float
    y: float
    z: float
    r: float
    on: Literal[0, 1]
    p: Pose | None = None


class Item(_Strict):
    id: int
    t: Literal["perso", "table", "chaise", "cube", "rhino", "modele"]
    n: str
    c1: Color
    c2: Color | None = None
    s: float | None = None
    w: float | None = None
    h: float | None = None
    d: float | None = None
    # `modele` : le fichier importé (empreinte de son contenu, `store.save_model`), et de combien
    # de quarts de tour on l'a basculé pour le redresser (vers l'avant, sur le côté).
    m: Annotated[str, Field(pattern=r"^[0-9a-f]{64}$")] | None = None
    rx: Annotated[int, Field(ge=0, le=3)] | None = None
    rz: Annotated[int, Field(ge=0, le=3)] | None = None


class BulbLevels(_Strict):
    l: list[Percent]  # noqa: E741  (nom du prototype)
    c: list[Color] | None = None


class Cue(_Strict):
    id: str
    de: str | None = None
    br: Literal[True] | None = None  # brouillon : conservé, jamais joué
    scene_id: int | None = None  # la mémoire du projet que ce tableau gardé est (DEC-137)
    sm: Literal[True] | None = None  # sa mémoire a été supprimée dans padloom2 : pas recréée d'office
    n: str
    v: str
    txt: str = ""
    fd: Annotated[float, Field(ge=0)]
    ev: float = 0
    lv: dict[str, Percent]
    co: dict[str, Color]
    g: dict[str, BulbLevels]
    pl: dict[str, Placement]


class Project(_Strict):
    v: Literal[2]
    nom: str
    salle: str | None = None  # la dernière salle posée (SIMU-07), pour nommer ses images
    W: Annotated[float, Field(gt=0)]
    D: Annotated[float, Field(gt=0)]
    H: Annotated[float, Field(gt=0)]
    sol: Literal["bois", "noir", "gris"]
    fond: Literal["velours", "toile", "cyclo"]
    haze: Percent
    cam: Camera
    fx: list[Fixture]
    gu: list[Garland]
    it: list[Item]
    cues: Annotated[list[Cue], Field(min_length=1)]


class Room(_Strict):
    """Une fiche de salle (SIMU-07) : plateau, accroche de base et adresses. Rangée hors projet,
    elle ne pointe vers aucune fixture : `fixture_id` est retiré, les rôles DMX de chaque
    projecteur (par son `id`) sont gardés à part, pour un mode DMX réglé à la main."""

    nom: Annotated[str, Field(min_length=1)]
    W: Annotated[float, Field(gt=0)]
    D: Annotated[float, Field(gt=0)]
    H: Annotated[float, Field(gt=0)]
    sol: Literal["bois", "noir", "gris"]
    fond: Literal["velours", "toile", "cyclo"]
    fx: list[Fixture]
    # Absent d'une fiche d'avant SIMU-05b : le spectacle garde alors ses guirlandes.
    gu: list[Garland] | None = None
    roles: dict[str, dict[str, Annotated[int, Field(ge=0, le=511)]]] = {}


def load_room(doc: Any) -> dict:
    room = Room.model_validate(doc)
    for f in [*room.fx, *(room.gu or [])]:
        f.fixture_id = None
    return room.model_dump(exclude_none=True)


class SchemaVersionError(ValueError):
    """Le fichier annonce une version que ce simulateur ne sait pas lire."""


def _from_v1(doc: dict[str, Any]) -> dict[str, Any]:
    """Donne un identifiant à chaque tableau ; une variante (même nom qu'un tableau précédent)
    pointe vers le premier tableau de ce nom."""
    first: dict[str, str] = {}
    cues = []
    for index, cue in enumerate(doc.get("cues", []), start=1):
        cue = {**cue, "id": f"t{index}"}
        name = cue.get("n", "")
        cue["de"] = first.get(name)
        first.setdefault(name, cue["id"])
        cues.append(cue)
    return {**doc, "v": 2, "cues": cues}


_MIGRATIONS = {1: _from_v1}


def _one_kept(doc: dict[str, Any]) -> dict[str, Any]:
    """Une seule variante gardée par tableau (les tableaux reliés par `de`) : la première déjà
    gardée, sinon la première du groupe. Les autres passent en brouillon."""
    kept: dict[str, str] = {}
    for cue in doc["cues"]:
        if isinstance(cue, dict) and not cue.get("br"):
            kept.setdefault(cue.get("de") or cue.get("id"), cue.get("id"))
    cues = []
    for cue in doc["cues"]:
        if isinstance(cue, dict):
            group = cue.get("de") or cue.get("id")
            cue = {k: v for k, v in cue.items() if k != "br"}
            if kept.setdefault(group, cue.get("id")) != cue.get("id"):
                cue["br"] = True
        cues.append(cue)
    return {**doc, "cues": cues}


def load(doc: Any) -> Project:
    """Valide un document de projet, en le migrant d'abord s'il vient d'une version antérieure."""
    if not isinstance(doc, dict):
        raise SchemaVersionError("Un projet est un objet JSON.")
    version = doc.get("v")
    while version in _MIGRATIONS:
        doc = _MIGRATIONS[version](doc)
        version = doc["v"]
    if version != VERSION:
        raise SchemaVersionError(f"Version de projet inconnue : {version!r}.")
    if isinstance(doc.get("cues"), list):
        doc = _one_kept(doc)
    return Project.model_validate(doc)
