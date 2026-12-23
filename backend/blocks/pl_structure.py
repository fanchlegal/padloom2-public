"""Ce que `pl` donne à voir de la **structure** : vues, widgets, flows, entités, devices, blocs.

Séparé de `pl.py` pour que la façade reste lisible d'un coup d'œil : `pl.py` dit ce qu'on peut
appeler, ce fichier dit comment c'est résolu. Aucun domaine ici non plus (invariant 1) — un
widget a un `kind`, une entité a un `kind`, et ce que ces chaînes veulent dire ne regarde que
les packs.

Principe de lecture : **tout se désigne par id ou par nom**. Dans un script, écrire
`pl.view("Lecture")` ou `pl.entity("scene", "Noir")` vaut mieux qu'un nombre en dur qui ne
survit pas à un réimport de projet (tâche R5).
"""

from typing import Any

from sqlmodel import Session, select

from errors import NotFoundError
from models import Binding, BlockFlow, Device, Entity, View, Widget


def _one_by_name(session: Session, statement, label: str, wanted: str):
    """Résout un nom en un seul enregistrement. Un nom ambigu est une erreur explicite plutôt
    qu'un choix arbitraire : dans un script, prendre « le premier » est un bug silencieux."""
    rows = session.exec(statement).all()
    if not rows:
        raise NotFoundError(label, wanted)
    if len(rows) > 1:
        raise ValueError(f"{label} « {wanted} » : {len(rows)} correspondances, préciser par id")
    return rows[0]


class WidgetHandle:
    """Un widget vu depuis un script. Les lectures sont des copies : modifier le dict rendu
    par `.style` ne change rien en base, il faut passer par `.set()`."""

    def __init__(self, pl: Any, widget: Widget) -> None:
        self._pl = pl
        self._widget = widget

    @property
    def id(self) -> int:
        return self._widget.id

    @property
    def local_no(self) -> int:
        return self._widget.local_no

    @property
    def kind(self) -> str:
        return self._widget.kind

    @property
    def view_id(self) -> int:
        return self._widget.view_id

    @property
    def name(self) -> str:
        """Le libellé affiché s'il y en a un, sinon `#<local_no>`. Confort de log : le noyau
        n'impose aucun champ de nom sur un widget, c'est du style laissé à chaque widget."""
        return str(self._widget.style.get("label") or f"#{self._widget.local_no}")

    @property
    def style(self) -> dict:
        return dict(self._widget.style)

    @property
    def layout(self) -> dict:
        return dict(self._widget.layout)

    @property
    def bindings(self) -> list[dict]:
        """Les déclencheurs externes attachés, sous la forme `{id, kind, config}`."""
        return [{"id": b.id, "kind": b.kind, "config": dict(b.config)} for b in self._widget.bindings]

    @property
    def flow(self) -> dict:
        """Le graphe de blocs, tel qu'il est stocké : `{nodes, edges}`. Vide s'il n'y en a pas."""
        flow = self._pl.session.exec(
            select(BlockFlow).where(BlockFlow.widget_id == self._widget.id)
        ).first()
        return dict(flow.graph_data) if flow else {"nodes": [], "edges": []}

    def set(self, **style: Any) -> "WidgetHandle":
        """Fusionne ces clés dans le style du widget **et l'écrit en base** — contrairement à
        `.color()`, qui ne fait que pousser vers les Players et repart au rechargement."""
        self._widget.style = {**self._widget.style, **style}
        self._pl.session.add(self._widget)
        self._pl.session.commit()
        self._pl.session.refresh(self._widget)
        return self

    def move(self, **layout: Any) -> "WidgetHandle":
        """Même chose pour la position/taille (les clés dépendent du mode de canvas de la vue)."""
        self._widget.layout = {**self._widget.layout, **layout}
        self._pl.session.add(self._widget)
        self._pl.session.commit()
        self._pl.session.refresh(self._widget)
        return self

    async def trigger(self, **context: Any) -> None:
        """Déclenche le flow de ce widget comme si on avait appuyé dessus."""
        await self._pl.run_widget(self._widget.id, None, context)

    async def call(self, method: str, **context: Any) -> None:
        """Déclenche un point d'entrée nommé de son flow (nœud `call_entry`)."""
        await self._pl.run_widget(self._widget.id, method, context)

    async def color(self, color: str) -> None:
        """Pousse une couleur vers les Players. Non persistée : le widget reprend la couleur
        de son style au rechargement (même philosophie que le bloc « Couleur du widget »)."""
        await self._pl.emit_raw({"type": "widget_color", "widget_id": self._widget.id, "color": color})

    async def value(self, value: float) -> None:
        """Pousse une valeur vers les Players (widget continu : fader, knob, XY)."""
        await self._pl.emit_raw({"type": "widget_value", "widget_id": self._widget.id, "v": value})

    async def emit(self, command: str, **payload: Any) -> None:
        """Pousse une commande arbitraire à CE widget, qui l'interprète comme il l'entend."""
        await self._pl.emit(self._widget.id, command, **payload)

    def __repr__(self) -> str:
        return f"<widget #{self.local_no} id={self.id} kind={self.kind!r}>"


