from packs.dmx import state as console_state

BLOCK = {
    "kind": "blind_discard",
    "label": "Aveugle : annuler et sortir",
    "category": "Logique",
    "fields": [],
    "outputs": ["live"],
}


async def run(ctx, config, pl):
    if console_state.is_blind():
        console_state.leave_blind(apply=False)
    return "live"
