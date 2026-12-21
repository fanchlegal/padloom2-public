"""Ce que les quatre blocs de contrôle d'une séquence partagent : résoudre son id, appeler le
verbe `pl.sequence` qui leur correspond, rapporter l'erreur pareil pour les quatre.

Chaque bloc ne diffère que par **le verbe appelé** (jouer, arrêter, mettre en pause, reprendre) —
un vrai partage à factoriser, pas une configuration à masquer derrière un champ (invariant 6).
"""

from typing import Awaitable, Callable

SEQUENCE_ID_FIELD = {"key": "sequence_id", "label": "Séquence", "type": "ref", "entity": "sequence", "default": None}


async def run_action(ctx: dict, config: dict, pl, action: Callable[[object, int], Awaitable[None]]) -> str:
    sequence_id = config.get("sequence_id")
    if sequence_id is None:
        ctx["sequence_error"] = "Aucune séquence configurée"
        return "error"
    try:
        await action(pl, int(sequence_id))
    except Exception as exc:
        ctx["sequence_error"] = str(exc)
        return "error"
    return "default"
