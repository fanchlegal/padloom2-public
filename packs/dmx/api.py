"""Helper `pl.dmx` exposé aux scripts de l'opérateur, et aux blocs de ce pack.

Déplacé depuis `blocks/pl.py` en R4. Contient aussi l'envoi réel vers un Device
(`send_to_device`, ex-`blocks/handlers/_dmx_send.py`) : c'est ce pack qui sait ce qu'est un
univers Art-Net ou un port USB-DMX.
"""

import asyncio
import time

from sqlmodel import Session

import extensions
import live
from models import Device

from . import entities, grand_master, transport as dmx
from models import Widget
from sqlmodel import select


async def send_to_device(device: Device, channel_values: dict[int, int], session: Session) -> bool:
    """Envoie sur un Device DMX (Art-Net ou USB), diffuse l'état résultant aux Players
    connectés, puis pousse la couleur résultante vers le retour physique éventuel.

    `extensions.led_set` est un puits générique : ce pack calcule une couleur depuis SES
    fixtures, et le pack qui sait parler au matériel (midi) l'allume. Aucun des deux
    n'importe l'autre."""
    # Dernière étape avant le câble : le niveau général (GRANDMASTER-01). Ce qui est diffusé aux
    # Players et poussé vers les LEDs est donc bien ce qui sort réellement, pas ce qui a été
    # demandé — baisser le général éteint aussi les retours, comme la lumière.
    channel_values = grand_master.apply(device.id, channel_values)
    if device.kind == "dmx_artnet":
        dmx.send_artnet(device.config["host"], device.config.get("universe", 0), device.id, channel_values)
    elif device.kind == "dmx_usb":
        dmx.send_usb(device.config["port"], device.id, channel_values, device.config.get("baudrate", 250000))
    else:
        return False

    await live.broadcast({"type": "dmx_state", "device_id": device.id, "channels": channel_values})
    try:
        _push_led_colors(session, device.id, channel_values)
    except Exception:
        pass  # best-effort : le retour physique ne doit jamais faire échouer un envoi DMX
    return True


# Un fondu par canal à la fois : (device_id, canal) -> jeton du fondu qui le pilote. Un nouvel
# envoi (fondu ou non) sur ce canal prend la main, l'ancien fondu s'y arrête net.
# Le jeton dit où chaque canal arrivera (cible du fondu, valeur que l'effet rendra) : `table.py` y
# lit la valeur d'avant d'un canal pris en plein mouvement. Il se compare avec `is`, jamais `==`.
_fade_owner: dict[tuple[int, int], dict[tuple[int, int], int]] = {}
# > outputs.dmx.USB_MIN_INTERVAL, sinon le throttle USB pourrait avaler la dernière image du fondu.
FADE_STEP = 0.05  # ponytail: 20Hz fixe, ajuster (et le throttle USB) si les fondus paraissent saccadés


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


def _progress(elapsed: float, fade: float) -> float:
    return 1.0 if elapsed >= fade else elapsed / fade


class DmxApi:
    def __init__(self, session: Session) -> None:
        self._session = session

    async def _send_now(self, device: Device, channel_values: dict[int, int]) -> None:
        if not await send_to_device(device, channel_values, self._session):
            raise ValueError(f"Device {device.id} n'est pas un device DMX (kind={device.kind})")

    async def send(self, device_id: int, channel_values: dict[int, int], fade: float = 0.0) -> None:
        """`fade` (secondes) : interpole depuis la valeur courante du buffer jusqu'à la cible.
        Rend la main à la fin du fondu, pour qu'une sortie `success` s'enchaîne après."""
        device = self._session.get(Device, device_id)
        if device is None:
            raise ValueError(f"Device {device_id} introuvable")
        if fade <= 0:
            for channel in channel_values:
                _fade_owner.pop((device_id, channel), None)
            await self._send_now(device, channel_values)
            return

        await self._fade(device, channel_values, dict.fromkeys(channel_values, fade), fade)

    async def _fade(
        self, device: Device, channel_values: dict[int, int], fades: dict[int, float], duration: float
    ) -> None:
        """Le fondu de `send`, avec un temps par canal (0 = saute). Un canal arrivé reste tenu jusqu'à
        `duration`, le plus long de ces temps : le fondu se reprend et se termine d'un bloc."""
        device_id = device.id
        targets = {ch: v for ch, v in channel_values.items() if 1 <= ch <= 512}
        # Le fondu interpole sur les valeurs DEMANDÉES, pas sur le buffer réellement envoyé :
        # général baissé, celui-ci est déjà atténué et le fondu partirait trop bas vers une cible
        # qui ne l'est pas (GRANDMASTER-01). Repli sur le buffer pour un canal jamais écrit.
        requested = grand_master.requested(device_id)
        current = dmx.get_channels(device_id)
        start = {ch: requested.get(ch, current[ch - 1]) for ch in targets}
        token = {(device_id, channel): value for channel, value in targets.items()}
        for channel in targets:
            _fade_owner[(device_id, channel)] = token
        started = time.monotonic()
        try:
            while True:
                elapsed = min(duration, time.monotonic() - started)
                frame = {
                    ch: round(start[ch] + (target - start[ch]) * _progress(elapsed, fades[ch]))
                    for ch, target in targets.items()
                    if _fade_owner.get((device_id, ch)) is token
                }
                if not frame:
                    # Repris par un autre envoi (ou panic) : le fondu n'a pas abouti, le flow
                    # s'arrête là comme un delay coupé (cf. engine.py) au lieu d'émettre `success`.
                    raise asyncio.CancelledError("fondu interrompu")
                await self._send_now(device, frame)
                if elapsed >= duration:
                    return
                await asyncio.sleep(FADE_STEP)
        finally:
            for channel in targets:
                if _fade_owner.get((device_id, channel)) is token:
                    del _fade_owner[(device_id, channel)]


