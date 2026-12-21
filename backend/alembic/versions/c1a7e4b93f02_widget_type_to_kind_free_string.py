"""widget.type (enum VARCHAR(6)) -> widget.kind (chaine libre)

R2 : un widget est un fichier cote frontend (`lib/widgets/<kind>/`), donc en
ajouter un ne doit plus couter ni valeur d'enumeration ni migration. Regle du
meme coup la dette DETTE-ENUM-01 : la colonne etait declaree VARCHAR(6) alors
que l'enumeration comptait 17 valeurs, dont 8 plus longues que 6 caracteres
(`audioplayer`, `seqmonitor`, `checklist`...) — sans effet sous SQLite, qui
n'applique pas la longueur, mais qui aurait tronque sous PostgreSQL.

Renomme aussi la colonne `type` en `kind`, pour le meme mot partout : un bloc,
un Device, une Entity et un Binding ont tous un `kind`.

Revision ID: c1a7e4b93f02
Revises: 9d4a6c2e7f10
Create Date: 2026-09-23 18:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = 'c1a7e4b93f02'
down_revision: Union[str, Sequence[str], None] = '9d4a6c2e7f10'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # batch_alter_table : SQLite ne sait ni renommer ni retyper une colonne en place,
    # Alembic recree donc la table et recopie les donnees.
    with op.batch_alter_table('widget') as batch_op:
        batch_op.alter_column('type', new_column_name='kind', type_=sa.String(), existing_nullable=False)


def downgrade() -> None:
    with op.batch_alter_table('widget') as batch_op:
        batch_op.alter_column('kind', new_column_name='type', type_=sa.String(length=6), existing_nullable=False)
