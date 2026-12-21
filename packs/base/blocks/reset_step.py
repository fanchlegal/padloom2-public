import runtime_state

BLOCK = {
    "kind": "reset_step",
    "label": "Remettre à zéro une liste d'étapes",
    "category": "Logique",
    "fields": [
        {
            "key": "name",
            "label": "Liste",
            "type": "text",
            "placeholder": "go",
            "default": "go",
            "hint": "Doit correspondre au nom donné dans le bloc « Étape suivante (GO) » à remettre à zéro.",
        },
    ],
    "outputs": ["default"],
}


async def run(ctx, config, pl):
    runtime_state.reset_steps(config.get("name") or "go")
    return "default"
