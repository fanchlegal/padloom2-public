"""État runtime générique du noyau : ce qu'un flow peut retenir entre deux déclenchements,
sans qu'aucun domaine n'entre en jeu. Remis à zéro au redémarrage.

Exposé aux blocs et aux scripts par `pl.state`. Un pack qui a besoin d'un état à lui le garde
dans ses propres modules (cf. `packs/dmx/state.py`), il n'encombre pas celui-ci.
"""

# État on/off générique par (Widget, clé) — sert par ex. à un pad "switch/toggle"
# (bloc toggle_state) : même logique éphémère que le reste de ce module, pas de
# notion de pad "spécial", juste une clé que n'importe quel flow peut lire/écrire.
_widget_toggle_state: dict[tuple[int, str], bool] = {}


def toggle_widget_state(widget_id: int, key: str = "on") -> bool:
    state_key = (widget_id, key)
    new_value = not _widget_toggle_state.get(state_key, False)
    _widget_toggle_state[state_key] = new_value
    return new_value


def get_widget_state(widget_id: int, key: str = "on") -> bool:
    return _widget_toggle_state.get((widget_id, key), False)


# Compteurs du bloc "Étape suivante" (GO séquentiel), partagés par tous les widgets qui
# utilisent le même nom : un pad GO et un pad "retour au début" agissent sur la même liste.
_step_counters: dict[str, int] = {}


def next_step(name: str, count: int, loop: bool) -> int:
    """Avance le compteur `name` et renvoie l'étape à jouer (1..count). Au-delà de la
    dernière, repart à 1 si `loop`, sinon reste sur la dernière."""
    done = _step_counters.get(name, 0)
    _step_counters[name] = done + 1
    return done % count + 1 if loop else min(done + 1, count)


def reset_steps(name: str) -> None:
    _step_counters.pop(name, None)


# --- magasin clé/valeur générique, à portée choisie (tâche R5) ------------------------
#
# Ce qu'un flow veut retenir entre deux déclenchements et qui n'a pas de forme imposée : un
# numéro de banque, un préréglage courant, un drapeau « on a déjà fait l'annonce ». Trois
# portées, parce que les trois se rencontrent vraiment :
#
# - `global` : tout le process — un mode d'exploitation partagé par toutes les vues ;
# - `view`   : la vue en cours — deux vues du même projet ne se marchent pas dessus ;
# - `widget` : le widget en cours — l'équivalent de `toggle_widget_state`, en plus général.
#
# `pl.state.set(...)` remplit `scope_id` tout seul depuis le flow courant ; on ne le passe à la
# main que pour viser un AUTRE widget ou une AUTRE vue.

_store: dict[tuple[str, int | None, str], object] = {}


def _key(key: str, scope: str, scope_id: int | None) -> tuple[str, int | None, str]:
    if scope not in ("global", "view", "widget"):
        raise ValueError(f"Portée inconnue : {scope!r} (global, view ou widget)")
    if scope != "global" and scope_id is None:
        raise ValueError(f"Portée « {scope} » : aucun {scope} courant, préciser scope_id")
    return (scope, None if scope == "global" else scope_id, key)


def get(key: str, default: object = None, scope: str = "global", scope_id: int | None = None) -> object:
    return _store.get(_key(key, scope, scope_id), default)


def set(key: str, value: object, scope: str = "global", scope_id: int | None = None) -> object:
    """Nommé `set` comme le verbe attendu dans un script (`pl.state.set("banque", 2)`) ; il
    masque le builtin du même nom dans CE module, qui ne s'en sert pas."""
    _store[_key(key, scope, scope_id)] = value
    return value


def toggle(key: str, scope: str = "global", scope_id: int | None = None) -> bool:
    """Bascule un booléen et renvoie sa nouvelle valeur. Une valeur non booléenne déjà posée
    est lue pour sa véracité (`bool(...)`), pas rejetée : un script qui écrit 0 puis bascule
    attend `True`."""
    state_key = _key(key, scope, scope_id)
    new_value = not bool(_store.get(state_key, False))
    _store[state_key] = new_value
    return new_value


def clear(scope: str = "global", scope_id: int | None = None) -> int:
    """Vide une portée entière et renvoie le nombre de clés retirées."""
    prefix = _key("", scope, scope_id)[:2]
    doomed = [k for k in _store if k[:2] == prefix]
    for k in doomed:
        del _store[k]
    return len(doomed)


def demo() -> None:
    """Vérification minimale des portées — `python3 backend/runtime_state.py`."""
    assert get("x") is None
    assert set("x", 1) == 1
    assert get("x") == 1
    assert get("x", scope="view", scope_id=7) is None, "une portée ne fuit pas dans une autre"
    assert set("x", 2, scope="view", scope_id=7) == 2
    assert get("x") == 1 and get("x", scope="view", scope_id=7) == 2
    assert toggle("on", scope="widget", scope_id=3) is True
    assert toggle("on", scope="widget", scope_id=3) is False
    assert get("on", scope="widget", scope_id=4) is None, "deux widgets ne partagent rien"
    assert clear("view", 7) == 1 and get("x", scope="view", scope_id=7) is None
    try:
        get("x", scope="view")
    except ValueError:
        pass
    else:
        raise AssertionError("une portée view sans id doit lever")
    clear()
    clear("widget", 3)
    print("runtime_state : portées OK")


if __name__ == "__main__":
    demo()
