"""Lecture audio (sounddevice + soundfile).

Un "canal" (au sens logiciel, pas une sortie matérielle) identifie un groupe
de lecture : en mode exclusif, démarrer une lecture sur un canal coupe la
précédente (et les tâches qui lui sont rattachées via `linked_task`, ex. une
branche "on_start" -> delay -> cue lumière) ; en mode superposé, elles
cohabitent — cf. CAHIER_DES_CHARGES.md §6.4 et .dev/DECISIONS.md DEC-05.

La sortie matérielle (quelle carte son) est un réglage global au process
(`_output_device`, cf. `list_output_devices`/`get_output_device`/
`set_output_device`), pas un champ par bloc — même choix que padloom v1
(`server/actions/audio.py`). Les fichiers (chemins, liste, import, forme d'onde,
métadonnées) sont gérés par `audio_files.py`.

La lecture réelle n'est pas déclenchée automatiquement par les tests de ce
projet : elle produirait un son audible sur la machine qui l'exécute. La
logique de canal/exclusivité est testée avec un lecteur factice injectable
(`_player`, cf. tests/test_outputs_audio.py) ; le lecteur réel
(`_SoundDevicePlayer`) est à valider par François sur sa machine.
"""

import asyncio
import os
from collections import OrderedDict
from dataclasses import dataclass, field
from typing import Callable

# La bibliothèque de fichiers vit dans audio_files.py ; réexportée ici pour que `audio.list_files`,
# `audio.resolve_audio_path`... restent l'API de ce module (routeur, tests).
from .files import (  # noqa: F401
    AudioFileTooLargeError,
    AudioFolderNotEmptyError,
    AudioPathExistsError,
    InvalidAudioPathError,
    UnsupportedAudioFileError,
    compute_waveform,
    list_files,
    read_metadata,
    resolve_audio_path,
    create_folder,
    delete_entry,
    move_entry,
    save_uploaded_file,
)

# Fichiers décodés gardés en mémoire (float32) : un mp3/flac de plusieurs minutes met du temps à
# décoder, ce qui retardait le son après l'appui. Rempli par `preload` ET par toute lecture
# (un 2e appui est donc instantané) ; le plus ancien est évincé au-delà du budget.
AUDIO_CACHE_BYTES = int(os.environ.get("AUDIO_CACHE_MB", "1024")) * 1024 * 1024
_cache: "OrderedDict[str, tuple[int | None, object, int]]" = OrderedDict()  # chemin -> (mtime, données, samplerate)

# Sortie audio matérielle sélectionnée (None = sortie système par défaut). Un
# seul réglage pour tout le process, comme padloom v1 (server/actions/audio.py) —
# pas un champ par bloc, ça n'a pas de sens d'avoir 10 cues qui sortent chacune
# sur une carte son différente. ponytail : non persisté, un redémarrage du
# serveur revient au défaut système ; ajouter une persistance si besoin réel.
_output_device: int | str | None = None


def list_output_devices() -> list[dict]:
    import sounddevice as sd

    default_index = sd.default.device[1]
    return [
        {"index": i, "name": d["name"], "is_default": i == default_index}
        for i, d in enumerate(sd.query_devices())
        if d["max_output_channels"] > 0
    ]


def get_output_device() -> int | str | None:
    return _output_device


def set_output_device(device: int | str | None) -> None:
    global _output_device
    _output_device = device


