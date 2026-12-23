"""Pack DMX : deux kinds de Device (Art-Net, USB), le patch de projecteurs, les mémoires,
le mode console (sélection, Programmeur, aveugle), les submasters et les effets.

C'est le plus gros pack, et le test de la refonte : supprimer ce dossier doit laisser une
application qui démarre et ne mentionne plus nulle part un projecteur.
"""

import asyncio

# Aliasé : sans ça, le nom `entities` du noyau masquerait le sous-module `entities` de ce
# pack pour ses propres imports relatifs (collision classique paquet/module de même nom).
import entities as entity_registry
import extensions

from . import effects, entities as dmx_entities, faders, grand_master, patch, relance, router, state, submasters, transport
from .api import DmxApi
from .effects_api import EffectApi


async def _panic(session) -> None:
    """Coupe tout ce que ce pack peut avoir en cours, puis noircit tous ses Devices.

    Reçoit la session de l'exécution en cours (cf. `extensions.register_panic`) : ouvrir la
    sienne noircirait les périphériques d'une autre base que celle où le panic a été déclenché."""
    from sqlmodel import select

    from models import Device

    from . import transport as dmx_transport

    from .api import _fade_owner

    submasters.reset()  # les niveaux d'avant le panic ne doivent plus se mélanger aux suivants
    grand_master.reset()  # sinon tout resterait baissé après le panic, sans rien pour le dire
    _fade_owner.clear()  # les fondus en cours s'arrêtent à leur prochaine image
    await effects.stop_all(restore=False)  # sans rendre l'ancienne valeur : le noir suit
    # Laisse les fondus en cours voir qu'ils sont coupés et passer le throttle USB — sinon le
    # noir pourrait être avalé s'il suit de moins de 40 ms une dernière image de fondu.
    await asyncio.sleep(dmx_transport.USB_MIN_INTERVAL + 0.01)
    blackout = {channel: 0 for channel in range(1, 513)}
    api = DmxApi(session)
    for device in session.exec(select(Device).where(Device.kind.in_(("dmx_artnet", "dmx_usb")))).all():
        try:
            await api._send_now(device, blackout)
        except Exception:
            pass  # un device injoignable (USB débranché) ne doit pas empêcher de noircir les autres
    await faders.show(session)  # général à fond, submasters à zéro : les faders le montrent


async def _sequence_stopped(sequence_id: int) -> None:
    """Une séquence s'arrête ou se déplace (`extensions.emit_async`, `packs/sequences/engine.py`) :
    les effets qu'elle a lancés s'arrêtent avec elle. Un pack n'importe jamais un autre pack
    (§3.2) — c'est pour ça que `sequences` ne nous appelle pas directement."""
    await effects.stop_owned(sequence_id)


def _on_server_loop(coroutine) -> None:
    """Attend `coroutine`, depuis le fil de `view_shown`, sur la boucle du serveur. Écrire aux écrans d'un autre
    fil casse leur liaison si le serveur y écrit au même moment (BUG-129). Pas de serveur (tests) : une boucle à soi."""
    if _loop is not None and _loop.is_running():
        asyncio.run_coroutine_threadsafe(coroutine, _loop).result()
    else:
        asyncio.run(coroutine)


def _on_view_shown(session, view_id: int) -> None:
    """Repousse la couleur COURANTE des projecteurs suivis par les widgets de cette vue, et le niveau
    réel de ses faders de général et de submaster.

    Sans ça, un pad qui reflète un projecteur garderait sa couleur configurée jusqu'au
    prochain envoi DMX fortuit (cf. BUG-019). Le noyau nous prévient qu'une vue s'affiche ;
    on lui rend une couleur par widget, il la passe à qui sait l'allumer."""
    from sqlmodel import select

    from models import Widget

    from .api import fixture_color

    by_fixture = {f.id: f for f in dmx_entities.fixtures(session)}
    for widget in session.exec(select(Widget).where(Widget.view_id == view_id)).all():
        fixture = by_fixture.get(widget.style.get("fixture_id"))
        if fixture is None:
            continue
        rgb = fixture_color(fixture)
        # Projecteur éteint : on laisse la couleur configurée du widget. Sans elle, on éteint, sinon le
        # bouton garderait la couleur que lui avait donnée la vue d'avant.
        if rgb != (0, 0, 0) or not widget.style.get("color"):
            extensions.led_set(session, widget.id, rgb)
    # Après le pack MIDI (`first=True`) : la position d'un fader physique ne dit pas le niveau qui sort.
    _on_server_loop(faders.show(session, {view_id}))


def _show_check(report) -> None:
    """La vérification avant spectacle : les projecteurs qui se marchent dessus. Un groupe voulu va
    dans ce qui est vérifié : compté comme un problème à chaque spectacle, il ferait ignorer les vrais."""
    for alert in patch.alerts(dmx_entities.fixtures(report.session, report.project_id)):
        if alert.a_corriger:
            report.problem(alert.texte, ("Projecteurs", "/p/fixtures"))
        else:
            report.ok(alert.texte)


_resender = None
_loop: asyncio.AbstractEventLoop | None = None


async def start() -> None:
    global _loop, _resender
    _loop = asyncio.get_running_loop()
    _resender = asyncio.create_task(transport.resend_artnet_forever())
    relance.start()


def stop() -> None:
    relance.stop()
    if _resender is not None:
        _resender.cancel()


def setup(app) -> None:
    extensions.register_device_kind("dmx_artnet", "Univers DMX Art-Net")
    # Sans `first` : passe APRÈS le pack qui pose les couleurs configurées, et les écrase là où
    # un projecteur est réellement piloté.
    extensions.on("view_shown", _on_view_shown)
    extensions.register_device_kind(
        "dmx_usb", "Interface DMX USB", port_key="port", list_ports=lambda: transport.list_serial_ports()
    )
    entity_registry.register(
        "fixture", dmx_entities.list_fixtures, dmx_entities._validate_fixture,
        label="Projecteurs", fields=dmx_entities._FIXTURE_FIELDS, editable=True, page="/p/fixtures",
    )
    entity_registry.register(
        "fixture_profile", dmx_entities.list_fixture_profiles, dmx_entities._validate_fixture_profile,
        label="Modèles de projecteur", fields=dmx_entities._PROFILE_FIELDS, editable=True,
        scoped=False,
    )
    entity_registry.register(
        "scene", dmx_entities.list_scenes, dmx_entities._validate_scene,
        label="Mémoires", fields=dmx_entities._SCENE_FIELDS, editable=True, page="/p/memoires",
    )
    extensions.on("panic", _panic)
    extensions.on("show_check", _show_check)
    extensions.on("sequence_stopped", _sequence_stopped)
    extensions.register_pl_api("dmx", DmxApi)
    extensions.register_pl_api("effects", EffectApi)
    if app is not None:
        app.include_router(router.router)
        app.include_router(router.live_router)
