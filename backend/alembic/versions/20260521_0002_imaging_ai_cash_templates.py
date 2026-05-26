"""imaging ai cash sessions and clinical templates

Revision ID: 20260521_0002
Revises: 20260521_0001
Create Date: 2026-05-21
"""
from typing import Sequence, Union

from alembic import op

from app import models


revision: str = "20260521_0002"
down_revision: Union[str, None] = "20260521_0001"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


NEW_TABLES = (
    "imaging_studies",
    "ai_imaging_analyses",
    "diagnostic_reports",
    "clinical_templates",
    "cash_sessions",
    "print_jobs",
)


def upgrade() -> None:
    bind = op.get_bind()
    models.Base.metadata.create_all(bind=bind)


def downgrade() -> None:
    for table_name in reversed(NEW_TABLES):
        op.drop_table(table_name)
