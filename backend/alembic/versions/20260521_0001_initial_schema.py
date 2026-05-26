"""initial clinical platform schema

Revision ID: 20260521_0001
Revises:
Create Date: 2026-05-21
"""
from typing import Sequence, Union

from alembic import op

from app import models


revision: str = "20260521_0001"
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    bind = op.get_bind()
    models.Base.metadata.create_all(bind=bind)


def downgrade() -> None:
    bind = op.get_bind()
    models.Base.metadata.drop_all(bind=bind)
