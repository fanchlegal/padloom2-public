"""Lire un extrait de son (EXTRAIT-01) : le vrai lecteur sur la fausse carte son de `test_audio_fondus`, et
les échantillons qui en sortent comparés à ceux du fichier."""

import asyncio

import numpy as np
import pytest
import soundfile as sf

import live
from models import BlockFlow, View
from packs.audio import channels, engine as audio, files as audio_files, pads
from packs.audio.api import AudioApi
from packs.verification import check
from tests.factories import add_bound_widget
from tests.test_audio_fondus import RATE, _flow, _settle, _steps, card, press  # noqa: F401

SECONDS = 10
# Chaque échantillon a sa propre valeur : on lit à la sortie quel endroit du fichier est joué.
RAMP = (0.1 + np.arange(SECONDS * RATE, dtype="float32") / 20000).reshape(-1, 1)
EDGE = 5  # 5 ms à 1000 échantillons par seconde


@pytest.fixture(autouse=True)
async def _files(card, monkeypatch):  # noqa: F811
    constant = sf.read

    def read(path, **kwargs):
        return (RAMP, RATE) if path.endswith("rampe.wav") else constant(path, **kwargs)

    monkeypatch.setattr(sf, "read", read)
    yield
    await _settle()  # les flows sont annulés : laisser les extraits coupés finir de s'éteindre
    await card.play(0.05)


def _extrait(**config) -> dict:
    return {"file": "rampe.wav", **config}


def _heard(card) -> np.ndarray:  # noqa: F811
    return np.array(card.last.tape, dtype="float32")


def _jumps(samples) -> float:
    return float(np.abs(np.diff(np.concatenate([[0.0], samples, [0.0]]))).max())


async def test_three_plays_of_the_exact_passage_then_on_end_once(card, press):  # noqa: F811
    count = ("n", "script", {"code": "ctx['fins'] = ctx.get('fins', 0) + 1"})
    task = await press(
        _flow(("b", "audio_excerpt", _extrait(start_at=2, end_at=3, plays=3)), count, edges=(("b", "on_end", "n"),))
    )
    await card.play(2.9)
    assert not task.done()
    await card.play(0.2)
    assert _steps(task) == {"b": "on_end", "n": "default"}
    assert [s.node_id for s in task.result().steps].count("n") == 1

    heard, passage = _heard(card), RAMP[2000:3000, 0]
    assert np.all(heard[3000:] == 0) and heard[2990] > 0  # trois secondes, pas un échantillon de plus
    for lap in range(3):
        played = heard[lap * 1000 : (lap + 1) * 1000]
        begin = EDGE if lap == 0 else 0  # à la reprise, l'attaque du passage est intacte
        assert played[begin : 1000 - EDGE] == pytest.approx(passage[begin : 1000 - EDGE])


@pytest.mark.parametrize("config, first, last", [
    ({}, 0, 10_000),
    ({"start_at": 9}, 9000, 10_000),
    ({"start_at": None, "end_at": 1.5, "plays": None}, 0, 1500),
    ({"start_at": 9.5, "end_at": 60}, 9500, 10_000),  # une fin trop loin : la fin du fichier
    ({"start_at": -3, "end_at": 0.05}, 0, 50),
])
async def test_what_an_empty_or_distant_bound_means(card, press, config, first, last):  # noqa: F811
    task = await press("audio_excerpt", _extrait(**config))
    await card.play(11)
    assert _steps(task) == {"b": "on_end"}
    heard = _heard(card)
    assert np.count_nonzero(heard) == last - first - 1  # le dernier échantillon est le silence
    assert heard[EDGE] == pytest.approx(RAMP[first + EDGE, 0])
    assert (heard[0] == pytest.approx(RAMP[0, 0])) == (first == 0)  # un début de fichier n'est pas adouci


@pytest.mark.parametrize("config, message", [
    ({"start_at": 10}, "Le début (10 s) est après la fin du fichier, qui dure 10 s"),
    ({"start_at": 5, "end_at": 2.5}, "La fin (2,5 s) doit être après le début (5 s)"),
    ({"end_at": 0}, "La fin (0 s) doit être après le début (0 s)"),
    ({"start_at": 2, "end_at": 2.01}, "Le passage dure 0,01 s : il en faut au moins 0,05 s"),
    ({"plays": -1}, "Le nombre de lectures doit être un nombre entier, ou 0 pour jouer sans fin"),
    ({"plays": 0.5}, "Le nombre de lectures doit être un nombre entier, ou 0 pour jouer sans fin"),
    ({"file": ""}, "Aucun fichier audio configuré"),
    ({"file": "absent.wav"}, "fichier illisible"),
])
async def test_an_impossible_passage_says_why_and_leaves_the_current_sound(card, press, config, message):  # noqa: F811
    await press("audio_output", {"file": "a.wav"})
    tell = ("n", "script", {"code": "raise RuntimeError(ctx['audio_error'])"})
    task = await press(_flow(("b", "audio_excerpt", _extrait(**config)), tell, edges=(("b", "error", "n"),)))
    assert _steps(task) == {"b": "error", "n": message}
    assert len(card.streams) == 1 and await card.play(0.1) == pytest.approx(0.5)


