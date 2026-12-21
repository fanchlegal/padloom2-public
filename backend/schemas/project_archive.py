from typing import Literal

from pydantic import BaseModel, Field

FORMAT = "padloom2-project"
# 2 : les listes typées fixtures/scenes/sequences deviennent une liste générique `entities`,
# et `widget.midi_binding` devient `widget.bindings` (R3). Une archive v1 n'est plus lisible —
# casse assumée, cf. .dev/DECISIONS.md DEC-77.
FORMAT_VERSION = 2


class ArchiveDevice(BaseModel):
    id: int
    name: str
    kind: str
    config: dict = Field(default_factory=dict)


class ArchiveEntity(BaseModel):
    """N'importe quel objet nommé d'un projet : projecteur, mémoire, séquence, ou ce qu'un pack
    déclarera. L'archive n'a plus une liste par sorte — elle en a une seule."""

    id: int
    kind: str
    name: str
    data: dict = Field(default_factory=dict)


class ArchiveBinding(BaseModel):
    kind: str
    config: dict = Field(default_factory=dict)


class ArchiveWidget(BaseModel):
    id: int
    local_no: int = 0
    kind: str
    layout: dict = Field(default_factory=dict)
    style: dict = Field(default_factory=dict)
    bindings: list[ArchiveBinding] = Field(default_factory=list)
    flow: dict | None = None  # graph_data du BlockFlow


class ArchiveView(BaseModel):
    id: int
    name: str
    description: str | None = None
    canvas_mode: str = "grid"
    canvas_config: dict = Field(default_factory=dict)
    init_script: str | None = None
    widgets: list[ArchiveWidget] = Field(default_factory=list)


class ArchiveBlock(BaseModel):
    """Bloc perso utilisé par le projet (fichier Python de la bibliothèque, code à installer sur
    l'autre machine sur confirmation)."""

    kind: str
    source: str


class ArchiveProject(BaseModel):
    name: str


class ProjectArchive(BaseModel):
    """Contenu de `project.json` dans l'archive (cf. DEC-69). Les identifiants sont ceux de la
    machine d'origine : ils ne servent qu'à relier les objets entre eux, l'import en crée de nouveaux."""

    format: Literal["padloom2-project"] = FORMAT
    format_version: int = FORMAT_VERSION
    exported_at: str
    project: ArchiveProject
    devices: list[ArchiveDevice] = Field(default_factory=list)
    entities: list[ArchiveEntity] = Field(default_factory=list)
    views: list[ArchiveView] = Field(default_factory=list)
    audio: list[str] = Field(default_factory=list)  # chemins relatifs à la bibliothèque audio
    blocks: list[ArchiveBlock] = Field(default_factory=list)


class PortIssue(BaseModel):
    """Un périphérique importé dont le port n'existe pas sur cette machine, avec de quoi proposer un
    remplaçant (`suggestion` = le port le plus proche, s'il y en a un)."""

    device_id: int
    device_name: str
    kind: str  # "midi" | "dmx_usb"
    config_key: str  # clé de `config` qui porte le port
    config: dict
    missing: str
    candidates: list[str]
    suggestion: str | None = None


class BlockOffer(BaseModel):
    """Un bloc perso apporté par l'archive. `missing` : absent de cette machine, à installer sur
    confirmation (`source` fournie pour être relue) ; `identical` : déjà là ; `different` : une autre
    version est installée ici, elle est gardée."""

    kind: str
    status: Literal["missing", "identical", "different"]
    source: str | None = None


class ProjectImportResult(BaseModel):
    project_id: int
    name: str
    counts: dict[str, int]
    warnings: list[str]
    ports: list[PortIssue] = Field(default_factory=list)
    blocks: list[BlockOffer] = Field(default_factory=list)
