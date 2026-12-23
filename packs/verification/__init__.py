"""Pack vérification : ce qui empêcherait de jouer ce soir, avant que le public n'entre.

Il lit ce que le noyau expose (vues, blocs, entités, ports) et ne connaît aucun domaine. Ce que seul un
autre pack sait, ce pack le dit lui-même : `extensions.emit("show_check", report)` est émis à chaque
vérification, et un pack qui écoute appelle `report.problem`, `report.unknown` ou `report.ok`
(cf. `check.Report`). Personne n'importe personne (DEC-173).
"""

from . import router


def setup(app) -> None:
    if app is not None:
        app.include_router(router.router)