@dataclass
class _PlaybackState:
    """Position/pause d'une lecture en cours — lue et écrite depuis le thread
    audio (callback PortAudio) ET depuis la boucle asyncio (pause/resume/seek
    appelés par un bloc ou l'endpoint `/api/audio/seek`). `position`/`paused`
    sont de simples int/bool : sous CPython le GIL rend chaque accès atomique,
    même sans lock — même niveau de rigueur que `position`/`peak` déjà mutés
    depuis le callback ailleurs dans ce fichier (pas de nouveau mécanisme)."""

    samplerate: int
    total_frames: int
    position: int = 0
    paused: bool = False
    # Looper "à la Ableton" (DEC-45) : `loop_start` posé en marquant le début
    # pendant la lecture, `loop_end` en marquant la fin — dès que les deux sont
    # posés (`loop_end` > `loop_start`), le callback revient à `loop_start`
    # sample-accurate dès qu'il atteint `loop_end`, jamais par un seek externe
    # périodique (qui produirait un décrochage audible à chaque boucle).
    loop_start: int | None = None
    loop_end: int | None = None
    # Facteur multiplicatif appliqué aux échantillons dans le callback (0.0-1.0) —
    # réglable au départ (`play(volume=...)`) et en direct (`set_volume`).
    volume: float = 1.0
    # Ouverture des filtres : 1.0 = ouvert (rien n'est filtré), 0.0 = fermé. Le passe-bas coupe
    # alors les aigus, le passe-haut le grave. Les deux sont INDÉPENDANTS et se cumulent : les
    # poser tous les deux fait un passe-bande dont on règle chaque bord séparément.
    # Réglés en direct par `set_lowpass`/`set_highpass`, lus par le callback. Même contrat que
    # `volume` — l'état des filtres vit dans le callback, pas ici (cf. `dsp.Filter`).
    lowpass: float = 1.0
    highpass: float = 1.0
    # Égaliseur trois bandes : 0.5 = son intact, 0 = bande creusée, 1 = bande poussée. Se cumule
    # avec les filtres. Réglé par `set_eq`, appliqué dans le callback (cf. `dsp.Filter`).
    eq_low: float = 0.5
    eq_mid: float = 0.5
    eq_high: float = 0.5
    # Écho et reverb : `*_mix` à 0 court-circuite l'effet (rien ne tourne). Les autres réglages
    # viennent des champs du bloc, qui les pose tous d'un coup — cf. `set_delay`/`set_reverb`.
    delay_mix: float = 0.0
    delay_time_ms: float = 375.0
    delay_feedback: float = 0.35
    reverb_mix: float = 0.0
    reverb_size: float = 0.6
    reverb_damping: float = 0.5


@dataclass
class _ChannelState:
    task: asyncio.Task | None = None
    linked_tasks: list[asyncio.Task] = field(default_factory=list)
    playback: _PlaybackState | None = None
    # Widget qui a lancé la lecture en cours — pour qu'un pad d'une banque de chansons
    # (AUDIO-BANK-01) sache si CE canal joue déjà SON fichier (pause/reprise) ou celui
    # d'un autre pad (coupe et relance), même esprit que `status()`.
    widget_id: int | None = None


_channels: dict[str, _ChannelState] = {}


def _decode(resolved: str):
    import soundfile as sf

    data, samplerate = sf.read(resolved, dtype="float32")
    data.flags.writeable = False  # partagé entre lectures simultanées du même fichier
    return data, samplerate


async def load(file_path: str):
    """(données, samplerate) — depuis le cache si le fichier n'a pas changé, sinon décodé puis mis en cache."""
    resolved = resolve_audio_path(file_path)
    try:
        mtime: int | None = os.stat(resolved).st_mtime_ns
    except OSError:
        mtime = None  # le décodage ci-dessous remontera l'erreur habituelle
    hit = _cache.get(resolved)
    if hit is not None and hit[0] == mtime:
        _cache.move_to_end(resolved)
        return hit[1], hit[2]
    data, samplerate = await asyncio.to_thread(_decode, resolved)
    _cache[resolved] = (mtime, data, samplerate)
    _cache.move_to_end(resolved)
    while len(_cache) > 1 and sum(entry[1].nbytes for entry in _cache.values()) > AUDIO_CACHE_BYTES:
        _cache.popitem(last=False)
    return data, samplerate


async def preload(file_path: str) -> None:
    await load(file_path)


# 20 images par seconde. Assez pour que le vumètre et le spectre bougent de façon continue :
# en dessous, l'écran redessine à 60 Hz mais n'a rien de neuf à montrer entre deux valeurs, et
# ça se voit — un escalier, pas une aiguille. C'était 0,25 s (repris de padloom v1), ce qui suffit
# à un affichage de minutage mais pas à un niveau qui danse.
_PROGRESS_INTERVAL_SECONDS = 0.05

# Les pads physiques, eux, ne suivent pas cette cadence : un pad n'a que 8 paliers, et chaque
# poussée coûte une lecture de liaison par case plus un SysEx par paquet de 16, espacés de 10 ms
# (BUG-018/BUG-020). Une image sur deux, soit 10 Hz, c'est déjà 2,5 fois plus vif qu'avant.
_LED_EVERY_N_TICKS = 2


