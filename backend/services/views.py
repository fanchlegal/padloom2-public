import copy

from sqlmodel import Session, select

from blocks import library
from errors import NotFoundError
from models import Binding, BlockFlow, Device, Entity, View, Widget
from schemas.view import ViewCreate, ViewUpdate

# `entity` d'un champ `ref` qui se remappe par nom à la duplication d'une vue. `device` et
# `view` sont des tables du noyau ; tout le reste est une ligne d'`entity` du `kind`
# correspondant, donc rien à énumérer — d'où le `None` (cf. R3). Les kinds absents de ce
# dict (`audio_channel`, `widget`) ne portent pas un identifiant remappable.
# Cf. .dev/DECISIONS.md DEC-26, R1 pour le passage à `ref`.
_REFERENCE_MODELS: dict[str, type | None] = {
    "device": Device,
    "view": View,
    "fixture": None,
    "fixture_profile": None,
    "scene": None,
    "sequence": None,
}


def list_views(session: Session, project_id: int, is_template: bool = False) -> list[View]:
    query = select(View).where(View.is_template == is_template)
    if not is_template:
        # Un modèle est une bibliothèque globale, pas rattachée à un projet — project_id
        # n'a de sens que pour les vues réelles (cf. .dev/DECISIONS.md).
        query = query.where(View.project_id == project_id)
    return list(session.exec(query).all())


def get_view(session: Session, view_id: int) -> View:
    view = session.get(View, view_id)
    if view is None:
        raise NotFoundError("View", view_id)
    return view


def create_view(session: Session, data: ViewCreate) -> View:
    payload = data.model_dump()
    if payload["is_template"]:
        payload["project_id"] = None
    elif payload["project_id"] is None:
        # Confort tests/scripts (même logique que le default=1 ORM de Device,
        # cf. .dev/DECISIONS.md) — le frontend réel envoie toujours project_id explicitement.
        payload["project_id"] = 1
    view = View(**payload)
    session.add(view)
    session.commit()
    session.refresh(view)
    return view


def update_view(session: Session, view_id: int, data: ViewUpdate) -> View:
    view = get_view(session, view_id)
    for field, value in data.model_dump(exclude_unset=True).items():
        setattr(view, field, value)
    session.add(view)
    session.commit()
    session.refresh(view)
    return view


def delete_view(session: Session, view_id: int) -> None:
    view = get_view(session, view_id)
    session.delete(view)
    session.commit()


def _remap_reference_id(
    session: Session,
    model: type | None,
    old_id: int,
    target_project_id: int,
    device_kinds: list[str] | None = None,
    entity_kind: str | None = None,
) -> tuple[int | None, str | None]:
    """Résout `old_id` par nom dans le projet cible. Renvoie (nouvel_id, None) si trouvé,
    (None, nom_source) si le nom source existe mais introuvable dans le projet cible, ou
    (None, None) si l'id source lui-même n'existe déjà plus.

    `model=None` : l'objet est une ligne d'`entity`, et `entity_kind` dit laquelle — le
    `kind` fait partie de l'identité maintenant que tout partage une table."""
    if model is None:
        source_entity = session.get(Entity, old_id)
        if source_entity is None or source_entity.kind != entity_kind:
            return None, None
        match_entity = session.exec(
            select(Entity).where(
                Entity.kind == entity_kind,
                Entity.name == source_entity.name,
                Entity.project_id == target_project_id,
            )
        ).first()
        return (match_entity.id, None) if match_entity else (None, source_entity.name)

    source = session.get(model, old_id)
    if source is None:
        return None, None
    query = select(model).where(model.name == source.name)
    if hasattr(model, "project_id"):
        query = query.where(model.project_id == target_project_id)
    if model is Device and device_kinds:
        query = query.where(model.kind.in_(device_kinds))
    match = session.exec(query).first()
    return (match.id, None) if match else (None, source.name)


