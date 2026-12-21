"""Les rôles d'un projecteur dans l'ordre, et la couleur qui les rend reconnaissables.

Sert aux briques qui montrent à l'opérateur ce que chaque fader règle en ce moment : les rôles
changent avec le projecteur sélectionné (un PC LED n'a pas ceux d'un laser).
"""

# L'ordre d'affichage : les couleurs d'abord, dans l'ordre où on les lit, puis le reste tel que le
# patch le donne. Sans ça, l'ordre dépendrait du dictionnaire de rôles du projecteur.
_PREFERRED = ("dimmer", "red", "green", "blue", "white", "amber", "uv", "warm", "cold")

# Un rôle qu'on ne connaît pas garde un gris neutre : mieux vaut « pas de couleur » qu'une couleur
# trompeuse sur un canal de mode ou de pan.
UNKNOWN = "#6b7280"
_COLORS = {
    "red": "#ef4444", "green": "#22c55e", "blue": "#3b82f6", "white": "#ffffff",
    "amber": "#f59e0b", "uv": "#a855f7", "dimmer": "#d1d5db", "warm": "#fbbf24",
    "cold": "#93c5fd",
}


def ordered_roles(fixture) -> list[str]:
    known = [r for r in _PREFERRED if r in fixture.roles]
    rest = sorted((r for r in fixture.roles if r not in _PREFERRED),
                  key=lambda r: fixture.roles[r])
    return known + rest


def color_of(role: str) -> str:
    return _COLORS.get(role, UNKNOWN)