class ViewHandle:
    def __init__(self, pl: Any, view: View) -> None:
        self._pl = pl
        self._view = view

    @property
    def id(self) -> int:
        return self._view.id

    @property
    def name(self) -> str:
        return self._view.name

    @property
    def project_id(self) -> int | None:
        return self._view.project_id

    @property
    def canvas_mode(self) -> str:
        return self._view.canvas_mode.value

    @property
    def canvas_config(self) -> dict:
        return dict(self._view.canvas_config)

    def widgets(self, kind: str | None = None) -> list[WidgetHandle]:
        """Les widgets de la vue, par `local_no` croissant. `kind` filtre sur la sorte."""
        widgets = sorted(self._view.widgets, key=lambda w: w.local_no)
        return [WidgetHandle(self._pl, w) for w in widgets if kind is None or w.kind == kind]

    def widget(self, ref: int | str) -> WidgetHandle:
        """Un widget de CETTE vue, par `local_no` (int) ou par libellé (str)."""
        for handle in self.widgets():
            if handle.local_no == ref or (isinstance(ref, str) and handle.name == ref):
                return handle
        raise NotFoundError("Widget", str(ref))

    async def show(self) -> None:
        """Affiche cette vue sur les Players connectés (ce que fait le bloc « Changer de vue »)."""
        await self._pl.emit_raw({"type": "view_changed", "view_id": self._view.id})

    def __repr__(self) -> str:
        return f"<view {self.name!r} id={self.id}>"


def resolve_view(pl: Any, ref: int | str | None) -> ViewHandle:
    """`None` = la vue du widget qui exécute ce script."""
    session: Session = pl.session
    if ref is None:
        if pl.view_id is None:
            raise ValueError("Aucune vue courante : préciser un id ou un nom")
        ref = pl.view_id
    if isinstance(ref, int):
        view = session.get(View, ref)
        if view is None:
            raise NotFoundError("Vue", str(ref))
    else:
        view = _one_by_name(session, select(View).where(View.name == ref), "Vue", ref)
    return ViewHandle(pl, view)


def resolve_widget(pl: Any, ref: int | str, view_ref: int | str | None = None) -> WidgetHandle:
    """Un `int` est un id global si aucune vue n'est précisée et qu'il existe, sinon un
    `local_no` dans la vue visée. Un `str` est un libellé, cherché dans la vue visée.

    Chercher l'id global d'abord garde `pl.widget(id)` littéral — le cas des scripts écrits
    à partir de ce que montre l'éditeur — tout en laissant `pl.widget(3)` désigner le 3e
    widget de la vue courante quand aucun widget ne porte l'id 3.
    """
    session: Session = pl.session
    if isinstance(ref, int) and view_ref is None:
        widget = session.get(Widget, ref)
        if widget is not None:
            return WidgetHandle(pl, widget)
    return resolve_view(pl, view_ref).widget(ref)


def list_views(pl: Any, project_id: int | None = None, templates: bool = False) -> list[ViewHandle]:
    """Les vues d'un projet (celui de la vue courante par défaut), triées par nom."""
    session: Session = pl.session
    if project_id is None:
        project_id = _current_project_id(pl)
    statement = select(View).where(View.is_template == templates)
    if project_id is not None:
        statement = statement.where(View.project_id == project_id)
    return [ViewHandle(pl, v) for v in sorted(session.exec(statement).all(), key=lambda v: v.name)]


