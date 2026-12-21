"""Fabriques d'entités pour les tests.

Depuis R3, un projecteur ou une mémoire est une ligne d'`entity` avec un blob `data` : écrire
`Entity(kind="fixture", name=..., data={"device_id": ..., ...})` dans chaque test serait
illisible. Ces fabriques gardent les tests aussi lisibles qu'avant les tables génériques.
"""

from models import Binding, Entity


def make_fixture(name: str, device_id: int, base_channel: int, roles: dict | None = None,
                 category: str | None = None, project_id: int | None = 1) -> Entity:
    return Entity(
        kind="fixture",
        name=name,
        project_id=project_id,
        data={
            "device_id": device_id,
            "base_channel": base_channel,
            "roles": roles or {},
            "category": category,
        },
    )


def make_scene(name: str, entries: list[dict] | None = None, project_id: int | None = 1) -> Entity:
    return Entity(kind="scene", name=name, project_id=project_id, data={"entries": entries or []})


def make_sequence(name: str, tracks: list[dict] | None = None, blocks: list[dict] | None = None,
                  project_id: int | None = 1) -> Entity:
    return Entity(
        kind="sequence",
        name=name,
        project_id=project_id,
        data={"tracks": tracks or [], "blocks": blocks or []},
    )


def make_binding(widget_id: int, config: dict, kind: str = "midi") -> Binding:
    return Binding(widget_id=widget_id, kind=kind, config=config)


def add_bound_widget(session, view_id: int, binding: dict | None = None, kind: str = "pad",
                     style: dict | None = None, binding_kind: str = "midi", **extra):
    """Crée un widget et son déclencheur en une fois — le cas le plus courant des tests MIDI.
    `binding=None` : widget sans déclencheur."""
    from models import Widget

    widget = Widget(view_id=view_id, kind=kind, style=style or {}, **extra)
    session.add(widget)
    session.commit()
    session.refresh(widget)
    if binding is not None:
        session.add(Binding(widget_id=widget.id, kind=binding_kind, config=binding))
        session.commit()
        session.refresh(widget)
    return widget
