from pydantic import BaseModel


class MacroRunResult(BaseModel):
    """Ce que rend l'exécution d'une macro. Une macro fautive est un `ok: false` à afficher,
    pas une erreur HTTP : le script est écrit dans l'interface, il échoue comme on se trompe."""

    ok: bool
    # Ce que la macro a imprimé (`print`) — c'est son compte rendu, rien ne le remplace.
    output: str = ""
    error: str | None = None