class _SoundDevicePlayer:
    async def play(
        self,
        file_path: str,
        widget_id: int | None = None,
        channel: str = "principal",
        start_at: float = 0.0,
        volume: float = 1.0,
        on_ready: "Callable[[_PlaybackState], None] | None" = None,
    ) -> None:
        """`sd.OutputStream` explicite (callback + position/niveau suivis nous-mêmes)
        plutôt que la petite API "convenience" `sd.play()`/`wait()`/`stop()` utilisée
        jusqu'ici : cette dernière est un singleton global documenté comme
        incompatible avec des lectures superposées (deux canaux = deux `sd.play()`
        concurrents se marchent dessus, cause du gel serveur de BUG-021). Un
        `OutputStream` par lecture est indépendant, et permet en prime de connaître
        la position/le niveau réels pour les widgets Meter/AudioPlayer (`widget_id`),
        repris de padloom v1 qui utilisait déjà ce mécanisme."""
        import numpy as np
        import sounddevice as sd

        from . import dsp

        data, samplerate = await load(file_path)
        channels = data.shape[1] if data.ndim > 1 else 1
        total_frames = len(data)
        duration = (total_frames / samplerate) if samplerate else 0.0

        playback = _PlaybackState(samplerate=samplerate, total_frames=total_frames)
        playback.position = max(0, min(total_frames, int(start_at * samplerate)))
        playback.volume = max(0.0, min(1.0, volume))
        peak = 0.0
        lowpass = dsp.Filter(samplerate, channels, "low")
        highpass = dsp.Filter(samplerate, channels, "high")
        eq = [(band, dsp.Filter(samplerate, channels, band)) for band in _EQ_BANDS]
        delay = dsp.Delay(samplerate)
        reverb = dsp.Reverb(samplerate)
        finished = asyncio.Event()
        loop = asyncio.get_running_loop()

        def callback(outdata, frames, _time_info, _status) -> None:
            # Sample-accurate : une seule invocation de callback peut traverser
            # la fin de boucle (voire, pour une boucle très courte, plusieurs
            # tours) — on remplit `outdata` par morceaux successifs plutôt que
            # de renvoyer un `outdata` tronqué et de compter sur l'appel
            # suivant, ce qui produirait un décrochage audible à chaque tour
            # (cf. DEC-45 : pas de seek() externe périodique pour boucler).
            nonlocal peak
            if playback.paused:
                outdata[:] = 0
                return
            written = 0
            while written < frames:
                has_loop = playback.loop_start is not None and playback.loop_end is not None
                limit = playback.loop_end if has_loop else total_frames
                available = max(0, limit - playback.position)
                take = min(frames - written, available)
                if take > 0:
                    chunk = data[playback.position : playback.position + take]
                    # Les filtres d'abord : le pic et l'écriture portent sur ce qu'on ENTEND.
                    chunk = lowpass.process(chunk, playback.lowpass)
                    chunk = highpass.process(chunk, playback.highpass)
                    for band, flt in eq:
                        chunk = flt.process(chunk, getattr(playback, band))
                    # Filtres d'abord, espace ensuite : on met en écho ce qu'on a filtré, pas
                    # l'inverse — c'est l'ordre d'une console, et l'inverse filtrerait la queue.
                    chunk = delay.process(
                        chunk, playback.delay_mix, playback.delay_time_ms, playback.delay_feedback
                    )
                    chunk = reverb.process(
                        chunk, playback.reverb_mix, playback.reverb_size, playback.reverb_damping
                    )
                    peak = max(peak, float(np.abs(chunk).max()) * playback.volume)
                    shaped = chunk.reshape(-1, channels) if channels > 1 else chunk.reshape(-1, 1)
                    outdata[written : written + take] = shaped * playback.volume
                    playback.position += take
                    written += take
                if playback.position >= limit:
                    if has_loop and playback.loop_start < limit:
                        playback.position = playback.loop_start
                        continue
                    # Fin réelle du fichier, ou boucle invalide (garde-fou —
                    # ne devrait jamais arriver, `loop_mark_end` valide déjà
                    # loop_end > loop_start ; jamais de spin sans fin sur ce
                    # thread audio temps réel, quoi qu'il arrive).
                    if has_loop:
                        playback.loop_start = None
                        playback.loop_end = None
                    outdata[written:] = 0
                    raise sd.CallbackStop()

        def on_finished() -> None:
            # Callback rtmidi-like : thread PortAudio, jamais l'event loop —
            # rebascule via call_soon_threadsafe (même précaution que midi_dispatch.py).
            loop.call_soon_threadsafe(finished.set)

        stream = sd.OutputStream(
            samplerate=samplerate,
            channels=channels,
            device=_output_device,
            callback=callback,
            finished_callback=on_finished,
        )
        if on_ready is not None:
            on_ready(playback)

        async def broadcast_progress() -> None:
            nonlocal peak
            import live

            from . import dsp, pads, spectrum

            led_paused: bool | None = None
            tick = 0
            while not finished.is_set():
                if playback.paused != led_paused:
                    led_paused = playback.paused
                    _led_state(widget_id, "paused" if led_paused else "playing")
                await asyncio.sleep(_PROGRESS_INTERVAL_SECONDS)
                level = min(1.0, peak)
                peak = 0.0
                # Le spectre est relu depuis les échantillons déjà joués (`data` est en
                # cache, la position suffit) : rien à accumuler dans le callback temps réel.
                # Pause = silence en sortie, donc un spectre plat, pas la dernière image figée.
                bands = (
                    [0.0] * spectrum.BAND_COUNT
                    if playback.paused
                    else spectrum.band_levels(
                        # Le spectre montre ce qu'on ENTEND : mêmes aigus coupés qu'à la sortie.
                        dsp.apply_once(
                            data[max(0, playback.position - spectrum.WINDOW_FRAMES) : playback.position],
                            samplerate,
                            {
                                "low": playback.lowpass,
                                "high": playback.highpass,
                                **{band: getattr(playback, band) for band in _EQ_BANDS},
                            },
                        ),
                        samplerate,
                        playback.volume,
                    )
                )
                await live.broadcast(
                    {
                        "type": "audio_progress",
                        "widget_id": widget_id,
                        "channel": channel,
                        "file": file_path,
                        "elapsed": round(playback.position / samplerate, 2) if samplerate else 0.0,
                        "duration": round(duration, 2),
                        "level": round(level, 4),
                        "bands": bands,
                        # Pour la banque de chansons (AUDIO-BANK-01) : distinguer un pad en pause
                        # d'un pad qui joue un passage silencieux (level bas dans les deux cas).
                        "paused": playback.paused,
                    }
                )
                # Les cases de spectre posées sur un contrôleur : hors boucle asyncio, les
                # envois MIDI s'espacent avec des `sleep` bloquants (cf. BUG-018/BUG-020).
                tick += 1
                if tick % _LED_EVERY_N_TICKS == 0:
                    await asyncio.to_thread(pads.push, channel, bands)

        stream.start()
        progress_task = asyncio.create_task(broadcast_progress()) if widget_id is not None else None
        try:
            await finished.wait()
        except asyncio.CancelledError:
            # `.abort()` coupe immédiatement (contrairement à `.stop()`, qui laisse
            # le buffer en cours se terminer) — annuler CETTE tâche asyncio seule
            # n'arrête jamais le flux PortAudio réel sous-jacent (cf. BUG-010).
            stream.abort()
            raise
        finally:
            if progress_task is not None:
                progress_task.cancel()
            stream.close()
            if widget_id is not None:
                # Widgets Meter/AudioPlayer : signal de fin pour effacer la barre/le
                # niveau au lieu de rester figés sur la dernière valeur diffusée.
                import live

                _led_state(widget_id, "rest")
                # Les cases de spectre reviennent à leur couleur de repos. Synchrone, comme
                # `_led_state` juste au-dessus : sur une lecture ANNULÉE (bloc Arrêt), un
                # `await` de ce `finally` ne s'exécuterait pas et les pads resteraient allumés.
                from . import pads, spectrum

                pads.push(channel, [0.0] * spectrum.BAND_COUNT)
                await live.broadcast(
                    {
                        "type": "audio_progress",
                        "widget_id": widget_id,
                        "channel": channel,
                        "file": file_path,
                        "elapsed": 0.0,
                        "duration": round(duration, 2),
                        "level": 0.0,
                        "bands": [],
                        "finished": True,
                    }
                )


