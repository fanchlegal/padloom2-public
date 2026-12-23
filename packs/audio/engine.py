"""Lecture audio (sounddevice + soundfile).

Un "canal" (au sens logiciel, pas une sortie matérielle) identifie un groupe
de lecture : en mode exclusif, démarrer une lecture sur un canal coupe la
précédente (et les tâches qui lui sont rattachées via `linked_task`, ex. une
branche "on_start" -> delay -> cue lumière) ; en mode superposé, elles
cohabitent — cf. CAHIER_DES_CHARGES.md §6.4 et .dev/DECISIONS.md DEC-05.

La sortie matérielle (quelle carte son) est un réglage de l'ordinateur (`sortie.py`),
pas un champ par bloc — même choix que padloom v1 (`server/actions/audio.py`).
Les fichiers (chemins, liste, import, forme d'onde, métadonnées) sont gérés par
`audio_files.py`.

La lecture réelle n'est pas déclenchée automatiquement par les tests de ce
projet : elle produirait un son audible sur la machine qui l'exécute. La
logique de canal/exclusivité est testée avec un lecteur factice injectable
(`_player`, cf. tests/test_outputs_audio.py) ; le lecteur réel
(`_SoundDevicePlayer`) est à valider par François sur sa machine.
"""

import asyncio
import contextvars
import math
import os
import sys
from collections import OrderedDict
from dataclasses import dataclass, field
from typing import Awaitable, Callable

from . import corrections, loudness, sortie
from .excerpt import EDGE_SECONDS, Edge, Excerpt
from .resample import read as read_at_speed

