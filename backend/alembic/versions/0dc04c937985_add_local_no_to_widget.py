"""add local_no to widget

Revision ID: 0dc04c937985
Revises: 5900e158b720
Create Date: 2026-09-17 00:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
import sqlmodel


# revision identifiers, used by Alembic.
revision: str = '0dc04c937985'
down_revision: Union[str, Sequence[str], None] = '5900e158b720'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    with op.batch_alter_table('widget', schema=None) as batch_op:
        batch_op.add_column(sa.Column('local_no', sa.Integer(), nullable=True))

    # Backfill : numérote chaque widget existant dans l'ordre de son id, par vue —
    # cf. modèle (Widget.local_no) pour la sémantique ("1er widget créé dans cette
    # vue" plutôt qu'une valeur arbitraire).
    conn = op.get_bind()
    rows = conn.execute(sa.text('SELECT id, view_id FROM widget ORDER BY view_id, id')).fetchall()
    counters: dict[int, int] = {}
    for widget_id, view_id in rows:
        counters[view_id] = counters.get(view_id, 0) + 1
        conn.execute(
            sa.text('UPDATE widget SET local_no = :n WHERE id = :id'),
            {'n': counters[view_id], 'id': widget_id},
        )

    with op.batch_alter_table('widget', schema=None) as batch_op:
        batch_op.alter_column('local_no', nullable=False)


def downgrade() -> None:
    """Downgrade schema."""
    with op.batch_alter_table('widget', schema=None) as batch_op:
        batch_op.drop_column('local_no')
