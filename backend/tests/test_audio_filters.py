"""Les filtres : ce qu'ils coupent, ce qu'ils laissent passer, et ce que les deux font ensemble."""

import numpy as np

from packs.audio import dsp, engine as audio

SR = 44100


def _sine(hz: float, seconds: float = 1.0) -> np.ndarray:
    return np.sin(2 * np.pi * hz * np.arange(int(seconds * SR)) / SR).astype("float32")


def _stream(signal: np.ndarray, block: int = 512, **positions: float) -> np.ndarray:
    """Passe le signal dans les filtres bloc par bloc, comme le fait le callback audio.
    `_stream(x, low=0.35)` n'engage que le passe-bas ; donner les deux les met en série."""
    channels = 1 if signal.ndim == 1 else signal.shape[1]
    filters = [(dsp.Filter(SR, channels, kind), position) for kind, position in positions.items()]
    out = []
    for i in range(0, len(signal), block):
        chunk = signal[i : i + block]
        for flt, position in filters:
            chunk = flt.process(chunk, position)
        out.append(chunk)
    return np.concatenate(out)


def _settled(signal: np.ndarray) -> float:
    """Amplitude une fois le lissage du réglage terminé (les 500 premières ms ne comptent pas)."""
    return float(np.abs(signal[SR // 2 :]).max())


# ── Passe-bas ───────────────────────────────────────────────────────────────


def test_closing_the_lowpass_kills_the_treble_and_keeps_the_bass() -> None:
    assert _settled(_stream(_sine(5000), low=0.35)) < 0.1
    assert _settled(_stream(_sine(100), low=0.35)) > 0.9


def test_a_fully_open_lowpass_returns_the_signal_untouched() -> None:
    treble = _sine(5000)
    assert np.array_equal(_stream(treble, low=1.0), treble)


# ── Passe-haut : le miroir, même convention de fader ────────────────────────


def test_closing_the_highpass_kills_the_bass_and_keeps_the_treble() -> None:
    assert _settled(_stream(_sine(60), high=0.35)) < 0.1
    assert _settled(_stream(_sine(8000), high=0.35)) > 0.9


def test_a_fully_open_highpass_returns_the_signal_untouched() -> None:
    bass = _sine(60)
    assert np.array_equal(_stream(bass, high=1.0), bass)


def test_the_two_filters_open_in_the_same_direction() -> None:
    # Fader en haut = « laisse passer », pour les deux blocs. C'est tout l'intérêt du `1 - position`
    # dans `_design` : sans lui, un fader monté fermerait le passe-haut.
    assert dsp.cutoff_hz(1.0, SR) > dsp.cutoff_hz(0.0, SR)  # passe-bas : ouvert = coupure haute
    ouvert = dsp._design("high", 1.0, SR)
    ferme = dsp._design("high", 0.0, SR)
    assert not np.array_equal(ouvert, ferme)


# ── Les deux en série = un passe-bande construit à la main ──────────────────


def test_both_filters_together_make_a_bandpass() -> None:
    # Ce test est la raison pour laquelle il n'y a PAS de bloc passe-bande : le grave et l'aigu
    # tombent, le médium passe. Avec deux faders, donc deux bords réglables séparément.
    mid = _settled(_stream(_sine(1000), low=0.62, high=0.45))
    bass = _settled(_stream(_sine(60), low=0.62, high=0.45))
    treble = _settled(_stream(_sine(12000), low=0.62, high=0.45))
    assert mid > 0.7, mid
    assert bass < 0.2, bass
    assert treble < 0.2, treble


# ── Propriétés communes ─────────────────────────────────────────────────────


def test_neither_filter_amplifies_once_settled() -> None:
    # Un Butterworth n'a pas de gain dans sa bande passante. Le dépassement au moment où on ferme
    # le filtre est le transitoire du balayage (cf. `dsp.SMOOTHING`), pas un gain.
    for hz in (50, 100, 200):
        assert _settled(_stream(_sine(hz), low=0.5)) <= 1.0
    for hz in (4000, 8000, 12000):
        assert _settled(_stream(_sine(hz), high=0.5)) <= 1.0


def test_stereo_keeps_its_shape_and_its_dtype() -> None:
    stereo = np.stack([_sine(5000), _sine(5000)], axis=1)
    out = _stream(stereo, low=0.35, high=0.6)
    assert out.shape == stereo.shape and out.dtype == stereo.dtype


def test_the_cutoff_follows_the_fader_from_bass_to_open() -> None:
    assert dsp.cutoff_hz(0.0, SR) == dsp.MIN_HZ
    assert dsp.cutoff_hz(0.5, SR) < dsp.cutoff_hz(0.75, SR) < dsp.cutoff_hz(1.0, SR)
    assert dsp.cutoff_hz(1.0, SR) < SR / 2  # jamais au-delà de Nyquist, le filtre diverge


def test_the_display_filter_applies_both_and_tolerates_a_missing_one() -> None:
    # `apply_once` sert au spectre : il doit montrer ce qu'on entend, donc les deux filtres.
    treble = _sine(5000, seconds=0.1)
    assert np.array_equal(dsp.apply_once(treble, SR, {}), treble)  # rien d'engagé : intact
    assert np.abs(dsp.apply_once(treble, SR, {"low": 0.35})).max() < np.abs(treble).max()
    assert np.abs(dsp.apply_once(treble, SR, {"low": 0.35, "high": 0.4})).max() < np.abs(treble).max()


# ── Réglage depuis un bloc ──────────────────────────────────────────────────


def test_setting_a_filter_on_a_silent_channel_does_nothing(monkeypatch) -> None:
    monkeypatch.setattr(audio, "_channels", {})
    audio.set_lowpass("principal", 0.3)  # ne doit pas lever
    audio.set_highpass("principal", 0.3)


def test_both_openings_are_clamped_between_closed_and_open() -> None:
    class _Playback:
        lowpass = 1.0
        highpass = 1.0

    class _State:
        playback = _Playback()

    audio._channels["essai"] = _State()
    try:
        audio.set_lowpass("essai", 5.0)
        audio.set_highpass("essai", 5.0)
        assert _State.playback.lowpass == 1.0 and _State.playback.highpass == 1.0
        audio.set_lowpass("essai", -2.0)
        audio.set_highpass("essai", -2.0)
        assert _State.playback.lowpass == 0.0 and _State.playback.highpass == 0.0
    finally:
        del audio._channels["essai"]
