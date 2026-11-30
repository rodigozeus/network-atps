"""analistas: nome registrado no Portal quando o nome informado não confere

Revision ID: c6d7e8f9a0b1
Revises: b5c6d7e8f9a0
Create Date: 2026-11-30 12:00:00.000000

"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op


revision: str = 'c6d7e8f9a0b1'
down_revision: Union[str, None] = 'b5c6d7e8f9a0'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # Só o admin vê; apagado quando o vínculo é confirmado (automática ou manualmente).
    op.add_column("analistas", sa.Column("nome_portal", sa.String(200), nullable=True))


def downgrade() -> None:
    op.drop_column("analistas", "nome_portal")
