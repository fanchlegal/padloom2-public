"""L'écho et la reverb : ce qui sort, quand, et à quel niveau.

Ces deux effets sont les seuls du pack qui gardent une mémoire du passé (une ligne à retard) ;
le risque n'est donc pas de « mal sonner » mais de produire un résultat qui dépend de la taille
de bloc du périphérique — ce que ces tests écartent en rejouant tout avec une taille non multiple.
"""

import numpy as np

from packs.audio import dsp, engine as audio

SR = 44100


def _impulse(seconds: float = 3.0) -> np.ndarray:
    signal = np.zeros(int(seconds * SR), dtype="float32")
    signal[0] = 1.0
    return signal


def _run(effect, signal: np.ndarray, block: int = 512, **params) -> np.ndarray:
    return np.concatenate([effect.process(signal[i : i + block], **params) for i in range(0, len(signal), block)])


def _at(signal: np.ndarray, seconds: float) -> float:
    start = int(seconds * SR)
    return float(np.abs(signal[start : start + 8]).max())


# ── Écho ────────────────────────────────────────────────────────────────────


def test_the_echo_repeats_on_time_and_fades_by_its_feedback() -> None:
    out = _run(dsp.Delay(SR), _impulse(), mix=1.0, time_ms=200, feedback=0.5)
    assert _at(out, 0.0) == 1.0  # le son sec passe en entier
    assert _at(out, 0.2) == 1.0
    assert _at(out, 0.4) == 0.5
    assert _at(out, 0.6) == 0.25
    assert _at(out, 0.5) == 0.0  # et rien entre deux répétitions


def test_the_echo_is_the_same_whatever_the_block_size() -> None:
    # Le vrai risque d'une ligne à retard : une tranche qui franchit la fin du tampon. La taille
    # de bloc vient du périphérique, on ne la choisit pas.
    reference = _run(dsp.Delay(SR), _impulse(1.0), 512, mix=1.0, time_ms=200, feedback=0.5)
    for block in (64, 333, 1024, 4096):
        other = _run(dsp.Delay(SR), _impulse(1.0), block, mix=1.0, time_ms=200, feedback=0.5)
        assert np.allclose(reference, other, atol=1e-6), block


def test_a_silent_echo_returns_the_signal_untouched() -> None:
    dry = _impulse(0.5)
    assert np.array_equal(_run(dsp.Delay(SR), dry, mix=0.0, time_ms=200, feedback=0.5), dry)


def test_the_feedback_is_capped_so_an_echo_always_dies() -> None:
    out = _run(dsp.Delay(SR), _impulse(), mix=1.0, time_ms=100, feedback=5.0)
    assert _at(out, 0.1) >= _at(out, 2.0)  # jamais croissant, même en demandant l'impossible
    assert dsp.MAX_FEEDBACK < 1.0


# ── Reverb ──────────────────────────────────────────────────────────────────


def _rt60(tail: np.ndarray) -> float:
    """Temps que met la queue à perdre 60 dB — la mesure normalisée d'une reverb."""
    envelope = np.abs(tail)
    peak = envelope.max()
    if peak <= 0:
        return 0.0
    audible = np.where(envelope > peak / 1000)[0]
    return float(audible[-1]) / SR if len(audible) else 0.0


def _burst(seconds: float = 5.0, length: float = 0.15) -> np.ndarray:
    """150 ms de bruit, puis le silence. C'est APRÈS le bruit qu'une reverb s'entend."""
    signal = np.zeros(int(seconds * SR), dtype="float32")
    noise = np.random.default_rng(0).standard_normal(int(length * SR)) * 0.3
    signal[: int(length * SR)] = noise.astype("float32")
    return signal


def _tail_db(out: np.ndarray, dry: np.ndarray, after: float, from_end: float = 0.15) -> float:
    """Niveau de la queue `after` secondes après la fin du son, en dB sous le son sec."""
    start = int((from_end + after) * SR)
    level = float(np.abs(out[start : start + 2205]).max()) / float(np.abs(dry).max())
    return -99.0 if level <= 1e-9 else float(20 * np.log10(level))


def test_the_tail_is_still_audible_well_after_the_sound_stopped() -> None:
    """LE test que la première version de cette reverb ne passait pas, et qui manquait.

    Elle était calée sur la valeur efficace du traité pendant du bruit continu — une mesure qui
    ne dit rien : ajouter de la reverb à du bruit ne change presque pas son niveau efficace. Elle
    sonnait donc « correcte » en test et François n'entendait aucune différence, parce que sa
    queue tombait à -25 dB en 200 ms et passait sous la musique.

    Ce qu'on entend d'une reverb, c'est que sa queue PERSISTE quand le son s'arrête."""
    dry = _burst()
    out = _run(dsp.Reverb(SR), dry, mix=1.0, size=0.6, damping=0.3)
    assert _tail_db(out, dry, 0.05) > -12.0, _tail_db(out, dry, 0.05)
    assert _tail_db(out, dry, 0.2) > -18.0, _tail_db(out, dry, 0.2)
    assert _tail_db(out, dry, 0.5) > -36.0, _tail_db(out, dry, 0.5)


