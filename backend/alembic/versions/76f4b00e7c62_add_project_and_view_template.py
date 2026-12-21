"""add_project_and_view_template

Revision ID: 76f4b00e7c62
Revises: a4dc64e84c82
Create Date: 2026-09-12 18:55:12.205338

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
import sqlmodel


# revision identifiers, used by Alembic.
revision: str = '76f4b00e7c62'
down_revision: Union[str, Sequence[str], None] = 'a4dc64e84c82'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    op.create_table(
        "project",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("name", sqlmodel.sql.sqltypes.AutoString(), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    op.execute("INSERT INTO project (id, name) VALUES (1, 'Défaut')")

    for table in ("device", "fixture", "scene"):
        with op.batch_alter_table(table, schema=None) as batch_op:
            batch_op.add_column(
                sa.Column("project_id", sa.Integer(), nullable=False, server_default="1")
            )
            batch_op.create_foreign_key(f"fk_{table}_project_id", "project", ["project_id"], ["id"])

    with op.batch_alter_table("view", schema=None) as batch_op:
        # nullable=True : les vues existantes sont backfillées à 1 (server_default), mais un
        # modèle (is_template=True) aura project_id=NULL désormais — bibliothèque globale, pas
        # de contrainte NOT NULL ici (cf. .dev/DECISIONS.md).
        batch_op.add_column(
            sa.Column("project_id", sa.Integer(), nullable=True, server_default="1")
        )
        batch_op.create_foreign_key("fk_view_project_id", "project", ["project_id"], ["id"])
        batch_op.add_column(
            sa.Column("is_template", sa.Boolean(), nullable=False, server_default=sa.false())
        )


def downgrade() -> None:
    """Downgrade schema."""
    with op.batch_alter_table("view", schema=None) as batch_op:
        batch_op.drop_column("is_template")
        batch_op.drop_constraint("fk_view_project_id", type_="foreignkey")
        batch_op.drop_column("project_id")

    for table in ("device", "fixture", "scene"):
        with op.batch_alter_table(table, schema=None) as batch_op:
            batch_op.drop_constraint(f"fk_{table}_project_id", type_="foreignkey")
            batch_op.drop_column("project_id")

    op.drop_table("project")