# La bibliothèque de fichiers vit dans audio_files.py ; réexportée ici pour que `audio.list_files`,
# `audio.resolve_audio_path`... restent l'API de ce module (routeur, tests).
from .files import (  # noqa: F401
    AudioFileTooLargeError,
    AudioFolderNotEmptyError,
    AudioPathExistsError,
    InvalidAudioPathError,
    UnreadableAudioFileError,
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
# chemin -> ((mtime, correction en dB), données corrigées, samplerate)
_cache: "OrderedDict[str, tuple[tuple[int | None, float], object, int]]" = OrderedDict()


def check_output() -> str:
    """Le nom de la sortie, après l'avoir ouverte et refermée sans rien jouer ; lève une exception si
    elle n'est plus là. La liste de PortAudio ne suffit pas : figée au démarrage, elle garde une carte
    son débranchée depuis. Si un son joue, la sortie marche : on n'y touche pas."""
    import sounddevice as sd

    device = sortie.index()
    name = sd.query_devices(device, kind="output")["name"]
    if not any(status(channel) == "playing" for channel in list(_channels)):
        sd.check_output_settings(device=device)
    return name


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
    # À virgule dès que la vitesse n'est pas 1 : entre deux échantillons du fichier.
    position: float = 0
    paused: bool = False
    # 1 = normale, 1.05 = 5 % plus vite et plus aigu. Lue par le callback au début de chaque morceau.
    speed: float = 1.0
    # L'instant, à l'horloge de la carte son, où sortira l'échantillon de `position` (cf. `heard`).
    due: float | None = None
    clock: "Callable[[], float] | None" = None
    # Le passage joué, `last` exclu (tout le fichier, sauf pour un extrait), et le nombre de lectures qui
    # restent, celle en cours comprise ; 0 = sans fin. `plays` n'est décompté que par le callback.
    first: int = 0
    last: int | None = None
    plays: int = 1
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
    # Son superposé, un autre s'étant posé dessus : sa part du volume du groupe (BUG-128). Fixée à ce moment-là,
    # et pas recalculée à chaque réglage : un fader descendu à zéro puis remonté doit rendre l'équilibre d'avant.
    share: float = 1.0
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
    # Fondu d'entrée ou de départ (DEC-174), À CÔTÉ du volume et jamais dedans : régler le volume
    # pendant un fondu reste juste, le son arrive au nouveau volume. `fade_pos` (0 = silence, 1 = plein)
    # n'est écrit que par le callback, `fade_step` (par échantillon) que par la boucle asyncio : aucun
    # des deux ne peut effacer ce que l'autre vient de décider. Négatif = ce son s'en va, et le
    # callback termine lui-même la lecture au silence : personne n'a à penser à l'arrêter.
    fade_pos: float = 1.0
    fade_step: float = 0.0
    # Annonce la fin aux écrans et aux pads, une seule fois : dès qu'un autre son prend le groupe,
    # sans attendre que celui-ci se taise. Posé par le lecteur.
    release: "Callable[[], Awaitable[None]] | None" = None

    def __post_init__(self) -> None:
        if self.last is None:
            self.last = self.total_frames

    @property
    def leaving(self) -> bool:
        return self.fade_step < 0

    @property
    def fade_gain(self) -> float:
        # Quart de sinus : à mi-parcours les deux sons sont à -3 dB, sans creux au milieu.
        return math.sin(self.fade_pos * math.pi / 2)


@dataclass
class _ChannelState:
    task: asyncio.Task | None = None
    # La lecture de `task` est finie, même si la tâche vit encore : elle déroule sa sortie `on_end`.
    over: bool = False
    linked_tasks: list[asyncio.Task] = field(default_factory=list)
    playback: _PlaybackState | None = None
    # Le volume demandé au lancement de la lecture en cours : les sons dessous comptent leur part par rapport à lui.
    launch_volume: float = 1.0
    # Widget qui a lancé la lecture en cours — pour qu'un pad d'une banque de chansons
    # (AUDIO-BANK-01) sache si CE canal joue déjà SON fichier (pause/reprise) ou celui
    # d'un autre pad (coupe et relance), même esprit que `status()`.
    widget_id: int | None = None
    # Fondus (DEC-174). Le groupe n'a toujours qu'UNE lecture (ci-dessus) ; ces tâches-ci sont ce qu'un
    # arrêt doit couper en plus : sons en train de partir, sons demandés mais encore en décodage.
    leaving: dict[asyncio.Task, _PlaybackState] = field(default_factory=dict)
    loading: list[asyncio.Task] = field(default_factory=list)
    # Mode superposé : les sons lancés avant la lecture en cours et qui jouent encore dessous, avec leur
    # widget (lecture absente = encore en décodage).
    layers: "dict[asyncio.Task, tuple[_PlaybackState | None, int | None]]" = field(default_factory=dict)

    def playbacks(self) -> list[_PlaybackState]:
        return [p for p in (self.playback, *self.leaving.values()) if p is not None]

    def tasks(self) -> list[asyncio.Task]:
        """Tout ce qui vit encore sur ce groupe."""
        every = (self.task, *self.linked_tasks, *self.loading, *self.leaving, *self.layers)
        return [t for t in every if t is not None and not t.done()]


_channels: dict[str, _ChannelState] = {}

# Les lectures (et branches `on_start`) d'où descend le code en cours. Un bloc posé derrière un son peut
# prendre sa place sur le groupe : il ne doit pas annuler la tâche dans laquelle il tourne (BUG-097).
_lineage: contextvars.ContextVar[frozenset[asyncio.Task]] = contextvars.ContextVar("audio_lineage", default=frozenset())


def _mark_lineage(linked_task: asyncio.Task | None) -> None:
    """À appeler avant toute attente : `linked_task` vient d'être créée et n'a pas encore tourné, ce
    qu'on écrit dans son contexte vaut donc pour tout ce qu'elle lancera."""
    base = _lineage.get()
    _lineage.set(base | {asyncio.current_task()})
    if linked_task is not None:
        linked_task.get_context().run(_lineage.set, base | {linked_task})


def _decode(resolved: str):
    import soundfile as sf

    data, samplerate = sf.read(resolved, dtype="float32")
    data.flags.writeable = False  # partagé entre lectures simultanées du même fichier
    return data, samplerate


async def load(file_path: str):
    """(données, samplerate) — depuis le cache si ni le fichier ni sa correction de volume n'ont changé, sinon
    décodé, corrigé (`corrections.py`), puis mis en cache. Un son en cours garde les données qu'il a reçues."""
    resolved = resolve_audio_path(file_path)
    try:
        mtime: int | None = os.stat(resolved).st_mtime_ns
    except OSError:
        mtime = None  # le décodage ci-dessous remontera l'erreur habituelle
    gain_db = await corrections.gain_for(resolved)
    hit = _cache.get(resolved)
    if hit is not None and hit[0] == (mtime, gain_db):
        _cache.move_to_end(resolved)
        return hit[1], hit[2]
    data, samplerate = await asyncio.to_thread(_decode, resolved)
    if gain_db:
        await asyncio.to_thread(loudness.apply, data, gain_db)
    _cache[resolved] = ((mtime, gain_db), data, samplerate)
    _cache.move_to_end(resolved)
    while len(_cache) > 1 and sum(entry[1].nbytes for entry in _cache.values()) > AUDIO_CACHE_BYTES:
        _cache.popitem(last=False)
    return data, samplerate


async def preload(file_path: str) -> None:
    await load(file_path)


# La réserve de son de la carte. Celle qu'elle propose (15 ms) ne couvre pas les moments où Python est occupé
# ailleurs : un trou s'entend. Plus grande, chaque son partirait avec un retard qu'on sent sous le doigt (BUG-130).
_LATENCY_SECONDS = 0.03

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
        excerpt: Excerpt | None = None,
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
        edge: Edge | None = None
        if excerpt is not None:
            # Avant d'ouvrir la carte son : un passage impossible n'a encore rien coupé.
            playback.first, playback.last = excerpt.bounds(total_frames, samplerate)
            playback.position = playback.first
            playback.plays = int(excerpt.plays)
            edge = Edge(data, playback.first, playback.last, samplerate)
        peak = 0.0
        lowpass = dsp.Filter(samplerate, channels, "low")
        highpass = dsp.Filter(samplerate, channels, "high")
        eq = [(band, dsp.Filter(samplerate, channels, band)) for band in _EQ_BANDS]
        delay = dsp.Delay(samplerate)
        reverb = dsp.Reverb(samplerate)
        finished = asyncio.Event()
        loop = asyncio.get_running_loop()

        def callback(outdata, frames, time_info, _status) -> None:
            # Sample-accurate : une seule invocation de callback peut traverser
            # la fin de boucle (voire, pour une boucle très courte, plusieurs
            # tours) — on remplit `outdata` par morceaux successifs plutôt que
            # de renvoyer un `outdata` tronqué et de compter sur l'appel
            # suivant, ce qui produirait un décrochage audible à chaque tour
            # (cf. DEC-45 : pas de seek() externe périodique pour boucler).
            if playback.paused:
                outdata[:] = 0
                playback.due = None
                return
            fill(outdata, frames)
            # Certains pilotes ne datent pas leurs blocs : ils laissent zéro.
            dac = time_info.outputBufferDacTime if time_info is not None else 0
            playback.due = dac + frames / samplerate if dac > 0 else None

        def fill(outdata, frames) -> None:
            nonlocal peak
            written = 0
            while written < frames:
                has_loop = playback.loop_start is not None and playback.loop_end is not None
                limit = playback.loop_end if has_loop else playback.last
                speed = playback.speed
                position = playback.position if speed != 1 else int(playback.position)
                available = max(0, math.ceil((limit - position) / speed))
                take = min(frames - written, available)
                if take > 0:
                    ending = falling = None
                    if speed != 1:
                        repeats = edge is not None and not has_loop and playback.plays != 1
                        chunk = read_at_speed(data, position, speed, take, edge.seam if repeats else None)
                        if edge is not None and not has_loop and not repeats:
                            falling = edge.falling(position, speed, take)
                    else:
                        chunk = data[position : position + take]
                        ending = edge.within(position, take) if edge is not None and not has_loop else None
                    if ending is not None and playback.plays != 1:
                        chunk = chunk.copy()
                        chunk[ending.start - ending.stop :] = edge.join[ending]
                        ending = None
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
                    shaped = chunk.reshape(-1, channels) * playback.volume
                    step = playback.fade_step
                    if step < 0 or playback.fade_pos < 1:
                        ramp = np.clip(playback.fade_pos + step * np.arange(1, take + 1), 0.0, 1.0)
                        shaped = shaped * np.sin(ramp * np.pi / 2).reshape(-1, 1)
                        playback.fade_pos = float(ramp[-1])
                    if ending is not None:  # après les effets : leur queue s'éteint avec le passage
                        shaped[ending.start - ending.stop :] *= edge.fall[ending]
                    if falling is not None:
                        shaped = shaped * falling
                    peak = max(peak, float(np.abs(shaped).max()))
                    outdata[written : written + take] = shaped
                    playback.position += take * speed
                    written += take
                    if step < 0 and playback.fade_pos <= 0:
                        outdata[written:] = 0
                        raise sd.CallbackStop()
                if playback.position >= limit:
                    # À une autre vitesse, on tombe rarement juste sur la fin : le dépassement est reporté, sinon
                    # chaque tour serait un peu trop long. Plus loin, c'est un déplacement hors de la boucle.
                    over = playback.position - limit
                    over = over if over < speed else 0
                    if has_loop and playback.loop_start < limit:
                        playback.position = playback.loop_start + over
                        continue
                    if not has_loop and playback.plays != 1:
                        if playback.plays:
                            playback.plays -= 1
                        playback.position = playback.first + over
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
            device=sortie.index(),
            latency=_LATENCY_SECONDS,
            callback=callback,
            finished_callback=on_finished,
        )
        playback.clock = lambda: stream.time if stream is not None else 0.0
        released = widget_id is None

        async def release() -> None:
            """Widgets Meter/AudioPlayer : signal de fin pour effacer la barre/le niveau au lieu de
            rester figés sur la dernière valeur diffusée."""
            nonlocal released
            if released:
                return
            released = True
            import live

            from . import pads, spectrum

            _led_state(widget_id, "rest")
            # Les cases de spectre reviennent à leur couleur de repos. Synchrone, comme
            # `_led_state` juste au-dessus : sur une lecture ANNULÉE (bloc Arrêt), un
            # `await` du `finally` ci-dessous ne s'exécuterait pas et les pads resteraient allumés.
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

        playback.release = release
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
                if released:
                    return  # un autre son a pris le groupe : c'est lui qu'on montre désormais
                level = min(1.0, peak)
                peak = 0.0
                # Le spectre est relu depuis les échantillons déjà joués (`data` est en
                # cache, la position suffit) : rien à accumuler dans le callback temps réel.
                # Pause = silence en sortie, donc un spectre plat, pas la dernière image figée.
                read = int(playback.position)
                bands = (
                    [0.0] * spectrum.BAND_COUNT
                    if playback.paused
                    else spectrum.band_levels(
                        # Le spectre montre ce qu'on ENTEND : mêmes aigus coupés qu'à la sortie.
                        dsp.apply_once(
                            data[max(playback.first, read - spectrum.WINDOW_FRAMES) : read],
                            samplerate,
                            {
                                "low": playback.lowpass,
                                "high": playback.highpass,
                                **{band: getattr(playback, band) for band in _EQ_BANDS},
                            },
                        ),
                        samplerate,
                        playback.volume * playback.fade_gain,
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
                        # Le passage joué dans ce fichier : le lecteur audio compte jusqu'à sa fin.
                        "start": round(playback.first / samplerate, 2) if samplerate else 0.0,
                        "end": round(playback.last / samplerate, 2) if samplerate else 0.0,
                        # Les secondes ci-dessus sont celles du fichier : plus vite, il en reste moins à attendre.
                        "speed": playback.speed,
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
            if edge is None or playback.paused:
                stream.abort()
            else:
                # Un extrait se tait en quelques millisecondes au lieu de claquer. Ça finit tout seul à
                # côté : l'arrêt, ou le son qui prend sa place, n'attend pas.
                _leave(playback, EDGE_SECONDS)
                fading_out = asyncio.create_task(_close_when_silent(stream, finished))
                _background.add(fading_out)
                fading_out.add_done_callback(_background.discard)
                stream = None
            raise
        finally:
            playback.due = None  # l'horloge d'un flux fermé ne se lit plus
            if progress_task is not None:
                progress_task.cancel()
            if stream is not None:
                stream.close()
            await release()


async def _close_when_silent(stream, finished: asyncio.Event) -> None:
    try:
        await asyncio.wait_for(finished.wait(), 0.5)
    except TimeoutError:
        pass  # mis en pause entre-temps, ou carte son débranchée : fermer coupe ce qui reste
    finally:
        stream.close()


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
    inside_a_playback = bool(_lineage.get() - {asyncio.current_task()})
    olds = [p for p in (state.playback, *(p for p, _ in state.layers.values())) if p is not None]
    # `while` : une autre lecture exclusive, lancée au même instant, a pu prendre le groupe pendant l'attente.
    while pending := [t for t in state.tasks() if t not in _lineage.get()]:
        _cancel(pending)
        if inside_a_playback:
            # Une des tâches annulées peut attendre la fin de celle-ci : l'attendre bloquerait les deux
            # (BUG-097). Leurs sons se coupent d'eux-mêmes ; seule l'annonce doit passer avant la suite.
            for old in olds:
                if old.release is not None:
                    await old.release()
            break
        await asyncio.gather(*pending, return_exceptions=True)
    state.linked_tasks = [t for t in state.linked_tasks if t in _lineage.get()]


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
    _mark_lineage(linked_task)
    me = asyncio.current_task()
    group_speed = 1.0
    if mode == "exclusive":
        await _cancel_pending(state)
    elif state.task is not None and state.task is not me and not state.task.done():
        if state.over:
            state.linked_tasks.append(state.task)
        else:
            state.layers[state.task] = (state.playback, state.widget_id)
            if state.playback is not None:
                group_speed = state.playback.speed
        for below, _ in state.layers.values():
            if below is not None:
                below.share = below.volume / (volume or 1.0)
    if linked_task is not None:
        state.linked_tasks.append(linked_task)
    state.task = me
    state.over = False
    state.playback = None
    state.launch_volume = volume
    state.widget_id = widget_id
    mine: _PlaybackState | None = None

    def ready(playback: _PlaybackState) -> None:
        nonlocal mine
        mine = playback
        playback.speed = group_speed
        if me in state.layers:  # un autre son s'est posé par-dessus pendant le décodage
            playback.share = playback.volume / (state.launch_volume or 1.0)
            state.layers[me] = (playback, widget_id)
        else:
            state.playback = playback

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
            on_ready=ready,
        )
    finally:
        _forget(state)
    _raise_if_replaced(mine)


def _forget(state: _ChannelState) -> None:
    """La lecture de la tâche en cours est finie — sans effacer celle qui aurait pris sa place. S'il reste
    des sons superposés, le plus récent redevient la lecture du groupe."""
    me = asyncio.current_task()
    state.leaving.pop(me, None)
    state.layers.pop(me, None)
    if state.task is not me:
        return
    state.playback = None
    # Coupée, sa tâche n'a plus rien à dérouler : elle attend ses propres cues, qu'un arrêt atteint déjà.
    # L'annuler une seconde fois ferait échouer tout son flow.
    cut = isinstance(sys.exception(), asyncio.CancelledError)
    if cut:
        state.task = None
    if state.layers:
        if not cut:
            state.linked_tasks.append(me)  # sa sortie `on_end` reste coupée par un arrêt
        state.task, (state.playback, state.widget_id) = state.layers.popitem()
        if state.playback is not None and state.playback.share > 0:
            for below, _ in state.layers.values():
                if below is not None:
                    below.share /= state.playback.share
    else:
        state.over = True


def _raise_if_replaced(mine: _PlaybackState | None) -> None:
    """Un son parti en fondu a été remplacé, pas joué jusqu'au bout : même issue qu'une coupure par une
    lecture exclusive, sinon sa sortie `on_end` lancerait la suite par-dessus le nouveau son."""
    if mine is not None and mine.leaving:
        raise asyncio.CancelledError("remplacé en fondu")


async def play_fading(
    file_path: str,
    channel: str,
    seconds: float,
    crossfade: bool,
    linked_task: asyncio.Task | None = None,
    widget_id: int | None = None,
    start_at: float = 0.0,
    volume: float = 1.0,
    excerpt: Excerpt | None = None,
) -> None:
    """Lance un son en fondu d'entrée. `crossfade` : le son en cours part en fondu en même temps ; sinon
    il est coupé net. Le groupe ne change de main qu'une fois le nouveau son prêt à sortir : pas de trou
    pendant le décodage, et un fichier illisible laisse jouer le son en cours."""
    state = _channels.setdefault(channel, _ChannelState())
    _mark_lineage(linked_task)
    _cancel(state.loading)  # un second appui pendant le décodage : seul le dernier demandé viendra
    me = asyncio.current_task()
    waiting = [t for t in (me, linked_task) if t is not None]
    state.loading.extend(waiting)
    mine: _PlaybackState | None = None

    def loaded() -> None:
        state.loading[:] = [t for t in state.loading if t not in waiting]

    def ready(playback: _PlaybackState) -> None:
        nonlocal mine
        loaded()
        _clear_the_way(state, seconds if crossfade else 0.0)
        if seconds > 0:
            playback.fade_pos = 0.0
            playback.fade_step = 1.0 / max(1.0, seconds * playback.samplerate)
        if linked_task is not None:
            state.linked_tasks.append(linked_task)
        state.task = me
        state.over = False
        state.widget_id = widget_id
        mine = state.playback = playback

    try:
        await _player.play(
            file_path,
            widget_id=widget_id,
            channel=channel,
            start_at=start_at,
            volume=volume,
            on_ready=ready,
            excerpt=excerpt,
        )
    finally:
        if mine is None:
            loaded()
            if linked_task is not None:
                state.linked_tasks.append(linked_task)  # fichier illisible : ses cues restent arrêtables
        _forget(state)
    _raise_if_replaced(mine)


# Références gardées jusqu'au bout : asyncio ne retient pas les tâches qu'on n'attend pas.
_background: set[asyncio.Task] = set()


def _cancel(tasks: "list[asyncio.Task]") -> None:
    """Annule ces tâches, sauf celles dont descend le code en cours (cf. `_lineage`)."""
    for task in list(tasks):
        if not task.done() and task not in _lineage.get():
            task.cancel()


def _clear_the_way(state: _ChannelState, seconds: float) -> None:
    """Fait partir ce qui joue : en fondu sur `seconds`, ou net si `seconds` vaut 0. Ses cues en
    attente sont annulées dans les deux cas, comme par une lecture exclusive."""
    olds = [p for p in (state.playback, *(p for p, _ in state.layers.values())) if p is not None]
    # Groupe en pause : il est déjà silencieux, et un son figé n'arriverait jamais au bout de son fondu.
    if seconds <= 0 or any(p.paused for p in state.playbacks()):
        _cancel([state.task] if state.task is not None else [])
        _cancel([*state.leaving, *state.layers])
        state.layers.clear()
    else:
        _send_layers_out(state, seconds)
        if state.playback is not None:
            _leave(state.playback, seconds)
            state.leaving[state.task] = state.playback
        elif state.task is not None:
            _cancel([state.task])
    _cancel(state.linked_tasks)
    state.linked_tasks = [t for t in state.linked_tasks if t in _lineage.get()]
    for old in olds:
        if old.release is not None:
            # Avant la première progression du nouveau son : le même pad peut avoir lancé les deux.
            task = asyncio.create_task(old.release())
            _background.add(task)
            task.add_done_callback(_background.discard)


def _send_layers_out(state: _ChannelState, seconds: float) -> None:
    for task, (playback, _widget_id) in state.layers.items():
        if playback is None:
            _cancel([task])
        else:
            _leave(playback, seconds)
            state.leaving[task] = playback
    state.layers.clear()


def _leave(playback: _PlaybackState, seconds: float) -> None:
    # De là où il en est (peut-être au milieu de son propre fondu d'entrée) jusqu'au silence. Jamais un
    # pas nul : ce serait un son qui ne part pas.
    step = -max(playback.fade_pos, 1e-3) / max(1.0, seconds * playback.samplerate)
    playback.fade_step = min(step, playback.fade_step) if playback.leaving else step


def hasten(channel: str, seconds: float) -> None:
    """Un arrêt en fondu vient d'être demandé : ce qui part doit être parti d'ici là, et ce qui n'a pas
    encore commencé ne viendra pas."""
    state = _channels.get(channel)
    if state is None:
        return
    _cancel(state.loading)
    _send_layers_out(state, seconds)
    for playback in state.leaving.values():
        _leave(playback, seconds)


def status(channel: str) -> str:
    """"stopped" / "playing" / "paused" — pour un bloc qui doit décider quoi
    faire d'un appui (ex. `audio_toggle`) sans dupliquer cette logique."""
    state = _channels.get(channel)
    if state is None or state.task is None or state.over or state.task.done():
        return "stopped"
    if state.playback is not None and state.playback.paused:
        return "paused"
    return "playing"


def current_widget(channel: str) -> int | None:
    """Widget à l'origine de la lecture en cours sur ce canal (None si le canal est arrêté ou si
    la lecture n'a pas de widget associé) — cf. `_ChannelState.widget_id`."""
    state = _channels.get(channel)
    if state is None or state.task is None or state.over or state.task.done():
        return None
    return state.widget_id


def pause(channel: str) -> None:
    _set_paused(channel, True)


def resume(channel: str) -> None:
    _set_paused(channel, False)


def _set_paused(channel: str, paused: bool) -> None:
    state = _channels.get(channel)
    if state is not None:
        # Les sons qui partent se figent avec le reste, et finiront leur fondu à la reprise.
        for playback in state.playbacks():
            playback.paused = paused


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
        volume = max(0.0, min(1.0, volume))
        # Baisser le groupe baisse d'autant le son qui part (à 0, on n'entend plus rien) ; le monter ne
        # le fait pas revenir.
        if volume < state.playback.volume:
            for playback in state.leaving.values():
                playback.volume *= volume / state.playback.volume
        state.playback.volume = volume
        for below, _ in state.layers.values():
            if below is not None:
                below.volume = min(1.0, below.share * volume)


MIN_SPEED, MAX_SPEED = 0.5, 2.0


def set_speed(channel: str, speed: float) -> None:
    """Vitesse de la lecture en cours et des sons superposés dessous (sans effet sur un canal inactif) :
    1 = normale, 1.05 = 5 % plus vite, la hauteur suit. Un son en train de partir garde la sienne. Cf. bloc
    `audio_speed`."""
    state = _channels.get(channel)
    if state is None or state.playback is None or not math.isfinite(speed):
        return
    speed = max(MIN_SPEED, min(MAX_SPEED, speed))
    for playback in (state.playback, *(below for below, _ in state.layers.values())):
        if playback is not None:
            playback.speed = speed


def heard(channel: str) -> float | None:
    """L'endroit du fichier qui sort des enceintes à cet instant, en secondes. `position`, elle, avance par
    blocs, avec l'avance de la carte son : comparer deux groupes par elle se tromperait d'une dizaine de
    millisecondes. Sans horloge fiable, ou en pause, rend `position`."""
    playback = playback_of(channel)
    if playback is None:
        return None
    position, due = playback.position, playback.due
    ahead = due - playback.clock() if due is not None and playback.clock is not None else 0.0
    if 0 < ahead < 1:  # au-delà, les deux horloges ne sont pas la même
        position -= ahead * playback.samplerate * playback.speed
        start, end = playback.loop_start, playback.loop_end
        if start is not None and end is not None and position < start <= playback.position:
            position += end - start  # la carte finit de jouer le tour d'avant
    return max(playback.first, position) / playback.samplerate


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
    pb.position = max(pb.first, min(pb.last, int(seconds * pb.samplerate)))


def loop_mark_start(channel: str) -> None:
    """Looper "à la Ableton" (DEC-45) : capture la position actuelle comme
    début de boucle. Efface une éventuelle fin déjà marquée — reposer un
    début désactive la boucle en cours plutôt que d'en garder une périmée."""
    state = _channels.get(channel)
    if state is None or state.playback is None:
        return
    state.playback.loop_start = int(state.playback.position)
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
    position = int(pb.position)
    if pb.loop_start is None or position <= pb.loop_start:
        return False
    pb.loop_end = position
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
    # Sauf la branche d'où vient l'arrêt, s'il est posé dans la suite du son (BUG-099) : ce qui est
    # branché derrière lui doit s'exécuter. Elle reste rattachée au groupe, un autre arrêt la coupera.
    _cancel(state.tasks())
    state.linked_tasks = [t for t in state.linked_tasks if t in _lineage.get()]


def stop_all() -> None:
    for channel in list(_channels):
        stop(channel)
