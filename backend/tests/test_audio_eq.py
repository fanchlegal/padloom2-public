"""L'égaliseur trois bandes : neutre au milieu, chaque bande agit sur sa zone et pas sur les autres."""

import numpy as np

from packs.audio import dsp, engine as audio

SR = 44100


def _sine(hz: float, seconds: float = 1.0) -> np.ndarray:
    return np.sin(2 * np.pi * hz * np.arange(int(seconds * SR)) / SR).astype("float32")


def _level(hz: float, **positions: float) -> float:
    """Amplitude d'un sinus traité bloc par bloc, une fois le lissage du réglage terminé."""
    signal = _sine(hz)
    filters = [(dsp.Filter(SR, 1, kind), position) for kind, position in positions.items()]
    out = []
    for i in range(0, len(signal), 512):
        chunk = signal[i : i + 512]
        for flt, position in filters:
            chunk = flt.process(chunk, position)
        out.append(chunk)
    return float(np.abs(np.concatenate(out)[SR // 2 :]).max())


def test_a_centered_knob_returns_the_signal_untouched() -> None:
    signal = _sine(200)
    for band in ("eq_low", "eq_mid", "eq_high"):
        flt = dsp.Filter(SR, 1, band)
        out = np.concatenate([flt.process(signal[i : i + 512], 0.5) for i in range(0, len(signal), 512)])
        assert np.array_equal(out, signal), band
    assert np.array_equal(dsp.apply_once(signal, SR, {"eq_low": 0.5, "eq_mid": 0.5, "eq_high": 0.5}), signal)


def test_each_band_cuts_its_own_zone_and_spares_the_others() -> None:
    # Bouton à fond à gauche : -24 dB dans sa zone (~0,06), presque rien ailleurs.
    zones = {"eq_low": 50, "eq_mid": 1000, "eq_high": 12000}
    for band, inside in zones.items():
        assert _level(inside, **{band: 0.0}) < 0.1, band
        for other, outside in zones.items():
            if other != band:
                assert _level(outside, **{band: 0.0}) > 0.8, (band, other)


def test_turning_right_boosts_the_band_moderately() -> None:
    boosted = _level(50, eq_low=1.0)
    assert 1.8 < boosted < 2.1  # +6 dB = x2, pas plus
    assert _level(12000, eq_low=1.0) < 1.05


def test_the_gain_curve_is_cut_neutral_boost() -> None:
    assert dsp.eq_gain_db(0.0) == dsp.EQ_CUT_DB
    assert dsp.eq_gain_db(0.5) == 0.0
    assert dsp.eq_gain_db(1.0) == dsp.EQ_BOOST_DB


def test_eq_stacks_with_the_filters() -> None:
    # Passe-haut fermé à moitié + grave creusé : le grave tombe plus bas qu'avec l'un des deux seul.
    both = _level(60, high=0.5, eq_low=0.0)
    assert both < _level(60, eq_low=0.0) and both < _level(60, high=0.5)


def test_setting_a_band_is_clamped_and_harmless_on_a_silent_channel(monkeypatch) -> None:
    monkeypatch.setattr(audio, "_channels", {})
    audio.set_eq("principal", "eq_low", 0.3)  # rien ne joue : ne lève pas

    class _Playback:
        eq_low = eq_mid = eq_high = 0.5

    class _State:
        playback = _Playback()

    audio._channels["essai"] = _State()
    audio.set_eq("essai", "eq_mid", 5.0)
    audio.set_eq("essai", "eq_high", -1.0)
    pb = _State.playback
    assert (pb.eq_low, pb.eq_mid, pb.eq_high) == (0.5, 1.0, 0.0)