def test_a_bigger_room_makes_a_longer_tail() -> None:
    impulse = _impulse(6.0)
    durations = [
        _rt60(_run(dsp.Reverb(SR), impulse, mix=1.0, size=size, damping=0.3) - impulse)
        for size in (0.0, 0.3, 0.6, 0.9)
    ]
    assert durations == sorted(durations), durations
    assert 0.5 < durations[0] < 1.2, durations[0]  # petite pièce
    assert durations[-1] > 3.0, durations[-1]  # grande salle

    # Et la taille doit vraiment décider, ce qui n'était pas le cas quand l'amortissement
    # écrasait tout : une grande salle tient au moins deux fois plus longtemps qu'une petite.
    assert durations[-1] > 2 * durations[0], durations


def test_damping_is_gentle_enough_not_to_drive_the_decay_on_its_own() -> None:
    # La cause de la reverb inaudible : un amortisseur traversé ~35 fois par seconde perdait 4 dB
    # par tour, soit -156 dB/s, contre -40 dB/s pour la réinjection. Il faisait toute la
    # décroissance. Un moyenneur à un pôle en perd environ 1 dB à mi-course.
    noise = (np.random.default_rng(0).standard_normal((2048, 1)) * 0.2).astype("float32")
    loss = 20 * np.log10(
        np.sqrt((dsp._Damping(SR).process(noise, 0.5) ** 2).mean()) / np.sqrt((noise**2).mean())
    )
    assert -2.5 < loss < -0.2, loss
    # Et à zéro, c'est un court-circuit exact — pas « presque ».
    assert np.array_equal(dsp._Damping(SR).process(noise, 0.0), noise)


def test_damping_takes_the_treble_out_of_the_tail() -> None:
    impulse = _impulse(2.0)

    def treble_ratio(damping: float) -> float:
        tail = _run(dsp.Reverb(SR), impulse, mix=1.0, size=0.6, damping=damping)[int(0.2 * SR) :][:8192]
        spectrum = np.abs(np.fft.rfft(tail * np.hanning(len(tail))))
        freqs = np.fft.rfftfreq(len(tail), 1 / SR)
        return float(spectrum[(freqs > 4000) & (freqs < 10000)].mean() / spectrum[(freqs > 200) & (freqs < 800)].mean())

    assert treble_ratio(0.9) < treble_ratio(0.1)


def test_a_silent_reverb_returns_the_signal_untouched() -> None:
    dry = _impulse(0.5)
    assert np.array_equal(_run(dsp.Reverb(SR), dry, mix=0.0, size=0.6, damping=0.5), dry)


def test_the_reverb_is_audible_without_clipping_at_full_mix() -> None:
    # Le calage de `_REVERB_INPUT_GAIN` : assez fort pour que le fader serve, assez bas pour ne
    # pas écrêter sur du matériel déjà au taquet.
    noise = (np.random.default_rng(1).standard_normal(2 * SR) * 0.2).astype("float32")
    for size in (0.3, 0.9):
        out = _run(dsp.Reverb(SR), noise, mix=1.0, size=size, damping=0.3)
        wet = out - noise
        ratio = float(np.sqrt((wet**2).mean()) / np.sqrt((noise**2).mean()))
        assert 0.3 < ratio < 0.8, (size, ratio)  # clairement audible, sans noyer le sec
        # Le son sec est déjà à 0,95 de pic ici : l'effet ne doit pas le faire écrêter franchement.
        assert np.abs(out).max() < 1.1, (size, float(np.abs(out).max()))


def test_the_reverb_is_the_same_whatever_the_block_size() -> None:
    reference = _run(dsp.Reverb(SR), _impulse(1.0), 512, mix=1.0, size=0.6, damping=0.3)
    for block in (333, 2048):
        other = _run(dsp.Reverb(SR), _impulse(1.0), block, mix=1.0, size=0.6, damping=0.3)
        assert np.allclose(reference, other, atol=1e-5), block


# ── Multicanal, et réglage depuis un bloc ───────────────────────────────────


def test_both_effects_keep_stereo_shape_and_dtype() -> None:
    stereo = np.stack([_impulse(0.5), _impulse(0.5)], axis=1)
    for out in (
        _run(dsp.Delay(SR), stereo, mix=0.5, time_ms=120, feedback=0.4),
        _run(dsp.Reverb(SR), stereo, mix=0.5, size=0.6, damping=0.5),
    ):
        assert out.shape == stereo.shape and out.dtype == stereo.dtype


def test_setting_an_effect_on_a_silent_channel_does_nothing(monkeypatch) -> None:
    monkeypatch.setattr(audio, "_channels", {})
    audio.set_delay("principal", 0.5, 300, 0.4)  # ne doit pas lever
    audio.set_reverb("principal", 0.5, 0.6, 0.5)


def test_every_setting_is_clamped_into_something_playable() -> None:
    class _Playback:
        delay_mix = delay_feedback = reverb_mix = reverb_size = reverb_damping = 0.0
        delay_time_ms = 0.0

    class _State:
        playback = _Playback()

    audio._channels["essai"] = _State()
    try:
        audio.set_delay("essai", 9.0, 99999.0, 9.0)
        assert _State.playback.delay_mix == 1.0
        assert _State.playback.delay_time_ms == 2000.0
        assert _State.playback.delay_feedback == dsp.MAX_FEEDBACK
        audio.set_reverb("essai", -1.0, -1.0, 9.0)
        assert _State.playback.reverb_mix == 0.0
        assert _State.playback.reverb_size == 0.0
        assert _State.playback.reverb_damping == 1.0
    finally:
        del audio._channels["essai"]
