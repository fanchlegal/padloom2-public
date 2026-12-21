"""dmx_output -> dmx_channels/dmx_roles, effect -> effect_fixtures/effect_channels

DETTE-DMX-TARGET-01 : ces deux blocs portaient un champ `target` qui changeait ce qu'ils
FAISAIENT (invariant 3 du cahier des charges, §2). Ils sont scindes en deux briques chacun.

Les flux deja enregistres sont reecrits plutot que supprimes : la valeur de `target` dit vers
quelle brique chaque noeud part, donc la reprise est exacte et les vues de Francois continuent
de fonctionner. Le champ `target` lui-meme est retire de la config des noeuds, ainsi que
l'ancien format de role a un seul rele (role/source/value), converti en `roles: [...]`.

Concerne les `block_flow.graph_data` (les flux des widgets), les `viewversion.data`
(l'historique des vues) et les `entity.data` de kind "sequence" (les blocs poses sur une
timeline).

Revision ID: e5b2d90c41af
Revises: d3f81c50a7b6
Create Date: 2026-09-24 20:00:00.000000

"""
import json
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op


revision: str = 'e5b2d90c41af'
down_revision: Union[str, Sequence[str], None] = 'd3f81c50a7b6'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def _split(node_type: str, config: dict) -> tuple[str, dict]:
    """(nouveau type, nouvelle config) pour un noeud. Inchange si ce n'est pas un des deux."""
    if node_type == "dmx_output":
        target = config.pop("target", "device")
        if target == "selection":
            config.pop("device_id", None)
            config.pop("channels", None)
            if not config.get("roles") and config.get("role"):
                # Ancien format a un seul role, porte a plat sur le noeud.
                config["roles"] = [{
                    "role": config["role"],
                    "source": config.get("source", "fixed"),
                    "value": config.get("value", 0),
                }]
            for key in ("role", "source", "value"):
                config.pop(key, None)
            return "dmx_roles", config
        for key in ("fixture_ids", "roles", "role"):
            config.pop(key, None)
        return "dmx_channels", config

    if node_type == "effect":
        target = config.pop("target", "fixtures")
        if target == "device":
            config.pop("fixture_ids", None)
            config.pop("role", None)
            return "effect_channels", config
        config.pop("device_id", None)
        config.pop("channels", None)
        return "effect_fixtures", config

    return node_type, config


def _rewrite(payload, reverse: bool = False) -> tuple:
    """Parcourt une structure JSON et reecrit tout noeud/bloc reconnu. Renvoie (payload, touche)."""
    touched = False

    def walk(value):
        nonlocal touched
        if isinstance(value, list):
            return [walk(v) for v in value]
        if not isinstance(value, dict):
            return value

        node = {k: walk(v) for k, v in value.items()}
        # Un noeud de flux porte `type` + `data` ; un bloc de timeline porte `type` + `config`.
        for type_key, config_key in (("type", "data"), ("type", "config")):
            kind = node.get(type_key)
            if not isinstance(kind, str):
                continue
            config = node.get(config_key)
            if not isinstance(config, dict):
                continue
            new_kind, new_config = (
                _merge(kind, config) if reverse else _split(kind, dict(config))
            )
            if new_kind != kind:
                node[type_key] = new_kind
                node[config_key] = new_config
                touched = True
                break
        return node

    return walk(payload), touched


def _merge(node_type: str, config: dict) -> tuple[str, dict]:
    """Retour en arriere : les deux briques redeviennent une, avec son champ `target`."""
    config = dict(config)
    if node_type == "dmx_channels":
        return "dmx_output", {**config, "target": "device"}
    if node_type == "dmx_roles":
        return "dmx_output", {**config, "target": "selection"}
    if node_type == "effect_fixtures":
        return "effect", {**config, "target": "fixtures"}
    if node_type == "effect_channels":
        return "effect", {**config, "target": "device"}
    return node_type, config


# Noms de tables tels que SQLModel les cree (pas de underscore) : `blockflow`, `viewversion`.
_TARGETS = [
    ("blockflow", "id", "graph_data", None),
    ("viewversion", "id", "data", None),
    ("entity", "id", "data", "sequence"),
]


def _apply(reverse: bool) -> None:
    connection = op.get_bind()
    inspector = sa.inspect(connection)
    for table, id_column, json_column, kind in _TARGETS:
        # Jamais en silence : une table absente ici voudrait dire un nom faux, et la migration
        # ne ferait rien sans le dire (c'est arrive pendant l'ecriture de celle-ci).
        assert inspector.has_table(table), f"table introuvable : {table}"
        where = " WHERE kind = :kind" if kind else ""
        rows = connection.execute(
            sa.text(f"SELECT {id_column}, {json_column} FROM {table}{where}"),
            {"kind": kind} if kind else {},
        ).fetchall()
        for row_id, raw in rows:
            if not raw:
                continue
            payload = json.loads(raw) if isinstance(raw, str) else raw
            rewritten, touched = _rewrite(payload, reverse=reverse)
            if touched:
                connection.execute(
                    sa.text(f"UPDATE {table} SET {json_column} = :payload WHERE {id_column} = :id"),
                    {"payload": json.dumps(rewritten), "id": row_id},
                )


def upgrade() -> None:
    _apply(reverse=False)


def downgrade() -> None:
    _apply(reverse=True)
