"""Le découpage en bandes : un sinus doit allumer SA bande, et pas les autres."""

import numpy as np

from packs.audio import spectrum


def _sine(hz: float, samplerate: int = 44100, frames: int = 4096) -> np.ndarray:
    return np.sin(2 * np.pi * hz * np.arange(frames) / samplerate).astype("float32")


def test_a_sine_lights_its_own_band_and_leaves_the_others_dark() -> None:
    levels = spectrum.band_levels(_sine(1000), 44100)
    assert len(levels) == spectrum.BAND_COUNT
    loudest = levels.index(max(levels))
    assert spectrum.BAND_EDGES_HZ[loudest] <= 1000 < spectrum.BAND_EDGES_HZ[loudest + 1]
    assert levels[loudest] > 0.8
    assert levels[0] == 0.0  # 22-44 Hz : rien à 1 kHz


def test_a_low_sine_lands_in_a_low_band_and_a_high_one_in_a_high_band() -> None:
    low = spectrum.band_levels(_sine(60), 44100)
    high = spectrum.band_levels(_sine(8000), 44100)
    assert low.index(max(low)) < high.index(max(high))


def test_silence_and_a_too_short_chunk_give_no_level_at_all() -> None:
    assert spectrum.band_levels(np.zeros(2048, dtype="float32"), 44100) == [0.0] * spectrum.BAND_COUNT
    assert spectrum.band_levels(np.zeros(8, dtype="float32"), 44100) == [0.0] * spectrum.BAND_COUNT


def test_stereo_is_mixed_down_instead_of_crashing() -> None:
    mono = _sine(1000)
    stereo = np.stack([mono, mono], axis=1)
    assert spectrum.band_levels(stereo, 44100) == spectrum.band_levels(mono, 44100)


def test_the_volume_lowers_every_band() -> None:
    full = spectrum.band_levels(_sine(1000), 44100, volume=1.0)
    half = spectrum.band_levels(_sine(1000), 44100, volume=0.1)
    assert max(half) < max(full)


# ── Regroupement en colonnes d'affichage ────────────────────────────────────


def test_every_band_lands_in_exactly_one_column_whatever_the_count() -> None:
    # Doublé en TypeScript dans `live.ts` pour les widgets : les deux doivent découper pareil.
    for columns in (1, 2, 3, 4, 5, 6, 7, 8, 10, 15, 16, 29, 30):
        covered: set[int] = set()
        for band in range(spectrum.BAND_COUNT):
            levels = [0.0] * spectrum.BAND_COUNT
            levels[band] = 1.0
            hits = [i for i, v in enumerate(spectrum.group(levels, columns)) if v == 1.0]
            assert hits == [i for i in hits], columns
            assert len(hits) == 1, (columns, band, hits)
        for column in range(columns):
            start = spectrum.first_band(column, columns)
            end = spectrum.BAND_COUNT if column == columns - 1 else spectrum.first_band(column + 1, columns)
            assert start < end, (columns, column)
            covered.update(range(start, end))
        assert covered == set(range(spectrum.BAND_COUNT)), columns


def test_a_column_takes_the_loudest_of_its_bands_not_the_average() -> None:
    levels = [0.0] * spectrum.BAND_COUNT
    levels[1] = 0.8  # une pointe étroite dans la 1re colonne d'un découpage en 10
    assert spectrum.group(levels, 10)[0] == 0.8


def test_grouping_survives_an_absent_or_short_measurement() -> None:
    assert spectrum.group([], 5) == [0.0] * 5
    assert spectrum.group([1.0], 3)[0] == 1.0


def test_an_absurd_column_count_is_brought_back_into_range() -> None:
    assert len(spectrum.group([0.0] * spectrum.BAND_COUNT, 0)) == 1
    assert len(spectrum.group([0.0] * spectrum.BAND_COUNT, 999)) == spectrum.BAND_COUNT


def test_the_tilt_is_per_octave_so_it_survives_a_change_of_resolution() -> None:
    # Le piège corrigé en passant de 10 à 30 bandes : une inclinaison PAR BANDE valait 3 dB par
    # octave par coïncidence (une bande = une octave), et serait devenue 9 dB par octave ici.
    # Deux sinus de même amplitude à une octave d'écart doivent donc différer d'UNE fois
    # `TILT_DB_PER_OCTAVE`, pas de trois.
    assert spectrum.BAND_COUNT == spectrum.BANDS_PER_OCTAVE * spectrum.OCTAVES

    def level(hz: float) -> float:
        quiet = _sine(hz, frames=spectrum.WINDOW_FRAMES) * 0.01  # assez bas pour ne pas saturer
        return max(spectrum.band_levels(quiet, 44100))

    gap = level(2000) - level(1000)
    one_octave = spectrum.TILT_DB_PER_OCTAVE / spectrum.FLOOR_DB
    assert abs(gap - one_octave) < one_octave / 2, (gap, one_octave)