def _row(obj: Entity | Device) -> dict:
    field = "data" if isinstance(obj, Entity) else "config"
    return {
        "id": obj.id,
        "name": obj.name,
        "kind": obj.kind,
        "project_id": obj.project_id,
        **getattr(obj, field),
    }


def resolve_entity(pl: Any, kind: str, ref: int | str) -> dict:
    """Une entité par id ou par nom, à plat : `{id, name, kind, project_id, **data}` — la même
    forme que ce qu'un menu déroulant de champ `ref` affiche."""
    session: Session = pl.session
    if isinstance(ref, int):
        entity = session.get(Entity, ref)
        if entity is None or entity.kind != kind:
            raise NotFoundError(f"Entité « {kind} »", str(ref))
    else:
        entity = _one_by_name(
            session,
            select(Entity).where(Entity.kind == kind, Entity.name == ref),
            f"Entité « {kind} »",
            ref,
        )
    return _row(entity)


def list_entities(pl: Any, kind: str, project_id: int | None = None) -> list[dict]:
    session: Session = pl.session
    statement = select(Entity).where(Entity.kind == kind)
    if project_id is not None:
        statement = statement.where(Entity.project_id == project_id)
    return [_row(e) for e in sorted(session.exec(statement).all(), key=lambda e: e.name)]


def resolve_device(pl: Any, ref: int | str) -> dict:
    session: Session = pl.session
    if isinstance(ref, int):
        device = session.get(Device, ref)
        if device is None:
            raise NotFoundError("Périphérique", str(ref))
    else:
        device = _one_by_name(
            session, select(Device).where(Device.name == ref), "Périphérique", ref
        )
    return _row(device)


def list_devices(pl: Any, kind: str | None = None) -> list[dict]:
    session: Session = pl.session
    statement = select(Device)
    if kind is not None:
        statement = statement.where(Device.kind == kind)
    return [_row(d) for d in sorted(session.exec(statement).all(), key=lambda d: d.name)]


def widgets_bound_to(pl: Any, binding_kind: str) -> list[WidgetHandle]:
    """Tous les widgets qui portent un déclencheur de ce `kind` — de quoi écrire un script qui
    repasse un contrôleur entier dans le bon état, sans connaître le protocole."""
    session: Session = pl.session
    widgets = session.exec(
        select(Widget).join(Binding).where(Binding.kind == binding_kind)
    ).all()
    return [WidgetHandle(pl, w) for w in widgets]


# ── création et suppression ─────────────────────────────────────────────────────────
#
# Le pendant écriture de tout ce qui précède : `pl` savait lire une structure et modifier
# l'existant (`.set()`, `.move()`), pas en créer une. C'est ce qui obligeait un script de
# construction à passer par HTTP au lieu de la façade — ce script est devenu la macro
# « Poser Live light et Show light » (DEC-93).
#
# Tout passe par la couche `services/`, la même que les routes HTTP : attribution du
# `local_no`, 404 propres et `flow_changed` compris, rien n'est réimplémenté ici. Aucun
# domaine non plus (invariant 1) — `kind` reste une chaîne que seuls les packs savent lire.
#
# Les imports de `services/` sont **locaux aux fonctions** : `services/views.py` importe
# `blocks.library`, qui importe `blocks.pl`, qui importe ce module — au niveau module, le
# cycle casserait le démarrage.


def _current_project_id(pl: Any) -> int | None:
    """Le projet visé quand l'appelant ne le précise pas : celui qu'on a donné à `pl` s'il y en
    a un (une macro, lancée hors de toute vue), sinon celui de la vue qui exécute ce script."""
    if pl.project_id is not None:
        return pl.project_id
    if pl.view_id is None:
        return None
    current = pl.session.get(View, pl.view_id)
    return current.project_id if current else None


def _touch(pl: Any, view_id: int | None) -> None:
    """Note qu'une vue vient de changer de structure. Un écran qui l'affiche doit le savoir ;
    le noyau ne décide pas ici quoi en faire (cf. services/macros.py)."""
    if view_id is not None:
        pl.touched_views.add(view_id)


def _widget_handle(pl: Any, widget: "WidgetHandle | int | str") -> "WidgetHandle":
    """Accepte indifféremment un handle déjà résolu ou de quoi le résoudre — pour qu'un script
    puisse écrire `pl.set_flow(pad, …)` juste après `pad = pl.create_widget(…)`."""
    return widget if isinstance(widget, WidgetHandle) else resolve_widget(pl, widget)


