"""Le spectre sur des pads physiques : une case s'allume quand sa bande dépasse son palier.

Une « case de spectre » est un widget ordinaire (`spectrumcell`) qui dit deux choses : quelle
bande il regarde, et à partir de quel niveau il s'allume. Posées en colonnes sur une grille,
elles font un spectre en barres — à l'écran, et sur le contrôleur si elles portent un
déclencheur MIDI.

L'envoi passe par `extensions.led_set_many` : tout ce qui vise la même surface part dans le même
message. Un appel par case ferait décrocher un APC (BUG-018, BUG-020, BUG-026, BUG-027).
"""

from sqlmodel import Session, select

from . import spectrum

KIND = "spectrumcell"

# Dernière couleur envoyée à chaque case, pour n'envoyer que ce qui change. Une barre qui monte
# et descend ne bouge que de deux ou trois cases par image : sans ce souvenir on renverrait les
# 64 pads quatre fois par seconde pour rien.
_last: dict[int, tuple[int, int, int]] = {}


def _rgb(hexcolor: str | None) -> tuple[int, int, int]:
    text = (hexcolor or "").lstrip("#")
    try:
        return int(text[0:2], 16), int(text[2:4], 16), int(text[4:6], 16)
    except ValueError:
        return (0, 0, 0)


def push(channel: str, bands: list[float]) -> None:
    """Repeint les cases du groupe `channel` affichées par un Player. Appelée hors de la boucle
    asyncio (`asyncio.to_thread`) : les envois MIDI s'espacent avec des `sleep` bloquants."""
    import extensions
    import live
    from db import engine as db_engine
    from models import Widget

    views = live.active_view_ids()
    if not views:
        return

    changed: list[tuple[int, tuple[int, int, int]]] = []
    # Regroupé une fois par nombre de colonnes rencontré, pas une fois par case : toutes les cases
    # d'une même grille partagent le même découpage.
    grouped: dict[int, list[float]] = {}
    with Session(db_engine) as session:
        cells = session.exec(select(Widget).where(Widget.kind == KIND, Widget.view_id.in_(views))).all()
        for cell in cells:
            style = cell.style or {}
            if (style.get("channel") or "principal") != channel:
                continue
            columns = max(1, min(spectrum.BAND_COUNT, int(style.get("columns") or 8)))
            column = int(style.get("column") or 1)
            step = float(style.get("step") or 1)
            if columns not in grouped:
                grouped[columns] = spectrum.group(bands, columns)
            levels = grouped[columns]
            level = levels[column - 1] if 1 <= column <= len(levels) else 0.0
            lit = level >= step / 8.0
            rgb = _rgb(style.get("on_color") if lit else style.get("color"))
            if _last.get(cell.id) != rgb:
                _last[cell.id] = rgb
                changed.append((cell.id, rgb))
        extensions.led_set_many(session, changed)