_LED_PLAYING = (239, 68, 68)  # même rouge que le widget pad à l'écran
_LED_PAUSED = (245, 158, 11)  # même orange


def _rest_rgb(session, widget_id: int) -> tuple[int, int, int]:
    """Couleur de repos du pad : sa `style.color` configurée (comme à l'écran), noir sinon."""
    from models import Widget

    widget = session.get(Widget, widget_id)
    color = ((widget.style or {}).get("color") if widget else None) or ""
    color = color.lstrip("#")
    try:
        return int(color[0:2], 16), int(color[2:4], 16), int(color[4:6], 16)
    except ValueError:
        return (0, 0, 0)


def _led_state(widget_id: int, state: str) -> None:
    """Reflète l'état de lecture d'un pad sur son bouton physique (playing/paused/rest).
    Sans puits LED ou sans déclencheur MIDI sur le widget, ne fait rien (cf. `extensions.led_set`)."""
    import extensions
    from db import engine as db_engine
    from sqlmodel import Session

    with Session(db_engine) as session:
        rgb = _LED_PLAYING if state == "playing" else _LED_PAUSED if state == "paused" else _rest_rgb(session, widget_id)
        extensions.led_set(session, widget_id, rgb)


_player = _SoundDevicePlayer()  # remplacé par un lecteur factice dans les tests


