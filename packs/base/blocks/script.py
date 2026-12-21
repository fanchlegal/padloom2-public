import ast

BLOCK = {
    "kind": "script",
    "label": "Script Python",
    "category": "Logique",
    "fields": [
        {"key": "code", "label": "Code", "type": "python", "placeholder": "ctx['x'] = 1", "default": "ctx['x'] = 1"},
    ],
    "outputs": ["default"],
}


async def run(ctx, config, pl):
    # exec() direct, sans sandbox : outil local de confiance (cf. .dev/DECISIONS.md
    # DEC-01). `pl` est exposé en plus de `ctx` depuis cette migration (DEC-15/21) —
    # PyCF_ALLOW_TOP_LEVEL_AWAIT permet d'écrire "await pl.audio.play(...)"
    # directement dans le script ; sans lui, les méthodes async de pl.* ne
    # feraient rien (coroutine créée mais jamais awaitée).
    code = config.get("code", "")
    compiled = compile(code, "<script>", "exec", flags=ast.PyCF_ALLOW_TOP_LEVEL_AWAIT)
    # `pl` et `ctx` en globals, pas en locals : une fonction définie dans le script ne voit
    # que les globals de son module, donc `def f(): pl.…` levait un NameError (BUG-061).
    coro = eval(compiled, {"ctx": ctx, "pl": pl})
    if coro is not None:
        await coro
    return "default"
