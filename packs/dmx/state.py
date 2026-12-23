"""État runtime du mode console : sélection courante, Programmeur, mode aveugle.

Déplacé depuis `backend/console_state.py` en R4 — c'est de l'état de domaine, il appartient
au pack qui s'en sert. Du simple état de module, importé par les seuls blocs de ce pack :
pas de registre, pas de hook (cf. CAHIER_DES_CHARGES.md §3.2). Remis à zéro au redémarrage.
"""

# Sélection courante : ids de Fixture visés par les faders de la vue Enregistrement.
_selected_fixture_ids: set[int] = set()

# Programmeur : dernière valeur écrite par (device_id, channel), et lesquels
# sont "touchés" depuis le dernier record_scene (les valeurs, elles, restent
# en sortie même après un record_scene — seul le marquage est réinitialisé).
_programmer_values: dict[tuple[int, int], int] = {}
_touched: set[tuple[int, int]] = set()
# Canaux dont la valeur vient d'une mémoire rappelée en aveugle, pas d'un réglage : ils s'enregistrent
# comme les autres, mais ne sont pas une retouche (cf. `retouched_entries`).
_recalled: set[tuple[int, int]] = set()


def select_fixtures(fixture_ids: list[int], mode: str = "replace") -> set[int]:
    global _selected_fixture_ids
    if mode == "replace":
        _selected_fixture_ids = set(fixture_ids)
    elif mode == "toggle":
        for fixture_id in fixture_ids:
            _selected_fixture_ids.symmetric_difference_update({fixture_id})
    else:  # "add"
        _selected_fixture_ids.update(fixture_ids)
    return set(_selected_fixture_ids)


def get_selected_fixture_ids() -> set[int]:
    return set(_selected_fixture_ids)


def set_programmer_value(device_id: int, channel: int, value: int) -> None:
    key = (device_id, channel)
    _programmer_values[key] = value
    _touched.add(key)
    _recalled.discard(key)


# Mode aveugle (blind, cf. DEC-68) : tant qu'il est actif, la sélection courante et le rappel de scène
# ne modifient que le Programmeur (donc ce qu'on enregistrera), pas la sortie DMX. `_blind_pending` =
# valeurs à envoyer à la sortie à l'« Appliquer » ; `_blind_undo` = état du Programmeur d'avant la
# première écriture aveugle de chaque canal, pour « Annuler ».
_blind = False
_blind_pending: dict[tuple[int, int], int] = {}
_blind_undo: dict[tuple[int, int], tuple[int | None, bool, bool]] = {}


def is_blind() -> bool:
    return _blind


def enter_blind() -> None:
    global _blind
    _blind = True


def blind_write(device_id: int, channel: int, value: int, recalled: bool = False) -> None:
    """`recalled` : la valeur vient d'une mémoire rappelée, pas d'un réglage."""
    key = (device_id, channel)
    _blind_undo.setdefault(key, (_programmer_values.get(key), key in _touched, key in _recalled))
    _blind_pending[key] = value
    set_programmer_value(device_id, channel, value)
    if recalled:
        _recalled.add(key)


def is_prepared_blind(device_id: int, channel: int) -> bool:
    return (device_id, channel) in _blind_pending


def leave_blind(apply: bool) -> dict[int, dict[int, int]]:
    """Sort du mode aveugle. `apply` : renvoie les valeurs à envoyer à la sortie, par device ; sinon
    le Programmeur redevient tel qu'il était avant les écritures aveugles."""
    global _blind
    _blind = False
    pending = dict(_blind_pending)
    if not apply:
        for key, (previous, was_touched, was_recalled) in _blind_undo.items():
            if previous is None:
                _programmer_values.pop(key, None)
            else:
                _programmer_values[key] = previous
            if was_touched:
                _touched.add(key)
            else:
                _touched.discard(key)
            if was_recalled:
                _recalled.add(key)
            else:
                _recalled.discard(key)
    _blind_pending.clear()
    _blind_undo.clear()
    by_device: dict[int, dict[int, int]] = {}
    if apply:
        for (device_id, channel), value in pending.items():
            by_device.setdefault(device_id, {})[channel] = value
    return by_device


def touched_entries() -> list[dict]:
    return [
        {"device_id": device_id, "channel": channel, "value": _programmer_values[(device_id, channel)]}
        for device_id, channel in _touched
    ]


def retouched_entries() -> list[dict]:
    """Les canaux touchés à la main, sans ceux qu'un rappel en aveugle a chargés."""
    return [e for e in touched_entries() if (e["device_id"], e["channel"]) not in _recalled]


def clear_touched() -> None:
    _touched.clear()
