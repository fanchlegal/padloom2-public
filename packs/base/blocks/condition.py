BLOCK = {
    "kind": "condition",
    "label": "Condition",
    "category": "Logique",
    "fields": [
        {"key": "expression", "label": "Expression", "type": "text", "placeholder": "v > 0", "default": "v > 0"},
    ],
    "outputs": ["true", "false"],
}


async def run(ctx, config, pl):
    # Pas de sandbox (code de confiance, cf. .dev/DECISIONS.md DEC-01).
    expression = config.get("expression", "True")
    try:
        result = bool(eval(expression, {"__builtins__": {}}, dict(ctx)))
    except Exception:
        result = False
    return "true" if result else "false"
