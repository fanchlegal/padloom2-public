"""Façade `pl.*` : ce qu'un bloc ou un script de l'opérateur peut appeler.

La référence lisible est `docs/pl.md`. En résumé, quatre familles :

| | |
|---|---|
| **Structure** | `pl.views()`, `pl.view()`, `pl.widget()`, `pl.widgets_bound_to()` — et sur un widget : `.style`, `.flow`, `.bindings`, `.set()`, `.trigger()`, `.call()`, `.color()`, `.emit()` |
| **Données** | `pl.entity()`, `pl.entities()`, `pl.device()`, `pl.devices()`, `pl.blocks()`, `pl.block()` |
| **Exécution** | `pl.wait()`, `pl.fire()`, `pl.call()`, `pl.panic()`, `pl.state`, `pl.emit()` |
| **Packs** | `pl.dmx`, `pl.audio`, `pl.midi`… — greffés par les packs installés |

Tout se désigne **par id ou par nom** : `pl.view("Lecture")`, `pl.entity("scene", "Noir")`.
Un nom ambigu lève une erreur explicite plutôt que de choisir au hasard.

Le noyau n'y met que du générique — attendre, déclencher une sortie, appeler un autre widget,
lire l'état runtime, couper en urgence, faire un appel HTTP. **Aucun domaine** : `pl.dmx`,
`pl.audio`, `pl.midi`, `pl.osc`, `pl.sequence` et `pl.effects` sont attachés par leurs packs
(`extensions.register_pl_api`), pas définis ici. Un script qui écrit `await pl.dmx.send(...)`
continue donc de fonctionner, et cesse de fonctionner si on retire le pack DMX — ce qui est
exactement le comportement attendu.

Une instance est créée par exécution de bloc, liée à la session de cette exécution
(cf. .dev/DECISIONS.md DEC-15, et DEC-81 pour le passage en packs).
"""

import asyncio
from typing import Awaitable, Callable

import httpx
from sqlmodel import Session

import extensions
import live
import runtime_state
from . import pl_structure


# Delays en cours (futures), pour que `panic` les coupe : sans ça, un "delay -> DMX" posé avant le
# panic se déclencherait quand même après.
_pending_waits: set[asyncio.Future] = set()


async def _wait(seconds: float) -> None:
    """Attente sur l'horloge monotone (`call_at`, pas `sleep`, cf. DEC-05 : pas de dérive sur les
    délais longs), coupée par `panic`."""
    loop = asyncio.get_running_loop()
    future: asyncio.Future[None] = loop.create_future()
    timer_handle = loop.call_at(loop.time() + seconds, future.set_result, None)
    _pending_waits.add(future)
    try:
        await future
    finally:
        timer_handle.cancel()
        _pending_waits.discard(future)


class HttpApi:
    async def call(self, method: str, url: str, json: dict | None = None) -> httpx.Response:
        async with httpx.AsyncClient(timeout=5.0) as client:
            return await client.request(method, url, json=json)


class StateApi:
    """`pl.state` : le magasin clé/valeur de `runtime_state`, avec la portée remplie toute
    seule depuis le flow courant. `pl.state.set("banque", 2, scope="view")` vise la vue en
    cours sans qu'un script ait à retrouver son id.

    Tout ce qui n'est pas redéfini ici (`toggle_widget_state`, `next_step`…) est délégué au
    module tel quel, pour ne casser aucun bloc déjà écrit."""

    def __init__(self, pl: "Pl") -> None:
        self._pl = pl

    def _scope_id(self, scope: str, scope_id: int | None) -> int | None:
        if scope_id is not None or scope == "global":
            return scope_id
        return self._pl.view_id if scope == "view" else self._pl.current_widget_id

    def get(self, key: str, default: object = None, scope: str = "global", scope_id: int | None = None):
        return runtime_state.get(key, default, scope, self._scope_id(scope, scope_id))

    def set(self, key: str, value: object, scope: str = "global", scope_id: int | None = None):
        return runtime_state.set(key, value, scope, self._scope_id(scope, scope_id))

    def toggle(self, key: str, scope: str = "global", scope_id: int | None = None) -> bool:
        return runtime_state.toggle(key, scope, self._scope_id(scope, scope_id))

    def clear(self, scope: str = "global", scope_id: int | None = None) -> int:
        return runtime_state.clear(scope, self._scope_id(scope, scope_id))

    def __getattr__(self, name: str):
        return getattr(runtime_state, name)