async def test_no_click_at_44100_on_a_loud_sound(card, press, monkeypatch):  # noqa: F811
    # Un passage pris au pire : coupé sur une crête, repris sur la crête opposée. Stéréo, blocs de 441.
    rate = 44100
    wave = 0.9 * np.sin(2 * np.pi * 100 * np.arange(rate * 2) / rate)
    data = np.stack([wave, wave], axis=1).astype("float32")
    monkeypatch.setattr(sf, "read", lambda path, **kwargs: (data, rate))
    first, last = round(0.5075 * rate), round(1.0025 * rate)
    assert data[first, 0] < -0.89 and data[last, 0] > 0.89

    task = await press("audio_excerpt", _extrait(start_at=0.5075, end_at=1.0025, plays=4))
    out = np.zeros((441, 2), dtype="float32")
    heard = []
    stream = card.last
    for _ in range(250):
        if not card.streams:
            break
        try:
            stream.callback(out, 441, None, None)
        except Exception:
            card.streams.remove(stream)
            stream.finished()
        heard.append(out[:, 1].copy())
    await _settle()
    heard = np.concatenate(heard)
    assert _steps(task) == {"b": "on_end"}
    assert np.flatnonzero(heard)[-1] == pytest.approx(4 * (last - first), abs=3)
    # Sans jonction, 1,8 d'un échantillon au suivant ; la sinusoïde seule en fait 0,013.
    assert _jumps(heard) < 0.03
    assert np.abs(heard).max() <= 0.9  # la jonction ne dépasse jamais le son lui-même


async def test_a_steady_ambience_has_no_hole_at_the_seam(card, press):  # noqa: F811
    await press("audio_excerpt", {"file": "a.wav", "end_at": 0.05, "plays": 0})
    await card.play(60)  # 1200 tours
    assert _heard(card) == pytest.approx(np.full(60 * RATE, 0.5))
    # Un seul appel de la carte son peut contenir plusieurs tours.
    assert card.last.pull(500) == pytest.approx(0.5)


async def test_an_echo_does_not_make_the_end_click(card, press):  # noqa: F811
    await press("audio_excerpt", {"file": "a.wav", "end_at": 1})
    audio.set_reverb("principal", 1.0, 0.9, 0.0)
    await card.play(1.1)
    end = _heard(card)[990:]
    assert end[0] > 1 and end[-1] == 0  # la reverb porte loin au-dessus du son sec
    assert np.abs(np.diff(end)).max() < end[0] / 4


# --- Les autres blocs du groupe, sur un extrait sans fin ---


@pytest.fixture
def endless(press):  # noqa: F811
    async def _endless(**config):
        return await press("audio_excerpt", _extrait(start_at=2, end_at=3, plays=0, **config))

    return _endless


@pytest.mark.parametrize("how", ["audio_stop", "panic"])
async def test_a_stop_is_silent_in_a_few_milliseconds(card, press, endless, how):  # noqa: F811
    task = await endless()
    await card.play(25.5)
    before = len(card.last.tape)
    await press(how, {})
    assert _steps(task) == {"b": "annulé"}  # le flow n'attend pas la fin du son, et `on_end` ne part pas
    assert audio.status("principal") == "stopped"
    await card.play(0.1)
    assert card.streams == [] and not audio._background
    tail = np.array(card.last.tape[before - 1 :])
    assert tail[0] > 0.2 and np.abs(np.diff(tail)).max() < 0.12  # descend au lieu de tomber
    assert np.flatnonzero(tail)[-1] <= EDGE


async def test_a_stop_while_paused_or_on_a_dead_card_closes_the_stream(card, press, endless):  # noqa: F811
    await endless()
    await press("audio_toggle", {})
    await press("audio_stop", {})
    assert card.streams == []
    await endless()
    await press("audio_stop", {})  # et la carte ne demande plus rien
    await asyncio.sleep(0.6)
    assert card.streams == [] and not audio._background


