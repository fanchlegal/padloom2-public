from ..sequence_action import SEQUENCE_ID_FIELD, run_action

BLOCK = {
    "kind": "resume_sequence",
    "label": "Reprendre séquence",
    "category": "Sortie",
    "fields": [SEQUENCE_ID_FIELD],
    "outputs": ["default", "error"],
}


async def run(ctx, config, pl):
    return await run_action(ctx, config, pl, lambda pl, sid: pl.sequence.resume(sid))
