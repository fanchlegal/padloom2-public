from pydantic import BaseModel, Field


class ShowIf(BaseModel):
    """N'affiche le champ que si `field` vaut `equals` dans la config du bloc
    — ex. les paramètres du mode "device" de dmx_output n'ont pas de sens
    tant que target != "device". Un seul champ de comparaison à l'égalité :
    suffit à tous les cas actuels (un champ discriminant + des modes qui
    s'excluent), pas la peine d'un mini-langage d'expressions pour l'instant.
    """

    field: str
    equals: str | int | float | bool


class JsonColumn(BaseModel):
    """Colonne de la grille d'un champ `json` qui est une liste de dictionnaires."""

    key: str
    label: str
    type: str = "text"  # `text`, `number` ou `select`
    options: list[str] | None = None


class ConfigFieldSchema(BaseModel):
    """Vocabulaire figé à huit types (cf. CAHIER_DES_CHARGES.md §2, invariant 4) :
    `text`, `number`, `bool`, `select`, `color`, `json`, `python`, `ref`.

    `ref` remplace les six sélecteurs d'entité de la v1 (`device_select`,
    `fixture_select`, `fixture_select_multi`, `scene_select`, `view_select`,
    `sequence_select`) et `audio_channel_select` : il désigne un `entity` — un
    `kind` du registre `entities.py` — que le frontend va lister via
    `GET /api/entities/{kind}` sans rien savoir de la table derrière. Ajouter un
    type d'entité ne coûte donc aucune ligne de frontend.

    `audio_file_select` subsiste en exception documentée : c'est un navigateur de
    fichiers avec envoi, pas une liste (cf. `.dev/TASKS.md` R1)."""

    key: str
    label: str
    type: str
    options: list[str] | None = None
    # Libellés affichés pour les `options` (valeur stockée -> texte) : la valeur reste stable dans les
    # données, seul l'affichage change. Sans entrée, l'option s'affiche telle quelle.
    option_labels: dict[str, str] | None = None
    placeholder: str | None = None
    default: object | None = None
    # `text` : saisie sur plusieurs lignes (remplace l'ancien type `textarea`).
    multiline: bool | None = None
    # `ref` : le `kind` d'entité visé (cf. entities.py) — "device", "fixture", "scene"...
    entity: str | None = None
    # `ref` : stocke une liste d'ids plutôt qu'un seul.
    multi: bool | None = None
    # `ref` : autorise une valeur absente de la liste (ex. un groupe audio pas encore utilisé).
    creatable: bool | None = None
    # `ref` : ne propose que les entités dont ces attributs ont l'une des valeurs données
    # (ex. {"kind": ["dmx_artnet", "dmx_usb"]} pour ne pas proposer un port MIDI à un bloc DMX).
    # Remplace `device_kinds`, qui ne valait que pour `device_select`.
    filter: dict[str, list[object]] | None = None
    # Texte d'aide affiché sous le champ (ex. pour clarifier un concept non
    # évident) — même champ que ConfigField.hint côté frontend.
    hint: str | None = None
    # `json` : liste de dictionnaires saisie comme une grille (une colonne par clé) plutôt
    # que comme du JSON brut. Le format stocké ne change pas.
    columns: list[JsonColumn] | None = None
    # N'affiche ce champ que si un autre champ a une valeur donnée (ex. les
    # paramètres du mode "device" de dmx_output masqués si target != "device")
    # — même champ que ConfigField.showIf côté frontend.
    show_if: ShowIf | None = None


class BlockLibraryMeta(BaseModel):
    kind: str
    label: str
    category: str = "Perso"
    fields: list[ConfigFieldSchema] = Field(default_factory=list)
    outputs: list[str] = Field(default_factory=lambda: ["default"])
    source_file: str
    # Le pack d'où vient ce bloc — de quoi ranger la palette par famille plutôt que par la
    # catégorie héritée de la v1 (cf. `.dev/TASKS.md` ERGO-01).
    pack: str = "base"
    # Bloc d'un pack dans padloom2 installé : non modifiable, on en fait une copie (personnaliser).
    readonly: bool = False


class BlockLibraryCatalog(BaseModel):
    blocks: list[BlockLibraryMeta]
    errors: dict[str, str] = Field(default_factory=dict)


class BlockLibraryRead(BaseModel):
    meta: BlockLibraryMeta | None
    source: str
    error: str | None = None


class BlockLibraryCreate(BaseModel):
    kind: str
    source: str
    pack: str | None = None  # None = pack `base`


class BlockLibraryMove(BaseModel):
    pack: str


class BlockLibraryUpdate(BaseModel):
    source: str