async def test_a_new_sound_starts_without_waiting(card, press, endless):  # noqa: F811
    first = await endless()
    await card.play(1)
    await press("audio_output", {"file": "b.wav"})
    assert _steps(first) == {"b": "annulé"}
    assert await card.play(0.01) == pytest.approx(0.1)
    assert len(card.streams) == 1


async def test_stop_then_toggle_in_the_same_flow_starts_the_sound(card, press, endless):  # noqa: F811
    await endless()
    await press(_flow(("s", "audio_stop", {}), ("t", "audio_toggle", {"file": "b.wav"}), edges=(("s", "default", "t"),)))
    direct = await press("audio_toggle", {"file": "b.wav"})
    assert _steps(direct) == {"b": "paused"}  # le premier Lecture / Pause a bien lancé le sien


async def test_fading_stop_keeps_looping_while_it_goes_down(card, press, endless):  # noqa: F811
    task = await endless()
    stopping = await press("audio_stop", {"fade": 0.3})
    assert await card.play(2.5) > 0  # deux tours et demi plus loin, il descend toujours
    await asyncio.wait_for(stopping, 2)
    await card.play(0.1)
    assert card.streams == [] and _steps(task) == {"b": "annulé"}


async def test_crossfade_out_of_an_endless_excerpt(card, press, endless):  # noqa: F811
    task = await endless()
    await card.play(0.5)
    await press("audio_crossfade", {"file": "b.wav", "fade": 3})
    assert await card.play(1.5) > 0.2 and len(card.streams) == 2
    assert await card.play(1.6) == pytest.approx(0.1)
    assert len(card.streams) == 1 and _steps(task) == {"b": "annulé"}


async def test_pause_keeps_the_place_and_the_count(card, press):  # noqa: F811
    task = await press("audio_excerpt", _extrait(start_at=2, end_at=3, plays=2))
    await card.play(1.5)
    await press("audio_toggle", {})
    assert await card.play(5) == 0
    await press("audio_toggle", {})
    assert await card.play(0.1) == pytest.approx(RAMP[2599, 0])
    await card.play(0.5)
    assert _steps(task) == {"b": "on_end"}


async def test_seek_stays_inside_the_passage(card, press, endless):  # noqa: F811
    await endless()
    await press("audio_seek", {"seconds": 2.7})
    assert await card.play(0.1) == pytest.approx(RAMP[2799, 0])
    await press("audio_seek", {"seconds": 0})
    assert await card.play(0.1) == pytest.approx(RAMP[2099, 0])
    await press("audio_seek", {"seconds": 8})  # au-delà : cette lecture est finie, la suivante commence
    assert await card.play(0.1) == pytest.approx(RAMP[2099, 0])


async def test_a_loop_marked_by_hand_holds_then_lets_the_passage_finish(card, press):  # noqa: F811
    task = await press("audio_excerpt", _extrait(start_at=2, end_at=3, plays=2))
    await card.play(0.2)
    await press("audio_loop_mark_start", {})
    await card.play(0.3)
    await press("audio_loop_mark_end", {})
    await card.play(10)
    assert audio.playback_of("principal").plays == 2 and not task.done()
    await press("audio_loop_clear", {})
    await card.play(0.9)
    assert audio.playback_of("principal").plays == 1
    await card.play(1)
    assert _steps(task) == {"b": "on_end"}


async def test_a_loop_marked_on_the_very_end_does_not_fade(card, press):  # noqa: F811
    await press("audio_excerpt", {"file": "a.wav", "end_at": 1})
    playback = audio.playback_of("principal")
    playback.loop_start, playback.loop_end = 500, 999
    await card.play(5)
    assert _heard(card) == pytest.approx(np.full(5000, 0.5))


async def test_the_next_block_can_play_on_the_same_group(card, press):  # noqa: F811
    task = await press(
        _flow(
            ("a", "audio_excerpt", _extrait(start_at=2, end_at=3, plays=2)),
            ("b", "audio_excerpt", _extrait(start_at=5, end_at=6)),
            edges=(("a", "on_end", "b"),),
        )
    )
    await card.play(2.1)
    assert await card.play(0.1) == pytest.approx(RAMP[5099, 0])
    await card.play(1)
    assert _steps(task) == {"a": "on_end", "b": "on_end"}


async def test_the_player_widget_knows_where_the_passage_ends(card, press, monkeypatch):  # noqa: F811
    sent = []

    async def broadcast(message):
        sent.append(message)

    monkeypatch.setattr(live, "broadcast", broadcast)
    monkeypatch.setattr(audio, "_led_state", lambda *a: None)
    monkeypatch.setattr(pads, "push", lambda *a, **k: None)
    await press("audio_excerpt", _extrait(start_at=2, end_at=3, plays=0), widget_id=7)
    await card.play(1.5)
    await asyncio.sleep(0.1)
    # La position est celle du fichier, comme la forme d'onde ; elle revient au début du passage.
    assert {k: sent[-1][k] for k in ("elapsed", "duration", "start", "end")} == {
        "elapsed": 2.5, "duration": 10.0, "start": 2.0, "end": 3.0
    }