async def _cancel_pending(state: _ChannelState) -> None:
    pending = [t for t in (state.task, *state.linked_tasks) if t is not None and not t.done()]
    state.linked_tasks.clear()
    for task in pending:
        task.cancel()
    if pending:
        await asyncio.gather(*pending, return_exceptions=True)


async def play(
    file_path: str,
    channel: str = "principal",
    mode: str = "exclusive",
    linked_task: asyncio.Task | None = None,
    widget_id: int | None = None,
    start_at: float = 0.0,
    volume: float = 1.0,
) -> None:
    # `linked_task` (ex. la branche "on_start" d'un audio_output) n'est rattachée
    # au canal QU'APRÈS le nettoyage de l'occupant précédent — sinon une lecture
    # exclusive s'annulerait elle-même dès qu'on vient de lier sa propre tâche.
    state = _channels.setdefault(channel, _ChannelState())
    if mode == "exclusive":
        await _cancel_pending(state)
    if linked_task is not None:
        state.linked_tasks.append(linked_task)
    state.task = asyncio.current_task()
    state.playback = None
    state.widget_id = widget_id
    try:
        # `widget_id` : diffusion de la progression (élapsé/durée/niveau) sur `/ws`
        # pour les widgets Meter/AudioPlayer — cf. WIDGET-METER-01/WIDGET-AUDIOPLAYER-01.
        # `on_ready` : expose la position/pause de CETTE lecture à pause()/resume()/
        # seek() ci-dessous pendant qu'elle tourne encore (le `_player.play` ne
        # revient qu'à la toute fin) — cf. .dev/DECISIONS.md DEC-43.
        await _player.play(
            file_path,
            widget_id=widget_id,
            channel=channel,
            start_at=start_at,
            volume=volume,
            on_ready=lambda pb: setattr(state, "playback", pb),
        )
    finally:
        state.playback = None


def status(channel: str) -> str:
    """"stopped" / "playing" / "paused" — pour un bloc qui doit décider quoi
    faire d'un appui (ex. `audio_toggle`) sans dupliquer cette logique."""
    state = _channels.get(channel)
    if state is None or state.task is None or state.task.done():
        return "stopped"
    if state.playback is not None and state.playback.paused:
        return "paused"
    return "playing"


def current_widget(channel: str) -> int | None:
    """Widget à l'origine de la lecture en cours sur ce canal (None si le canal est arrêté ou si
    la lecture n'a pas de widget associé) — cf. `_ChannelState.widget_id`."""
    state = _channels.get(channel)
    if state is None or state.task is None or state.task.done():
        return None
    return state.widget_id


def pause(channel: str) -> None:
    state = _channels.get(channel)
    if state is not None and state.playback is not None:
        state.playback.paused = True


def resume(channel: str) -> None:
    state = _channels.get(channel)
    if state is not None and state.playback is not None:
        state.playback.paused = False


def playback_of(channel: str) -> "_PlaybackState | None":
    """La lecture en cours sur ce canal (None si rien ne joue) — sert à un fondu de sortie à
    reconnaître SA lecture, et à ne pas toucher un son lancé sur le canal entre-temps."""
    state = _channels.get(channel)
    return state.playback if state is not None else None


def set_volume(channel: str, volume: float) -> None:
    """Change le volume d'une lecture en cours (sans effet sur un canal inactif) —
    cf. bloc `audio_set_volume`, appelable depuis n'importe quel pad, pas
    seulement celui qui a lancé la lecture."""
    state = _channels.get(channel)
    if state is not None and state.playback is not None:
        state.playback.volume = max(0.0, min(1.0, volume))


def set_lowpass(channel: str, position: float) -> None:
    """Ouvre ou ferme le passe-bas d'une lecture en cours (sans effet sur un canal inactif) —
    1.0 = ouvert, rien n'est filtré ; 0.0 = fermé, il ne reste que le grave. Cf. bloc
    `audio_lowpass`, appelable depuis n'importe quel pad ou fader."""
    state = _channels.get(channel)
    if state is not None and state.playback is not None:
        state.playback.lowpass = max(0.0, min(1.0, position))


