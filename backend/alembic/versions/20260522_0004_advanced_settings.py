"""advanced settings configuration

Revision ID: 20260522_0004
Revises: 20260522_0003
Create Date: 2026-05-22
"""
from typing import Sequence, Union

from alembic import op

from app import models


revision: str = "20260522_0004"
down_revision: Union[str, None] = "20260522_0003"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    bind = op.get_bind()
    models.Base.metadata.create_all(bind=bind)


def downgrade() -> None:
    op.drop_table("clinic_configurations")