def create_view(
    pl: Any,
    name: str,
    *,
    canvas_mode: str = "grid",
    project_id: int | None = None,
    replace: bool = False,
    **canvas_config: Any,
) -> ViewHandle:
    """Crée une vue dans le projet courant (ou un autre) et la rend.

    Les kwargs restants forment son `canvas_config` — `cols`, `rows`, `cell_size`, `gap`… :
    leurs clés dépendent du mode de canvas, le noyau ne les interprète pas. En grille, ils
    complètent celle d'une vue neuve : sans taille de case, elle ne s'affiche pas (BUG-145).

    `replace=True` **supprime d'abord toute vue de même nom dans le projet**, widgets et flows
    compris. C'est ce qui rend une macro rejouable, et c'est destructeur : tout réglage fait à
    la main sur l'ancienne vue est perdu. D'où le défaut à `False`.
    """
    from models.view import CanvasMode
    from schemas.view import ViewCreate
    from services import views as views_service

    session: Session = pl.session
    if project_id is None:
        project_id = _current_project_id(pl)
    if replace:
        for existing in session.exec(
            select(View).where(View.name == name, View.project_id == project_id)
        ).all():
            views_service.delete_view(session, existing.id)
            _touch(pl, existing.id)  # un écran qui l'affichait doit le savoir
    data = ViewCreate(name=name, canvas_mode=CanvasMode(canvas_mode), project_id=project_id)
    if data.canvas_mode is CanvasMode.grid:
        canvas_config = data.canvas_config | canvas_config
    data.canvas_config = canvas_config
    view = views_service.create_view(session, data)
    _touch(pl, view.id)
    return ViewHandle(pl, view)


def create_widget(
    pl: Any,
    view: ViewHandle | int | str,
    kind: str,
    style: dict | None = None,
    **layout: Any,
) -> WidgetHandle:
    """Crée un widget et le rend, son `local_no` déjà attribué.

    `style` est son apparence (`label`, `color`… selon le widget), les kwargs restants sa
    position (`col`, `row`, `colspan`… selon le mode de canvas) — le même découpage que
    `.set()` et `.move()` sur un widget qui existe déjà.
    """
    from schemas.widget import WidgetCreate
    from services import widgets as widgets_service

    view_id = view.id if isinstance(view, ViewHandle) else resolve_view(pl, view).id
    widget = widgets_service.create_widget(
        pl.session,
        WidgetCreate(view_id=view_id, kind=kind, style=style or {}, layout=layout),
    )
    _touch(pl, view_id)
    return WidgetHandle(pl, widget)


def set_flow(
    pl: Any, widget: WidgetHandle | int | str, blocks: list[tuple]
) -> WidgetHandle:
    """Pose une **chaîne** de blocs sur un widget : `[(kind, config), …]`, exécutés dans
    l'ordre derrière le déclencheur. Rend le widget, pour enchaîner.

    Un 3e élément optionnel nomme la **sortie de ce bloc** d'où repart la chaîne. Sans lui on
    repart de la sortie par défaut, ce qui exécuterait la suite quel que soit le résultat :

        pl.set_flow(pad, [("condition", {"expression": "v > 0"}, "true"),
                          ("panic", {})])

    C'est la seule partie de la construction d'un flow qui ne va pas de soi à la main : les
    ids de nœuds, ceux des arêtes et leurs handles pesaient 60 des 351 lignes du script qui a
    servi de banc d'essai (DEC-93). Pour un graphe qui n'est pas une chaîne — une Condition et
    ses deux branches —, `set_flow_graph`.
    """
    nodes: list[dict] = [{"id": "t", "type": "trigger", "data": {}}]
    edges: list[dict] = []
    previous, handle = "t", None
    for i, block in enumerate(blocks):
        node_id = f"n{i}"
        nodes.append({"id": node_id, "type": block[0], "data": block[1]})
        edge = {"id": f"e{i}", "source": previous, "target": node_id}
        if handle:
            edge["sourceHandle"] = handle
        edges.append(edge)
        previous, handle = node_id, (block[2] if len(block) > 2 else None)
    return set_flow_graph(pl, widget, {"nodes": nodes, "edges": edges})