async def test_from_a_script(card):  # noqa: F811
    task = asyncio.create_task(AudioApi().play_excerpt("rampe.wav", 2, 3, 2, volume=0.5))
    await _settle()
    assert await card.play(1.1) == pytest.approx(RAMP[2099, 0] / 2)
    await card.play(1)
    await asyncio.wait_for(task, 1)


def test_the_check_before_the_show_and_the_group_list_know_this_block(db_session, monkeypatch, tmp_path):
    monkeypatch.setattr(audio_files, "AUDIO_FILES_DIR", tmp_path)
    monkeypatch.setattr(audio, "check_output", lambda: "Haut-parleurs")
    view = View(name="Régie", project_id=1)
    db_session.add(view)
    db_session.commit()
    widget = add_bound_widget(db_session, view.id, style={"label": "Cloche"}, local_no=1)
    flow = _flow(("b", "audio_excerpt", {"file": "cloche.wav", "channel": "cloches"}))
    db_session.add(BlockFlow(widget_id=widget.id, graph_data=flow))
    db_session.commit()
    report = check.run(db_session, 1)
    assert [p["texte"] for p in report.problems] == ["Lecture d'un extrait : le fichier « cloche.wav » est introuvable"]
    assert channels.list_channels(db_session) == ["cloches"]


def test_the_file_follows_the_project_to_another_computer(client, monkeypatch, tmp_path):
    folder = tmp_path / "ici"
    folder.mkdir()
    (folder / "cloche.wav").write_bytes(b"ICI")
    monkeypatch.setattr(audio_files, "AUDIO_FILES_DIR", folder)
    project = client.post("/api/projects", json={"name": "Spectacle"}).json()["id"]
    view = client.post("/api/views", json={"name": "Régie", "project_id": project}).json()["id"]
    pad = client.post(
        "/api/widgets", json={"view_id": view, "kind": "pad", "layout": {"col": 0, "row": 0}, "style": {}}
    ).json()["id"]
    passage = {"file": "cloche.wav", "start_at": 1.5, "end_at": 2, "plays": 3}
    flow = {"graph_data": _flow(("b", "audio_excerpt", passage))}
    assert client.put(f"/api/widgets/{pad}/block-flow", json=flow).status_code == 200
    archive = client.get(f"/api/projects/{project}/export").content

    there = tmp_path / "ailleurs"
    there.mkdir()
    (there / "cloche.wav").write_bytes(b"UN AUTRE SON")
    monkeypatch.setattr(audio_files, "AUDIO_FILES_DIR", there)
    done = client.post("/api/projects/import", files={"file": ("p.zip", archive, "application/zip")})
    assert done.status_code == 201, done.text
    [new] = client.get(f"/api/views?project_id={done.json()['project_id']}").json()
    [widget] = [w["id"] for w in client.get(f"/api/widgets?view_id={new['id']}").json()]
    nodes = client.get(f"/api/widgets/{widget}/block-flow").json()["graph_data"]["nodes"]
    config = next(n["data"] for n in nodes if n["type"] == "audio_excerpt")
    assert config["file"] != "cloche.wav" and (there / config["file"]).read_bytes() == b"ICI"
    assert {k: v for k, v in config.items() if k != "file"} == {"start_at": 1.5, "end_at": 2, "plays": 3}


async def test_the_first_play_rises_and_the_next_ones_do_not(card, press):  # noqa: F811
    await press("audio_excerpt", _extrait(file="a.wav", end_at=2, plays=0, fade=1, volume=60))
    assert await card.play(0.1) < 0.1
    assert await card.play(1) == pytest.approx(0.3, abs=0.01)  # 0,5 dans le fichier, à 60 %
    await card.play(1)  # la deuxième lecture a commencé
    assert min(_heard(card)[1100:]) > 0.29


async def test_a_fading_stop_during_the_rise_wins(card, press):  # noqa: F811
    await press("audio_excerpt", _extrait(file="a.wav", plays=0, fade=1))
    await card.play(0.2)
    stop = await press("audio_stop", {"fade": 0.1})
    await card.play(0.2)
    await stop
    await _settle()
    await card.play(0.1)
    assert card.streams == [] and audio.status("principal") == "stopped"