class Pl:
    def __init__(
        self,
        session: Session,
        fire: "Callable[[str], Awaitable[asyncio.Task]] | None" = None,
        view_id: int | None = None,
        widget_id: int | None = None,
        project_id: int | None = None,
    ) -> None:
        # Accès direct pour ce que la façade ne couvre pas encore (ex. requêtes
        # Fixture/console_state du mode "sélection" de dmx_output) — outil de
        # confiance sans sandbox (cf. DEC-01/DEC-15), pas de raison de le cacher.
        self.session = session
        self._fire = fire
        # Vue du widget qui exécute CE flow (cf. `ctx["view_id"]`, transmis depuis
        # `blocks/library.py`) — sert à résoudre un `local_no` (cf. `call_local`)
        # sans que l'auteur d'un script ait à le repasser à chaque appel.
        self.view_id = view_id
        # Projet visé quand il n'y a pas de vue courante d'où le déduire — une macro est
        # lancée depuis sa page, pas depuis une vue (cf. services/macros.py). Sinon `None` :
        # c'est `view_id` qui le donne.
        self.project_id = project_id
        # Les vues que ce script a modifiées, pour prévenir les écrans qui les affichent
        # (cf. services/macros.py). Rempli par les verbes de création ; personne n'est obligé
        # de le lire — un flow ordinaire l'ignore.
        self.touched_views: set[int] = set()
        # Widget qui exécute CE flow — sert de portée par défaut à `pl.state` et de cible par
        # défaut à `pl.emit()`.
        self.current_widget_id = widget_id
        self.http = HttpApi()
        # État runtime générique (clé/valeur à portée choisie, on/off par widget, compteurs
        # de GO) — ce qu'un flow peut retenir entre deux déclenchements sans qu'aucun domaine
        # n'entre en jeu.
        self.state = StateApi(self)
        # Helpers apportés par les packs : pl.dmx, pl.audio, pl.midi, pl.osc, pl.sequence,
        # pl.effects... Le noyau ne les nomme pas, il attache ce qu'on lui a donné. Un pack
        # retiré fait disparaître son helper, et un script qui l'utilisait lèvera un
        # AttributeError explicite plutôt que d'échouer en silence.
        for name, factory in extensions.pl_apis().items():
            setattr(self, name, factory(session))

    async def wait(self, seconds: float) -> None:
        """Attente annulable par `panic`, cf. `_wait`."""
        await _wait(seconds)

    async def panic(self) -> None:
        """Coupe tout : chaque pack arrête ce qu'il a en cours, puis les delays et attentes
        en vol sont annulés. Le noyau ne sait pas ce qu'il y a à couper — il demande.

        Un pack qui échoue n'empêche pas les autres de couper : sur un arrêt d'urgence, un
        silence partiel vaut mieux qu'un rien du tout."""
        # Les attentes en vol d'abord : un delay ou un fondu en cours n'appartient à aucun
        # pack, et le laisser finir pendant que les packs coupent le ferait aboutir juste
        # après l'arrêt d'urgence — exactement ce qu'on veut éviter.
        for future in list(_pending_waits):
            future.cancel()
        await extensions.emit_async("panic", self.session)

    async def call(self, widget_id: int, method: str, **context: object) -> None:
        """Déclenche un point d'entrée nommé (nœud `call_entry` dont `data.name
        == method`) du BlockFlow d'un AUTRE widget, dans le même process/session —
        cf. `entry_name` de `blocks/engine.py::run_flow`. Le pad appelant n'a
        pas à savoir comment le pad cible fait ce qu'il fait (DMX, couleur,
        audio...), seulement le nom de la "méthode" qu'il expose. Import de
        `run_flow` en local : `pl.py` est importé par `library.py`, lui-même
        importé par `engine.py` — un import en tête de fichier créerait un
        cycle. Pas de garde anti-boucle si la cible rappelle l'appelant."""
        await self.run_widget(widget_id, method, context)

    async def run_widget(self, widget_id: int, method: str | None, context: dict) -> None:
        """Exécute le flow d'un widget : son point d'entrée nommé si `method`, sinon tous ses
        déclencheurs — comme un appui sur le widget. Import de `run_flow` en local : `pl.py`
        est importé par `library.py`, lui-même importé par `engine.py`, et un import en tête
        de fichier créerait un cycle. Pas de garde anti-boucle si la cible rappelle l'appelant."""
        from services.block_flows import get_or_create_block_flow
        from services.widgets import get_widget

        from .engine import run_flow

        widget = get_widget(self.session, widget_id)
        block_flow = get_or_create_block_flow(self.session, widget_id)
        ctx = {
            **context,
            "widget_id": widget_id,
            "view_id": widget.view_id,
            "project_id": widget.view.project_id if widget.view else None,
            "trigger_source": "block",
        }
        await run_flow(block_flow.graph_data, ctx, self.session, entry_name=method)

    def widget_id(self, local_no: int) -> int:
        """Résout le `local_no` (numéro court, propre à la vue courante — cf.
        Widget.local_no) d'un widget en son id global, pour l'utiliser avec
        `call`/`fire`/n'importe quelle API attendant un id réel. Cherche dans la
        vue du widget qui exécute CE script (`ctx["view_id"]` passé à la
        construction de `Pl`, cf. `blocks/library.py`) — jamais dans une autre vue."""
        from sqlmodel import select

        from models import Widget

        if self.view_id is None:
            raise ValueError("Aucune vue courante connue pour résoudre ce local_no")
        widget_id = self.session.exec(
            select(Widget.id).where(Widget.view_id == self.view_id, Widget.local_no == local_no)
        ).first()
        if widget_id is None:
            raise ValueError(f"Aucun widget #{local_no} dans cette vue")
        return widget_id

    # --- structure : vues, widgets, flows (tâche R5) ---------------------------------

    def views(self, project_id: int | None = None, templates: bool = False) -> list:
        """Les vues du projet courant (ou d'un autre), triées par nom."""
        return pl_structure.list_views(self, project_id, templates)

    def view(self, ref: int | str | None = None):
        """Une vue par id ou par nom ; sans argument, celle qui exécute ce script."""
        return pl_structure.resolve_view(self, ref)

    def widget(self, ref: int | str, view: int | str | None = None):
        """Un widget par id global, par `local_no` ou par libellé (cf. `pl_structure`)."""
        return pl_structure.resolve_widget(self, ref, view)

    def widgets_bound_to(self, binding_kind: str) -> list:
        """Les widgets qui portent un déclencheur externe de ce `kind`."""
        return pl_structure.widgets_bound_to(self, binding_kind)

    def flow(self, widget_ref: int | str) -> dict:
        """Le graphe `{nodes, edges}` du widget visé — raccourci de `pl.widget(x).flow`."""
        return self.widget(widget_ref).flow

    # --- construction : créer la structure, pas seulement la lire ---------------------
    #
    # Le pendant écriture de ce qui précède, pour qu'un script puisse poser une vue entière
    # plutôt que de la reposer à la main (cf. pl_structure, section « création »).

    def create_view(self, name: str, **options):
        """Une vue neuve : `pl.create_view("Show", cols=9, rows=11, replace=True)`."""
        return pl_structure.create_view(self, name, **options)

    def create_widget(self, view, kind: str, style: dict | None = None, **layout):
        """Un widget neuf dans cette vue : `pl.create_widget(v, "pad", {"label": "GO"}, col=0, row=0)`."""
        return pl_structure.create_widget(self, view, kind, style, **layout)

    def set_flow(self, widget, blocks: list[tuple]):
        """Une chaîne de blocs derrière le déclencheur d'un widget : `[(kind, config), …]`."""
        return pl_structure.set_flow(self, widget, blocks)

    def set_flow_graph(self, widget, graph: dict):
        """Un graphe `{nodes, edges}` posé tel quel, pour ce qui n'est pas une chaîne."""
        return pl_structure.set_flow_graph(self, widget, graph)

    def bind(self, widget, kind: str, **config) -> dict:
        """Un déclencheur externe de plus sur un widget (`"midi"`, `"osc"`…)."""
        return pl_structure.bind(self, widget, kind, **config)

    def create_entity(self, kind: str, name: str, project_id: int | None = None, **data):
        """Une entité d'un pack : `pl.create_entity("scene", "Mém 1", entries=[])`."""
        return pl_structure.create_entity(self, kind, name, project_id, **data)

    def update_entity(self, kind: str, ref: int | str, name: str | None = None, **data):
        """Renomme et/ou **remplace** les données d'une entité (jamais une fusion)."""
        return pl_structure.update_entity(self, kind, ref, name, **data)

    def delete_entity(self, kind: str, ref: int | str) -> None:
        """Supprime une entité, par id ou par nom."""
        pl_structure.delete_entity(self, kind, ref)

    def delete_view(self, ref: int | str) -> None:
        """Supprime une vue, ses widgets et leurs flows. Irréversible."""
        pl_structure.delete_view(self, ref)

    def delete_widget(self, ref: int | str, view: int | str | None = None) -> None:
        """Supprime un widget, son flow et ses déclencheurs."""
        pl_structure.delete_widget(self, ref, view)

    # --- données : entités, périphériques, catalogue de blocs -------------------------

    def entity(self, kind: str, ref: int | str) -> dict:
        """Une entité d'un pack, par id ou par nom : `pl.entity("scene", "Noir")`."""
        return pl_structure.resolve_entity(self, kind, ref)

    def entities(self, kind: str, project_id: int | None = None) -> list[dict]:
        return pl_structure.list_entities(self, kind, project_id)

    def device(self, ref: int | str) -> dict:
        return pl_structure.resolve_device(self, ref)

    def devices(self, kind: str | None = None) -> list[dict]:
        return pl_structure.list_devices(self, kind)

    def blocks(self) -> list[dict]:
        """Le catalogue des blocs disponibles ici — packs installés compris. Chaque entrée est
        le `BLOCK` du fichier : `{kind, label, category, fields, outputs}`."""
        from services.block_library import list_library

        return sorted(list_library()["blocks"], key=lambda b: b.get("kind", ""))

    def block(self, kind: str) -> dict:
        """Le catalogue d'un bloc et son code source (`["source"]`)."""
        from services.block_library import get_library_block

        return get_library_block(kind)

    # --- pousser vers les Players -----------------------------------------------------

    async def emit(self, widget_id: int | None = None, command: str = "", **payload: object) -> None:
        """Pousse une commande arbitraire vers un widget du Player, sans que `live.py` ni le
        rendu générique sachent ce que ce widget en fera. C'est l'échappatoire qui rend tenable
        « une capacité nouvelle = un widget de plus » (invariant 2) : un widget d'un pack peut
        recevoir n'importe quoi de son propre bloc, sans champ de plus dans le noyau.

        Sans `widget_id`, cible le widget qui exécute ce script."""
        target = widget_id if widget_id is not None else self.current_widget_id
        if target is None:
            raise ValueError("Aucun widget courant : préciser widget_id")
        await self.emit_raw(
            {"type": "widget_command", "widget_id": target, "command": command, "payload": payload}
        )

    async def emit_raw(self, message: dict) -> None:
        """Diffuse un message brut à tous les Players connectés. Réservé aux cas où `emit()`
        ne suffit pas (un pack qui a son propre type de message et son `live.ts` pour le lire)."""
        await live.broadcast(message)

    async def call_local(self, local_no: int, method: str, **context: object) -> None:
        """Raccourci de `call()` : cible un widget par son `local_no` (ex. le
        3e widget posé dans cette vue) plutôt que son id global — évite de
        retaper un grand nombre en dur dans un script (cf. `widget_id`)."""
        await self.call(self.widget_id(local_no), method, **context)

    async def fire(self, handle: str) -> "asyncio.Task":
        """Déclenche une sortie du bloc courant AVANT qu'il ait fini de s'exécuter
        (ex. "on_start" d'une lecture audio pendant qu'elle continue de jouer,
        cf. .dev/DECISIONS.md DEC-05/DEC-15) — même mécanisme que le paramètre
        `fire` des blocs codés en dur (`blocks/registry.py::FireFn`). La tâche
        retournée peut être passée en `linked_task` à `pl.audio.play` pour que
        les branches qui en dépendent soient annulées avec la lecture."""
        if self._fire is None:
            raise RuntimeError("pl.fire() n'est disponible que pendant l'exécution d'un flow")
        return await self._fire(handle)