# Delays en cours (futures), pour que `panic` les coupe : sans ça, un "delay -> DMX" posé avant le
# panic se déclencherait quand même après.
_pending_waits: set[asyncio.Future] = set()


def fixture_color(fixture: entities.Fixture) -> tuple[int, int, int]:
    """Couleur résolue depuis les canaux DMX live de la Fixture — même principe
    que le widget Light côté frontend, mais côté backend : pas besoin d'attendre le WebSocket
    pour allumer un pad physique."""
    channels = dmx.get_channels(fixture.device_id)

    def value(role: str) -> int | None:
        offset = fixture.roles.get(role)
        if offset is None:
            return None
        index = fixture.base_channel + offset - 1
        return channels[index] if 0 <= index < len(channels) else 0

    dimmer = value("dimmer")
    colour = [value(role) for role in ("red", "green", "blue", "white", "amber")]
    if all(c is None for c in colour):
        return (dimmer or 0,) * 3
    # Même mélange que `liveFixtureBeam` (ui/fixture-color.ts) : le blanc pousse les trois teintes,
    # l'ambre le rouge et le vert, et le gradateur multiplie le tout (BUG-064, BUG-148).
    red, green, blue, white, amber = (c or 0 for c in colour)
    mix = (red + white + amber, green + white + amber * 0.6, blue + white)
    scale = min(1, 255 / (max(mix) or 1)) * (255 if dimmer is None else dimmer) / 255
    return round(mix[0] * scale), round(mix[1] * scale), round(mix[2] * scale)


def scene_color(session: Session, scene) -> tuple[int, int, int]:
    """La couleur qu'une mémoire produirait si on la rappelait — pour colorer le pad qui la
    rappelle, à l'écran comme sur le contrôleur.

    Même lecture que `fixture_color`, mais sur les valeurs ENREGISTRÉES au lieu des canaux live.
    On prend la fixture la plus lumineuse de la mémoire : une mémoire éclaire rarement tout, et
    c'est sa dominante qui renseigne l'opérateur. Une mémoire vide, ou qui ne touche aucun canal
    de couleur, rend du noir — donc un pad éteint, ce qui est l'information juste.
    """
    stored = {(e["device_id"], e["channel"]): e["value"] for e in scene.entries}
    best: tuple[int, int, int] | None = None
    best_rank = (-1, -1, 0)
    for fixture in sorted(entities.fixtures(session), key=lambda f: f.id):
        def value(role: str) -> int | None:
            offset = fixture.roles.get(role)
            if offset is None:
                return None
            return stored.get((fixture.device_id, fixture.base_channel + offset))

        r, g, b = value("red"), value("green"), value("blue")
        if r is None and g is None and b is None:
            dimmer = value("dimmer")
            if dimmer is None:
                continue
            r = g = b = dimmer
        candidate = (r or 0, g or 0, b or 0)
        # Départage STABLE quand plusieurs projecteurs sont patchés à la même adresse : celui
        # dont la mémoire touche le plus de canaux l'explique le mieux ; à égalité, le plus
        # lumineux ; à égalité encore, le plus petit id, pour que la couleur ne dépende pas de
        # l'ordre de lecture. Un patch superposé reste ambigu par nature — deux projecteurs
        # lisent les mêmes canaux avec des rôles différents, et rien ne dit lequel est branché.
        covered = sum(1 for offset in fixture.roles.values()
                      if (fixture.device_id, fixture.base_channel + offset) in stored)
        rank = (covered, sum(candidate), -fixture.id)
        if rank > best_rank:
            best_rank, best = rank, candidate
    return best or (0, 0, 0)


def _push_led_colors(session: Session, device_id: int, channel_values: dict[int, int]) -> None:
    """Après un envoi DMX, rafraîchit le retour physique des widgets qui suivent un projecteur
    de ce device (`style.fixture_id`).

    Ce pack sait calculer une couleur depuis ses projecteurs ; il ne sait pas allumer quoi que
    ce soit. Il la donne au noyau (`extensions.led_set`), qui la passe au pack capable de le
    faire (MIDI, sur un pad RGB) — ou à personne si ce pack est retiré. Aucun des deux packs
    n'importe l'autre (cf. DEC-81)."""
    touched = set(channel_values)
    concerned = [f for f in entities.fixtures(session) if f.device_id == device_id]
    if not concerned:
        return
    widgets: list[Widget] | None = None
    for fixture in concerned:
        if not ({fixture.base_channel + o for o in fixture.roles.values()} & touched):
            continue
        if widgets is None:
            widgets = list(session.exec(select(Widget)).all())
        rgb = fixture_color(fixture)
        for widget in widgets:
            if widget.style.get("fixture_id") == fixture.id:
                extensions.led_set(session, widget.id, rgb)