def _remap_graph_data(
    session: Session, graph_data: dict, target_project_id: int
) -> tuple[dict, list[str]]:
    """Copie profonde de `graph_data` où chaque champ de bloc au `type` déclaratif référençant
    un Device/une Vue/une entité est réécrit vers l'objet de même nom dans le projet cible (ou
    vidé + averti si introuvable). Cf. .dev/DECISIONS.md DEC-26."""
    new_graph = copy.deepcopy(graph_data)
    warnings: list[str] = []
    for node in new_graph.get("nodes", []):
        block = library.get_meta(node.get("type", ""))
        if block is None:
            continue
        data = node.get("data", {})
        for field in block.get("fields", []):
            if field["type"] != "ref":
                continue
            entity_kind = field.get("entity") or ""
            if entity_kind not in _REFERENCE_MODELS:
                continue
            model = _REFERENCE_MODELS[entity_kind]
            if field["key"] not in data or data[field["key"]] is None:
                continue
            is_multi = bool(field.get("multi"))
            raw_ids = data[field["key"]] if is_multi else [data[field["key"]]]
            remapped: list[int] = []
            for old_id in raw_ids:
                new_id, missing_name = _remap_reference_id(
                    session,
                    model,
                    old_id,
                    target_project_id,
                    (field.get("filter") or {}).get("kind"),
                    entity_kind=entity_kind,
                )
                if new_id is not None:
                    remapped.append(new_id)
                elif missing_name:
                    warnings.append(
                        f"{block['label']} : « {missing_name} » introuvable dans le projet cible"
                    )
            data[field["key"]] = remapped if is_multi else (remapped[0] if remapped else None)
    return new_graph, warnings


def duplicate_view(
    session: Session, view_id: int, name: str, project_id: int
) -> tuple[View, list[str]]:
    """Duplique une vue (widgets + flows + déclencheurs) dans `project_id`, en remappant par
    nom toute référence à un Device, une Vue ou une entité — sert notamment à "créer une vue
    depuis un modèle" (cf. CAHIER_DES_CHARGES.md §4, .dev/DECISIONS.md DEC-26).

    Les `Binding` du widget sont recopiés avec leur `device_id` remappé par nom (cf. DEC-31) —
    note/controller/channel/message sont des constantes matérielles, recopiées telles quelles.
    `style.fixture_id` est remappé comme n'importe quelle référence d'entité. La copie est
    toujours une vue normale (`is_template=False`), même si la source était un modèle."""
    source = get_view(session, view_id)
    new_view = View(
        name=name,
        project_id=project_id,
        canvas_mode=source.canvas_mode,
        canvas_config=dict(source.canvas_config),
        is_template=False,
    )
    session.add(new_view)
    session.flush()

    warnings: list[str] = []
    for widget in source.widgets:
        style = dict(widget.style)
        if style.get("fixture_id") is not None:
            new_fixture_id, missing_name = _remap_reference_id(
                session, None, style["fixture_id"], project_id, entity_kind="fixture"
            )
            style["fixture_id"] = new_fixture_id
            if new_fixture_id is None and missing_name:
                label = style.get("label") or widget.kind
                warnings.append(
                    f"Widget « {label} » : Fixture « {missing_name} » introuvable dans le projet cible"
                )

        new_widget = Widget(
            view_id=new_view.id,
            local_no=widget.local_no,  # vue neuve, aucune collision possible
            kind=widget.kind,
            layout=dict(widget.layout),
            style=style,
        )
        session.add(new_widget)
        session.flush()

        # Les déclencheurs suivent le widget, avec leur Device remappé par nom. Le `kind` du
        # Device attendu se déduit du `kind` du binding (un binding "midi" vise un Device midi),
        # ce qui évite au noyau d'avoir une table protocole -> kind de Device.
        for binding in widget.bindings:
            config = dict(binding.config)
            if config.get("device_id") is not None:
                new_device_id, missing_name = _remap_reference_id(
                    session, Device, config["device_id"], project_id, device_kinds=[binding.kind]
                )
                config["device_id"] = new_device_id
                if new_device_id is None and missing_name:
                    label = style.get("label") or widget.kind
                    warnings.append(
                        f"Widget « {label} » : Device « {missing_name} » introuvable dans le projet "
                        f"cible (déclencheur {binding.kind} non résolu, à réappliquer ou re-apprendre)"
                    )
            session.add(Binding(widget_id=new_widget.id, kind=binding.kind, config=config))

        if widget.block_flow is not None:
            remapped_graph, flow_warnings = _remap_graph_data(
                session, widget.block_flow.graph_data, project_id
            )
            warnings.extend(flow_warnings)
            session.add(BlockFlow(widget_id=new_widget.id, graph_data=remapped_graph))

    session.commit()
    session.refresh(new_view)
    return new_view, warnings
