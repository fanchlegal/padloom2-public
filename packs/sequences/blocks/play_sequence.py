from ..sequence_action import SEQUENCE_ID_FIELD, run_action

BLOCK = {
    "kind": "play_sequence",
    "label": "Lancer séquence",
    "category": "Sortie",
    "fields": [
        SEQUENCE_ID_FIELD,
        {"key": "loop", "label": "Boucle", "type": "bool", "default": False},
    ],
    "outputs": ["default", "error"],
}


async def run(ctx, config, pl):
    loop = bool(config.get("loop"))
    return await run_action(ctx, config, pl, lambda pl, sid: pl.sequence.play(sid, loop=loop))