def set_highpass(channel: str, position: float) -> None:
    """Ouvre ou ferme le passe-haut d'une lecture en cours (sans effet sur un canal inactif) —
    1.0 = ouvert, rien n'est filtré ; 0.0 = fermé, le grave a disparu. Indépendant du passe-bas :
    régler les deux fait un passe-bande. Cf. bloc `audio_highpass`."""
    state = _channels.get(channel)
    if state is not None and state.playback is not None:
        state.playback.highpass = max(0.0, min(1.0, position))


_EQ_BANDS = ("eq_low", "eq_mid", "eq_high")


def set_eq(channel: str, band: str, gain: float) -> None:
    """Règle une bande de l'égaliseur d'une lecture en cours (sans effet sur un canal inactif) —
    0.5 = son intact, 0 = bande presque coupée, 1 = bande poussée. `band` vaut `eq_low`, `eq_mid`
    ou `eq_high` ; chaque bande a son propre bloc et son propre verbe de `pl.audio`."""
    assert band in _EQ_BANDS, band
    state = _channels.get(channel)
    if state is not None and state.playback is not None:
        setattr(state.playback, band, max(0.0, min(1.0, gain)))


def set_delay(channel: str, mix: float, time_ms: float, feedback: float) -> None:
    """Règle l'écho d'une lecture en cours (sans effet sur un canal inactif). `mix` à 0 coupe
    l'effet ; le son sec passe toujours en entier, `mix` ajoute les répétitions par dessus.
    Cf. bloc `audio_delay`."""
    state = _channels.get(channel)
    if state is not None and state.playback is not None:
        state.playback.delay_mix = max(0.0, min(1.0, mix))
        state.playback.delay_time_ms = max(1.0, min(2000.0, time_ms))
        state.playback.delay_feedback = max(0.0, min(0.95, feedback))


def set_reverb(channel: str, mix: float, size: float, damping: float) -> None:
    """Règle la reverb d'une lecture en cours (sans effet sur un canal inactif). `mix` à 0 coupe
    l'effet ; `size` allonge la queue, `damping` lui fait perdre ses aigus plus vite.
    Cf. bloc `audio_reverb`."""
    state = _channels.get(channel)
    if state is not None and state.playback is not None:
        state.playback.reverb_mix = max(0.0, min(1.0, mix))
        state.playback.reverb_size = max(0.0, min(1.0, size))
        state.playback.reverb_damping = max(0.0, min(1.0, damping))


def seek(channel: str, seconds: float) -> None:
    state = _channels.get(channel)
    if state is None or state.playback is None:
        return
    pb = state.playback
    pb.position = max(0, min(pb.total_frames, int(seconds * pb.samplerate)))


def loop_mark_start(channel: str) -> None:
    """Looper "à la Ableton" (DEC-45) : capture la position actuelle comme
    début de boucle. Efface une éventuelle fin déjà marquée — reposer un
    début désactive la boucle en cours plutôt que d'en garder une périmée."""
    state = _channels.get(channel)
    if state is None or state.playback is None:
        return
    state.playback.loop_start = state.playback.position
    state.playback.loop_end = None


def loop_mark_end(channel: str) -> bool:
    """Capture la position actuelle comme fin de boucle et active le bouclage
    — seulement si un début a déjà été marqué et que la fin lui est
    postérieure. Renvoie False (ignoré, aucune boucle activée) sinon : le
    seul endroit qui valide `loop_end > loop_start`, jamais fait confiance
    au callback audio temps réel (cf. garde-fou dans `_SoundDevicePlayer`)."""
    state = _channels.get(channel)
    if state is None or state.playback is None:
        return False
    pb = state.playback
    if pb.loop_start is None or pb.position <= pb.loop_start:
        return False
    pb.loop_end = pb.position
    return True


def loop_clear(channel: str) -> None:
    state = _channels.get(channel)
    if state is not None and state.playback is not None:
        state.playback.loop_start = None
        state.playback.loop_end = None


def stop(channel: str) -> None:
    state = _channels.get(channel)
    if state is None:
        return
    for task in (state.task, *state.linked_tasks):
        if task is not None and not task.done():
            task.cancel()
    state.linked_tasks.clear()


def stop_all() -> None:
    for channel in list(_channels):
        stop(channel)
