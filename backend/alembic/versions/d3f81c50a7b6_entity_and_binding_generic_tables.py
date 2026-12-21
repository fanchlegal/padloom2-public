"""tables generiques Entity et Binding (R3)

Fixture, FixtureProfile, Scene et Sequence fusionnent dans `entity` : toutes etaient deja
`(id, name, project_id, + blobs JSON)`, seule la forme de `data` changeait — et c'est ce que
le noyau n'a pas a connaitre. `widget.midi_binding` devient une ligne de `binding`, ce qui
permet d'en avoir PLUSIEURS par widget, de kinds differents. `widget.feedback_source`, mort
depuis DEC-47, disparait.

Les donnees sont reprises plutot que jetees, bien que Francois ait autorise la casse : ca
garde une base reelle (projecteurs patches, scenes enregistrees, vue AKAI a 64 pads lies)
pour verifier R4 en conditions reelles.

Les quatre tables fusionnant dans une seule, leurs ids se telescopent (une Fixture #3 et une
Scene #3 existaient toutes deux). Les lignes sont donc renumerotees, et toutes les references
a ces numeros sont reecrites : graphes de blocs, styles de widgets, blocs de sequences,
instantanes de versions de vue. Les noms de champs concernes (`fixture_id`, `fixture_ids`,
`scene_id`, `sequence_id`) sont ecrits en dur ici — c'est la seule facon de le faire dans une
migration, qui est par nature l'instantane d'un schema a une date donnee.

Ce qu'on perd volontairement, cf. DEC-77 : la cle etrangere fixture -> device. Une Fixture qui
pointe un Device supprime est desormais detectee a l'execution du bloc.

Revision ID: d3f81c50a7b6
Revises: c1a7e4b93f02
Create Date: 2026-09-23 19:00:00.000000

"""
import json
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = 'd3f81c50a7b6'
down_revision: Union[str, Sequence[str], None] = 'c1a7e4b93f02'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


# Nom du champ -> famille d'entite visee. Un champ au pluriel porte une liste d'ids.
REFERENCE_FIELDS = {
    'fixture_id': 'fixture',
    'fixture_ids': 'fixture',
    'scene_id': 'scene',
    'sequence_id': 'sequence',
    'source_widget_id': None,  # widget, pas une entite : jamais reecrit
}


def _json(value):
    """Une colonne JSON de SQLite revient en texte ou en objet selon le driver."""
    if isinstance(value, (dict, list)):
        return value
    if value in (None, ''):
        return None
    try:
        return json.loads(value)
    except (TypeError, ValueError):
        return None


def _remap(node, mapping: dict[tuple[str, int], int]):
    """Reecrit en profondeur tout `fixture_id`/`scene_id`/... d'un blob JSON quelconque.
    Un id introuvable dans la table de correspondance est laisse tel quel (reference deja
    cassee avant la migration : on ne la repare pas, on ne l'aggrave pas non plus)."""
    if isinstance(node, list):
        return [_remap(item, mapping) for item in node]
    if not isinstance(node, dict):
        return node
    out = {}
    for key, value in node.items():
        kind = REFERENCE_FIELDS.get(key)
        if kind and isinstance(value, int):
            out[key] = mapping.get((kind, value), value)
        elif kind and isinstance(value, list):
            out[key] = [mapping.get((kind, v), v) if isinstance(v, int) else v for v in value]
        else:
            out[key] = _remap(value, mapping)
    return out


