"""master open source sync modules

Revision ID: 20260522_0003
Revises: 20260521_0002
Create Date: 2026-05-22
"""
from typing import Sequence, Union

from alembic import op
from sqlalchemy import Column, DateTime, String, Text, inspect

from app import models


revision: str = "20260522_0003"
down_revision: Union[str, None] = "20260521_0002"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


APPOINTMENT_COLUMNS = {
    "google_calendar_event_id": Column("google_calendar_event_id", String(180), nullable=True),
    "google_calendar_id": Column("google_calendar_id", String(180), nullable=True),
    "sync_status": Column("sync_status", String(40), nullable=False, server_default="pending"),
    "google_meet_link": Column("google_meet_link", String(255), nullable=True),
    "last_synced_at": Column("last_synced_at", DateTime(timezone=True), nullable=True),
    "sync_error_message": Column("sync_error_message", Text(), nullable=True),
    "sync_direction": Column("sync_direction", String(40), nullable=True, server_default="internal_to_google"),
}


def upgrade() -> None:
    bind = op.get_bind()
    models.Base.metadata.create_all(bind=bind)
    inspector = inspect(bind)
    appointment_columns = {column["name"] for column in inspector.get_columns("appointments")}
    for name, column in APPOINTMENT_COLUMNS.items():
        if name not in appointment_columns:
            op.add_column("appointments", column)


def downgrade() -> None:
    for name in reversed(tuple(APPOINTMENT_COLUMNS.keys())):
        op.drop_column("appointments", name)
    for table_name in (
        "data_export_jobs",
        "ai_runtime_settings",
        "clinical_alerts",
        "clinical_decision_rules",
        "medication_catalog_items",
        "terminology_concepts",
    ):
        op.drop_table(table_name)
