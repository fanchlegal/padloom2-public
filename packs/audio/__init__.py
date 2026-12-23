"""Pack audio : lecture de fichiers sonores par groupe, avec fondus, boucles et retour de
progression vers les widgets."""

import gc
import os

# Aliasé : sans ça, le nom `entities` du noyau masquerait le sous-module `entities` de ce
# pack pour ses propres imports relatifs (collision classique paquet/module de même nom).
import entities as entity_registry
import extensions

from . import channels, corrections, engine, files, router, sortie
from .api import AudioApi


def _audio_channels(session, project_id):
    # Type d'entité « virtuel » : pas une table, mais les groupes déjà utilisés dans les flows.
    # L'id EST le nom, d'où un champ `ref` qui stocke une chaîne et se déclare `creatable`.
    return [{"id": name, "name": name} for name in channels.list_channels(session)]


async def _panic(session) -> None:
    engine.stop_all()


def _sequence_channel_paused(channel: str) -> None:
    """Une séquence se met en pause (`extensions.emit`, `packs/sequences/engine.py`) : elle
    connaît ses propres canaux, pas les nôtres — c'est elle qui nous dit lequel figer plutôt
    que nous appeler en direct (§3.2)."""
    engine.pause(channel)


def _sequence_channel_resumed(channel: str) -> None:
    engine.resume(channel)


def _check_sounds(report) -> None:
    """La vérification sait qu'un fichier est là, pas s'il se lit."""
    for file in sorted(corrections.sounds_in(report.blocks)):
        if not os.path.isfile(files.resolve_audio_path(file)) or files.is_readable(file):
            continue
        places = [
            (report.place(view, widget)[0], f"/widgets/{widget.id}/blocks")
            for view in report.views
            for widget in view.widgets
            if widget.block_flow
            and file in corrections.sounds_in(
                (node.get("type", ""), node.get("data") or {}) for node in widget.block_flow.graph_data.get("nodes", [])
            )
        ]
        for place in places or [("Sortie audio", "/p/audio")]:  # une séquence, un script de démarrage
            report.problem(
                f"Le son « {file} » ne se lira pas : format non pris en charge, ou fichier abîmé. Convertis-le en "
                "WAV, FLAC ou MP3",
                place,
            )


def _show_check(report) -> None:
    """La vérification avant spectacle demande à qui sait : la sortie son est-elle encore là ? Un projet
    sans aucun son n'a pas à s'en soucier."""
    if not any(t.startswith("audio_") or "pl.audio" in str(c.get("code", "")) for t, c in report.blocks):
        return
    _check_sounds(report)
    try:
        name, absent = engine.check_output(), sortie.missing()
        if absent is None:
            report.ok(f"La sortie son s'ouvre ({name})")
        else:
            report.problem(
                f"La sortie son choisie, « {absent} », n'est pas là : le son sort par « {name} ». Branche-la et "
                "relance padloom2, ou choisis-en une autre",
                ("Sortie audio", "/p/audio"),
            )
    except Exception:
        report.problem(
            "La sortie son ne s'ouvre pas : débranchée ou absente. Choisis-en une autre, ou rebranche-la "
            "et relance padloom2",
            ("Sortie audio", "/p/audio"),
        )


# Le ramasse-miettes de Python fige aussi le calcul du son, de 15 à 200 ms par passage : à son seuil d'origine
# (2 000), il passe toutes les deux secondes quand la lumière bouge, et la musique saccade (BUG-130).
_GC_THRESHOLD = 50_000


async def start() -> None:
    gc.set_threshold(_GC_THRESHOLD)
    sortie.load()


def setup(app) -> None:
    entity_registry.register("audio_channel", _audio_channels, label="Groupes audio")
    entity_registry.register(
        corrections.KIND, corrections.list_names, corrections.validate, label="Volumes corrigés", page="/p/audio"
    )
    # Les champs `audio_file_select` portent un chemin relatif à la bibliothèque de sons :
    # l'export d'un projet les emporte sans savoir qu'il s'agit d'audio.
    extensions.register_file_store("files", lambda: files.AUDIO_FILES_DIR)
    extensions.on("panic", _panic)
    extensions.on("show_check", _show_check)
    extensions.on("sequence_channel_paused", _sequence_channel_paused)
    extensions.on("sequence_channel_resumed", _sequence_channel_resumed)
    extensions.register_pl_api("audio", lambda session: AudioApi())
    if app is not None:
        app.include_router(router.router)
