"""Références d'un bloc vers d'autres objets, lues d'après les métadonnées de la bibliothèque : le
`type` de champ (jamais son nom) dit ce que la valeur désigne — même principe que la duplication de
vue (`services/views.py`, DEC-26). Sert à l'export (quels fichiers audio emporter) et à l'import
(réécrire les identifiants). Cf. DEC-69."""

import re
from typing import Callable

from blocks import library

# Les `kind` d'entité qui ne portent pas un identifiant réécrivable : leur valeur n'est pas
# une clé primaire. Tous les autres se remappent, sans rien à énumérer ici — ajouter un type
# d'entité ne touche donc pas ce fichier.
NOT_REMAPPABLE = {"audio_channel"}

# Champs qui ne sont pas des `ref` mais désignent quand même quelque chose à réécrire.
FIELD_MAPS = {"audio_file_select": "files"}

# Clés portant un identifiant hors des champs déclarés d'un bloc : dans le `style` d'un widget
# et dans le `data` d'une entité (`device_id` d'un projecteur, `device_id` des canaux d'une
# mémoire). Réécrites en profondeur par `remap_ids_deep`.
DEEP_ID_FIELDS = {
    "device_id": "device",
    "fixture_id": "fixture",
    "fixture_ids": "fixture",
    "scene_id": "scene",
    "sequence_id": "sequence",
    "source_widget_id": "widget",
}

# Blocs natifs sans champ : pas dans la bibliothèque, aucune référence à réécrire.
_NATIVE = {"trigger", "call_entry"}

# Un script qui désigne un objet par son numéro (pl.call(12), pl.dmx.send(3, ...)) ne peut pas être
# réécrit : on le signale.
_SCRIPT_BY_ID = re.compile(r"pl\.(?:call|dmx\.send|midi\.send|osc\.send|sequence\.\w+)\(\s*\d+")


def references(
    block_type: str, config: dict, extra_meta: dict[str, dict] | None = None
) -> list[tuple[str, str, bool, list]]:
    """[(table, clé du champ, multi, valeurs)] pour chaque champ de référence renseigné.
    `extra_meta` : métadonnées de blocs pas encore installés (lues statiquement dans l'archive)."""
    meta = library.get_meta(block_type) or (extra_meta or {}).get(block_type)
    found = []
    for field in (meta or {}).get("fields", []):
        if field["type"] == "ref":
            entity = field.get("entity") or ""
            table = None if entity in NOT_REMAPPABLE or not entity else entity
            multi = bool(field.get("multi"))
        else:
            table = FIELD_MAPS.get(field["type"])
            multi = False
        value = config.get(field["key"])
        if table is None or value in (None, "", []):
            continue
        found.append((table, field["key"], multi, list(value) if multi else [value]))
    return found


def remap_config(
    block_type: str,
    config: dict,
    maps: dict[str, dict],
    warn: Callable[[str], None],
    extra_meta: dict[str, dict] | None = None,
) -> dict:
    """Copie de `config` dont les références passent par `maps` (ancien -> nouvel identifiant).
    Une référence inconnue de l'archive est vidée et signalée ; un fichier audio absent de la
    table (chemin absolu, fichier manquant) est laissé tel quel."""
    if library.get_meta(block_type) is None and block_type not in _NATIVE and block_type not in (extra_meta or {}):
        warn(f"Bloc « {block_type} » absent de la bibliothèque de cette machine et de l'archive")
    out = dict(config)
    if block_type == "script":
        _warn_script(str(out.get("code", "")), f"Bloc Script : ", warn)
    for table, key, multi, values in references(block_type, config, extra_meta):
        if table == "files":
            out[key] = maps["files"].get(values[0], values[0])
            continue
        # Pas de table du tout : l'archive ne contient aucun objet de cette sorte (BUG-094).
        known = maps.get(table, {})
        mapped = []
        for value in values:
            if value in known:
                mapped.append(known[value])
            else:
                warn(f"Bloc « {block_type} » : référence {table} {value} absente de l'archive, champ vidé")
        out[key] = mapped if multi else (mapped[0] if mapped else None)
    return out


def _warn_script(code: str, prefix: str, warn: Callable[[str], None]) -> None:
    if _SCRIPT_BY_ID.search(code):
        warn(f"{prefix}désigne un objet par son numéro (ex. pl.call(12)) : à vérifier après l'import")


def warn_view_script(code: str | None, view_name: str, warn: Callable[[str], None]) -> None:
    if code:
        _warn_script(code, f"Script de démarrage de la vue « {view_name} » : ", warn)


def remap_ids_deep(node, maps: dict[str, dict], warn: Callable[[str], None] | None = None):
    """Réécrit en profondeur tout identifiant reconnu (`DEEP_ID_FIELDS`) d'un blob JSON.

    Sert là où les identifiants ne passent pas par un champ déclaré de bloc : le `style` d'un
    widget et le `data` d'une entité. Un id absent de la table de correspondance est mis à
    `None` (et signalé) plutôt que laissé tel quel — il pointerait sinon vers l'objet d'un
    autre projet, ce qui est pire qu'un champ vide."""
    if isinstance(node, list):
        return [remap_ids_deep(item, maps, warn) for item in node]
    if not isinstance(node, dict):
        return node
    out = {}
    for key, value in node.items():
        kind = DEEP_ID_FIELDS.get(key)
        table = maps.get(kind, {}) if kind else None
        if table is None:
            out[key] = remap_ids_deep(value, maps, warn)
        elif isinstance(value, list):
            out[key] = [table[v] for v in value if v in table]
            if warn and len(out[key]) != len(value):
                warn(f"« {key} » : une référence absente de l'archive a été retirée")
        elif value is None:
            out[key] = None
        else:
            out[key] = table.get(value)
            if warn and out[key] is None:
                warn(f"« {key} » : référence {value} absente de l'archive, champ vidé")
    return out
