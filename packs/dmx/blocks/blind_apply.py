import asyncio

from packs.dmx import state as console_state

from ..block_values import settle

BLOCK = {
    "kind": "blind_apply",
    "label": "Aveugle : appliquer et sortir",
    "category": "Logique",
    "fields": [
        {"key": "fade", "label": "Fondu (s)", "type": "number", "default": 0},
    ],
    "outputs": ["live"],
}


async def run(ctx, config, pl):
    if not console_state.is_blind():
        return "live"  # pas entré en aveugle : rien à appliquer
    fade = float(config.get("fade") or 0)
    results = await asyncio.gather(  # fondus en parallèle
        *(pl.dmx.send(d, v, fade=fade) for d, v in console_state.leave_blind(apply=True).items()),
        return_exceptions=True,
    )
    settle([r for r in results if not isinstance(r, ValueError)])  # ValueError : Device supprimé entre-temps
    return "live"
