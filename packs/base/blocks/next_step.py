import runtime_state

MAX_STEPS = 8

BLOCK = {
    "kind": "next_step",
    "label": "Étape suivante (GO)",
    "category": "Logique",
    "fields": [
        {
            "key": "name",
            "label": "Liste",
            "type": "text",
            "placeholder": "go",
            "default": "go",
            "hint": (
                "Nom de la liste d'étapes. Tous les pads qui utilisent le même nom partagent le même "
                "compteur (remis à zéro au redémarrage du serveur, ou par « Remettre à zéro une liste "
                "d'étapes »)."
            ),
        },
        {
            "key": "count",
            "label": "Nombre d'étapes",
            "type": "number",
            "default": 4,
            "hint": f"Maximum {MAX_STEPS}. Chaque appui déclenche la sortie suivante : 1, puis 2, puis 3…",
        },
        {
            "key": "loop",
            "label": "Après la dernière",
            "type": "select",
            "options": ["loop", "stay"],
            "option_labels": {"loop": "Repartir à l'étape 1", "stay": "Rester sur la dernière"},
            "default": "loop",
        },
    ],
    "outputs": [str(i) for i in range(1, MAX_STEPS + 1)],
}


async def run(ctx, config, pl):
    name = config.get("name") or "go"
    count = max(1, min(int(config.get("count") or 4), MAX_STEPS))
    step = runtime_state.next_step(name, count, config.get("loop", "loop") == "loop")
    return str(step)
