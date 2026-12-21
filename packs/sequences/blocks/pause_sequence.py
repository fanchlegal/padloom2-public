from ..sequence_action import SEQUENCE_ID_FIELD, run_action

BLOCK = {
    "kind": "pause_sequence",
    "label": "Mettre en pause séquence",
    "category": "Sortie",
    "fields": [SEQUENCE_ID_FIELD],
    "outputs": ["default", "error"],
}


async def run(ctx, config, pl):
    return await run_action(ctx, config, pl, lambda pl, sid: pl.sequence.pause(sid))