def upgrade() -> None:
    op.create_table(
        'entity',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('kind', sa.String(), nullable=False),
        sa.Column('name', sa.String(), nullable=False),
        sa.Column('project_id', sa.Integer(), nullable=True),
        sa.Column('data', sa.JSON(), nullable=True),
        sa.ForeignKeyConstraint(['project_id'], ['project.id']),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index('ix_entity_kind', 'entity', ['kind'])
    op.create_index('ix_entity_project_id', 'entity', ['project_id'])

    op.create_table(
        'binding',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('widget_id', sa.Integer(), nullable=False),
        sa.Column('kind', sa.String(), nullable=False),
        sa.Column('config', sa.JSON(), nullable=True),
        sa.ForeignKeyConstraint(['widget_id'], ['widget.id']),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index('ix_binding_widget_id', 'binding', ['widget_id'])
    op.create_index('ix_binding_kind', 'binding', ['kind'])

    bind = op.get_bind()
    inspector = sa.inspect(bind)
    tables = set(inspector.get_table_names())
    mapping: dict[tuple[str, int], int] = {}

    def copy_rows(table: str, kind: str, to_data, scoped: bool = True) -> None:
        if table not in tables:
            return
        cols = {c['name'] for c in inspector.get_columns(table)}
        for r in bind.execute(sa.text(f'SELECT * FROM {table}')).mappings().all():
            project_id = r['project_id'] if scoped and 'project_id' in cols else None
            result = bind.execute(
                sa.text(
                    'INSERT INTO entity (kind, name, project_id, data) '
                    'VALUES (:kind, :name, :project_id, :data)'
                ),
                {
                    'kind': kind,
                    'name': r['name'],
                    'project_id': project_id,
                    'data': json.dumps(to_data(r)),
                },
            )
            mapping[(kind, r['id'])] = result.lastrowid

    copy_rows('fixture', 'fixture', lambda r: {
        'device_id': r['device_id'],
        'base_channel': r['base_channel'],
        'roles': _json(r['roles']) or {},
        'category': r['category'] if 'category' in r.keys() else None,
    })
    copy_rows('fixtureprofile', 'fixture_profile', lambda r: {
        'channel_count': r['channel_count'],
        'roles': _json(r['roles']) or {},
        'category': r['category'] if 'category' in r.keys() else None,
    }, scoped=False)
    copy_rows('scene', 'scene', lambda r: {'entries': _json(r['entries']) or []})
    copy_rows('sequence', 'sequence', lambda r: {
        'tracks': _json(r['tracks']) or [],
        'blocks': _json(r['blocks']) or [],
    })

    # Reecriture des references vers les ids renumerotes, partout ou un blob JSON peut en
    # contenir : graphes de blocs, styles de widgets, blocs de sequences (devenus des
    # entites), et instantanes de versions de vue.
    for table, column, key in (
        ('blockflow', 'graph_data', 'id'),
        ('widget', 'style', 'id'),
        ('entity', 'data', 'id'),
        ('viewversion', 'data', 'id'),
    ):
        if table not in tables:
            continue
        for r in bind.execute(sa.text(f'SELECT {key}, {column} FROM {table}')).mappings().all():
            blob = _json(r[column])
            if blob is None:
                continue
            bind.execute(
                sa.text(f'UPDATE {table} SET {column} = :v WHERE {key} = :k'),
                {'v': json.dumps(_remap(blob, mapping)), 'k': r[key]},
            )

    # widget.midi_binding -> une ligne binding de kind "midi"
    widget_cols = {c['name'] for c in inspector.get_columns('widget')}
    if 'midi_binding' in widget_cols:
        for r in bind.execute(sa.text('SELECT id, midi_binding FROM widget')).mappings().all():
            config = _json(r['midi_binding'])
            if not config:
                continue
            bind.execute(
                sa.text('INSERT INTO binding (widget_id, kind, config) VALUES (:w, :k, :c)'),
                {'w': r['id'], 'k': 'midi', 'c': json.dumps(config)},
            )

    with op.batch_alter_table('widget') as batch_op:
        if 'midi_binding' in widget_cols:
            batch_op.drop_column('midi_binding')
        if 'feedback_source' in widget_cols:
            batch_op.drop_column('feedback_source')

    for table in ('fixture', 'fixtureprofile', 'scene', 'sequence'):
        if table in tables:
            op.drop_table(table)


def downgrade() -> None:
    # Retour arriere non supporte : les tables de domaine avaient chacune leurs colonnes
    # typees et leurs ids d'origine, qu'on ne peut pas reconstituer a l'identique depuis un
    # blob generique renumerote. Repartir d'une sauvegarde.
    raise NotImplementedError(
        "downgrade non supporte pour d3f81c50a7b6 (R3) — restaurer une sauvegarde de la base"
    )