def set_flow_graph(pl: Any, widget: WidgetHandle | int | str, graph: dict) -> WidgetHandle:
    """Pose un graphe `{nodes, edges}` tel quel, sans rien en vérifier — l'échappatoire pour
    ce que `set_flow` ne sait pas exprimer."""
    from schemas.block_flow import BlockFlowUpdate
    from services import block_flows as block_flows_service

    handle = _widget_handle(pl, widget)
    block_flows_service.update_block_flow(
        pl.session, handle.id, BlockFlowUpdate(graph_data=graph)
    )
    _touch(pl, handle.view_id)
    return handle


def bind(pl: Any, widget: WidgetHandle | int | str, kind: str, **config: Any) -> dict:
    """Attache un déclencheur externe à un widget et le rend sous la forme `{id, kind, config}` :

        pl.bind(pad, "midi", device_id=2, message="note", note=32, channel=0)

    La forme de `config` appartient au pack qui a déclaré ce `kind` ; le noyau ne la valide pas
    (cf. services/bindings.py).
    """
    from schemas.binding import BindingCreate
    from services import bindings as bindings_service

    handle = _widget_handle(pl, widget)
    binding = bindings_service.create_binding(
        pl.session, BindingCreate(widget_id=handle.id, kind=kind, config=config)
    )
    _touch(pl, handle.view_id)
    return {"id": binding.id, "kind": binding.kind, "config": dict(binding.config)}


def create_entity(pl: Any, kind: str, name: str, project_id: int | None = None, **data: Any) -> dict:
    """Crée une entité d'un `kind` déclaré par un pack et la rend à plat, comme `pl.entity` :

        pl.create_entity("scene", "Mém 1", entries=[])

    Le noyau ne sait toujours pas ce que « scene » veut dire — il passe par le validateur que le
    pack a déclaré pour ce `kind`, exactement comme `POST /api/entities/{kind}`.
    """
    from schemas.entity import EntityCreate
    from services import entities as entities_service

    if project_id is None:
        project_id = _current_project_id(pl)
    entity = entities_service.create_entity(
        pl.session, kind, EntityCreate(name=name, project_id=project_id, data=data)
    )
    return _row(entity)


def update_entity(pl: Any, kind: str, ref: int | str, name: str | None = None, **data: Any) -> dict:
    """Renomme une entité, et/ou **remplace** ses données.

    Attention : `data` est remplacé en entier, jamais fusionné — c'est la règle de
    `PATCH /api/entities/{kind}/{id}` (une clé supprimée doit pouvoir s'exprimer), et c'est
    l'inverse de `widget.set()`, qui fusionne dans le style. Sans aucun kwarg, seules les données
    passées à `name` changent ; pour une mise à jour partielle, relire d'abord avec `pl.entity`.
    """
    from schemas.entity import EntityUpdate
    from services import entities as entities_service

    entity_id = resolve_entity(pl, kind, ref)["id"]
    # Seulement ce qu'on veut changer : le service applique les champs `exclude_unset`, donc un
    # `name=None` passé explicitement écraserait le nom par NULL.
    changes: dict[str, Any] = {}
    if name is not None:
        changes["name"] = name
    if data:
        changes["data"] = data
    entity = entities_service.update_entity(pl.session, kind, entity_id, EntityUpdate(**changes))
    return _row(entity)


def delete_entity(pl: Any, kind: str, ref: int | str) -> None:
    """Supprime une entité. Rien ne vérifie qu'un bloc la référençait encore — un champ `ref`
    resté sur elle pointera dans le vide, comme après une suppression depuis l'interface."""
    from services import entities as entities_service

    entities_service.delete_entity(pl.session, kind, resolve_entity(pl, kind, ref)["id"])


def delete_view(pl: Any, ref: int | str) -> None:
    """Supprime une vue, ses widgets et leurs flows. Irréversible."""
    from services import views as views_service

    view_id = resolve_view(pl, ref).id
    views_service.delete_view(pl.session, view_id)
    _touch(pl, view_id)


def delete_widget(pl: Any, ref: int | str, view_ref: int | str | None = None) -> None:
    """Supprime un widget, son flow et ses déclencheurs. Son `local_no` n'est jamais réattribué."""
    from services import widgets as widgets_service

    handle = resolve_widget(pl, ref, view_ref)
    view_id = handle.view_id
    widgets_service.delete_widget(pl.session, handle.id)
    _touch(pl, view_id)
