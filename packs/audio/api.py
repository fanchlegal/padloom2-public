"""Helper `pl.audio` exposé aux scripts de l'opérateur, et aux blocs de ce pack.

Déplacé depuis `blocks/pl.py` en R4 : le noyau n'a pas à savoir ce qu'est un fondu de volume.
Enregistré par `setup()` via `extensions.register_pl_api("audio", ...)`, ce qui garde
`await pl.audio.play(...)` fonctionnel dans les scripts déjà écrits.
"""

import asyncio
import time

from blocks.pl import _wait

from . import engine as audio

# Pas d'interpolation d'un fondu de volume : 20 Hz, comme les fondus DMX.
FADE_STEP = 0.05


# Un fondu de volume par canal à la fois (jeton du fondu propriétaire), comme `_fade_owner` en DMX.
_volume_owner: dict[str, object] = {}


class AudioApi:
    async def play(
        self,
        file_path: str,
        *,
        channel: str = "principal",
        mode: str = "exclusive",
        linked_task: "asyncio.Task | None" = None,
        widget_id: int | None = None,
        start_at: float = 0.0,
        volume: float = 1.0,
    ) -> None:
        await audio.play(
            file_path,
            channel=channel,
            mode=mode,
            linked_task=linked_task,
            widget_id=widget_id,
            start_at=start_at,
            volume=volume,
        )

    async def preload(self, file_path: str) -> None:
        """Décode le fichier en mémoire pour que la prochaine lecture démarre sans délai."""
        await audio.preload(file_path)

    def stop(self, channel: str) -> None:
        audio.stop(channel)

    async def fade_volume(self, channel: str, target: float, seconds: float) -> bool:
        """Fait glisser le volume du canal (0..1) de sa valeur courante à `target` sur `seconds`, et
        rend la main à la fin. Renvoie False sans rien faire si rien ne joue, ou si le son se
        termine / est remplacé par un autre pendant le fondu. Un autre réglage de volume sur ce
        canal (fondu ou non) reprend la main : le fondu lève alors `CancelledError`, comme un fondu
        DMX interrompu, ainsi que `panic`."""
        playback = audio.playback_of(channel)
        if playback is None:
            return False
        if seconds <= 0:
            self.set_volume(channel, target)
            return True
        token = object()
        _volume_owner[channel] = token
        start = playback.volume
        started = time.monotonic()
        try:
            while True:
                if audio.playback_of(channel) is not playback:
                    return False
                if _volume_owner.get(channel) is not token:
                    raise asyncio.CancelledError("fondu de volume repris")
                progress = min(1.0, (time.monotonic() - started) / seconds)
                audio.set_volume(channel, start + (target - start) * progress)
                if progress >= 1.0:
                    return True
                await _wait(FADE_STEP)
        finally:
            if _volume_owner.get(channel) is token:
                del _volume_owner[channel]

    async def fade_out(self, channel: str, seconds: float) -> None:
        """Baisse le volume du canal jusqu'à 0 sur `seconds`, puis l'arrête (`stop`, qui annule aussi
        les cues rattachées — elles continuent donc de se déclencher PENDANT le fondu). Cf.
        `fade_volume` pour les cas d'interruption."""
        if audio.playback_of(channel) is None or seconds <= 0:
            audio.stop(channel)
        elif await self.fade_volume(channel, 0.0, seconds):
            audio.stop(channel)

    def status(self, channel: str) -> str:
        """"stopped" / "playing" / "paused" — cf. `audio_toggle`."""
        return audio.status(channel)

    def current_widget(self, channel: str) -> int | None:
        """Widget qui a lancé la lecture en cours sur ce canal — cf. `audio_bank_play`."""
        return audio.current_widget(channel)

    def pause(self, channel: str) -> None:
        audio.pause(channel)

    def resume(self, channel: str) -> None:
        audio.resume(channel)

    def set_volume(self, channel: str, volume: float) -> None:
        _volume_owner.pop(channel, None)  # un réglage direct reprend la main sur un fondu en cours
        audio.set_volume(channel, volume)

    def set_lowpass(self, channel: str, position: float) -> None:
        """Ouvre ou ferme le filtre passe-bas de la lecture en cours : 1.0 = ouvert (rien n'est
        filtré), 0.0 = fermé (il ne reste que le grave). Sans effet si rien ne joue sur ce canal."""
        audio.set_lowpass(channel, position)

    def set_highpass(self, channel: str, position: float) -> None:
        """Ouvre ou ferme le filtre passe-haut de la lecture en cours : 1.0 = ouvert (rien n'est
        filtré), 0.0 = fermé (le grave a disparu). Indépendant du passe-bas — régler les deux fait
        un passe-bande. Sans effet si rien ne joue sur ce canal."""
        audio.set_highpass(channel, position)

    def set_eq_low(self, channel: str, gain: float) -> None:
        """Règle le grave de la lecture en cours (plateau sous ~200 Hz) : 0.5 = intact, 0 = presque
        coupé, 1 = poussé. Se cumule avec les filtres et les autres bandes."""
        audio.set_eq(channel, "eq_low", gain)

    def set_eq_mid(self, channel: str, gain: float) -> None:
        """Règle le médium de la lecture en cours (cloche autour de 1 kHz) : 0.5 = intact, 0 =
        presque coupé, 1 = poussé."""
        audio.set_eq(channel, "eq_mid", gain)

    def set_eq_high(self, channel: str, gain: float) -> None:
        """Règle l'aigu de la lecture en cours (plateau au-dessus de ~4 kHz) : 0.5 = intact, 0 =
        presque coupé, 1 = poussé."""
        audio.set_eq(channel, "eq_high", gain)

    def set_delay(self, channel: str, mix: float, time_ms: float = 375.0, feedback: float = 0.35) -> None:
        """Règle l'écho de la lecture en cours : `mix` à 0 coupe l'effet, 1 met les répétitions au
        plus fort. Le son sec passe toujours en entier. Sans effet si rien ne joue sur ce canal."""
        audio.set_delay(channel, mix, time_ms, feedback)

    def set_reverb(self, channel: str, mix: float, size: float = 0.6, damping: float = 0.5) -> None:
        """Règle la reverb de la lecture en cours : `mix` à 0 coupe l'effet, `size` allonge la queue
        (0 = une demi-seconde, 0.9 = deux secondes et demie), `damping` lui fait perdre ses aigus
        plus vite. Sans effet si rien ne joue sur ce canal."""
        audio.set_reverb(channel, mix, size, damping)

    def seek(self, channel: str, seconds: float) -> None:
        audio.seek(channel, seconds)

    def loop_mark_start(self, channel: str) -> None:
        audio.loop_mark_start(channel)

    def loop_mark_end(self, channel: str) -> bool:
        return audio.loop_mark_end(channel)

    def loop_clear(self, channel: str) -> None:
        audio.loop_clear(channel)
